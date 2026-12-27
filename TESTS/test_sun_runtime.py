"""Persistent clock acceptance, real process restart, single owner, fail closed."""
import json
from contextlib import closing
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from unittest.mock import patch

from DCL.life import LifeError
from INTERFACE.sun_runtime.session import PersistentSun


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / 'sun.sqlite'

    def make(self, interval=60):
        s = PersistentSun(self.db, interval)
        self.addCleanup(s.close)
        return s

    def test_identity_memory_restart_and_stop(self):
        s = self.make()
        initial = s.status()
        self.assertEqual(initial['life']['tick'], 0)
        warm = s.advance(initial['trace_sha256'], {'warmth':90,'food_near':1,'water_near':1,'greeting':1})
        self.assertEqual(warm['status']['life']['states']['familiar'], 3)
        self.assertEqual(warm['status']['life']['totals'], {'energy':560,'water':280})
        memory = s.memory()
        self.assertEqual(len(memory['records']), 1)
        self.assertEqual(memory['records'][0]['observed_state'], 'observed')
        self.assertEqual(memory['records'][0]['replay_scope'], 'computational_replay_only')
        committed = s.trace.copy()
        with self.assertRaises(LifeError):
            s.advance(initial['trace_sha256'], {})
        with self.assertRaises(LifeError):
            PersistentSun(self.db)
        s.close()
        recovered = self.make()
        self.assertEqual(recovered.trace, committed)
        self.assertEqual(recovered.status()['entity_id'], initial['entity_id'])
        self.assertEqual(recovered.memory(), memory)
        stopped = recovered.stop(recovered.status()['trace_sha256'])
        recovered.close()
        again = self.make(1)
        again.start_clock()
        self.assertEqual(again.status()['clock']['state'], 'stopped')
        self.assertEqual(again.status()['trace_sha256'], stopped['status']['trace_sha256'])
        with self.assertRaises(LifeError):
            again.advance(again.status()['trace_sha256'], {})

    def test_complete_mission_across_restart(self):
        from INTERFACE.sun_dashboard.export import ROOT
        frames=json.loads((ROOT/'DCL/life/examples/recovery.json').read_text(encoding='utf-8'))
        s=self.make()
        for frame in frames[:10]:
            s.advance(s.status()['trace_sha256'], frame['senses'])
        ident=s.entity_id
        self.assertEqual(s.status()['task']['phase'],'paused')
        s.close()
        s=self.make()
        self.assertEqual(s.entity_id,ident)
        for frame in frames[10:]:
            s.advance(s.status()['trace_sha256'], frame['senses'])
        self.assertEqual(s.status()['task']['phase'],'completed')
        self.assertEqual([r['receipt']['value'] for r in s.memory()['records']],[90,50])
        self.assertEqual(s.memory()['records'][1]['recalled_steps'],['baseline'])
        self.assertEqual(s.status()['life']['totals'],{'energy':560,'water':280})

    def test_actual_timer_unknown_and_fault(self):
        s = self.make(1)
        s.start_clock()
        self.assertEqual(s.status()['clock']['state'], 'running')
        deadline = time.monotonic() + 6
        while s.status()['life']['tick'] < 1 and time.monotonic() < deadline:
            time.sleep(.05)
        st = s.status()
        self.assertGreaterEqual(st['life']['tick'], 1)
        self.assertIsNone(st['life']['senses']['warmth'])
        self.assertFalse(s.memory()['records'])
        with patch.object(s, '_ingest', side_effect=LifeError('test disk fault')):
            deadline = time.monotonic() + 6
            while s.status()['clock']['state'] != 'fault' and time.monotonic() < deadline:
                time.sleep(.05)
        fault = s.status()
        self.assertEqual(fault['clock']['state'], 'fault')
        self.assertEqual(fault['trace_sha256'], st['trace_sha256'])
        with self.assertRaises(LifeError):
            s.advance(fault['trace_sha256'], {})
        s.close()
        self.assertEqual(self.make().status()['trace_sha256'], st['trace_sha256'])

    def test_budget_clock_stops_without_reset(self):
        with patch('INTERFACE.sun_mcp.session.MAX_STEPS', 1), patch('INTERFACE.sun_runtime.session.MAX_STEPS', 1):
            s = self.make()
            one = s.advance(s.status()['trace_sha256'], {})
            s.start_clock()
            self.assertEqual(s.status()['clock']['state'], 'budget_exhausted')
            with self.assertRaises(LifeError):
                s.advance(one['status']['trace_sha256'], {})
            self.assertTrue(s.stop(one['status']['trace_sha256'])['status']['life']['stopped'])

    def test_tamper_not_overwritten(self):
        s = self.make()
        s.advance(s.status()['trace_sha256'], {})
        s.close()
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("UPDATE runs SET trace_sha='invalid'")
        with self.assertRaises(LifeError):
            PersistentSun(self.db)
        with closing(sqlite3.connect(self.db)) as conn, conn:
            self.assertEqual(conn.execute('SELECT trace_sha FROM runs').fetchone()[0], 'invalid')

    def test_reject_foreign_db_and_bad_clock(self):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute('CREATE TABLE unrelated (value INTEGER)')
        for interval in [False,0,3601,1.5]:
            with self.assertRaises(LifeError):
                PersistentSun(self.db, interval)
        with self.assertRaises(LifeError):
            PersistentSun(self.db)
        with closing(sqlite3.connect(self.db)) as conn, conn:
            self.assertEqual(conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall(), [('unrelated',)])

    def start_process(self, interval):
        # Use a controlled ephemeral port. Log to a real file to avoid pipe
        # buffering/readline deadlock on Windows.
        path = Path(self.tmp.name)/f'server-{time.monotonic_ns()}.log'
        with path.open('wb') as log:
            p = subprocess.Popen([sys.executable,'-m','INTERFACE.sun_dashboard','--port','0','--interactive',
                                  '--state-db',str(self.db),'--tick-seconds',str(interval)],
                                 stdout=log,stderr=subprocess.STDOUT)
        def cleanup():
            if p.poll() is None:
                p.kill()
            p.wait(timeout=10)
        self.addCleanup(cleanup)
        deadline = time.monotonic()+15
        while time.monotonic()<deadline:
            content = path.read_text(encoding='utf-8',errors='replace')
            match = re.search(r'http://127\.0\.0\.1:(\d+)/', content)
            if match:
                return p, 'http://127.0.0.1:'+match[1]
            if p.poll() is not None:
                self.fail(content)
            time.sleep(.05)
        self.fail('server startup timeout: '+path.read_text(errors='replace'))

    def test_real_http_process_crash_and_recovery(self):
        p, url = self.start_process(1)
        def get(base, path='/api/runtime/status'):
            with urlopen(base+path, timeout=5) as r:
                return json.load(r)
        init = get(url)['status']
        deadline = time.monotonic()+6
        while get(url)['status']['life']['tick']<1 and time.monotonic()<deadline:
            time.sleep(.05)
        before = get(url)['status']
        self.assertGreaterEqual(before['life']['tick'],1)
        self.assertEqual(before['clock']['state'],'running')
        # A second process must not administer the same entity.
        competing=subprocess.run([sys.executable,'-m','INTERFACE.sun_dashboard','--port','0','--interactive',
                                   '--state-db',str(self.db)],capture_output=True,timeout=8)
        self.assertNotEqual(competing.returncode,0)
        self.assertIn(b'Runtime already owned',competing.stderr)
        before = get(url)['status']
        p.kill()
        p.wait(timeout=10)
        time.sleep(1.1)  # Offline time must not generate fake observations.
        p2, fresh = self.start_process(60)
        after = get(fresh)['status']
        self.assertEqual(after['entity_id'],init['entity_id'])
        self.assertGreaterEqual(after['life']['tick'],before['life']['tick'])
        self.assertLessEqual(after['life']['tick'],before['life']['tick']+1)
        self.assertFalse(after['clock']['offline_catchup'])
        frozen = after['trace_sha256']
        self.assertEqual(get(fresh)['status']['trace_sha256'], frozen)
        def post(body, origin=fresh):
            request = Request(fresh+'/api/dialogue',data=json.dumps(body).encode(),
                              headers={'Content-Type':'application/json','Origin':origin})
            with urlopen(request,timeout=5) as r:
                return json.load(r)
        with self.assertRaises(HTTPError) as exc:
            post({'intent':'hello','expected_trace_sha256':frozen},'https://example.org')
        self.assertEqual(exc.exception.code,403)
        hello = post({'intent':'hello','expected_trace_sha256':frozen})
        self.assertIn('acknowledge_greeting', hello['events'])
        stopped = post({'intent':'stop','expected_trace_sha256':hello['status']['trace_sha256']})
        self.assertTrue(stopped['status']['life']['stopped'])
        p2.kill(); p2.wait(timeout=10)
        _, third = self.start_process(1)
        self.assertEqual(get(third)['status']['clock']['state'],'stopped')
        self.assertEqual(get(third)['status']['trace_sha256'],stopped['status']['trace_sha256'])


if __name__ == '__main__':
    unittest.main()
