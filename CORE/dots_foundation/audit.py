"""Append-only, hash-chained tamper-evident audit log (Foundation Spec 0.1 §13)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List

from .identity import generate_canonical_id

_FORBIDDEN_AUDIT_KEYS = {
    "password",
    "passwd",
    "secret",
    "private_key",
    "access_token",
    "api_key",
    "authorization_header",
}


def _assert_no_secrets(details: Dict[str, Any]) -> None:
    for key, value in details.items():
        if key.lower() in _FORBIDDEN_AUDIT_KEYS:
            raise ValueError(f"Audit log MUST NOT record sensitive field '{key}'.")
        if isinstance(value, dict):
            _assert_no_secrets(value)


def _compute_record_hash(payload: Dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


@dataclass(frozen=True)
class AuditRecord:
    audit_id: str
    sequence: int
    occurred_at: str
    event_type: str
    actor_id: str
    correlation_id: str
    target_id: str | None
    outcome: str
    policy_version: str
    details: Dict[str, Any]
    prev_hash: str
    record_hash: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "audit_id": self.audit_id,
            "sequence": self.sequence,
            "occurred_at": self.occurred_at,
            "event_type": self.event_type,
            "actor_id": self.actor_id,
            "correlation_id": self.correlation_id,
            "target_id": self.target_id,
            "outcome": self.outcome,
            "policy_version": self.policy_version,
            "details": self.details,
            "prev_hash": self.prev_hash,
            "record_hash": self.record_hash,
        }


@dataclass
class AuditLog:
    """In-memory append-only tamper-evident audit log for development & tests."""

    available: bool = True
    _records: List[AuditRecord] = field(default_factory=list)

    GENESIS_HASH = "0" * 64

    def append(
        self,
        *,
        event_type: str,
        actor_id: str,
        correlation_id: str,
        outcome: str,
        policy_version: str,
        target_id: str | None = None,
        details: Dict[str, Any] | None = None,
    ) -> AuditRecord:
        if not self.available:
            raise RuntimeError("Audit subsystem is unavailable.")
        safe_details = dict(details or {})
        _assert_no_secrets(safe_details)
        sequence = len(self._records)
        prev_hash = self._records[-1].record_hash if self._records else self.GENESIS_HASH
        audit_id = generate_canonical_id("audit")
        occurred_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        body = {
            "audit_id": audit_id,
            "sequence": sequence,
            "occurred_at": occurred_at,
            "event_type": event_type,
            "actor_id": actor_id,
            "correlation_id": correlation_id,
            "target_id": target_id,
            "outcome": outcome,
            "policy_version": policy_version,
            "details": safe_details,
            "prev_hash": prev_hash,
        }
        record_hash = _compute_record_hash(body)
        record = AuditRecord(record_hash=record_hash, **body)
        self._records.append(record)
        return record

    def records(self) -> List[AuditRecord]:
        return list(self._records)

    def by_correlation(self, correlation_id: str) -> List[AuditRecord]:
        return [r for r in self._records if r.correlation_id == correlation_id]

    def verify_integrity(self) -> bool:
        """Verify the entire SHA-256 hash chain has not been tampered with."""
        expected_prev = self.GENESIS_HASH
        for idx, rec in enumerate(self._records):
            if rec.sequence != idx or rec.prev_hash != expected_prev:
                return False
            body = rec.to_dict()
            claimed_hash = body.pop("record_hash")
            if _compute_record_hash(body) != claimed_hash:
                return False
            expected_prev = claimed_hash
        return True
