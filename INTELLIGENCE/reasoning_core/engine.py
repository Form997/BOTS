"""HAI DAT DOTS — REASONING 0.1 Engine (REASONING_SPEC_0.1).

Connects:
- EvidenceRegistry (VERIFIED / OBSERVED / DISPUTED claims)
- Durable or in-memory MemoryStore (scoped episodic & semantic memories)
- Optional pluggable model callable via MODEL_GATEWAY boundary
- Self-aware abstention (ABSTAINED) when evidence is insufficient or unverified
- Contradiction escalation (DISPUTED_ESCALATION) when claims conflict
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

from CORE.dots_foundation import (
    AuditLog,
    EpistemicState,
    EvidenceClaim,
    EvidenceRegistry,
    UncertaintyType,
    generate_canonical_id,
)


class ReasoningOutcome(str, Enum):
    CONCLUDED = "CONCLUDED"
    ABSTAINED = "ABSTAINED"
    DISPUTED_ESCALATION = "DISPUTED_ESCALATION"


@dataclass(frozen=True)
class ReasoningTrace:
    trace_id: str
    question: str
    outcome: ReasoningOutcome
    conclusion: Optional[str]
    conclusion_claim_id: Optional[str]
    epistemic_state: Optional[EpistemicState]
    evidence_ids: List[str] = field(default_factory=list)
    memory_ids: List[str] = field(default_factory=list)
    disputed_claim_ids: List[str] = field(default_factory=list)
    missing_evidence: List[str] = field(default_factory=list)
    rationale_steps: List[str] = field(default_factory=list)
    model_used: str = "DETERMINISTIC_EVIDENCE_REASONER"


class ReasoningEngine:
    """Evidence-grounded reasoning engine with epistemic abstention and contradiction escalation."""

    ACTOR_ID = "hd-dots:service:reasoning-0.1"

    def __init__(
        self,
        *,
        evidence: EvidenceRegistry,
        memory: Any,
        audit_log: AuditLog,
        policy_version: str = "0.1.0",
    ) -> None:
        self.evidence = evidence
        self.memory = memory
        self.audit = audit_log
        self.policy_version = policy_version

    def _audit(self, event_type: str, target_id: str, outcome: str, details: Dict[str, Any]) -> None:
        if not self.audit.available:
            raise RuntimeError("Audit subsystem unavailable — Reasoning fail-closed.")
        self.audit.append(
            event_type=event_type,
            actor_id=self.ACTOR_ID,
            correlation_id=generate_canonical_id("corr"),
            target_id=target_id,
            outcome=outcome,
            policy_version=self.policy_version,
            details=details,
        )

    def reason(
        self,
        question: str,
        *,
        claim_ids: List[str],
        memory_scope: str = "scope:cns",
        min_evidence: int = 1,
        require_verified: bool = False,
        model_fn: Optional[Callable[[str, List[str], List[str]], str]] = None,
    ) -> ReasoningTrace:
        trace_id = generate_canonical_id("trace")
        steps: List[str] = [f"Received query: '{question.strip()}'"]

        # 1. Gather requested claims from EvidenceRegistry
        claims: List[EvidenceClaim] = []
        missing: List[str] = []
        disputed: List[str] = []

        for cid in claim_ids:
            c = self.evidence.get(cid)
            if c is None:
                missing.append(f"missing_claim:{cid}")
            elif c.epistemic_state == EpistemicState.DISPUTED:
                disputed.append(c.claim_id)
            elif c.epistemic_state in {EpistemicState.SUPERSEDED, EpistemicState.REVOKED}:
                missing.append(f"inactive_claim:{cid}:{c.epistemic_state.value}")
            else:
                claims.append(c)

        # 2. Retrieve scoped memories
        mem_records = self.memory.retrieve(requester_scope=memory_scope) if self.memory is not None else []
        mem_ids = [m.memory_id for m in mem_records]
        mem_texts = [m.content for m in mem_records]
        steps.append(f"Gathered {len(claims)} active claims, {len(disputed)} disputed claims, {len(mem_ids)} memories.")

        # 3. Escalate immediately if any relevant claim is DISPUTED (never silently pick a side)
        if disputed:
            steps.append("Detected DISPUTED evidence -> escalating contradiction instead of guessing.")
            trace = ReasoningTrace(
                trace_id=trace_id,
                question=question,
                outcome=ReasoningOutcome.DISPUTED_ESCALATION,
                conclusion=None,
                conclusion_claim_id=None,
                epistemic_state=EpistemicState.DISPUTED,
                evidence_ids=[c.claim_id for c in claims],
                memory_ids=mem_ids,
                disputed_claim_ids=disputed,
                missing_evidence=["manager_or_independent_contradiction_resolution"],
                rationale_steps=steps,
            )
            self._audit(
                "reasoning.disputed_escalation",
                trace_id,
                "DISPUTED_ESCALATION",
                {"disputed_count": len(disputed)},
            )
            return trace

        # 4. Self-aware abstention when evidence is insufficient or lacks required VERIFIED state
        usable = [c for c in claims if (not require_verified or c.epistemic_state == EpistemicState.VERIFIED)]
        if len(usable) < min_evidence:
            if require_verified:
                missing.append(f"need_at_least_{min_evidence}_verified_claims(found={len(usable)})")
            else:
                missing.append(f"need_at_least_{min_evidence}_active_claims(found={len(usable)})")
            steps.append(f"Insufficient evidence ({len(usable)} < {min_evidence}) -> ABSTAINED.")
            trace = ReasoningTrace(
                trace_id=trace_id,
                question=question,
                outcome=ReasoningOutcome.ABSTAINED,
                conclusion=None,
                conclusion_claim_id=None,
                epistemic_state=None,
                evidence_ids=[c.claim_id for c in usable],
                memory_ids=mem_ids,
                missing_evidence=missing,
                rationale_steps=steps,
            )
            self._audit(
                "reasoning.abstained",
                trace_id,
                "ABSTAINED",
                {"missing_count": len(missing)},
            )
            return trace

        # 5. Synthesize evidence-grounded inference (optional model_fn or deterministic reasoner)
        ev_texts = [f"{c.epistemic_state.value}: {c.proposition}" for c in usable]
        if model_fn is not None:
            conclusion_text = model_fn(question, ev_texts, mem_texts).strip()
            model_used = "MODEL_GATEWAY_PLUGGABLE"
        else:
            ev_summary = "; ".join(c.proposition for c in usable[:3])
            mem_clause = f" | Memory context: {mem_texts[0]}" if mem_texts else ""
            conclusion_text = f"Based on {len(usable)} evidence claim(s) ({ev_summary}){mem_clause}."
            model_used = "DETERMINISTIC_EVIDENCE_REASONER"

        # Register conclusion in EvidenceRegistry strictly as INFERRED (never auto-VERIFIED!)
        inferred_claim = EvidenceClaim.create(
            proposition=conclusion_text,
            initial_state=EpistemicState.INFERRED,
            source_ids=[self.ACTOR_ID],
            confidence=None,
            confidence_calibrated=False,
            uncertainty_types=[UncertaintyType.MODEL],
            parent_claim_ids=[c.claim_id for c in usable],
            transformations=[f"reasoning_0_1:{model_used}"],
        )
        self.evidence.register(inferred_claim)
        steps.append(f"Registered INFERRED conclusion claim {inferred_claim.claim_id} via {model_used}.")

        trace = ReasoningTrace(
            trace_id=trace_id,
            question=question,
            outcome=ReasoningOutcome.CONCLUDED,
            conclusion=conclusion_text,
            conclusion_claim_id=inferred_claim.claim_id,
            epistemic_state=EpistemicState.INFERRED,
            evidence_ids=[c.claim_id for c in usable],
            memory_ids=mem_ids,
            rationale_steps=steps,
            model_used=model_used,
        )
        self._audit(
            "reasoning.concluded",
            inferred_claim.claim_id,
            "CONCLUDED_INFERRED",
            {"evidence_count": len(usable), "memory_count": len(mem_ids), "model_used": model_used},
        )
        return trace
