"""Capability-based authorization, risk classes, and approval binding (Foundation §7, CNS §7.10)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional, Set

from .audit import AuditLog
from .envelope import validate_rfc3339_timestamp
from .identity import generate_canonical_id, validate_canonical_id


class RiskClass(str, Enum):
    R0 = "R0"  # Read-only
    R1 = "R1"  # Reversible local
    R2 = "R2"  # External or consequential
    R3 = "R3"  # Critical — manager approval required
    R4 = "R4"  # Emergency safety — preapproved bounded reflex only


class AuthorizationOutcome(str, Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    REQUIRE_APPROVAL = "REQUIRE_APPROVAL"
    REQUIRE_REVIEW = "REQUIRE_REVIEW"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"


@dataclass(frozen=True)
class CapabilityGrant:
    grant_id: str
    principal_id: str
    action: str
    resource_scope: str
    environment: str
    expires_at: str
    max_uses: Optional[int] = None
    approval_ref: Optional[str] = None

    def __post_init__(self) -> None:
        validate_canonical_id(self.grant_id)
        validate_canonical_id(self.principal_id)
        validate_rfc3339_timestamp(self.expires_at)


@dataclass(frozen=True)
class ApprovalRecord:
    """Manager approval strictly bound to action/plan version, target, scope, risk, budget, expiry."""

    approval_id: str
    approver_id: str
    action: str
    plan_version: str
    target: str
    scope: str
    risk_class: RiskClass
    budget_limit: Optional[float]
    expires_at: str
    policy_version: str
    approved_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    )

    def __post_init__(self) -> None:
        validate_canonical_id(self.approval_id)
        validate_canonical_id(self.approver_id)
        validate_rfc3339_timestamp(self.expires_at)


@dataclass(frozen=True)
class AuthorizationRequest:
    principal_id: str
    action: str
    target: str
    scope: str
    environment: str
    risk_class: RiskClass
    policy_version: str
    correlation_id: str
    plan_version: str = "1.0.0"
    budget_requested: Optional[float] = None
    approval_id: Optional[str] = None
    reflex_rule_id: Optional[str] = None


@dataclass(frozen=True)
class AuthorizationDecision:
    outcome: AuthorizationOutcome
    reason: str
    policy_version: str
    grant_id: Optional[str] = None
    approval_id: Optional[str] = None


class AuthorizationEngine:
    """Fail-closed capability & approval evaluator independent of proposing models."""

    def __init__(
        self,
        *,
        policy_version: str = "policy-0.1.0",
        manager_ids: Optional[Set[str]] = None,
        audit_log: Optional[AuditLog] = None,
    ) -> None:
        self.policy_version = policy_version
        self.manager_ids: Set[str] = set(manager_ids or set())
        self.audit_log = audit_log
        self.available: bool = True
        self._grants: Dict[str, CapabilityGrant] = {}
        self._grant_uses: Dict[str, int] = {}
        self._revoked_grants: Set[str] = set()
        self._approvals: Dict[str, ApprovalRecord] = {}
        self._revoked_approvals: Set[str] = set()
        self._preapproved_reflex_rules: Set[str] = set()

    def register_grant(self, grant: CapabilityGrant) -> None:
        self._grants[grant.grant_id] = grant
        self._grant_uses.setdefault(grant.grant_id, 0)

    def revoke_grant(self, grant_id: str, *, actor_id: str, correlation_id: str) -> None:
        self._revoked_grants.add(grant_id)
        self._audit("authorization.grant.revoked", actor_id, correlation_id, grant_id, "REVOKED")

    def register_approval(self, approval: ApprovalRecord, *, correlation_id: str) -> None:
        if approval.approver_id not in self.manager_ids:
            raise PermissionError(
                f"Approver '{approval.approver_id}' does not hold manager authority."
            )
        self._approvals[approval.approval_id] = approval
        self._audit(
            "authorization.approval.recorded",
            approval.approver_id,
            correlation_id,
            approval.approval_id,
            "RECORDED",
        )

    def revoke_approval(self, approval_id: str, *, actor_id: str, correlation_id: str) -> None:
        self._revoked_approvals.add(approval_id)
        self._audit("authorization.approval.revoked", actor_id, correlation_id, approval_id, "REVOKED")

    def register_reflex_rule(self, rule_id: str) -> None:
        self._preapproved_reflex_rules.add(rule_id)

    def _audit(
        self,
        event_type: str,
        actor_id: str,
        correlation_id: str,
        target_id: Optional[str],
        outcome: str,
        details: Optional[Dict[str, object]] = None,
    ) -> None:
        if self.audit_log is not None:
            self.audit_log.append(
                event_type=event_type,
                actor_id=actor_id,
                correlation_id=correlation_id,
                target_id=target_id,
                outcome=outcome,
                policy_version=self.policy_version,
                details=details or {},
            )

    def evaluate(
        self,
        request: AuthorizationRequest,
        *,
        now: Optional[datetime] = None,
    ) -> AuthorizationDecision:
        current_time = now or datetime.now(timezone.utc)

        # Fail closed if authorization service is unavailable (CNS-AC-07).
        if not self.available:
            return AuthorizationDecision(
                outcome=AuthorizationOutcome.DENY,
                reason="Authorization service unavailable (fail-closed).",
                policy_version=self.policy_version,
            )

        # Audit failure blocks high-risk consequential actions (Foundation §9.2).
        if (
            self.audit_log is not None
            and not self.audit_log.available
            and request.risk_class in {RiskClass.R2, RiskClass.R3}
        ):
            return AuthorizationDecision(
                outcome=AuthorizationOutcome.DENY,
                reason="Audit subsystem unavailable; high-risk action blocked (fail-closed).",
                policy_version=self.policy_version,
            )

        if request.policy_version != self.policy_version:
            decision = AuthorizationDecision(
                outcome=AuthorizationOutcome.REQUIRE_REVIEW,
                reason=f"Policy version mismatch: requested '{request.policy_version}', active '{self.policy_version}'.",
                policy_version=self.policy_version,
            )
            self._audit("authorization.evaluated", request.principal_id, request.correlation_id, request.target, decision.outcome.value)
            return decision

        # Emergency safety reflex (R4): only preapproved bounded reflex rules.
        if request.risk_class == RiskClass.R4:
            if request.reflex_rule_id and request.reflex_rule_id in self._preapproved_reflex_rules:
                decision = AuthorizationDecision(
                    outcome=AuthorizationOutcome.ALLOW,
                    reason=f"Preapproved bounded reflex rule '{request.reflex_rule_id}'.",
                    policy_version=self.policy_version,
                )
            else:
                decision = AuthorizationDecision(
                    outcome=AuthorizationOutcome.DENY,
                    reason="R4 emergency action requires a preapproved bounded reflex rule.",
                    policy_version=self.policy_version,
                )
            self._audit("authorization.evaluated", request.principal_id, request.correlation_id, request.target, decision.outcome.value)
            return decision

        # Locate matching capability grant.
        matching_grant: Optional[CapabilityGrant] = None
        saw_revoked = False
        saw_expired = False
        for grant in self._grants.values():
            if (
                grant.principal_id == request.principal_id
                and grant.action == request.action
                and grant.environment == request.environment
                and (grant.resource_scope == request.scope or grant.resource_scope == request.target)
            ):
                if grant.grant_id in self._revoked_grants:
                    saw_revoked = True
                    continue
                if validate_rfc3339_timestamp(grant.expires_at) <= current_time:
                    saw_expired = True
                    continue
                if grant.max_uses is not None and self._grant_uses.get(grant.grant_id, 0) >= grant.max_uses:
                    continue
                matching_grant = grant
                break

        if matching_grant is None:
            if saw_revoked:
                outcome = AuthorizationOutcome.REVOKED
                reason = "Matching capability grant was revoked."
            elif saw_expired:
                outcome = AuthorizationOutcome.EXPIRED
                reason = "Matching capability grant has expired."
            else:
                outcome = AuthorizationOutcome.DENY
                reason = "No valid capability grant covers this principal, action, scope, and environment."
            decision = AuthorizationDecision(
                outcome=outcome,
                reason=reason,
                policy_version=self.policy_version,
            )
            self._audit("authorization.evaluated", request.principal_id, request.correlation_id, request.target, decision.outcome.value)
            return decision

        # R2 and R3 require explicit approval binding (R3 ALWAYS requires manager approval).
        if request.risk_class in {RiskClass.R2, RiskClass.R3}:
            if not request.approval_id:
                decision = AuthorizationDecision(
                    outcome=AuthorizationOutcome.REQUIRE_APPROVAL,
                    reason=f"{request.risk_class.value} action requires explicit manager approval.",
                    policy_version=self.policy_version,
                    grant_id=matching_grant.grant_id,
                )
                self._audit("authorization.evaluated", request.principal_id, request.correlation_id, request.target, decision.outcome.value)
                return decision

            if request.approval_id in self._revoked_approvals:
                decision = AuthorizationDecision(
                    outcome=AuthorizationOutcome.REVOKED,
                    reason="Referenced approval has been revoked.",
                    policy_version=self.policy_version,
                    grant_id=matching_grant.grant_id,
                    approval_id=request.approval_id,
                )
                self._audit("authorization.evaluated", request.principal_id, request.correlation_id, request.target, decision.outcome.value)
                return decision

            approval = self._approvals.get(request.approval_id)
            if approval is None:
                decision = AuthorizationDecision(
                    outcome=AuthorizationOutcome.DENY,
                    reason="Referenced approval record not found.",
                    policy_version=self.policy_version,
                    grant_id=matching_grant.grant_id,
                )
                self._audit("authorization.evaluated", request.principal_id, request.correlation_id, request.target, decision.outcome.value)
                return decision

            # Separation of duties: requester cannot self-approve.
            if approval.approver_id == request.principal_id:
                decision = AuthorizationDecision(
                    outcome=AuthorizationOutcome.DENY,
                    reason="Separation of duties violation: requester cannot approve its own request.",
                    policy_version=self.policy_version,
                    grant_id=matching_grant.grant_id,
                    approval_id=approval.approval_id,
                )
                self._audit("authorization.evaluated", request.principal_id, request.correlation_id, request.target, decision.outcome.value)
                return decision

            if validate_rfc3339_timestamp(approval.expires_at) <= current_time:
                decision = AuthorizationDecision(
                    outcome=AuthorizationOutcome.EXPIRED,
                    reason="Approval record has expired.",
                    policy_version=self.policy_version,
                    grant_id=matching_grant.grant_id,
                    approval_id=approval.approval_id,
                )
                self._audit("authorization.evaluated", request.principal_id, request.correlation_id, request.target, decision.outcome.value)
                return decision

            # Approval binding check (CNS-AC-06): any material change invalidates approval.
            binding_mismatch = (
                approval.action != request.action
                or approval.plan_version != request.plan_version
                or approval.target != request.target
                or approval.scope != request.scope
                or approval.risk_class != request.risk_class
                or approval.policy_version != self.policy_version
                or (
                    approval.budget_limit is not None
                    and request.budget_requested is not None
                    and request.budget_requested > approval.budget_limit
                )
            )
            if binding_mismatch:
                decision = AuthorizationDecision(
                    outcome=AuthorizationOutcome.REQUIRE_APPROVAL,
                    reason="Approval binding mismatch (target, scope, plan version, risk class, policy, or budget changed).",
                    policy_version=self.policy_version,
                    grant_id=matching_grant.grant_id,
                    approval_id=approval.approval_id,
                )
                self._audit("authorization.evaluated", request.principal_id, request.correlation_id, request.target, decision.outcome.value)
                return decision

        self._grant_uses[matching_grant.grant_id] = self._grant_uses.get(matching_grant.grant_id, 0) + 1
        decision = AuthorizationDecision(
            outcome=AuthorizationOutcome.ALLOW,
            reason="Authorized under valid capability grant and policy.",
            policy_version=self.policy_version,
            grant_id=matching_grant.grant_id,
            approval_id=request.approval_id,
        )
        self._audit(
            "authorization.evaluated",
            request.principal_id,
            request.correlation_id,
            request.target,
            decision.outcome.value,
            details={"risk_class": request.risk_class.value, "grant_id": matching_grant.grant_id},
        )
        return decision
