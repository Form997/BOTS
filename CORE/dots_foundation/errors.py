"""Canonical machine-readable error model (Foundation Spec 0.1 §9)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict


class ErrorCategory(str, Enum):
    VALIDATION = "validation"
    AUTHORIZATION = "authorization"
    NOT_FOUND = "not_found"
    CONFLICT = "conflict"
    UNAVAILABLE = "unavailable"
    TIMEOUT = "timeout"
    INTEGRITY = "integrity"
    RESOURCE_LIMIT = "resource_limit"
    INTERNAL = "internal"


_SENSITIVE_MARKERS = (
    "secret",
    "password",
    "private_key",
    "-----begin",
    "bearer ",
    "traceback (most recent call last)",
)


def _sanitize_message(message: str) -> str:
    lower = message.lower()
    for marker in _SENSITIVE_MARKERS:
        if marker in lower:
            return "Redacted internal error message (sensitive content stripped)."
    return message


@dataclass(frozen=True)
class DotsError:
    """Canonical error object safe to expose across trust boundaries."""

    code: str
    category: ErrorCategory
    message: str
    retryable: bool
    correlation_id: str
    component_id: str
    occurred_at: str
    details_reference: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "message", _sanitize_message(self.message))

    @classmethod
    def create(
        cls,
        *,
        code: str,
        category: ErrorCategory,
        message: str,
        retryable: bool,
        correlation_id: str,
        component_id: str,
        details_reference: str | None = None,
    ) -> "DotsError":
        return cls(
            code=code,
            category=category,
            message=message,
            retryable=retryable,
            correlation_id=correlation_id,
            component_id=component_id,
            occurred_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            details_reference=details_reference,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "category": self.category.value,
            "message": self.message,
            "retryable": self.retryable,
            "correlation_id": self.correlation_id,
            "component_id": self.component_id,
            "occurred_at": self.occurred_at,
            "details_reference": self.details_reference,
        }
