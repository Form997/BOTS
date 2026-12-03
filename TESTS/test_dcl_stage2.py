"""Stage 2 tests: DCL 0.3 use, classification-safe route, epistemic guard, and DCVM trace."""

from __future__ import annotations

import unittest
from pathlib import Path

from CORE.dots_foundation import AuditLog, EvidenceRegistry
from DCL.dcl_lang import (
    DclGovernanceError,
    DclVirtualMachine,
    compile_to_dcb,
    lower_to_ir,
    parse_dcl,
)
from MEMORY.dots_memory import MemoryStore

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestDclStage2(unittest.TestCase):
    def test_cns_orchestrator_dcl_03_use_route_guard_and_vm_trace(self) -> None:
        src = (REPO_ROOT / "NEURAL_SYSTEM" / "cns_orchestrator.dcog").read_text(encoding="utf-8")
        dcb = compile_to_dcb(lower_to_ir(parse_dcl(src)))

        audit = AuditLog()
        vm = DclVirtualMachine(
            evidence=EvidenceRegistry(),
            memory=MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit),
            audit=audit,
        )
        report = vm.execute_dcb(dcb, trace=True)

        self.assertTrue(report.halted_cleanly)
        self.assertEqual(report.banks.g_bank_imports["sec_guard"], "cns_signal_guard")
        self.assertEqual(report.banks.g_bank_imports["infra_gov"], "resource_governor")
        self.assertEqual(
            report.banks.g_bank_routes["sec_to_audit"]["classification"], "confidential"
        )

        # Live guard evaluation on DCVM:
        # breach_confirmed was verified -> on_verified_breach triggers True
        # breach_obs stayed observed -> on_unverified_hold triggers False
        self.assertTrue(report.banks.g_bank_guards["on_verified_breach"]["triggered"])
        self.assertFalse(report.banks.g_bank_guards["on_unverified_hold"]["triggered"])

        # Step-by-step trace recorded for every executed instruction including HALT.
        self.assertEqual(len(report.trace), report.instructions_executed)
        self.assertEqual(report.trace[-1].opcode, "OP_HALT")
        self.assertTrue(audit.verify_integrity())

    def test_dcl_g_11_route_blocks_classification_downgrade(self) -> None:
        bad = """
        unit bad_route v0.3.0 {
            signal secret_sig : security from "hd-dots:node:n1" @confidential;
            route leak from secret_sig to "hd-dots:unit:public-feed" @public;
        }
        """
        with self.assertRaises(DclGovernanceError) as ctx:
            lower_to_ir(parse_dcl(bad))
        self.assertTrue(any(d.rule_id == "DCL-G-11" for d in ctx.exception.diagnostics))

    def test_dcl_g_12_guard_blocks_affect_condition_and_raw_command_action(self) -> None:
        bad = """
        unit bad_guard v0.3.0 {
            signal s1 : text from "hd-dots:node:n1" @internal;
            claim c1 := "Alert" state observed from [s1] conf 0.8;
            affect a1 := (V=-0.5, R=0.9, I=0.9, N=0.5, S=0.8) on c1;
            command cmd1 cap "node.reboot" on "n1" risk R2 approval "hd-dots:approval:A1";
            propose p1 outcome "Check" when "done" risk R1 evidence [c1];
            guard g_bad_cond when a1 is observed then p1;
            guard g_bad_act  when c1 is observed then cmd1;
        }
        """
        with self.assertRaises(DclGovernanceError) as ctx:
            lower_to_ir(parse_dcl(bad))
        g12 = [d for d in ctx.exception.diagnostics if d.rule_id == "DCL-G-12"]
        self.assertGreaterEqual(len(g12), 2)


if __name__ == "__main__":
    unittest.main()
