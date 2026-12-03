"""Command contract and idempotency ledger (Foundation Spec 0.1 §8, CNS Spec §8.2)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, Optional

from .authorization import RiskClass
from .envelope import validate_rfc3339_timestamp
from .identity import validate_canonical_id


class CommandStatus(str, Enum):
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


@dataclass(frozen=True)
class Command:
    command_id: str
    command_type: str
    requester_id: str
    target: str
    scope: str
    required_capability: str
    risk_class: RiskClass
    policy_version: str
    idempotency_key: str
    issued_at: str
    expires_at: str
    correlation_id: str
    plan_version: str = "1.0.0"
    budget_limit: Optional[float] = None
    approval_id: Optional[str] = None
    parameters: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        validate_canonical_id(self.command_id)
        validate_canonical_id(self.requester_id)
        validate_canonical_id(self.correlation_id)
        if not self.idempotency_key.strip():
            raise ValueError("Command MUST declare a non-empty idempotency_key.")
        validate_rfc3339_timestamp(self.issued_at)
        validate_rfc3339_timestamp(self.expires_at)


@dataclass(frozen=True)
class CommandReceipt:
    command_id: str
    idempotency_key: str
    status: CommandStatus
    duplicate: bool
    result: Any = None
    reason: Optional[str] = None


class IdempotencyLedger:
    """Prevents duplicate delivery from repeating side effects (G-FND-07)."""

    def __init__(self) -> None:
        self._receipts: Dict[str, CommandReceipt] = {}

    def execute_once(
        self,
        command: Command,
        executor: Callable[[Command], Any],
        *,
        now: Optional[datetime] = None,
    ) -> CommandReceipt:
        current_time = now or datetime.now(timezone.utc)
        if command.idempotency_key in self._receipts:
            prior = self._receipts[command.idempotency_key]
            return CommandReceipt(
                command_id=prior.command_id,
                idempotency_key=prior.idempotency_key,
                status=prior.status,
                duplicate=True,
                result=prior.result,
                reason="Duplicate delivery suppressed by idempotency ledger.",
            )

        if validate_rfc3339_timestamp(command.expires_at) <= current_time:
            expired_receipt = CommandReceipt(
                command_id=command.command_id,
                idempotency_key=command.idempotency_key,
                status=CommandStatus.EXPIRED,
                duplicate=False,
                reason="Command expired before execution.",
            )
            self._receipts[command.idempotency_key] = expired_receipt
            return expired_receipt

        try:
            outcome = executor(command)
            receipt = CommandReceipt(
                command_id=command.command_id,
                idempotency_key=command.idempotency_key,
                status=CommandStatus.SUCCEEDED,
                duplicate=False,
                result=outcome,
            )
        except Exception as exc:  # noqa: BLE001
            receipt = CommandReceipt(
                command_id=command.command_id,
                idempotency_key=command.idempotency_key,
                status=CommandStatus.FAILED,
                duplicate=False,
                reason=str(exc),
            )
        self._receipts[command.idempotency_key] = receipt
        return receipt
