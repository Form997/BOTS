"""Stable identifiers and module identity contracts (Foundation Spec 0.1 §3)."""

from __future__ import annotations

import re
import secrets
import time
from dataclasses import dataclass, field
from typing import Tuple

CANONICAL_ID_PATTERN = re.compile(
    r"^(?P<namespace>[a-z0-9][a-z0-9-]*):(?P<object_type>[a-z0-9][a-z0-9-]*):(?P<identifier>[A-Za-z0-9._-]+)$"
)

# Conservative heuristics to prevent accidental secret/PII leakage in identifiers.
_FORBIDDEN_ID_SUBSTRINGS = (
    "secret",
    "password",
    "passwd",
    "token",
    "apikey",
    "api_key",
    "bearer",
    "@",
)


def validate_canonical_id(value: str) -> Tuple[str, str, str]:
    """Validate `<namespace>:<object-type>:<identifier>` and return its 3 parts."""
    if not isinstance(value, str) or not value:
        raise ValueError("Identifier must be a non-empty string.")
    match = CANONICAL_ID_PATTERN.match(value)
    if not match:
        raise ValueError(
            f"Invalid canonical identifier '{value}'. Expected '<namespace>:<object-type>:<identifier>'."
        )
    lower = value.lower()
    for forbidden in _FORBIDDEN_ID_SUBSTRINGS:
        if forbidden in lower:
            raise ValueError(
                "Identifier MUST NOT contain secrets, tokens, or personal data markers."
            )
    return (
        match.group("namespace"),
        match.group("object_type"),
        match.group("identifier"),
    )


def generate_canonical_id(
    object_type: str,
    namespace: str = "hd-dots",
) -> str:
    """Generate a time-sortable, collision-resistant canonical identifier.

    Uses a 48-bit millisecond timestamp prefix + 80 bits of CSPRNG entropy encoded
    as uppercase hex (sortable and URL/filename safe).
    """
    ms = int(time.time() * 1000) & ((1 << 48) - 1)
    rand_bytes = secrets.token_bytes(10)
    unique_part = f"{ms:012X}{rand_bytes.hex().upper()}"
    candidate = f"{namespace}:{object_type}:{unique_part}"
    validate_canonical_id(candidate)
    return candidate


@dataclass(frozen=True)
class ModuleIdentity:
    """Required module identity declaration (Foundation Spec 0.1 §3.2)."""

    module_id: str
    module_name: str
    module_version: str
    contract_versions: Tuple[str, ...]
    owner: str
    lifecycle_state: str
    capabilities: Tuple[str, ...] = field(default_factory=tuple)
    required_permissions: Tuple[str, ...] = field(default_factory=tuple)
    build_artifact_digest: str | None = None
    source_revision: str | None = None

    def __post_init__(self) -> None:
        validate_canonical_id(self.module_id)
        if not self.module_name.strip():
            raise ValueError("module_name must be non-empty.")
        if self.lifecycle_state not in {
            "PLANNED",
            "SPECIFIED",
            "IMPLEMENTED",
            "TESTED",
            "VALIDATED",
            "RELEASED",
        }:
            raise ValueError(f"Invalid lifecycle_state: {self.lifecycle_state}")
