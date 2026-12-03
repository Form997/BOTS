"""HAI DAT DOTS — PNS 0.1 Protocol Implementation (PNS_SPEC_0.1).

Enforces:
- Node trust lifecycle: PENDING -> ACTIVE -> QUARANTINED -> REVOKED (terminal).
- Privacy-by-default: `sensor.camera` and `sensor.microphone` are NEVER granted during enrollment;
  they require explicit Manager opt-in grant.
- Nonce replay protection on every PnsInputFrame.
- Command capability authorization, R3 Manager approval requirement, idempotency, instant revocation,
  and fail-closed emergency stop with immutable SHA-256 audit logging.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, Optional, Set, Tuple

from CORE.dots_foundation import (
    AuditLog,
    DataClassification,
    EpistemicState,
    RiskClass,
    generate_canonical_id,
)

PRIVACY_SENSITIVE_CAPABILITIES: Set[str] = {"sensor.camera", "sensor.microphone"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class PnsNodeStatus(str, Enum):
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    QUARANTINED = "QUARANTINED"
    REVOKED = "REVOKED"


@dataclass
class PnsNodeDescriptor:
    node_id: str
    node_class: str
    declared_capabilities: Set[str]
    granted_capabilities: Set[str] = field(default_factory=set)
    trust_status: PnsNodeStatus = PnsNodeStatus.PENDING
    classification_ceiling: DataClassification = DataClassification.INTERNAL
    enrolled_at: str = field(default_factory=_now_iso)


@dataclass(frozen=True)
class PnsInputFrame:
    node_id: str
    modality: str
    capability: str
    payload: Dict[str, Any]
    nonce: str
    classification: DataClassification = DataClassification.INTERNAL
    frame_id: str = field(default_factory=lambda: generate_canonical_id("sig"))
    occurred_at: str = field(default_factory=_now_iso)


@dataclass(frozen=True)
class PnsOutputCommand:
    node_id: str
    capability: str
    risk_class: RiskClass
    payload: Dict[str, Any]
    idempotency_key: str
    approval_id: Optional[str] = None
    command_id: str = field(default_factory=lambda: generate_canonical_id("cmd"))


@dataclass(frozen=True)
class PnsCommandResult:
    allowed: bool
    executed: bool
    replayed_idempotent: bool
    reason: str
    output: Any = None


class PnsGateway:
    """Authoritative PNS 0.1 gateway mediating all peripheral node I/O."""

    def __init__(
        self,
        *,
        manager_ids: Set[str],
        audit_log: AuditLog,
        policy_version: str = "0.1.0",
    ) -> None:
        self.manager_ids = set(manager_ids)
        self.audit = audit_log
        self.policy_version = policy_version
        self.emergency_stopped: bool = False
        self._nodes: Dict[str, PnsNodeDescriptor] = {}
        self._seen_nonces: Set[Tuple[str, str]] = set()
        self._idempotency_cache: Dict[str, PnsCommandResult] = {}

    def _require_manager(self, actor_id: str) -> None:
        if actor_id not in self.manager_ids:
            raise PermissionError(f"Actor '{actor_id}' lacks Human Manager authority for PNS operation.")

    def _audit(self, event_type: str, actor_id: str, target_id: str, outcome: str, details: Dict[str, Any]) -> None:
        if not self.audit.available:
            raise RuntimeError("Audit subsystem unavailable — PNS fail-closed.")
        self.audit.append(
            event_type=event_type,
            actor_id=actor_id,
            correlation_id=generate_canonical_id("corr"),
            target_id=target_id,
            outcome=outcome,
            policy_version=self.policy_version,
            details=details,
        )

    def enroll_node(
        self,
        *,
        node_id: str,
        node_class: str,
        declared_capabilities: Set[str],
        classification_ceiling: DataClassification = DataClassification.INTERNAL,
    ) -> PnsNodeDescriptor:
        if node_id in self._nodes:
            raise ValueError(f"PNS node '{node_id}' is already enrolled.")
        desc = PnsNodeDescriptor(
            node_id=node_id,
            node_class=node_class,
            declared_capabilities=set(declared_capabilities),
            granted_capabilities=set(),  # Least privilege: nothing granted until Manager activation.
            trust_status=PnsNodeStatus.PENDING,
            classification_ceiling=classification_ceiling,
        )
        self._nodes[node_id] = desc
        self._audit(
            "pns.node.enrolled",
            node_id,
            node_id,
            "PENDING",
            {"node_class": node_class, "declared_caps": sorted(desc.declared_capabilities)},
        )
        return desc

    def activate_node(
        self,
        node_id: str,
        *,
        manager_id: str,
        grant_capabilities: Set[str],
        allow_privacy_sensors: bool = False,
    ) -> PnsNodeDescriptor:
        self._require_manager(manager_id)
        node = self._nodes.get(node_id)
        if node is None:
            raise KeyError(f"Unknown PNS node '{node_id}'.")
        if node.trust_status == PnsNodeStatus.REVOKED:
            raise PermissionError(f"Cannot activate revoked PNS node '{node_id}'.")
        if not grant_capabilities.issubset(node.declared_capabilities):
            extra = sorted(grant_capabilities - node.declared_capabilities)
            raise ValueError(f"Cannot grant undeclared capabilities: {extra}")
        privacy_requested = grant_capabilities & PRIVACY_SENSITIVE_CAPABILITIES
        if privacy_requested and not allow_privacy_sensors:
            raise PermissionError(
                f"Privacy-sensitive capabilities {sorted(privacy_requested)} denied by default (Governance #6)."
            )
        node.granted_capabilities = set(grant_capabilities)
        node.trust_status = PnsNodeStatus.ACTIVE
        self._audit(
            "pns.node.activated",
            manager_id,
            node_id,
            "ACTIVE",
            {"granted_caps": sorted(node.granted_capabilities)},
        )
        return node

    def quarantine_node(self, node_id: str, *, actor_id: str, reason: str) -> PnsNodeDescriptor:
        node = self._nodes[node_id]
        if node.trust_status != PnsNodeStatus.REVOKED:
            node.trust_status = PnsNodeStatus.QUARANTINED
        self._audit("pns.node.quarantined", actor_id, node_id, "QUARANTINED", {"reason": reason})
        return node

    def revoke_node(self, node_id: str, *, manager_id: str, reason: str) -> PnsNodeDescriptor:
        self._require_manager(manager_id)
        node = self._nodes[node_id]
        node.trust_status = PnsNodeStatus.REVOKED
        node.granted_capabilities.clear()
        self._audit("pns.node.revoked", manager_id, node_id, "REVOKED", {"reason": reason})
        return node

    def emergency_stop(self, *, manager_id: str, reason: str) -> None:
        self._require_manager(manager_id)
        self.emergency_stopped = True
        self._audit("pns.emergency_stop", manager_id, "hd-dots:service:pns-gateway", "STOPPED", {"reason": reason})

    def get_node(self, node_id: str) -> Optional[PnsNodeDescriptor]:
        return self._nodes.get(node_id)

    def ingest_input(self, frame: PnsInputFrame) -> Dict[str, Any]:
        if self.emergency_stopped:
            self._audit("pns.input.denied", frame.node_id, frame.frame_id, "DENY", {"reason": "EMERGENCY_STOP"})
            raise PermissionError("PNS input blocked: emergency stop active.")
        node = self._nodes.get(frame.node_id)
        if node is None or node.trust_status != PnsNodeStatus.ACTIVE:
            status = node.trust_status.value if node else "UNREGISTERED"
            self._audit("pns.input.denied", frame.node_id, frame.frame_id, "DENY", {"node_status": status})
            raise PermissionError(f"PNS node '{frame.node_id}' is not ACTIVE (status={status}).")
        if frame.capability not in node.granted_capabilities:
            self._audit(
                "pns.input.denied",
                frame.node_id,
                frame.frame_id,
                "DENY",
                {"reason": f"capability '{frame.capability}' not granted"},
            )
            raise PermissionError(f"Capability '{frame.capability}' is not granted to node '{frame.node_id}'.")

        nonce_key = (frame.node_id, frame.nonce)
        if nonce_key in self._seen_nonces:
            self.quarantine_node(frame.node_id, actor_id="hd-dots:service:pns-gateway", reason="Nonce replay detected")
            raise PermissionError(f"Replay detected for node '{frame.node_id}' nonce '{frame.nonce}'.")
        self._seen_nonces.add(nonce_key)

        record = {
            "frame_id": frame.frame_id,
            "node_id": frame.node_id,
            "modality": frame.modality,
            "capability": frame.capability,
            "classification": frame.classification.value,
            "epistemic_state": EpistemicState.OBSERVED.value,  # Never auto-verified!
            "payload": dict(frame.payload),
            "occurred_at": frame.occurred_at,
        }
        self._audit(
            "pns.input.ingested",
            frame.node_id,
            frame.frame_id,
            "OBSERVED",
            {"modality": frame.modality, "capability": frame.capability},
        )
        return record

    def dispatch_command(
        self,
        cmd: PnsOutputCommand,
        executor: Callable[[PnsOutputCommand], Any],
    ) -> PnsCommandResult:
        if cmd.idempotency_key in self._idempotency_cache:
            prev = self._idempotency_cache[cmd.idempotency_key]
            return PnsCommandResult(
                allowed=prev.allowed,
                executed=False,
                replayed_idempotent=True,
                reason="IDEMPOTENT_SUPPRESSED",
                output=prev.output,
            )

        if self.emergency_stopped:
            self._audit("pns.command.denied", cmd.node_id, cmd.command_id, "DENY", {"reason": "EMERGENCY_STOP"})
            return PnsCommandResult(False, False, False, "EMERGENCY_STOP")

        node = self._nodes.get(cmd.node_id)
        if node is None or node.trust_status != PnsNodeStatus.ACTIVE:
            status = node.trust_status.value if node else "UNREGISTERED"
            self._audit("pns.command.denied", cmd.node_id, cmd.command_id, "DENY", {"node_status": status})
            return PnsCommandResult(False, False, False, f"NODE_NOT_ACTIVE:{status}")

        if cmd.capability not in node.granted_capabilities:
            self._audit(
                "pns.command.denied",
                cmd.node_id,
                cmd.command_id,
                "DENY",
                {"reason": f"capability '{cmd.capability}' not granted"},
            )
            return PnsCommandResult(False, False, False, "CAPABILITY_NOT_GRANTED")

        if cmd.risk_class == RiskClass.R3 and not cmd.approval_id:
            self._audit(
                "pns.command.denied",
                cmd.node_id,
                cmd.command_id,
                "DENY",
                {"reason": "R3 command requires Manager approval_id"},
            )
            return PnsCommandResult(False, False, False, "R3_APPROVAL_REQUIRED")

        output = executor(cmd)
        result = PnsCommandResult(True, True, False, "ALLOW", output=output)
        self._idempotency_cache[cmd.idempotency_key] = result
        self._audit(
            "pns.command.executed",
            cmd.node_id,
            cmd.command_id,
            "ALLOW",
            {"capability": cmd.capability, "risk_class": cmd.risk_class.value, "approval_id": cmd.approval_id},
        )
        return result
