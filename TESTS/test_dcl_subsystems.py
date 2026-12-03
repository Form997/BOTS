"""Tests compiling and running DOTS subsystem modules authored directly in DCL (.dcog -> .dcb -> DCVM)."""

from __future__ import annotations

import unittest
from pathlib import Path

from CORE.dots_foundation import AuditLog, EpistemicState, EvidenceRegistry
from DCL.dcl_lang import (
    DclGovernanceError,
    DclVirtualMachine,
    compile_to_dcb,
    lower_to_ir,
    parse_dcl,
)
from MEMORY.dots_memory import MemoryStore

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestDclSubsystemModules(unittest.TestCase):
    def _compile_and_run_file(self, rel_path: str):
        src = (REPO_ROOT / rel_path).read_text(encoding="utf-8")
        dcb = compile_to_dcb(lower_to_ir(parse_dcl(src)))
        audit = AuditLog()
        evidence = EvidenceRegistry()
        memory = MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit)
        vm = DclVirtualMachine(evidence=evidence, memory=memory, audit=audit)
        report = vm.execute_dcb(dcb)
        self.assertTrue(report.halted_cleanly)
        self.assertTrue(audit.verify_integrity())
        return report, memory

    def test_sandbox_self_improve_guard_dcl(self) -> None:
        report, memory = self._compile_and_run_file("SANDBOX/self_improve_guard.dcog")
        self.assertIn("exp_branch", report.banks.g_bank_sandboxes)
        self.assertEqual(report.banks.g_bank_sandboxes["exp_branch"]["release_gate"], "manager")
        self.assertEqual(report.banks.g_bank_sandboxes["exp_branch"]["net_policy"], "isolated")
        self.assertEqual(
            report.banks.e_bank_claims["release_ready"].epistemic_state,
            EpistemicState.VERIFIED,
        )
        self.assertEqual(len(memory.retrieve(requester_scope="scope:sandbox")), 1)

    def test_security_reflex_thermal_cutoff_dcl(self) -> None:
        report, _ = self._compile_and_run_file("SECURITY/reflex_thermal_cutoff.dcog")
        self.assertIn("thermal_cutoff", report.banks.g_bank_reflexes)
        self.assertEqual(report.banks.g_bank_reflexes["thermal_cutoff"]["risk_class"], "R4")
        self.assertIn("hardware_fault_diag", report.banks.e_bank_abstentions)

    def test_pns_node_enrollment_dcl(self) -> None:
        report, _ = self._compile_and_run_file("NEURAL_SYSTEM/pns_node_enrollment.dcog")
        node = report.banks.g_bank_nodes["env_sensor_07"]
        self.assertEqual(node["granted_caps"], ["sensor.temp.read"])
        self.assertNotIn("sensor.camera.stream", node["granted_caps"])
        self.assertNotIn("sensor.mic.stream", node["granted_caps"])

    def test_affect_salience_prioritizer_dcl(self) -> None:
        report, _ = self._compile_and_run_file("AFFECT/salience_prioritizer.dcog")
        hyp = report.banks.e_bank_claims["degradation_hyp"]
        self.assertEqual(hyp.epistemic_state, EpistemicState.HYPOTHESIZED)
        self.assertIsNotNone(hyp.affect)
        self.assertIn("inspect_storage", report.banks.g_bank_proposals)

    def test_compile_time_governance_blocks_unsafe_reflex_sandbox_and_node(self) -> None:
        bad = """
        unit unsafe_unit v0.2.0 {
            reflex bad_rfx on "always" limit 1.0 cap "policy.override" risk R4;
            sandbox bad_sbx branch "exp" cpu 2.0 mem 1024.0 net isolated release_gate auto;
            node bad_node class "edge" declare ["sensor.read"] grant ["sensor.read", "root.exec"] trust active;
        }
        """
        unit = parse_dcl(bad)
        with self.assertRaises(DclGovernanceError) as ctx:
            lower_to_ir(unit)
        rules = {d.rule_id for d in ctx.exception.diagnostics}
        self.assertIn("DCL-G-08", rules)
        self.assertIn("DCL-G-09", rules)
        self.assertIn("DCL-G-10", rules)


if __name__ == "__main__":
    unittest.main()
