"""Peripheral Node Coordination (PNC) — CNS Spec 0.1 §7.11 (CNS-AC-12, CNS-AC-15, CNS-AC-16)."""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, Optional, Set

from CORE.dots_foundation import (
    AuditLog,
    Command,
    validate_canonical_id,
    validate_rfc3339_timestamp,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class NodeTrustStatus(str, Enum):
    ACTIVE = "ACTIVE"
    OFFLINE = "OFFLINE"
    QUARANTINED = "QUARANTINED"
    REVOKED = "REVOKED"


@dataclass
class NodeRecord:
    node_id: str
    node_class: str
    firmware_version: str
    owner_manager_id: str
    declared_capabilities: Set[str]
    granted_capabilities: Set[str] = field(default_factory=set)
    trust_status: NodeTrustStatus = NodeTrustStatus.ACTIVE
    last_heartbeat_at: str = field(default_factory=_now_iso)

    def __post_init__(self) -> None:
        validate_canonical_id(self.node_id)
        validate_canonical_id(self.owner_manager_id)


@dataclass(frozen=True)
class SignedNodeCommand:
    command: Command
    target_node_id: str
    signature: str


@dataclass(frozen=True)
class NodeVerificationResult:
    accepted: bool
    reason: str


def sign_node_command(command: Command, target_node_id: str, shared_key: bytes) -> SignedNodeCommand:
    """Create an HMAC-SHA256 integrity-protected node command (dev profile test double)."""
    body = json.dumps(
        {
            "command_id": command.command_id,
            "command_type": command.command_type,
            "target": command.target,
            "target_node_id": target_node_id,
            "required_capability": command.required_capability,
            "policy_version": command.policy_version,
            "idempotency_key": command.idempotency_key,
            "expires_at": command.expires_at,
            "approval_id": command.approval_id,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    sig = hmac.new(shared_key, body, hashlib.sha256).hexdigest()
    return SignedNodeCommand(command=command, target_node_id=target_node_id, signature=sig)


class NodeCoordinator:
    """Enforces node enrollment, declared != granted capabilities, command verification, and revocation."""

    def __init__(
        self,
        *,
        manager_ids: Set[str],
        policy_version: str = "policy-0.1.0",
        audit_log: Optional[AuditLog] = None,
    ) -> None:
        self.manager_ids: Set[str] = set(manager_ids)
        self.policy_version = policy_version
        self.audit_log = audit_log
        self._nodes: Dict[str, NodeRecord] = {}
        self._node_keys: Dict[str, bytes] = {}
        self._seen_command_ids: Set[str] = set()

    def _audit(
        self,
        event_type: str,
        actor_id: str,
        correlation_id: str,
        target_id: str,
        outcome: str,
    ) -> None:
        if self.audit_log is not None and self.audit_log.available:
            self.audit_log.append(
                event_type=event_type,
                actor_id=actor_id,
                correlation_id=correlation_id,
                target_id=target_id,
                outcome=outcome,
                policy_version=self.policy_version,
            )

    def enroll_node(
        self,
        node: NodeRecord,
        *,
        shared_key: bytes,
        approved_by: str,
        correlation_id: str,
    ) -> NodeRecord:
        if approved_by not in self.manager_ids:
            raise PermissionError(
                f"Node enrollment requires manager approval; '{approved_by}' is not a manager."
            )
        # Declared capability is NOT automatically granted (CNS §7.11).
        if not node.granted_capabilities.issubset(node.declared_capabilities):
            raise ValueError("granted_capabilities must be a subset of declared_capabilities.")
        self._nodes[node.node_id] = node
        self._node_keys[node.node_id] = shared_key
        self._audit("pnc.node.enrolled", approved_by, correlation_id, node.node_id, "ENROLLED")
        return node

    def set_node_status(
        self,
        node_id: str,
        status: NodeTrustStatus,
        *,
        actor_id: str,
        correlation_id: str,
    ) -> None:
        if actor_id not in self.manager_ids:
            raise PermissionError("Only a manager may change node trust status.")
        self._nodes[node_id].trust_status = status
        self._audit("pnc.node.status_changed", actor_id, correlation_id, node_id, status.value)

    def verify_command_for_node(
        self,
        signed: SignedNodeCommand,
        *,
        now: Optional[datetime] = None,
    ) -> NodeVerificationResult:
        """Reject expired, replayed, unsigned, invalid-signature, offline/revoked, or out-of-scope commands."""
        current_time = now or datetime.now(timezone.utc)
        node = self._nodes.get(signed.target_node_id)
        if node is None:
            return NodeVerificationResult(False, "Target node is not enrolled.")

        if node.trust_status == NodeTrustStatus.REVOKED:
            return NodeVerificationResult(False, "Target node credentials have been revoked.")
        if node.trust_status == NodeTrustStatus.QUARANTINED:
            return NodeVerificationResult(False, "Target node is quarantined.")
        if node.trust_status == NodeTrustStatus.OFFLINE:
            # Disconnected nodes fail closed for actions requiring fresh authorization (CNS-AC-15).
            return NodeVerificationResult(
                False, "Target node is offline; fail-closed for fresh command execution."
            )

        if not signed.signature:
            return NodeVerificationResult(False, "Unsigned node command rejected.")

        expected = sign_node_command(
            signed.command, signed.target_node_id, self._node_keys[signed.target_node_id]
        ).signature
        if not hmac.compare_digest(signed.signature, expected):
            return NodeVerificationResult(False, "Invalid command signature.")

        if validate_rfc3339_timestamp(signed.command.expires_at) <= current_time:
            return NodeVerificationResult(False, "Expired node command rejected.")

        if signed.command.command_id in self._seen_command_ids:
            return NodeVerificationResult(False, "Replayed node command rejected.")

        # Declared capability is NOT granted capability.
        if signed.command.required_capability not in node.granted_capabilities:
            return NodeVerificationResult(
                False,
                f"Capability '{signed.command.required_capability}' is not granted to node '{node.node_id}'.",
            )

        self._seen_command_ids.add(signed.command.command_id)
        self._audit(
            "pnc.command.verified",
            signed.command.requester_id,
            signed.command.correlation_id,
            signed.command.command_id,
            "ACCEPTED",
        )
        return NodeVerificationResult(True, "Command verified for execution on node.")
