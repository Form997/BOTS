"""Human Manager Governance Console (Master Architecture §3.1, Foundation Spec §7.4).

Provides an authenticated, auditable control plane over a booted `.dcogm` DCL Cognitive Mesh:
- Inspect pending GoalProposals and staged Commands
- Approve or reject proposals with tamper-evident audit records
- Issue scoped CapabilityGrants & bound ApprovalRecords to execute R0-R3 commands
- Trigger independent Emergency Stop (fail-closed)
- Verify SHA-256 AuditLog integrity
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from CORE.dots_foundation import (
    ApprovalRecord,
    AuditLog,
    AuthorizationDecision,
    AuthorizationEngine,
    AuthorizationOutcome,
    AuthorizationRequest,
    CapabilityGrant,
    Command,
    CommandReceipt,
    EvidenceRegistry,
    IdempotencyLedger,
    RiskClass,
    generate_canonical_id,
)
from DCL.dcl_lang import DclMesh, MeshExecutionReport, unpack_mesh_bundle
from MEMORY.dots_memory import MemoryStore, SqliteAuditLog, SqliteMemoryStore
from NEURAL_SYSTEM.cns_core import GoalProposal, GoalStatus


def _iso_utc(delta_minutes: int = 0) -> str:
    return (
        (datetime.now(timezone.utc) + timedelta(minutes=delta_minutes))
        .isoformat()
        .replace("+00:00", "Z")
    )


@dataclass(frozen=True)
class CommandExecutionOutcome:
    executed: bool
    decision: AuthorizationDecision
    receipt: Optional[CommandReceipt] = None


class ManagerGovernanceConsole:
    """Human Governance Plane controller for a booted HAI DAT DOTS `.dcogm` mesh."""

    def __init__(
        self,
        *,
        manager_id: str = "hd-dots:manager:haidat",
        environment: str = "development",
        policy_version: str = "policy-0.1.0",
        db_path: Optional[Path] = None,
    ) -> None:
        self.manager_id = manager_id
        self.environment = environment
        self.policy_version = policy_version
        self.db_path = db_path
        self.emergency_stopped: bool = False

        self.evidence = EvidenceRegistry()
        if db_path is not None:
            self.audit: Any = SqliteAuditLog(db_path)
            self.memory: Any = SqliteMemoryStore(
                db_path,
                manager_ids={manager_id},
                policy_version=policy_version,
                audit_log=self.audit,
            )
        else:
            self.audit = AuditLog()
            self.memory = MemoryStore(
                manager_ids={manager_id},
                policy_version=policy_version,
                audit_log=self.audit,
            )

        self.auth = AuthorizationEngine(
            policy_version=policy_version,
            manager_ids={manager_id},
            audit_log=self.audit,
        )
        self.ledger = IdempotencyLedger()
        self._proposals: Dict[str, GoalProposal] = {}
        self._commands: Dict[str, Command] = {}
        self.last_mesh_report: Optional[MeshExecutionReport] = None

    def close(self) -> None:
        if self.db_path is not None:
            self.memory.close()
            self.audit.close()

    def boot_bundle(self, bundle_path: Path) -> MeshExecutionReport:
        """Verify SHA-256 of `.dcogm` bundle, boot all linked units, and index proposals/commands."""
        decoded = unpack_mesh_bundle(bundle_path.read_bytes())
        mesh = DclMesh(
            evidence=self.evidence,
            memory=self.memory,
            audit=self.audit,
            policy_version=self.policy_version,
        )
        report = mesh.execute_mesh(list(decoded.dcb_blobs))
        self.last_mesh_report = report

        for unit_rep in report.unit_reports.values():
            for prop in unit_rep.banks.g_bank_proposals.values():
                self._proposals[prop.goal_id] = prop
            for cmd in unit_rep.banks.g_bank_commands.values():
                self._commands[cmd.command_id] = cmd
        return report

    def list_proposals(self) -> List[GoalProposal]:
        return list(self._proposals.values())

    def list_staged_commands(self) -> List[Command]:
        return list(self._commands.values())

    def approve_proposal(self, goal_id: str, *, reason: str) -> GoalProposal:
        prop = self._proposals[goal_id]
        prop.transition(to_status=GoalStatus.APPROVED, actor_id=self.manager_id, reason=reason)
        prop.transition(
            to_status=GoalStatus.PLANNABLE,
            actor_id=self.manager_id,
            reason="Manager approved for bounded planning",
        )
        self.audit.append(
            event_type="manager.proposal.approved",
            actor_id=self.manager_id,
            correlation_id=generate_canonical_id("workflow"),
            target_id=goal_id,
            outcome="APPROVED",
            policy_version=self.policy_version,
            details={"reason": reason},
        )
        return prop

    def reject_proposal(self, goal_id: str, *, reason: str) -> GoalProposal:
        prop = self._proposals[goal_id]
        prop.transition(to_status=GoalStatus.REJECTED, actor_id=self.manager_id, reason=reason)
        self.audit.append(
            event_type="manager.proposal.rejected",
            actor_id=self.manager_id,
            correlation_id=generate_canonical_id("workflow"),
            target_id=goal_id,
            outcome="REJECTED",
            policy_version=self.policy_version,
            details={"reason": reason},
        )
        return prop

    def emergency_stop(self, *, reason: str) -> None:
        """Independent manager kill-switch (Foundation Spec §7.4) — fails closed immediately."""
        self.emergency_stopped = True
        self.auth.available = False
        self.audit.append(
            event_type="manager.emergency_stop.activated",
            actor_id=self.manager_id,
            correlation_id=generate_canonical_id("workflow"),
            target_id="hd-dots:system:all",
            outcome="STOPPED",
            policy_version=self.policy_version,
            details={"reason": reason},
        )

    def authorize_and_execute_command(
        self,
        command_id: str,
        executor: Callable[[Command], Any],
    ) -> CommandExecutionOutcome:
        """Issue scoped grant + bound manager approval (for R2/R3) and execute once via ledger."""
        cmd = self._commands[command_id]
        if self.emergency_stopped:
            decision = AuthorizationDecision(
                outcome=AuthorizationOutcome.DENY,
                reason="Emergency stop is active; all command execution blocked.",
                policy_version=self.policy_version,
            )
            return CommandExecutionOutcome(executed=False, decision=decision, receipt=None)

        grant = CapabilityGrant(
            grant_id=generate_canonical_id("grant"),
            principal_id=cmd.requester_id,
            action=cmd.required_capability,
            resource_scope=cmd.scope,
            environment=self.environment,
            expires_at=_iso_utc(15),
            max_uses=1,
        )
        self.auth.register_grant(grant)

        approval_id: Optional[str] = None
        if cmd.risk_class in {RiskClass.R2, RiskClass.R3}:
            approval = ApprovalRecord(
                approval_id=generate_canonical_id("approval"),
                approver_id=self.manager_id,
                action=cmd.required_capability,
                plan_version=cmd.plan_version,
                target=cmd.target,
                scope=cmd.scope,
                risk_class=cmd.risk_class,
                budget_limit=cmd.budget_limit,
                expires_at=_iso_utc(15),
                policy_version=self.policy_version,
            )
            self.auth.register_approval(approval, correlation_id=cmd.correlation_id)
            approval_id = approval.approval_id

        req = AuthorizationRequest(
            principal_id=cmd.requester_id,
            action=cmd.required_capability,
            target=cmd.target,
            scope=cmd.scope,
            environment=self.environment,
            risk_class=cmd.risk_class,
            policy_version=cmd.policy_version,
            correlation_id=cmd.correlation_id,
            plan_version=cmd.plan_version,
            budget_requested=cmd.budget_limit,
            approval_id=approval_id,
        )
        decision = self.auth.evaluate(req)
        if decision.outcome != AuthorizationOutcome.ALLOW:
            return CommandExecutionOutcome(executed=False, decision=decision, receipt=None)

        receipt = self.ledger.execute_once(cmd, executor)
        return CommandExecutionOutcome(
            executed=not receipt.duplicate,
            decision=decision,
            receipt=receipt,
        )

    def verify_audit_integrity(self) -> bool:
        return bool(self.audit.verify_integrity())
