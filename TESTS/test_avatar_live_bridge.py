"""Live HTTP integration tests for INTERFACE/avatar_bridge.py -> DCVM/2.0 -> SQLite."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from INTERFACE.avatar_bridge import create_bridge_server


class TestAvatarLiveBridge(unittest.TestCase):
    def test_live_http_bridge_serves_studio_and_executes_manager_governance_over_dcvm2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "live_bridge.sqlite"
            server, runtime = create_bridge_server(host="127.0.0.1", port=0, db_path=db_path)
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()

            def get_json(path: str):
                with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as resp:
                    return json.loads(resp.read().decode("utf-8"))

            def post_json(path: str, payload: dict):
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}{path}",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    return json.loads(resp.read().decode("utf-8"))

            try:
                # 1. Serves 3D/VR Avatar Studio HTML
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as resp:
                    html = resp.read().decode("utf-8")
                    self.assertIn("avatarCanvas", html)
                    self.assertIn("/api/state", html)

                # 2. Live DCVM/2.0 state reports all 24 .dcog units + valid SQLite audit chain
                st = get_json("/api/state")
                self.assertEqual(st["mode"], "DCVM_2.0_LIVE")
                self.assertEqual(st["unit_count"], 24)
                self.assertTrue(st["audit_integrity"])
                self.assertGreaterEqual(len(st["proposals"]), 10)
                self.assertGreaterEqual(len(st["commands"]), 5)

                # 3. Approve proposal 0 & reject proposal 1
                res_app = post_json(
                    "/api/proposals/approve", {"goal_id": st["proposals"][0]["goal_id"]}
                )
                self.assertTrue(res_app["ok"])
                self.assertEqual(res_app["status"], "PLANNABLE")

                res_rej = post_json(
                    "/api/proposals/reject", {"goal_id": st["proposals"][1]["goal_id"]}
                )
                self.assertTrue(res_rej["ok"])
                self.assertEqual(res_rej["status"], "REJECTED")

                # 4. Authorize and execute a staged command
                res_cmd = post_json(
                    "/api/commands/execute", {"command_id": st["commands"][0]["command_id"]}
                )
                self.assertTrue(res_cmd["ok"])
                self.assertEqual(res_cmd["decision"], "ALLOW")

                # 5. Emergency Stop blocks subsequent commands fail-closed & keeps audit intact
                res_estop = post_json("/api/emergency-stop", {"reason": "Live integration drill"})
                self.assertTrue(res_estop["state"]["emergency_stopped"])

                res_blocked = post_json(
                    "/api/commands/execute", {"command_id": st["commands"][1]["command_id"]}
                )
                self.assertFalse(res_blocked["ok"])
                self.assertEqual(res_blocked["decision"], "DENY")
                self.assertTrue(res_blocked["state"]["audit_integrity"])
            finally:
                server.shutdown()
                server.server_close()
                runtime.close()
                thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
