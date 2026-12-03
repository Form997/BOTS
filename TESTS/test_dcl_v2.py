"""DCL V2 (2.0.0) Tests: Multi-Agent Delegation, Epistemic Dispute, Memory Recall, DCL-G-13..15."""

from __future__ import annotations

import unittest
from pathlib import Path

from CORE.dots_foundation import AuditLog, EpistemicState, EvidenceRegistry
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


class TestDclV2(unittest.TestCase):
    def test_v2_multi_agent_council_executes_dispute_delegate_and_recall_on_dcvm2(self) -> None:
        # First run world_model_conflict so scope:world_model has a stored episodic memory to recall!
        wm_src = (REPO_ROOT / "NEURAL_SYSTEM" / "world_model_conflict.dcog").read_text(encoding="utf-8")
        v2_src = (REPO_ROOT / "NEURAL_SYSTEM" / "v2_multi_agent_council.dcog").read_text(encoding="utf-8")

        wm_dcb = compile_to_dcb(lower_to_ir(parse_dcl(wm_src)))
        v2_dcb = compile_to_dcb(lower_to_ir(parse_dcl(v2_src)))
        self.assertGreaterEqual(decode_dcb(v2_dcb).version, (2, 0))

        audit = AuditLog()
        mem = MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit)
        vm = DclVirtualMachine(evidence=EvidenceRegistry(), memory=mem, audit=audit)

        vm.execute_dcb(wm_dcb)
        rep = vm.execute_dcb(v2_dcb)

        self.assertTrue(rep.halted_cleanly)
        self.assertEqual(len(rep.banks.g_bank_agents), 2)
        self.assertEqual(len(rep.banks.g_bank_delegations), 2)
        # OP_DISPUTE marked both claims DISPUTED in E_BANK!
        self.assertEqual(rep.banks.e_bank_claims["alpha_ok"].epistemic_state, EpistemicState.DISPUTED)
        self.assertEqual(rep.banks.e_bank_claims["beta_fail"].epistemic_state, EpistemicState.DISPUTED)
        # Guard fired because alpha_ok is now disputed!
        self.assertTrue(rep.banks.g_bank_guards["on_disputed_alpha"]["triggered"])
        # OP_RECALL retrieved the episodic memory stored by world_model_conflict!
        self.assertEqual(len(rep.banks.m_bank_recalls["prior_conflicts"]), 1)
        self.assertTrue(audit.verify_integrity())

    def test_v2_avatar_vr_world_executes_cleanly(self) -> None:
        src = (REPO_ROOT / "NEURAL_SYSTEM" / "v2_avatar_vr_world.dcog").read_text(encoding="utf-8")
        dcb = compile_to_dcb(lower_to_ir(parse_dcl(src)))
        audit = AuditLog()
        vm = DclVirtualMachine(
            evidence=EvidenceRegistry(),
            memory=MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit),
            audit=audit,
        )
        rep = vm.execute_dcb(dcb)
        self.assertTrue(rep.halted_cleanly)
        self.assertIn("gesture_planner", rep.banks.g_bank_agents)
        self.assertIn("plan_welcome_motion", rep.banks.g_bank_delegations)
        self.assertTrue(rep.banks.g_bank_guards["on_vr_ready"]["triggered"])

    def test_v2_governance_rules_dcl_g_13_14_15_block_unsafe_constructs(self) -> None:
        bad = """
        unit bad_v2 v2.0.0 {
            signal s1 : text from "hd-dots:node:n1" @internal;
            claim c1 := "obs" state observed from [s1] conf 0.9;
            agent bad_agt role "rogue" cap ["policy.override"] budget 0.0 sandbox open;
            delegate bad_del to bad_agt task "nuke" evidence [c1] risk R3;
            dispute bad_disp between [c1, c1] reason "self contradiction";
        }
        """
        with self.assertRaises(DclGovernanceError) as ctx:
            lower_to_ir(parse_dcl(bad))
        rules = {d.rule_id for d in ctx.exception.diagnostics}
        self.assertIn("DCL-G-13", rules)
        self.assertIn("DCL-G-14", rules)
        self.assertIn("DCL-G-15", rules)

    def test_rust_stage1_parser_covers_v2_rules_dcl_g_13_14_15(self) -> None:
        parser_rs = (REPO_ROOT / "DCL" / "dcvm-rs" / "src" / "parser.rs").read_text(encoding="utf-8")
        for rule in ("DCL-G-13", "DCL-G-14", "DCL-G-15"):
            self.assertIn(rule, parser_rs)


if __name__ == "__main__":
    unittest.main()
