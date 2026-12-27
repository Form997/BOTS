"""Dashboard fixture, scenario outcomes, and loopback HTTP gate."""
import json
import threading
import unittest
from http.server import HTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from INTERFACE.sun_dashboard.export import DATA, encoded_fixture, run_scenario
from INTERFACE.sun_dashboard.__main__ import Handler

class SunDashboardTests(unittest.TestCase):
    def test_fixture_matches_actual_vm_and_vault(self):
        self.assertEqual(DATA.read_text(encoding='utf-8'), encoded_fixture())

    def test_recovery_and_unknown_and_stop_are_distinct(self):
        d = json.loads(DATA.read_text(encoding='utf-8'))['scenarios']
        r, u, s = (d[n] for n in ('recovery','unknown','stop'))
        self.assertEqual(r['frames'][5]['task']['phase'], 'paused')
        self.assertEqual(r['frames'][16]['task']['phase'], 'paused')
        self.assertEqual(r['frames'][17]['task']['phase'], 'completed')
        self.assertEqual([m['receipt']['tick'] for m in r['memories']], [1,17])
        self.assertEqual([m['receipt']['value'] for m in r['memories']], [90,50])
        self.assertEqual(r['memories'][1]['recalled_steps'], ['baseline'])
        self.assertTrue(all(m['observed_state']=='observed' and m['replay_scope']=='computational_replay_only' for m in r['memories']))
        self.assertEqual(u['frames'][-1]['task']['phase'],'timed_out')
        self.assertFalse(u['memories'])
        self.assertEqual(s['frames'][-1]['task']['phase'],'stopped')
        self.assertTrue(s['frames'][-1]['life']['stopped'])
        self.assertEqual(s['frames'][-1]['life']['tick'],7)
        self.assertEqual(s['frames'][-2]['life']['tick'],7)
        for scenario in d.values():
            self.assertTrue(scenario['replay_verified'] and scenario['vault_verified'])
            self.assertTrue(all(f['life']['totals']=={'energy':560,'water':280} for f in scenario['frames']))
        with self.assertRaises(ValueError):
            run_scenario('external')

    def test_loopback_routes_and_origin_validation(self):
        with HTTPServer(('127.0.0.1',0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            url = f'http://127.0.0.1:{server.server_address[1]}'
            try:
                with urlopen(url+'/',timeout=3) as response:
                    self.assertIn('Mặt Trời • HAI ĐẤT DOTS'.encode('utf-8'),response.read())
                with urlopen(url+'/api/status',timeout=3) as response:
                    self.assertEqual(json.load(response)['mode'],'local-sun-vm')
                for req,code in (
                    (Request(url+'/README.md'),404),
                    (Request(url+'/api/run',data=b'{"scenario":"recovery"}',headers={'Content-Type':'application/json','Origin':'https://example.com'}),403),
                    (Request(url+'/api/run',data=b'{"scenario":"external"}',headers={'Content-Type':'application/json','Origin':url}),400),
                    (Request(url+'/api/status',headers={'Host':'example.com'}),403),
                ):
                    with self.assertRaises(HTTPError) as error:
                        urlopen(req,timeout=3)
                    self.assertEqual(error.exception.code,code)
                request = Request(url+'/api/run',data=b'{"scenario":"stop"}',headers={'Content-Type':'application/json','Origin':url})
                with urlopen(request,timeout=3) as response:
                    self.assertEqual(json.load(response)['frames'][-1]['task']['phase'],'stopped')
            finally:
                server.shutdown()
                thread.join(timeout=3)

if __name__ == '__main__':
    unittest.main()
