"""Tests for HAI DAT DOTS V3 Phase 2: DCL 3.0.0 (plan, revoke, reflect), DCLB/3.0, DCVM/3.0, and Mic UI."""

from __future__ import annotations

import unittest
from pathlib import Path

from CORE.dots_foundation import AuditLog, EvidenceRegistry
from DCL.dcl_lang import (
    DclGovernanceError,
    DclVirtualMachine,
    compile_to_dcb,
    decode_dcb,
    lower_to_ir,
    parse_dcl,
)
from MEMORY.dots_memory import MemoryStore

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestDclV3(unittest.TestCase):
    def test_v3_autonomous_planner_dcog_compiles_to_dclb3_and_executes_on_dcvm3(self) -> None:
        src = (REPO_ROOT / "NEURAL_SYSTEM" / "v3_autonomous_planner.dcog").read_text(encoding="utf-8")
        dcb = compile_to_dcb(lower_to_ir(parse_dcl(src)))
        decoded = decode_dcb(dcb)
        self.assertEqual(decoded.version, (3, 0))

        audit = AuditLog()
        vm = DclVirtualMachine(
            evidence=EvidenceRegistry(),
            memory=MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit),
            audit=audit,
        )
        rep = vm.execute_dcb(dcb)
        self.assertTrue(rep.halted_cleanly)
        self.assertIn("v3_sync_dag", rep.banks.g_bank_plans)
        self.assertEqual(len(rep.banks.g_bank_plans["v3_sync_dag"]["steps"]), 3)
        self.assertIn("revoke_legacy_adapter", rep.banks.g_bank_revocations)
        self.assertEqual(rep.banks.g_bank_nodes["legacy_adapter"]["trust_status"], "revoked")
        self.assertIn("planner_reflection", rep.banks.a_bank_reflections)
        self.assertTrue(audit.verify_integrity())

    def test_dcl_g16_g17_g18_reject_invalid_plan_revoke_and_reflect(self) -> None:
        bad_plan = """
        unit bad_plan v3.0.0 {
            signal s1 : telemetry from "hd-dots:node:n1" @internal;
            claim c1 := "ok" state observed from [s1] conf 0.9;
            propose p1 outcome "act" when "done" risk R1 evidence [c1];
            plan pl1 goal p1 steps ["s1"] rollback "" risk R1;
        }
        """
        with self.assertRaises(DclGovernanceError) as ctx1:
            lower_to_ir(parse_dcl(bad_plan))
        self.assertIn("DCL-G-16", str(ctx1.exception))

        bad_revoke = """
        unit bad_rev v3.0.0 {
            signal s1 : telemetry from "hd-dots:node:n1" @internal;
            claim c1 := "ok" state observed from [s1] conf 0.9;
            revoke r1 target c1 reason "test" authority "untrusted:user";
        }
        """
        with self.assertRaises(DclGovernanceError) as ctx2:
            lower_to_ir(parse_dcl(bad_revoke))
        self.assertIn("DCL-G-17", str(ctx2.exception))

        bad_reflect = """
        unit bad_ref v3.0.0 {
            signal s1 : telemetry from "hd-dots:node:n1" @internal;
            claim c1 := "ok" state observed from [s1] conf 0.9;
            reflect rf1 on c1 affect (V=2.5, R=0.5, I=0.5, N=0.5, S=0.5) summary "too high";
        }
        """
        with self.assertRaises(DclGovernanceError) as ctx3:
            lower_to_ir(parse_dcl(bad_reflect))
        self.assertIn("DCL-G-18", str(ctx3.exception))

    def test_avatar_studio_has_governed_mic_control_and_bottom_left_subtitles(self) -> None:
        html = (REPO_ROOT / "INTERFACE" / "avatar_studio" / "index.html").read_text(encoding="utf-8")
        for marker in ("btnMic", "SpeechRecognition", "subtitleBox", "subtitleText", "Micro: TẮT"):
            self.assertIn(marker, html)


if __name__ == "__main__":
    unittest.main()
