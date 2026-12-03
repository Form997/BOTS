"""Executable tests for DCL 0.1 Acceptance Gates (DCL-AC-01..DCL-AC-06)."""

from __future__ import annotations

import unittest
from pathlib import Path

from CORE.dots_foundation import (
    AuditLog,
    EpistemicState,
    EvidenceRegistry,
    RiskClass,
)
from DCL.dcl_lang import (
    DclGovernanceError,
    DclParseError,
    DclRuntime,
    lower_to_ir,
    parse_dcl,
)
from MEMORY.dots_memory import MemoryStore
from NEURAL_SYSTEM.cns_core import GoalStatus

EXAMPLE_DCL = Path(__file__).resolve().parents[1] / "DCL" / "examples" / "thermal_guard.dcog"


class TestDclLanguage(unittest.TestCase):
    def test_dcl_ac_01_lex_parse_and_syntax_diagnostics(self) -> None:
        source = EXAMPLE_DCL.read_text(encoding="utf-8")
        unit = parse_dcl(source)
        self.assertEqual(unit.name, "thermal_guard")
        self.assertEqual(unit.version, "0.1.0")
        self.assertEqual(len(unit.statements), 9)

        with self.assertRaises(DclParseError):
            parse_dcl("unit broken v0.1.0 { unknown_kw x; }")

    def test_dcl_ac_02_direct_verified_claim_rejected_at_compile_time(self) -> None:
        bad = """
        unit bad_epistemic v0.1.0 {
            signal s1 : text from "hd-dots:node:n1" @internal;
            claim c1 := "Unchecked fact" state verified from [s1] conf 0.99;
        }
        """
        unit = parse_dcl(bad)
        with self.assertRaises(DclGovernanceError) as ctx:
            lower_to_ir(unit)
        self.assertTrue(any(d.rule_id == "DCL-G-03" for d in ctx.exception.diagnostics))

    def test_dcl_ac_03_affect_cannot_be_used_as_verification_or_proposal_evidence(self) -> None:
        bad = """
        unit bad_affect v0.1.0 {
            signal s1 : text from "hd-dots:node:n1" @internal;
            claim c1 := "Rumor" state hypothesized from [s1] conf 0.3;
            affect panic := (V=-1.0, R=1.0, I=1.0, N=1.0, S=1.0) on c1;
            verify c1 via "feelings" using [panic];
            propose g1 outcome "Act now" when "done" risk R1 evidence [panic];
        }
        """
        unit = parse_dcl(bad)
        with self.assertRaises(DclGovernanceError) as ctx:
            lower_to_ir(unit)
        rules = {d.rule_id for d in ctx.exception.diagnostics}
        self.assertIn("DCL-G-04", rules)
        self.assertIn("DCL-G-05", rules)

    def test_dcl_ac_04_r3_command_without_approval_rejected_at_compile_time(self) -> None:
        bad = """
        unit bad_r3 v0.1.0 {
            command nuke cap "prod.delete" on "prod-db" risk R3 approval none;
        }
        """
        unit = parse_dcl(bad)
        with self.assertRaises(DclGovernanceError) as ctx:
            lower_to_ir(unit)
        self.assertTrue(any(d.rule_id == "DCL-G-06" for d in ctx.exception.diagnostics))

    def test_dcl_ac_05_deterministic_cognitive_ir_and_digest(self) -> None:
        source = EXAMPLE_DCL.read_text(encoding="utf-8")
        ir1 = lower_to_ir(parse_dcl(source))
        ir2 = lower_to_ir(parse_dcl(source))
        self.assertEqual(ir1.ir_version, "dcl-ir/0.1")
        self.assertEqual(ir1.ir_digest, ir2.ir_digest)
        self.assertEqual(ir1.to_dict(), ir2.to_dict())

    def test_dcl_ac_06_runtime_bridge_populates_cns_evidence_memory_and_audit(self) -> None:
        source = EXAMPLE_DCL.read_text(encoding="utf-8")
        audit = AuditLog()
        evidence = EvidenceRegistry()
        memory = MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit)
        runtime = DclRuntime(evidence=evidence, memory=memory, audit=audit)

        ctx = runtime.compile_and_run(source)

        # Claim was verified via explicit procedure + sensor evidence; affect attached separately.
        overheat = ctx.claims["overheat_risk"]
        self.assertEqual(overheat.epistemic_state, EpistemicState.VERIFIED)
        self.assertIsNotNone(overheat.affect)
        self.assertEqual(overheat.confidence, None)  # uncalibrated preserved

        # Proposal is PROPOSED (awaiting manager decision), never auto-executed.
        proposal = ctx.proposals["cool_rack"]
        self.assertEqual(proposal.status, GoalStatus.PROPOSED)
        self.assertEqual(proposal.risk_class, RiskClass.R2)

        # Command is staged with approval_id and idempotency key, ready for CNS authorization.
        cmd = ctx.staged_commands["throttle_job"]
        self.assertEqual(cmd.approval_id, "hd-dots:approval:MGR-2026-001")
        self.assertEqual(cmd.risk_class, RiskClass.R2)

        # Important episodic memory ingested into MemoryStore & audit chain intact.
        stored = memory.retrieve(requester_scope="scope:ops")
        self.assertEqual(len(stored), 1)
        self.assertTrue(stored[0].important)
        self.assertTrue(audit.verify_integrity())

    def test_textmate_grammar_for_dcog_is_valid(self) -> None:
        import json

        grammar_path = Path(__file__).resolve().parents[1] / "DCL" / "syntax" / "dcl.tmLanguage.json"
        data = json.loads(grammar_path.read_text(encoding="utf-8"))
        self.assertEqual(data["scopeName"], "source.dcog")
        self.assertIn("dcog", data["fileTypes"])


if __name__ == "__main__":
    unittest.main()
