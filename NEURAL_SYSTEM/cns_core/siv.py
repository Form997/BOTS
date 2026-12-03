"""Signal Intake and Validation (SIV) — CNS Specification 0.1 §7.1."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import List, Optional, Set

from CORE.dots_foundation import (
    AuditLog,
    DotsError,
    Envelope,
    ErrorCategory,
)


@dataclass(frozen=True)
class IntakeResult:
    accepted: bool
    envelope_id: str
    quarantined: bool
    error: Optional[DotsError] = None


@dataclass
class QuarantinedSignal:
    envelope_id: str
    source_id: str
    reason: str
    correlation_id: str


class SignalIntakeValidator:
    """Controlled entry point for all CNS inputs (CNS-AC-01)."""

    COMPONENT_ID = "hd-dots:service:cns-siv"

    def __init__(
        self,
        *,
        supported_major: int = 1,
        allowed_media_types: Optional[Set[str]] = None,
        max_payload_bytes: int = 65536,
        revoked_sources: Optional[Set[str]] = None,
        policy_version: str = "policy-0.1.0",
        audit_log: Optional[AuditLog] = None,
    ) -> None:
        self.supported_major = supported_major
        self.allowed_media_types = set(
            allowed_media_types
            or {"application/json", "text/plain", "application/octet-stream"}
        )
        self.max_payload_bytes = max_payload_bytes
        self.revoked_sources: Set[str] = set(revoked_sources or set())
        self.policy_version = policy_version
        self.audit_log = audit_log
        self._seen_signal_ids: Set[str] = set()
        self.quarantine: List[QuarantinedSignal] = []

    def revoke_source(self, source_id: str) -> None:
        self.revoked_sources.add(source_id)

    def _reject(
        self,
        envelope: Envelope,
        *,
        code: str,
        category: ErrorCategory,
        reason: str,
    ) -> IntakeResult:
        self.quarantine.append(
            QuarantinedSignal(
                envelope_id=envelope.id,
                source_id=envelope.source.source_id,
                reason=reason,
                correlation_id=envelope.correlation_id,
            )
        )
        if self.audit_log is not None and self.audit_log.available:
            self.audit_log.append(
                event_type="cns.siv.signal.quarantined",
                actor_id=envelope.source.source_id,
                correlation_id=envelope.correlation_id,
                target_id=envelope.id,
                outcome="QUARANTINED",
                policy_version=self.policy_version,
                details={"code": code, "category": category.value},
            )
        return IntakeResult(
            accepted=False,
            envelope_id=envelope.id,
            quarantined=True,
            error=DotsError.create(
                code=code,
                category=category,
                message=reason,
                retryable=False,
                correlation_id=envelope.correlation_id,
                component_id=self.COMPONENT_ID,
            ),
        )

    def ingest(self, envelope: Envelope) -> IntakeResult:
        # 1. Source authentication & revocation check.
        if not envelope.source.identity_verified:
            return self._reject(
                envelope,
                code="SIV_UNAUTHENTICATED_SOURCE",
                category=ErrorCategory.AUTHORIZATION,
                reason="Source identity is not verified.",
            )
        if envelope.source.source_id in self.revoked_sources:
            return self._reject(
                envelope,
                code="SIV_REVOKED_SOURCE",
                category=ErrorCategory.AUTHORIZATION,
                reason="Source credentials have been revoked.",
            )

        # 2. Replay / duplicate signal detection.
        if envelope.id in self._seen_signal_ids:
            return self._reject(
                envelope,
                code="SIV_REPLAY_DETECTED",
                category=ErrorCategory.CONFLICT,
                reason="Duplicate/replayed signal ID rejected.",
            )

        # 3. Envelope schema, semver, timestamp, and integrity digest validation.
        try:
            envelope.validate(supported_major=self.supported_major)
        except ValueError as exc:
            category = (
                ErrorCategory.INTEGRITY
                if "digest" in str(exc).lower()
                else ErrorCategory.VALIDATION
            )
            return self._reject(
                envelope,
                code="SIV_INVALID_ENVELOPE",
                category=category,
                reason=str(exc),
            )

        # 4. Content-type allowlist & payload size limit.
        if envelope.payload.media_type not in self.allowed_media_types:
            return self._reject(
                envelope,
                code="SIV_DISALLOWED_MEDIA_TYPE",
                category=ErrorCategory.VALIDATION,
                reason=f"Disallowed payload media_type: {envelope.payload.media_type}",
            )

        payload_bytes = len(
            json.dumps(envelope.payload.to_dict(), sort_keys=True).encode("utf-8")
        )
        if payload_bytes > self.max_payload_bytes:
            return self._reject(
                envelope,
                code="SIV_PAYLOAD_TOO_LARGE",
                category=ErrorCategory.RESOURCE_LIMIT,
                reason=f"Payload size {payload_bytes} exceeds limit {self.max_payload_bytes}.",
            )

        self._seen_signal_ids.add(envelope.id)
        if self.audit_log is not None and self.audit_log.available:
            self.audit_log.append(
                event_type="cns.siv.signal.accepted",
                actor_id=envelope.source.source_id,
                correlation_id=envelope.correlation_id,
                target_id=envelope.id,
                outcome="ACCEPTED",
                policy_version=self.policy_version,
                details={"kind": envelope.kind, "schema_version": envelope.schema_version},
            )
        return IntakeResult(accepted=True, envelope_id=envelope.id, quarantined=False)
