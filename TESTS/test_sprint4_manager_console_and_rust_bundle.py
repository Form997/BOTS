"""Sprint 4 tests: Human Manager Governance Console over .dcogm + Rust bundle boot parity."""

from __future__ import annotations

import tempfile
import unittest
import json
from pathlib import Path

from CORE.dots_foundation import AuthorizationOutcome, RiskClass
from CORE.manager_console import ManagerGovernanceConsole
from DCL.dcl_build import build_workspace
from DCL.dcl_lang import pack_mesh_bundle
from NEURAL_SYSTEM.cns_core import GoalStatus

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestSprint4ManagerConsoleAndRustBundle(unittest.TestCase):
    def test_manager_console_boot_approve_reject_execute_and_emergency_stop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dcb_dir = Path(tmp) / "dcb"
            bundle_path = Path(tmp) / "dots.dcogm"
            db_path = Path(tmp) / "manager.sqlite"

            build_workspace(repo_root=REPO_ROOT, out_dir=dcb_dir, verify_on_vm=False)
            blobs = [p.read_bytes() for p in sorted(dcb_dir.glob("*.dcb"))]
            bundle_path.write_bytes(pack_mesh_bundle(blobs))

            console = ManagerGovernanceConsole(db_path=db_path)
            try:
                mesh_rep = console.boot_bundle(bundle_path)
                self.assertEqual(len(mesh_rep.execution_order), len(json.loads((Path(__file__).resolve().parents[1] / "dots.dcog.json").read_text(encoding="utf-8"))["modules"]))

                proposals = console.list_proposals()
                commands = console.list_staged_commands()
                self.assertGreaterEqual(len(proposals), 8)
                self.assertGreaterEqual(len(commands), 5)

                # Manager approves one proposal and rejects another.
                p_approve = console.approve_proposal(
                    proposals[0].goal_id, reason="Reviewed evidence and approved"
                )
                self.assertEqual(p_approve.status, GoalStatus.PLANNABLE)

                p_reject = console.reject_proposal(
                    proposals[1].goal_id, reason="Deferred until next maintenance window"
                )
                self.assertEqual(p_reject.status, GoalStatus.REJECTED)

                # Manager authorizes and executes an R3 command once.
                r3_cmds = [c for c in commands if c.risk_class == RiskClass.R3]
                self.assertGreaterEqual(len(r3_cmds), 2)
                ran = []
                out1 = console.authorize_and_execute_command(
                    r3_cmds[0].command_id, lambda c: ran.append(c.command_id) or "executed"
                )
                self.assertTrue(out1.executed)
                self.assertEqual(out1.decision.outcome, AuthorizationOutcome.ALLOW)
                self.assertEqual(len(ran), 1)

                # Emergency stop immediately blocks all subsequent command execution fail-closed.
                console.emergency_stop(reason="Operator drill")
                out2 = console.authorize_and_execute_command(
                    r3_cmds[1].command_id, lambda c: ran.append(c.command_id)
                )
                self.assertFalse(out2.executed)
                self.assertEqual(out2.decision.outcome, AuthorizationOutcome.DENY)
                self.assertEqual(len(ran), 1)

                self.assertTrue(console.verify_audit_integrity())
            finally:
                console.close()

    def test_rust_stage1_bundle_boot_source_present(self) -> None:
        bundle_rs = REPO_ROOT / "DCL" / "dcvm-rs" / "src" / "bundle.rs"
        self.assertTrue(bundle_rs.is_file())
        self.assertIn("pub fn boot_dcogm_bundle(", bundle_rs.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
