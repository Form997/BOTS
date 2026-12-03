"""Governed Goal Proposal lifecycle and CNS Coordinator (CNS Spec 0.1 §7.6, §7.10, §7.12)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set

from CORE.dots_foundation import (
    AuditLog,
    AuthorizationDecision,
    AuthorizationEngine,
    AuthorizationOutcome,
    AuthorizationRequest,
    Command,
    CommandReceipt,
    CommandStatus,
    Envelope,
    EpistemicState,
    EvidenceClaim,
    EvidenceRegistry,
    IdempotencyLedger,
    RiskClass,
    generate_canonical_id,
    validate_canonical_id,
)
from .siv import IntakeResult, SignalIntakeValidator


class GoalStatus(str, Enum):
    DETECTED = "DETECTED"
    DRAFT = "DRAFT"
    EVIDENCE_REVIEW = "EVIDENCE_REVIEW"
    PROPOSED = "PROPOSED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    DEFERRED = "DEFERRED"
    EXPIRED = "EXPIRED"
    PLANNABLE = "PLANNABLE"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"
    SUPERSEDED = "SUPERSEDED"


_GOAL_TRANSITIONS: Dict[GoalStatus, Set[GoalStatus]] = {
    GoalStatus.DETECTED: {GoalStatus.DRAFT, GoalStatus.CANCELLED},
    GoalStatus.DRAFT: {GoalStatus.EVIDENCE_REVIEW, GoalStatus.CANCELLED},
    GoalStatus.EVIDENCE_REVIEW: {GoalStatus.PROPOSED, GoalStatus.DRAFT, GoalStatus.CANCELLED},
    GoalStatus.PROPOSED: {
        GoalStatus.APPROVED,
        GoalStatus.REJECTED,
        GoalStatus.DEFERRED,
        GoalStatus.EXPIRED,
    },
    GoalStatus.APPROVED: {GoalStatus.PLANNABLE, GoalStatus.CANCELLED, GoalStatus.SUPERSEDED},
    GoalStatus.PLANNABLE: {
        GoalStatus.COMPLETED,
        GoalStatus.CANCELLED,
        GoalStatus.FAILED,
        GoalStatus.SUPERSEDED,
    },
    GoalStatus.REJECTED: set(),
    GoalStatus.DEFERRED: {GoalStatus.EVIDENCE_REVIEW, GoalStatus.CANCELLED},
    GoalStatus.EXPIRED: set(),
    GoalStatus.COMPLETED: set(),
    GoalStatus.CANCELLED: set(),
    GoalStatus.FAILED: set(),
    GoalStatus.SUPERSEDED: set(),
}


@dataclass(frozen=True)
class GoalTransition:
    from_status: GoalStatus
    to_status: GoalStatus
    actor_id: str
    reason: str
    occurred_at: str


@dataclass
class GoalProposal:
    """Explicit goal proposal — strictly separated from execution authorization (CNS-AC-05)."""

    goal_id: str
    proposer_service: str
    origin_signal_ids: List[str]
    desired_outcome: str
    completion_conditions: List[str]
    evidence_claim_ids: List[str]
    risk_class: RiskClass
    status: GoalStatus = GoalStatus.DETECTED
    version: int = 1
    history: List[GoalTransition] = field(default_factory=list)

    def __post_init__(self) -> None:
        validate_canonical_id(self.goal_id)
        if not self.desired_outcome.strip():
            raise ValueError("GoalProposal requires a non-empty desired_outcome.")
        if not self.completion_conditions:
            raise ValueError("GoalProposal requires measurable completion_conditions.")

    @classmethod
    def create(
        cls,
        *,
        proposer_service: str,
        origin_signal_ids: List[str],
        desired_outcome: str,
        completion_conditions: List[str],
        evidence_claim_ids: List[str],
        risk_class: RiskClass,
    ) -> "GoalProposal":
        return cls(
            goal_id=generate_canonical_id("proposal"),
            proposer_service=proposer_service,
            origin_signal_ids=list(origin_signal_ids),
            desired_outcome=desired_outcome,
            completion_conditions=list(completion_conditions),
            evidence_claim_ids=list(evidence_claim_ids),
            risk_class=risk_class,
        )

    def transition(self, *, to_status: GoalStatus, actor_id: str, reason: str) -> GoalTransition:
        if to_status not in _GOAL_TRANSITIONS[self.status]:
            raise ValueError(f"Invalid goal transition: {self.status.value} -> {to_status.value}.")
        rec = GoalTransition(
            from_status=self.status,
            to_status=to_status,
            actor_id=actor_id,
            reason=reason,
            occurred_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        )
        self.status = to_status
        self.version += 1
        self.history.append(rec)
        return rec


@dataclass(frozen=True)
class DispatchOutcome:
    dispatched: bool
    decision: AuthorizationDecision
    receipt: Optional[CommandReceipt] = None
    replayed_non_actuating: bool = False


class CnsCoordinator:
    """Deterministic CNS coordinator enforcing SIV, evidence, authorization, idempotency, and replay safety."""

    def __init__(
        self,
        *,
        siv: SignalIntakeValidator,
        evidence: EvidenceRegistry,
        auth: AuthorizationEngine,
        audit: AuditLog,
        ledger: Optional[IdempotencyLedger] = None,
        environment: str = "development",
        replay_mode: bool = False,
    ) -> None:
        self.siv = siv
        self.evidence = evidence
        self.auth = auth
        self.audit = audit
        self.ledger = ledger or IdempotencyLedger()
        self.environment = environment
        self.replay_mode = replay_mode

    def receive_signal_as_observation(
        self,
        envelope: Envelope,
        *,
        proposition: str,
        confidence: Optional[float] = None,
    ) -> tuple[IntakeResult, Optional[EvidenceClaim]]:
        """Validate a signal through SIV and record an OBSERVED claim (never auto-VERIFIED)."""
        intake = self.siv.ingest(envelope)
        if not intake.accepted:
            return intake, None
        claim = EvidenceClaim.create(
            proposition=proposition,
            initial_state=EpistemicState.OBSERVED,
            source_ids=[envelope.source.source_id, envelope.id],
            confidence=confidence,
            confidence_calibrated=False,
            transformations=["cns.siv.validated"],
        )
        self.evidence.register(claim)
        return intake, claim

    def dispatch_command(
        self,
        command: Command,
        executor: Callable[[Command], Any],
        *,
        now: Optional[datetime] = None,
    ) -> DispatchOutcome:
        """Evaluate authorization fail-closed, enforce non-actuating replay, and execute once."""
        if not isinstance(command, Command):
            raise TypeError(
                "Only explicit Command objects may be dispatched; proposals or events cannot trigger execution."
            )

        auth_req = AuthorizationRequest(
            principal_id=command.requester_id,
            action=command.required_capability,
            target=command.target,
            scope=command.scope,
            environment=self.environment,
            risk_class=command.risk_class,
            policy_version=command.policy_version,
            correlation_id=command.correlation_id,
            plan_version=command.plan_version,
            budget_requested=command.budget_limit,
            approval_id=command.approval_id,
        )
        decision = self.auth.evaluate(auth_req, now=now)
        if decision.outcome != AuthorizationOutcome.ALLOW:
            return DispatchOutcome(dispatched=False, decision=decision, receipt=None)

        # CNS-AC-14: Replay mode MUST NOT actuate real-world side effects.
        if self.replay_mode:
            if self.audit.available:
                self.audit.append(
                    event_type="cns.replay.command.suppressed",
                    actor_id=command.requester_id,
                    correlation_id=command.correlation_id,
                    target_id=command.command_id,
                    outcome="NON_ACTUATING_REPLAY",
                    policy_version=self.auth.policy_version,
                )
            return DispatchOutcome(
                dispatched=False,
                decision=decision,
                receipt=CommandReceipt(
                    command_id=command.command_id,
                    idempotency_key=command.idempotency_key,
                    status=CommandStatus.CANCELLED,
                    duplicate=False,
                    reason="Non-actuating replay mode suppressed external execution.",
                ),
                replayed_non_actuating=True,
            )

        receipt = self.ledger.execute_once(command, executor, now=now)
        if self.audit.available:
            self.audit.append(
                event_type="cns.command.dispatched",
                actor_id=command.requester_id,
                correlation_id=command.correlation_id,
                target_id=command.command_id,
                outcome=receipt.status.value.upper(),
                policy_version=self.auth.policy_version,
                details={"duplicate": receipt.duplicate, "risk_class": command.risk_class.value},
            )
        return DispatchOutcome(dispatched=not receipt.duplicate and receipt.status == CommandStatus.SUCCEEDED, decision=decision, receipt=receipt)
