"""Governed Memory Store with access control, versioning, conflict sync, and recovery.

Normative basis: Master Architecture §3.8, Foundation Spec §11, CNS Spec §7.8 (CNS-AC-10, G-FND-10, CNS-AC-16).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional, Set, Tuple

from CORE.dots_foundation import (
    AffectVector,
    AuditLog,
    DataClassification,
    EpistemicState,
    generate_canonical_id,
    validate_canonical_id,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class MemoryClass(str, Enum):
    EPISODIC = "episodic"
    SEMANTIC = "semantic"
    PROCEDURAL = "procedural"
    AFFECTIVE = "affective"


class MemoryLifecycleState(str, Enum):
    ACTIVE = "active"
    ARCHIVED = "archived"
    REVOKED = "revoked"


@dataclass(frozen=True)
class MemoryVersion:
    version: int
    content: str
    updated_at: str
    updated_by: str
    reason: str
    epistemic_state: EpistemicState


@dataclass
class MemoryRecord:
    memory_id: str
    memory_class: MemoryClass
    content: str
    source_id: str
    owner_scope: str
    allowed_scopes: Set[str]
    classification: DataClassification
    epistemic_state: EpistemicState
    important: bool = False
    confidence: Optional[float] = None
    affect: Optional[AffectVector] = None
    lifecycle_state: MemoryLifecycleState = MemoryLifecycleState.ACTIVE
    version: int = 1
    created_at: str = field(default_factory=_now_iso)
    updated_at: str = field(default_factory=_now_iso)
    history: List[MemoryVersion] = field(default_factory=list)

    def __post_init__(self) -> None:
        validate_canonical_id(self.memory_id)
        if not self.content.strip():
            raise ValueError("Memory content must be non-empty.")
        if not self.history:
            self.history.append(
                MemoryVersion(
                    version=self.version,
                    content=self.content,
                    updated_at=self.created_at,
                    updated_by=self.source_id,
                    reason="Initial ingestion",
                    epistemic_state=self.epistemic_state,
                )
            )


@dataclass(frozen=True)
class MemorySyncConflict:
    conflict_id: str
    memory_id: str
    local_version: int
    remote_version: int
    local_content: str
    remote_content: str
    detected_at: str
    resolved: bool = False


@dataclass(frozen=True)
class MemoryBackup:
    backup_id: str
    created_at: str
    created_by: str
    records: Dict[str, MemoryRecord]
    conflicts: List[MemorySyncConflict]


class MemoryStore:
    """In-memory governed logical memory store enforcing ADR-002, ADR-005, ADR-006."""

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
        self._records: Dict[str, MemoryRecord] = {}
        self._conflicts: List[MemorySyncConflict] = []

    def _audit(
        self,
        event_type: str,
        actor_id: str,
        correlation_id: str,
        target_id: str,
        outcome: str,
        details: Optional[Dict[str, object]] = None,
    ) -> None:
        if self.audit_log is not None and self.audit_log.available:
            self.audit_log.append(
                event_type=event_type,
                actor_id=actor_id,
                correlation_id=correlation_id,
                target_id=target_id,
                outcome=outcome,
                policy_version=self.policy_version,
                details=details or {},
            )

    def _require_manager(self, actor_id: str) -> None:
        if actor_id not in self.manager_ids:
            raise PermissionError(
                f"Actor '{actor_id}' does not have manager authority for this memory operation."
            )

    def ingest(self, record: MemoryRecord, *, correlation_id: str) -> MemoryRecord:
        if record.memory_id in self._records:
            raise ValueError(f"Duplicate memory_id: {record.memory_id}")
        self._records[record.memory_id] = record
        self._audit(
            "memory.ingested",
            record.source_id,
            correlation_id,
            record.memory_id,
            "INGESTED",
            details={"memory_class": record.memory_class.value, "important": record.important},
        )
        return record

    def retrieve(
        self,
        *,
        requester_scope: str,
        memory_class: Optional[MemoryClass] = None,
        include_revoked: bool = False,
    ) -> List[MemoryRecord]:
        """Permission-scoped retrieval (CNS-AC-10)."""
        results: List[MemoryRecord] = []
        for rec in self._records.values():
            if not include_revoked and rec.lifecycle_state == MemoryLifecycleState.REVOKED:
                continue
            if memory_class is not None and rec.memory_class != memory_class:
                continue
            if requester_scope == rec.owner_scope or requester_scope in rec.allowed_scopes:
                results.append(rec)
        return results

    def autonomous_consolidate_purge(
        self,
        memory_id: str,
        *,
        actor_id: str,
        correlation_id: str,
    ) -> bool:
        """Ordinary consolidation MUST NOT delete important long-term memories (ADR-002, CNS-AC-10)."""
        rec = self._records[memory_id]
        if rec.important:
            self._audit(
                "memory.consolidation.purge_blocked",
                actor_id,
                correlation_id,
                memory_id,
                "DENIED",
                details={"reason": "important_memory_protected"},
            )
            raise PermissionError(
                f"Important memory '{memory_id}' cannot be autonomously purged."
            )
        rec.lifecycle_state = MemoryLifecycleState.ARCHIVED
        rec.updated_at = _now_iso()
        self._audit(
            "memory.consolidation.archived",
            actor_id,
            correlation_id,
            memory_id,
            "ARCHIVED",
        )
        return True

    def correct(
        self,
        memory_id: str,
        *,
        new_content: str,
        actor_id: str,
        reason: str,
        correlation_id: str,
        new_epistemic_state: Optional[EpistemicState] = None,
    ) -> MemoryRecord:
        """Manager-governed correction preserving full prior version history (Foundation §11.2)."""
        self._require_manager(actor_id)
        rec = self._records[memory_id]
        rec.version += 1
        rec.content = new_content
        if new_epistemic_state is not None:
            rec.epistemic_state = new_epistemic_state
        rec.updated_at = _now_iso()
        rec.history.append(
            MemoryVersion(
                version=rec.version,
                content=new_content,
                updated_at=rec.updated_at,
                updated_by=actor_id,
                reason=reason,
                epistemic_state=rec.epistemic_state,
            )
        )
        self._audit(
            "memory.corrected",
            actor_id,
            correlation_id,
            memory_id,
            "CORRECTED",
            details={"version": rec.version},
        )
        return rec

    def revoke(
        self,
        memory_id: str,
        *,
        actor_id: str,
        reason: str,
        correlation_id: str,
    ) -> MemoryRecord:
        """Revoke memory leaving an audit tombstone (Foundation §11.2, CNS-AC-16)."""
        self._require_manager(actor_id)
        rec = self._records[memory_id]
        rec.lifecycle_state = MemoryLifecycleState.REVOKED
        rec.epistemic_state = EpistemicState.REVOKED
        rec.version += 1
        rec.updated_at = _now_iso()
        rec.history.append(
            MemoryVersion(
                version=rec.version,
                content=rec.content,
                updated_at=rec.updated_at,
                updated_by=actor_id,
                reason=f"REVOKED: {reason}",
                epistemic_state=EpistemicState.REVOKED,
            )
        )
        self._audit(
            "memory.revoked",
            actor_id,
            correlation_id,
            memory_id,
            "REVOKED",
            details={"version": rec.version},
        )
        return rec

    def sync_incoming(
        self,
        remote: MemoryRecord,
        *,
        correlation_id: str,
    ) -> Tuple[bool, Optional[MemorySyncConflict]]:
        """Conflict-aware sync: NEVER silently overwrite conflicting edits via last-write-wins."""
        local = self._records.get(remote.memory_id)
        if local is None:
            self.ingest(copy.deepcopy(remote), correlation_id=correlation_id)
            return True, None

        if local.content == remote.content and local.version == remote.version:
            return True, None

        if remote.version <= local.version or (
            remote.version == local.version + 1 and local.content != remote.content
        ):
            conflict = MemorySyncConflict(
                conflict_id=generate_canonical_id("conflict"),
                memory_id=local.memory_id,
                local_version=local.version,
                remote_version=remote.version,
                local_content=local.content,
                remote_content=remote.content,
                detected_at=_now_iso(),
            )
            self._conflicts.append(conflict)
            self._audit(
                "memory.sync.conflict_detected",
                remote.source_id,
                correlation_id,
                local.memory_id,
                "CONFLICT",
                details={"conflict_id": conflict.conflict_id},
            )
            return False, conflict

        self._records[remote.memory_id] = copy.deepcopy(remote)
        return True, None

    def unresolved_conflicts(self) -> List[MemorySyncConflict]:
        return [c for c in self._conflicts if not c.resolved]

    def create_backup(self, *, actor_id: str, correlation_id: str) -> MemoryBackup:
        self._require_manager(actor_id)
        backup = MemoryBackup(
            backup_id=generate_canonical_id("backup"),
            created_at=_now_iso(),
            created_by=actor_id,
            records=copy.deepcopy(self._records),
            conflicts=copy.deepcopy(self._conflicts),
        )
        self._audit(
            "memory.backup.created",
            actor_id,
            correlation_id,
            backup.backup_id,
            "CREATED",
        )
        return backup

    def restore_backup(
        self,
        backup: MemoryBackup,
        *,
        actor_id: str,
        correlation_id: str,
    ) -> None:
        """Manager-authenticated rollback/restore (G-FND-10, CNS-AC-16)."""
        self._require_manager(actor_id)
        self._records = copy.deepcopy(backup.records)
        self._conflicts = copy.deepcopy(backup.conflicts)
        self._audit(
            "memory.backup.restored",
            actor_id,
            correlation_id,
            backup.backup_id,
            "RESTORED",
        )
