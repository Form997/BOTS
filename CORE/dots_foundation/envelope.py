"""Common Data Envelope, versioning, classification, and integrity (Foundation Spec 0.1 §4, §5, §10)."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, Tuple

from .identity import validate_canonical_id

SEMVER_PATTERN = re.compile(
    r"^(?P<major>0|[1-9][0-9]*)\.(?P<minor>0|[1-9][0-9]*)\.(?P<patch>0|[1-9][0-9]*)(?:-(?P<prerelease>[0-9A-Za-z.-]+))?$"
)


class DataClassification(str, Enum):
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"

    def rank(self) -> int:
        order = {
            DataClassification.PUBLIC: 0,
            DataClassification.INTERNAL: 1,
            DataClassification.CONFIDENTIAL: 2,
            DataClassification.RESTRICTED: 3,
        }
        return order[self]


def propagate_classification(
    source: DataClassification,
    requested: DataClassification,
    *,
    downgrade_authorized: bool = False,
) -> DataClassification:
    """Enforce Foundation Spec §5: classification MUST propagate unless authorized."""
    if requested.rank() < source.rank() and not downgrade_authorized:
        raise PermissionError(
            f"Cannot downgrade classification from {source.value} to {requested.value} without review."
        )
    return requested


def parse_semver(version: str) -> Tuple[int, int, int, str | None]:
    match = SEMVER_PATTERN.match(version)
    if not match:
        raise ValueError(f"Invalid semantic version: '{version}'")
    return (
        int(match.group("major")),
        int(match.group("minor")),
        int(match.group("patch")),
        match.group("prerelease"),
    )


def is_schema_compatible(
    schema_version: str,
    *,
    supported_major: int,
    allow_prerelease: bool = False,
) -> bool:
    """Check semver compatibility (Foundation Spec §10.2).

    Unknown major versions MUST be rejected. Pre-release versions MUST NOT be
    treated as production-approved unless explicitly allowed.
    """
    major, _minor, _patch, prerelease = parse_semver(schema_version)
    if prerelease is not None and not allow_prerelease:
        return False
    return major == supported_major


def validate_rfc3339_timestamp(ts: str) -> datetime:
    """Validate RFC 3339 / ISO 8601 timestamp with explicit UTC offset or 'Z'."""
    if not isinstance(ts, str) or not ts:
        raise ValueError("Timestamp must be a non-empty string.")
    normalized = ts[:-1] + "+00:00" if ts.endswith("Z") else ts
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        raise ValueError(f"Timestamp '{ts}' MUST include an explicit UTC offset or 'Z'.")
    return dt


def compute_payload_digest(payload: Dict[str, Any]) -> str:
    """Compute canonical SHA-256 hex digest of a JSON-serializable payload."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


@dataclass(frozen=True)
class SourceInfo:
    source_id: str
    identity_verified: bool

    def __post_init__(self) -> None:
        validate_canonical_id(self.source_id)


@dataclass(frozen=True)
class TargetInfo:
    service_id: str

    def __post_init__(self) -> None:
        validate_canonical_id(self.service_id)


@dataclass(frozen=True)
class PayloadRef:
    media_type: str
    reference: str | None = None
    inline: Any = None

    def __post_init__(self) -> None:
        if not self.media_type.strip():
            raise ValueError("payload.media_type must be non-empty.")
        if self.reference is None and self.inline is None:
            raise ValueError("Payload must specify either 'reference' or 'inline'.")

    def to_dict(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {"media_type": self.media_type}
        if self.reference is not None:
            data["reference"] = self.reference
        if self.inline is not None:
            data["inline"] = self.inline
        return data


@dataclass(frozen=True)
class Provenance:
    origin: str
    transformations: Tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not self.origin.strip():
            raise ValueError("provenance.origin must be non-empty.")


@dataclass(frozen=True)
class Integrity:
    algorithm: str
    digest: str
    signature: str | None = None

    def __post_init__(self) -> None:
        if self.algorithm != "sha-256":
            raise ValueError(f"Unsupported integrity algorithm: {self.algorithm}")
        if not self.digest.strip():
            raise ValueError("integrity.digest must be non-empty.")


@dataclass(frozen=True)
class Envelope:
    """Versioned inter-module message envelope (Foundation Spec 0.1 §4.1)."""

    id: str
    kind: str
    schema_version: str
    occurred_at: str | None
    recorded_at: str
    source: SourceInfo
    target: TargetInfo | None
    correlation_id: str
    causation_id: str | None
    payload: PayloadRef
    classification: DataClassification
    provenance: Provenance
    integrity: Integrity
    untrusted: bool = True

    def validate(self, *, supported_major: int = 1, allow_prerelease: bool = False) -> None:
        """Validate envelope structure, IDs, timestamps, semver, and digest."""
        validate_canonical_id(self.id)
        if not self.kind.strip():
            raise ValueError("Envelope kind must be non-empty.")
        if not is_schema_compatible(
            self.schema_version,
            supported_major=supported_major,
            allow_prerelease=allow_prerelease,
        ):
            raise ValueError(
                f"Unsupported schema_version '{self.schema_version}' (expected major {supported_major})."
            )
        if self.occurred_at is not None:
            validate_rfc3339_timestamp(self.occurred_at)
        validate_rfc3339_timestamp(self.recorded_at)
        validate_canonical_id(self.correlation_id)
        if self.causation_id is not None:
            validate_canonical_id(self.causation_id)
        expected_digest = compute_payload_digest(self.payload.to_dict())
        if self.integrity.digest != expected_digest:
            raise ValueError("Envelope integrity digest mismatch.")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "schema_version": self.schema_version,
            "occurred_at": self.occurred_at,
            "recorded_at": self.recorded_at,
            "source": {
                "source_id": self.source.source_id,
                "identity_verified": self.source.identity_verified,
            },
            "target": {"service_id": self.target.service_id} if self.target else None,
            "correlation_id": self.correlation_id,
            "causation_id": self.causation_id,
            "payload": self.payload.to_dict(),
            "classification": self.classification.value,
            "provenance": {
                "origin": self.provenance.origin,
                "transformations": list(self.provenance.transformations),
            },
            "integrity": {
                "algorithm": self.integrity.algorithm,
                "digest": self.integrity.digest,
                "signature": self.integrity.signature,
            },
        }
