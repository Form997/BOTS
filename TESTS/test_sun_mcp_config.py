"""Config generator never writes settings and never grants interactive authority."""
import json
import sys
import tomllib
import unittest
from pathlib import Path

from INTERFACE.sun_mcp.config import config, CLIENTS, ROOT, READ_TOOLS


class SunMcpConfigTests(unittest.TestCase):
    def test_local_profiles_absolute_readonly(self):
        for client in CLIENTS:
            if client=='copilot-repo': continue
            with self.subTest(client=client):
                c=config(client)
                if client=='codex':
                    spec=tomllib.loads(c)['mcp_servers']['sun']
                elif client=='deepseek-harness':
                    spec=c
                else:
                    spec=c['servers' if client=='vscode' else 'mcpServers']['sun']
                self.assertEqual(Path(spec['command']),Path(sys.executable))
                self.assertEqual(spec['args'], [str(ROOT/'INTERFACE/sun_mcp/launch.py')])
                self.assertNotIn('--interactive',spec['args'])

    def test_copilot_allowlist_matches_repository(self):
        actual=json.loads((ROOT/'.github/mcp.json').read_text(encoding='utf-8'))
        self.assertEqual(actual,config('copilot-repo'))
        self.assertEqual(actual['mcpServers']['sun']['tools'],list(READ_TOOLS))

    def test_unknown_clients_are_not_fabricated(self):
        with self.assertRaises(ValueError):
            config('chatgpt-web')
        with self.assertRaises(ValueError):
            config('deepseek-api')

if __name__=='__main__':
    unittest.main()
