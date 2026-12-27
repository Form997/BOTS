"""Environment, owner continuity, private MCP read boundary and feed controls."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import time
import unittest
from http.server import HTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from unittest.mock import patch

from DCL.life import LifeError
from INTERFACE.sun_runtime.environment import observation
from INTERFACE.sun_runtime.session import PersistentSun
from INTERFACE.sun_runtime.access import prepare_token, read_token, RuntimeReader
from INTERFACE.sun_dashboard.__main__ import Handler
from INTERFACE.sun_mcp.config import config, SHARED_TOOLS


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder=Path(self.temp.name)

    def new(self,name='sun.sqlite',feed='recovery',interval=60):
        session=PersistentSun(self.folder/name,interval,feed)
        self.addCleanup(session.close)
        return session

    def test_environment_controls_and_actual_clock(self):
        self.assertEqual(observation('unknown',1),{})
        with self.assertRaises(LifeError):
            observation('real-weather',1)
        s=self.new(interval=1)
        s.start_clock()
        deadline=time.monotonic()+6
        while s.status()['life']['tick']<1 and time.monotonic()<deadline:
            time.sleep(.05)
        s.close()
        recovered=self.new()
        self.assertGreaterEqual(recovered.status()['life']['tick'],1)
        self.assertEqual(recovered.status()['life']['senses']['warmth'],90)
        self.assertEqual(recovered.status()['environment']['source'],'synthetic_environment')
        self.assertEqual(recovered.memory()['records'][0]['receipt']['value'],90)
        self.assertEqual(recovered.entity_id,s.entity_id)

    def test_synthetic_feed_mission_and_no_feed_control_across_restart(self):
        s=self.new()
        control=self.new('control.sqlite','unknown')
        for tick in range(1,21):
            if tick==11:
                ident=s.entity_id
                trace=s.trace['sha256']
                s.close()
                s=self.new()
                self.assertEqual(s.entity_id,ident)
                self.assertEqual(s.trace['sha256'],trace)
            s.advance(s.trace['sha256'],observation('recovery',tick))
            control.advance(control.trace['sha256'],observation('unknown',tick))
        self.assertEqual(s.status()['task']['phase'],'completed')
        self.assertEqual(s.status()['life']['totals'],{'energy':560,'water':280})
        self.assertEqual([r['receipt']['value'] for r in s.memory()['records']],[90,50])
        self.assertEqual(control.status()['task']['phase'],'timed_out')
        self.assertFalse(control.memory()['records'])
        self.assertIsNone(control.status()['life']['senses']['warmth'])
        snap=s.snapshot()
        self.assertEqual(snap['status']['trace_sha256'],snap['memory']['trace_sha256'])
        self.assertEqual(snap['projection']['trace_sha256'],snap['status']['trace_sha256'])

    def test_04_vault_compatible_no_reset(self):
        s=self.new(feed='unknown')
        s.advance(s.trace['sha256'],{'greeting':1})
        ident=s.entity_id
        seal=s.trace['sha256']
        s.close()
        s=self.new(feed='recovery')
        self.assertEqual(s.entity_id,ident)
        self.assertEqual(s.trace['sha256'],seal)
        self.assertIn('does not label past',s.status()['environment']['history_note'])

    def test_private_capability_and_shared_revision(self):
        s=self.new()
        s.advance(s.trace['sha256'],observation('recovery',1))
        token_file=self.folder/'mcp.token'
        token=prepare_token(token_file)
        self.assertEqual(prepare_token(token_file),token)
        if os.name!='nt':
            token_file.chmod(0o644)
            with self.assertRaises(LifeError):
                read_token(token_file)
            token_file.chmod(0o600)
        wrong=self.folder/'wrong.token'
        prepare_token(wrong)
        with HTTPServer(('127.0.0.1',0),Handler) as server:
            server.sun_session=s
            server.mcp_token=token
            thread=Thread(target=server.serve_forever,daemon=True)
            thread.start()
            port=server.server_address[1]
            url=f'http://127.0.0.1:{port}'
            try:
                reader=RuntimeReader(port,token_file)
                with urlopen(url+'/api/runtime/status',timeout=5) as r:
                    browser=json.load(r)
                snap=reader.snapshot()
                self.assertEqual(snap['status'],browser['status'])
                self.assertEqual(snap['projection'],browser['projection'])
                self.assertEqual(snap['memory']['entity_id'],browser['status']['entity_id'])
                for headers in ({},{'Authorization':'Bearer '+token,'Host':'example.com'}):
                    with self.assertRaises(HTTPError) as e:
                        urlopen(Request(url+'/api/runtime/mcp',headers=headers),timeout=5)
                    self.assertEqual(e.exception.code,403)
                with self.assertRaises(LifeError):
                    RuntimeReader(port,wrong).snapshot()
                # No write endpoint using a capability token.
                with self.assertRaises(HTTPError) as e:
                    urlopen(Request(url+'/api/runtime/mcp',data=b'{}',headers={'Authorization':'Bearer '+token}),timeout=5)
                self.assertEqual(e.exception.code,404)
                # A restarted client must not silently switch to another ID.
                foreign=self.new('other.sqlite')
                server.sun_session=foreign
                with self.assertRaises(LifeError):
                    reader.snapshot()
                server.sun_session=s
                self.assertEqual(reader.snapshot()['status']['entity_id'],s.entity_id)
                # Rotating the token denies the existing client rather than
                # silently reading fresh credentials on its next call.
                token_file.unlink()
                server.mcp_token=prepare_token(token_file)
                with self.assertRaises(LifeError):
                    reader.snapshot()
                self.assertEqual(RuntimeReader(port,token_file).snapshot()['status']['entity_id'],s.entity_id)
            finally:
                server.shutdown()
                thread.join(timeout=5)
        with self.assertRaises(LifeError):
            reader.snapshot()

    def test_configuration_local_only(self):
        f=self.folder/'mcp.token'
        c=config('gemini-cli',runtime_port=8765,runtime_token_file=f)['mcpServers']['sun']
        self.assertEqual(c['includeTools'],list(SHARED_TOOLS))
        self.assertEqual(c['args'][1:],['--runtime-port','8765','--runtime-token-file',str(f)])
        self.assertNotIn('--interactive',c['args'])
        for args in ({'runtime_port':8765},{'runtime_token_file':f},{'runtime_port':False,'runtime_token_file':f}):
            with self.assertRaises(ValueError):
                config('codex',**args)
        with self.assertRaises(ValueError):
            config('copilot-repo',runtime_port=8765,runtime_token_file=f)


if __name__=='__main__':
    unittest.main()
