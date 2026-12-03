"""Epistemic state machine, provenance lineage, and affect separation (Foundation Spec 0.1 §6, Master §3.9)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional, Set, Tuple

from .identity import generate_canonical_id, validate_canonical_id


class EpistemicState(str, Enum):
    OBSERVED = "observed"
    INFERRED = "inferred"
    HYPOTHESIZED = "hypothesized"
    VERIFIED = "verified"
    DISPUTED = "disputed"
    SUPERSEDED = "superseded"
    REVOKED = "revoked"


class UncertaintyType(str, Enum):
    MEASUREMENT = "measurement"
    SAMPLING = "sampling"
    MODEL = "model"
    MISSING_CONTEXT = "missing_context"
    SOURCE_RELIABILITY = "source_reliability"
    TEMPORAL = "temporal"


# Allowed transitions per Foundation Spec 0.1 §6.1.
# SUPERSEDED and REVOKED are terminal historical/tombstone states.
ALLOWED_TRANSITIONS: Dict[EpistemicState, Set[EpistemicState]] = {
    EpistemicState.OBSERVED: {
        EpistemicState.INFERRED,
        EpistemicState.DISPUTED,
        EpistemicState.SUPERSEDED,
        EpistemicState.REVOKED,
    },
    EpistemicState.INFERRED: {
        EpistemicState.HYPOTHESIZED,
        EpistemicState.VERIFIED,
        EpistemicState.DISPUTED,
        EpistemicState.SUPERSEDED,
        EpistemicState.REVOKED,
    },
    EpistemicState.HYPOTHESIZED: {
        EpistemicState.VERIFIED,
        EpistemicState.DISPUTED,
        EpistemicState.SUPERSEDED,
        EpistemicState.REVOKED,
    },
    EpistemicState.VERIFIED: {
        EpistemicState.DISPUTED,
        EpistemicState.SUPERSEDED,
        EpistemicState.REVOKED,
    },
    EpistemicState.DISPUTED: {
        EpistemicState.VERIFIED,
        EpistemicState.SUPERSEDED,
        EpistemicState.REVOKED,
    },
    EpistemicState.SUPERSEDED: set(),
    EpistemicState.REVOKED: set(),
}

# Sources that are forbidden from solely verifying a claim (Foundation Spec §6.4).
FORBIDDEN_SOLE_VERIFICATION_BASES = {
    "llm_output",
    "unverified_repetition",
    "affect_score",
    "memory_presence",
    "internal_module_only",
}


@dataclass(frozen=True)
class TransitionRecord:
    from_state: EpistemicState
    to_state: EpistemicState
    initiated_by: str
    occurred_at: str
    reason: str
    evidence_ids: Tuple[str, ...]
    policy_version: str
    verification_procedure: Optional[str] = None


@dataclass(frozen=True)
class AffectVector:
    """Computational affect A = (V, R, I, N, S) — strictly separated from truth/confidence.

    Missing values remain None rather than defaulting to certainty (CNS Spec §7.9).
    """

    valence: Optional[float] = None
    arousal: Optional[float] = None
    importance: Optional[float] = None
    novelty: Optional[float] = None
    significance: Optional[float] = None
    policy_version: str = "affect-policy-0.1"
    source: str = "cns-affect"

    def priority_score(self) -> float:
        """Compute a bounded prioritization weight from available affect components."""
        present = [
            v
            for v in (
                self.arousal,
                self.importance,
                self.novelty,
                self.significance,
            )
            if v is not None
        ]
        if not present:
            return 0.0
        return sum(present) / len(present)


@dataclass
class EvidenceClaim:
    """Evidence-bearing claim with strict epistemic transitions and provenance lineage."""

    claim_id: str
    proposition: str
    epistemic_state: EpistemicState
    source_ids: List[str]
    recorded_at: str
    confidence: Optional[float] = None
    confidence_calibrated: bool = False
    uncertainty_types: List[UncertaintyType] = field(default_factory=list)
    parent_claim_ids: List[str] = field(default_factory=list)
    transformations: List[str] = field(default_factory=list)
    contradicting_claim_ids: List[str] = field(default_factory=list)
    superseded_by: Optional[str] = None
    version: int = 1
    transitions: List[TransitionRecord] = field(default_factory=list)
    # Affect is stored separately and NEVER alters epistemic_state or confidence.
    affect: Optional[AffectVector] = None

    def __post_init__(self) -> None:
        validate_canonical_id(self.claim_id)
        if not self.proposition.strip():
            raise ValueError("Claim proposition must be non-empty.")
        if self.confidence is not None and not (0.0 <= self.confidence <= 1.0):
            raise ValueError("Confidence must be in [0.0, 1.0] when provided.")

    @classmethod
    def create(
        cls,
        *,
        proposition: str,
        initial_state: EpistemicState,
        source_ids: List[str],
        confidence: Optional[float] = None,
        confidence_calibrated: bool = False,
        uncertainty_types: Optional[List[UncertaintyType]] = None,
        parent_claim_ids: Optional[List[str]] = None,
        transformations: Optional[List[str]] = None,
    ) -> "EvidenceClaim":
        if initial_state == EpistemicState.VERIFIED:
            raise PermissionError(
                "Claims cannot be created directly as VERIFIED; they must pass a verification transition."
            )
        if not source_ids:
            raise ValueError("Every claim MUST retain at least one source_id for provenance.")
        return cls(
            claim_id=generate_canonical_id("claim"),
            proposition=proposition,
            epistemic_state=initial_state,
            source_ids=list(source_ids),
            recorded_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            confidence=confidence,
            confidence_calibrated=confidence_calibrated,
            uncertainty_types=list(uncertainty_types or []),
            parent_claim_ids=list(parent_claim_ids or []),
            transformations=list(transformations or []),
        )

    def transition(
        self,
        *,
        to_state: EpistemicState,
        initiated_by: str,
        reason: str,
        evidence_ids: List[str],
        policy_version: str,
        verification_procedure: Optional[str] = None,
        verification_basis: Optional[str] = None,
    ) -> TransitionRecord:
        allowed = ALLOWED_TRANSITIONS[self.epistemic_state]
        if to_state not in allowed:
            raise ValueError(
                f"Invalid epistemic transition: {self.epistemic_state.value} -> {to_state.value}."
            )
        if to_state == EpistemicState.VERIFIED:
            if not verification_procedure or not evidence_ids:
                raise PermissionError(
                    "Transition to VERIFIED requires a declared verification_procedure and supporting evidence_ids."
                )
            if verification_basis in FORBIDDEN_SOLE_VERIFICATION_BASES:
                raise PermissionError(
                    f"Claim cannot be marked VERIFIED solely on basis '{verification_basis}'."
                )
        record = TransitionRecord(
            from_state=self.epistemic_state,
            to_state=to_state,
            initiated_by=initiated_by,
            occurred_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            reason=reason,
            evidence_ids=tuple(evidence_ids),
            policy_version=policy_version,
            verification_procedure=verification_procedure,
        )
        self.epistemic_state = to_state
        self.version += 1
        self.transitions.append(record)
        return record

    def attach_affect(self, affect: AffectVector) -> None:
        """Attach computational affect without modifying epistemic state or confidence."""
        self.affect = affect

    def record_contradiction(self, other_claim_id: str) -> None:
        validate_canonical_id(other_claim_id)
        if other_claim_id not in self.contradicting_claim_ids:
            self.contradicting_claim_ids.append(other_claim_id)


class EvidenceRegistry:
    """Tracks claims and provenance lineage so upstream revocations flag dependents."""

    def __init__(self) -> None:
        self._claims: Dict[str, EvidenceClaim] = {}

    def register(self, claim: EvidenceClaim) -> EvidenceClaim:
        if claim.claim_id in self._claims:
            raise ValueError(f"Duplicate claim_id: {claim.claim_id}")
        self._claims[claim.claim_id] = claim
        return claim

    def get(self, claim_id: str) -> Optional[EvidenceClaim]:
        return self._claims.get(claim_id)

    def dependents_of(self, claim_id: str) -> List[EvidenceClaim]:
        """Return all claims directly or transitively derived from claim_id."""
        visited: Set[str] = set()
        queue = [claim_id]
        result: List[EvidenceClaim] = []
        while queue:
            current = queue.pop(0)
            for c in self._claims.values():
                if current in c.parent_claim_ids and c.claim_id not in visited:
                    visited.add(c.claim_id)
                    result.append(c)
                    queue.append(c.claim_id)
        return result

    def mark_contradiction(
        self,
        claim_a_id: str,
        claim_b_id: str,
        *,
        initiated_by: str,
        policy_version: str,
    ) -> None:
        """Preserve conflicting evidence explicitly instead of silently overwriting."""
        a = self._claims[claim_a_id]
        b = self._claims[claim_b_id]
        a.record_contradiction(b.claim_id)
        b.record_contradiction(a.claim_id)
        for claim, other in ((a, b), (b, a)):
            if EpistemicState.DISPUTED in ALLOWED_TRANSITIONS[claim.epistemic_state]:
                claim.transition(
                    to_state=EpistemicState.DISPUTED,
                    initiated_by=initiated_by,
                    reason=f"Contradicted by {other.claim_id}",
                    evidence_ids=[other.claim_id],
                    policy_version=policy_version,
                )
