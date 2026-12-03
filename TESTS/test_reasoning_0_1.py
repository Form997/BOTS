"""Tests for Roadmap Stage 4: REASONING 0.1 (Evidence-Grounded Inference, Abstention & Dispute Escalation)."""

from __future__ import annotations

import unittest
from pathlib import Path

from CORE.dots_foundation import (
    AuditLog,
    DataClassification,
    EpistemicState,
    EvidenceClaim,
    EvidenceRegistry,
    generate_canonical_id,
)
from DCL.dcl_lang import DclVirtualMachine, compile_to_dcb, lower_to_ir, parse_dcl
from INTELLIGENCE.reasoning_core import ReasoningEngine, ReasoningOutcome
from MEMORY.dots_memory import MemoryClass, MemoryRecord, MemoryStore

REPO_ROOT = Path(__file__).resolve().parents[1]
MANAGER_ID = "hd-dots:manager:haidat"


class TestReasoning01(unittest.TestCase):
    def test_reasoning_engine_0_1_dcog_runs_on_dcvm3(self) -> None:
        src = (REPO_ROOT / "INTELLIGENCE" / "reasoning_engine_0_1.dcog").read_text(encoding="utf-8")
        dcb = compile_to_dcb(lower_to_ir(parse_dcl(src)))
        audit = AuditLog()
        vm = DclVirtualMachine(
            evidence=EvidenceRegistry(),
            memory=MemoryStore(manager_ids={MANAGER_ID}, audit_log=audit),
            audit=audit,
        )
        rep = vm.execute_dcb(dcb)
        self.assertTrue(rep.halted_cleanly)
        self.assertIn("reasoning_0_1_dag", rep.banks.g_bank_plans)
        self.assertIn("insufficient_data_guard", rep.banks.e_bank_abstentions)
        self.assertIn("epistemic_humility", rep.banks.a_bank_reflections)
        self.assertTrue(audit.verify_integrity())

    def test_reasoning_engine_concludes_abstains_and_escalates_disputes(self) -> None:
        audit = AuditLog()
        ev = EvidenceRegistry()
        mem = MemoryStore(manager_ids={MANAGER_ID}, audit_log=audit)
        mem.ingest(
            MemoryRecord(
                memory_id=generate_canonical_id("mem"),
                memory_class=MemoryClass.SEMANTIC,
                content="Mekong dry season normal water level is 1.0m to 1.6m",
                source_id="hd-dots:unit:memory",
                owner_scope="scope:cns",
                allowed_scopes={"scope:cns"},
                classification=DataClassification.INTERNAL,
                epistemic_state=EpistemicState.OBSERVED,
                important=True,
            ),
            correlation_id=generate_canonical_id("corr"),
        )
        engine = ReasoningEngine(evidence=ev, memory=mem, audit_log=audit)

        # 1. Insufficient data -> self-aware ABSTAINED
        abstained = engine.reason(
            "Is the Mekong river flooding?",
            claim_ids=[],
            memory_scope="scope:cns",
            min_evidence=1,
            require_verified=True,
        )
        self.assertEqual(abstained.outcome, ReasoningOutcome.ABSTAINED)
        self.assertIsNone(abstained.conclusion)
        self.assertTrue(abstained.missing_evidence)

        # 2. Register OBSERVED claim -> still ABSTAINED if require_verified=True
        c1 = EvidenceClaim.create(
            proposition="Gauge 01 reads river_level=1.35m",
            initial_state=EpistemicState.OBSERVED,
            source_ids=["hd-dots:node:gauge-01"],
            confidence=0.95,
        )
        ev.register(c1)
        still_abstained = engine.reason(
            "Is the river normal?",
            claim_ids=[c1.claim_id],
            require_verified=True,
        )
        self.assertEqual(still_abstained.outcome, ReasoningOutcome.ABSTAINED)

        # 3. Verify c1 -> CONCLUDED with INFERRED state and parent lineage
        c1.transition(
            to_state=EpistemicState.INFERRED,
            initiated_by="hd-dots:service:verifier",
            reason="stage",
            evidence_ids=[c1.claim_id],
            policy_version="0.1.0",
        )
        c1.transition(
            to_state=EpistemicState.VERIFIED,
            initiated_by="hd-dots:service:verifier",
            reason="cross-checked with visual gauge",
            evidence_ids=[c1.claim_id],
            policy_version="0.1.0",
            verification_procedure="dual_gauge_check",
        )
        concluded = engine.reason(
            "Is the river normal?",
            claim_ids=[c1.claim_id],
            require_verified=True,
            model_fn=lambda q, evs, mems: f"Normal level confirmed using {len(evs)} verified claim(s) and {len(mems)} memory.",
        )
        self.assertEqual(concluded.outcome, ReasoningOutcome.CONCLUDED)
        self.assertEqual(concluded.epistemic_state, EpistemicState.INFERRED)
        self.assertEqual(concluded.model_used, "MODEL_GATEWAY_PLUGGABLE")
        self.assertEqual(ev.get(concluded.conclusion_claim_id).parent_claim_ids, [c1.claim_id])

        # 4. Contradictory claims -> DISPUTED_ESCALATION
        c2 = EvidenceClaim.create(
            proposition="Gauge 02 reads river_level=3.10m (flood)",
            initial_state=EpistemicState.OBSERVED,
            source_ids=["hd-dots:node:gauge-02"],
            confidence=0.9,
        )
        ev.register(c2)
        ev.mark_contradiction(c1.claim_id, c2.claim_id, initiated_by="hd-dots:service:wm", policy_version="0.1.0")
        escalated = engine.reason("Is the river normal?", claim_ids=[c1.claim_id, c2.claim_id])
        self.assertEqual(escalated.outcome, ReasoningOutcome.DISPUTED_ESCALATION)
        self.assertEqual(len(escalated.disputed_claim_ids), 2)
        self.assertTrue(audit.verify_integrity())


if __name__ == "__main__":
    unittest.main()
