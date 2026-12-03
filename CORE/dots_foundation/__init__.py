"""HAI DAT DOTS Foundation 0.1 reference primitives (Python stdlib, dev profile)."""

from .audit import AuditLog, AuditRecord
from .authorization import (
    ApprovalRecord,
    AuthorizationDecision,
    AuthorizationEngine,
    AuthorizationOutcome,
    AuthorizationRequest,
    CapabilityGrant,
    RiskClass,
)
from .envelope import (
    DataClassification,
    Envelope,
    Integrity,
    PayloadRef,
    Provenance,
    SourceInfo,
    TargetInfo,
    compute_payload_digest,
    is_schema_compatible,
    parse_semver,
    propagate_classification,
    validate_rfc3339_timestamp,
)
from .epistemics import (
    AffectVector,
    EpistemicState,
    EvidenceClaim,
    EvidenceRegistry,
    TransitionRecord,
    UncertaintyType,
)
from .errors import DotsError, ErrorCategory
from .idempotency import Command, CommandReceipt, CommandStatus, IdempotencyLedger
from .identity import ModuleIdentity, generate_canonical_id, validate_canonical_id

__all__ = [
    "AffectVector",
    "ApprovalRecord",
    "AuditLog",
    "AuditRecord",
    "AuthorizationDecision",
    "AuthorizationEngine",
    "AuthorizationOutcome",
    "AuthorizationRequest",
    "CapabilityGrant",
    "Command",
    "CommandReceipt",
    "CommandStatus",
    "DataClassification",
    "DotsError",
    "Envelope",
    "EpistemicState",
    "ErrorCategory",
    "EvidenceClaim",
    "EvidenceRegistry",
    "IdempotencyLedger",
    "Integrity",
    "ModuleIdentity",
    "PayloadRef",
    "Provenance",
    "RiskClass",
    "SourceInfo",
    "TargetInfo",
    "TransitionRecord",
    "UncertaintyType",
    "compute_payload_digest",
    "generate_canonical_id",
    "is_schema_compatible",
    "parse_semver",
    "propagate_classification",
    "validate_canonical_id",
    "validate_rfc3339_timestamp",
]
