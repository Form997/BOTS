"""Durable SQLite (WAL) AuditLog and Governed MemoryStore (ADR-008, G-FND-09, G-FND-10, CNS-AC-10).

Drop-in durable implementations compatible with DclVirtualMachine (DCVM) and CnsCoordinator.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from CORE.dots_foundation import (
    AuditRecord,
    DataClassification,
    EpistemicState,
    generate_canonical_id,
)
from CORE.dots_foundation.audit import _assert_no_secrets, _compute_record_hash

from .store import MemoryClass, MemoryLifecycleState, MemoryRecord, MemoryVersion


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class SqliteAuditLog:
    """Append-only, SHA-256 hash-chained audit log persisted in SQLite WAL mode."""

    GENESIS_HASH = "0" * 64

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.available: bool = True
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute("PRAGMA foreign_keys=ON;")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_records (
                sequence INTEGER PRIMARY KEY,
                audit_id TEXT NOT NULL UNIQUE,
                occurred_at TEXT NOT NULL,
                event_type TEXT NOT NULL,
                actor_id TEXT NOT NULL,
                correlation_id TEXT NOT NULL,
                target_id TEXT,
                outcome TEXT NOT NULL,
                policy_version TEXT NOT NULL,
                details_json TEXT NOT NULL,
                prev_hash TEXT NOT NULL,
                record_hash TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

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

        row = self._conn.execute(
            "SELECT sequence, record_hash FROM audit_records ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
        if row is None:
            sequence = 0
            prev_hash = self.GENESIS_HASH
        else:
            sequence = int(row[0]) + 1
            prev_hash = str(row[1])

        audit_id = generate_canonical_id("audit")
        occurred_at = _now_iso()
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
        self._conn.execute(
            """
            INSERT INTO audit_records (
                sequence, audit_id, occurred_at, event_type, actor_id,
                correlation_id, target_id, outcome, policy_version,
                details_json, prev_hash, record_hash
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sequence,
                audit_id,
                occurred_at,
                event_type,
                actor_id,
                correlation_id,
                target_id,
                outcome,
                policy_version,
                json.dumps(safe_details, sort_keys=True, separators=(",", ":")),
                prev_hash,
                record_hash,
            ),
        )
        self._conn.commit()
        return AuditRecord(record_hash=record_hash, **body)

    def records(self) -> List[AuditRecord]:
        rows = self._conn.execute(
            """
            SELECT audit_id, sequence, occurred_at, event_type, actor_id,
                   correlation_id, target_id, outcome, policy_version,
                   details_json, prev_hash, record_hash
            FROM audit_records ORDER BY sequence ASC
            """
        ).fetchall()
        return [
            AuditRecord(
                audit_id=r[0],
                sequence=r[1],
                occurred_at=r[2],
                event_type=r[3],
                actor_id=r[4],
                correlation_id=r[5],
                target_id=r[6],
                outcome=r[7],
                policy_version=r[8],
                details=json.loads(r[9]),
                prev_hash=r[10],
                record_hash=r[11],
            )
            for r in rows
        ]

    def by_correlation(self, correlation_id: str) -> List[AuditRecord]:
        return [r for r in self.records() if r.correlation_id == correlation_id]

    def verify_integrity(self) -> bool:
        expected_prev = self.GENESIS_HASH
        for idx, rec in enumerate(self.records()):
            if rec.sequence != idx or rec.prev_hash != expected_prev:
                return False
            body = rec.to_dict()
            claimed = body.pop("record_hash")
            if _compute_record_hash(body) != claimed:
                return False
            expected_prev = claimed
        return True


class SqliteMemoryStore:
    """Durable SQLite-backed governed memory store enforcing ADR-002, ADR-005, ADR-006."""

    def __init__(
        self,
        db_path: str | Path,
        *,
        manager_ids: Set[str],
        policy_version: str = "policy-0.1.0",
        audit_log: Optional[SqliteAuditLog] = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.manager_ids: Set[str] = set(manager_ids)
        self.policy_version = policy_version
        self.audit_log = audit_log
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute("PRAGMA foreign_keys=ON;")
        self._init_schema()

    def _init_schema(self) -> None:
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS memory_records (
                memory_id TEXT PRIMARY KEY,
                memory_class TEXT NOT NULL,
                content TEXT NOT NULL,
                source_id TEXT NOT NULL,
                owner_scope TEXT NOT NULL,
                allowed_scopes_json TEXT NOT NULL,
                classification TEXT NOT NULL,
                epistemic_state TEXT NOT NULL,
                important INTEGER NOT NULL,
                confidence REAL,
                lifecycle_state TEXT NOT NULL,
                version INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                history_json TEXT NOT NULL
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS memory_sync_conflicts (
                conflict_id TEXT PRIMARY KEY,
                memory_id TEXT NOT NULL,
                peer_id TEXT NOT NULL,
                local_version INTEGER NOT NULL,
                local_content TEXT NOT NULL,
                peer_version INTEGER NOT NULL,
                peer_content TEXT NOT NULL,
                detected_at TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def _audit(
        self,
        event_type: str,
        actor_id: str,
        correlation_id: str,
        target_id: str,
        outcome: str,
        details: Optional[Dict[str, Any]] = None,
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
                f"Actor '{actor_id}' lacks manager authority for durable memory operation."
            )

    def _serialize_history(self, history: List[MemoryVersion]) -> str:
        return json.dumps(
            [
                {
                    "version": h.version,
                    "content": h.content,
                    "updated_at": h.updated_at,
                    "updated_by": h.updated_by,
                    "reason": h.reason,
                    "epistemic_state": h.epistemic_state.value,
                }
                for h in history
            ],
            sort_keys=True,
        )

    def _row_to_record(self, r: tuple[Any, ...]) -> MemoryRecord:
        raw_hist = json.loads(r[14])
        history = [
            MemoryVersion(
                version=h["version"],
                content=h["content"],
                updated_at=h["updated_at"],
                updated_by=h["updated_by"],
                reason=h["reason"],
                epistemic_state=EpistemicState(h["epistemic_state"]),
            )
            for h in raw_hist
        ]
        return MemoryRecord(
            memory_id=r[0],
            memory_class=MemoryClass(r[1]),
            content=r[2],
            source_id=r[3],
            owner_scope=r[4],
            allowed_scopes=set(json.loads(r[5])),
            classification=DataClassification(r[6]),
            epistemic_state=EpistemicState(r[7]),
            important=bool(r[8]),
            confidence=r[9],
            lifecycle_state=MemoryLifecycleState(r[10]),
            version=r[11],
            created_at=r[12],
            updated_at=r[13],
            history=history,
        )

    def ingest(self, record: MemoryRecord, *, correlation_id: str) -> MemoryRecord:
        self._conn.execute(
            """
            INSERT INTO memory_records (
                memory_id, memory_class, content, source_id, owner_scope,
                allowed_scopes_json, classification, epistemic_state, important,
                confidence, lifecycle_state, version, created_at, updated_at, history_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.memory_id,
                record.memory_class.value,
                record.content,
                record.source_id,
                record.owner_scope,
                json.dumps(sorted(record.allowed_scopes)),
                record.classification.value,
                record.epistemic_state.value,
                1 if record.important else 0,
                record.confidence,
                record.lifecycle_state.value,
                record.version,
                record.created_at,
                record.updated_at,
                self._serialize_history(record.history),
            ),
        )
        self._conn.commit()
        self._audit(
            "memory.sqlite.ingested",
            record.source_id,
            correlation_id,
            record.memory_id,
            "INGESTED",
            details={"important": record.important},
        )
        return record

    def get(self, memory_id: str) -> Optional[MemoryRecord]:
        row = self._conn.execute(
            "SELECT * FROM memory_records WHERE memory_id = ?", (memory_id,)
        ).fetchone()
        return self._row_to_record(row) if row else None

    def retrieve(
        self,
        *,
        requester_scope: str,
        memory_class: Optional[MemoryClass] = None,
        include_revoked: bool = False,
    ) -> List[MemoryRecord]:
        rows = self._conn.execute("SELECT * FROM memory_records").fetchall()
        results: List[MemoryRecord] = []
        for row in rows:
            rec = self._row_to_record(row)
            if not include_revoked and rec.lifecycle_state == MemoryLifecycleState.REVOKED:
                continue
            if memory_class is not None and rec.memory_class != memory_class:
                continue
            if requester_scope == rec.owner_scope or requester_scope in rec.allowed_scopes:
                results.append(rec)
        return results

    def autonomous_consolidate_purge(
        self, memory_id: str, *, actor_id: str, correlation_id: str
    ) -> bool:
        rec = self.get(memory_id)
        if rec is None:
            raise KeyError(memory_id)
        if rec.important:
            self._audit(
                "memory.sqlite.purge_blocked",
                actor_id,
                correlation_id,
                memory_id,
                "DENIED",
            )
            raise PermissionError(f"Important memory '{memory_id}' cannot be autonomously purged.")
        now = _now_iso()
        self._conn.execute(
            "UPDATE memory_records SET lifecycle_state = ?, updated_at = ? WHERE memory_id = ?",
            (MemoryLifecycleState.ARCHIVED.value, now, memory_id),
        )
        self._conn.commit()
        return True

    def correct(
        self,
        memory_id: str,
        *,
        new_content: str,
        actor_id: str,
        reason: str,
        correlation_id: str,
    ) -> MemoryRecord:
        self._require_manager(actor_id)
        rec = self.get(memory_id)
        if rec is None:
            raise KeyError(memory_id)
        rec.version += 1
        rec.content = new_content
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
        self._conn.execute(
            """
            UPDATE memory_records
            SET content = ?, version = ?, updated_at = ?, history_json = ?
            WHERE memory_id = ?
            """,
            (
                rec.content,
                rec.version,
                rec.updated_at,
                self._serialize_history(rec.history),
                memory_id,
            ),
        )
        self._conn.commit()
        self._audit("memory.sqlite.corrected", actor_id, correlation_id, memory_id, "CORRECTED")
        return rec

    def create_backup_file(
        self, backup_path: str | Path, *, actor_id: str, correlation_id: str
    ) -> str:
        """Create a consistent SQLite backup file and return its SHA-256 digest."""
        self._require_manager(actor_id)
        dest = Path(backup_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dst_conn = sqlite3.connect(str(dest))
        try:
            self._conn.backup(dst_conn)
        finally:
            dst_conn.close()
        digest = hashlib.sha256(dest.read_bytes()).hexdigest()
        self._audit(
            "memory.sqlite.backup_created",
            actor_id,
            correlation_id,
            str(dest.name),
            "CREATED",
            details={"sha256": digest},
        )
        return digest

    def restore_backup_file(
        self, backup_path: str | Path, *, actor_id: str, correlation_id: str
    ) -> None:
        """Atomically restore the SQLite database from a manager-approved backup file (G-FND-10)."""
        self._require_manager(actor_id)
        src = Path(backup_path)
        if not src.is_file():
            raise FileNotFoundError(f"Backup file not found: {src}")
        src_conn = sqlite3.connect(str(src))
        try:
            src_conn.backup(self._conn)
        finally:
            src_conn.close()
        self._conn.commit()
        self._audit(
            "memory.sqlite.backup_restored",
            actor_id,
            correlation_id,
            str(src.name),
            "RESTORED",
        )

    def rollback_memory(
        self,
        memory_id: str,
        *,
        target_version: int,
        actor_id: str,
        reason: str,
        correlation_id: str,
    ) -> MemoryRecord:
        """Roll back a memory to a prior recorded version while preserving immutable version history."""
        self._require_manager(actor_id)
        rec = self.get(memory_id)
        if rec is None:
            raise KeyError(memory_id)
        match = next((h for h in rec.history if h.version == target_version), None)
        if match is None:
            raise ValueError(f"Version {target_version} not found in history for memory '{memory_id}'.")
        return self.correct(
            memory_id,
            new_content=match.content,
            actor_id=actor_id,
            reason=f"rollback_to_v{target_version}: {reason}",
            correlation_id=correlation_id,
        )

    def create_verified_snapshot(
        self, backup_path: str | Path, *, actor_id: str, correlation_id: str
    ) -> Dict[str, Any]:
        """Create an atomic SQLite snapshot and sidecar SHA-256 manifest (MEMORY 0.2)."""
        digest = self.create_backup_file(backup_path, actor_id=actor_id, correlation_id=correlation_id)
        dest = Path(backup_path)
        count = int(self._conn.execute("SELECT COUNT(*) FROM memory_records").fetchone()[0])
        meta = {
            "backup_file": dest.name,
            "sha256": digest,
            "record_count": count,
            "created_at": _now_iso(),
        }
        Path(f"{dest}.sha256.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return meta

    def restore_verified_snapshot(
        self,
        backup_path: str | Path,
        *,
        expected_sha256: str,
        actor_id: str,
        correlation_id: str,
    ) -> None:
        """Verify backup SHA-256 before restoring; reject tampered backups fail-closed (MEMORY 0.2)."""
        self._require_manager(actor_id)
        src = Path(backup_path)
        if not src.is_file():
            raise FileNotFoundError(f"Backup file not found: {src}")
        actual = hashlib.sha256(src.read_bytes()).hexdigest()
        if actual != expected_sha256:
            self._audit(
                "memory.sqlite.restore_rejected_tamper",
                actor_id,
                correlation_id,
                str(src.name),
                "DENIED",
                details={"expected_sha256": expected_sha256, "actual_sha256": actual},
            )
            raise ValueError(f"Backup integrity verification failed for '{src.name}' (SHA-256 mismatch).")
        self.restore_backup_file(src, actor_id=actor_id, correlation_id=correlation_id)

    def export_records(self) -> List[MemoryRecord]:
        rows = self._conn.execute("SELECT * FROM memory_records ORDER BY created_at ASC").fetchall()
        return [self._row_to_record(r) for r in rows]

    def sync_from_peer(
        self,
        peer_records: List[MemoryRecord],
        *,
        peer_id: str,
        correlation_id: str,
    ) -> Dict[str, int]:
        """Synchronize records from a peer node without silent overwrite; preserve conflicts durably."""
        imported = 0
        unchanged = 0
        conflicts = 0
        for prec in peer_records:
            local = self.get(prec.memory_id)
            if local is None:
                self.ingest(prec, correlation_id=correlation_id)
                imported += 1
            elif local.content == prec.content:
                unchanged += 1
            else:
                conflict_id = generate_canonical_id("conflict")
                self._conn.execute(
                    """
                    INSERT INTO memory_sync_conflicts (
                        conflict_id, memory_id, peer_id,
                        local_version, local_content,
                        peer_version, peer_content, detected_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        conflict_id,
                        prec.memory_id,
                        peer_id,
                        local.version,
                        local.content,
                        prec.version,
                        prec.content,
                        _now_iso(),
                    ),
                )
                self._conn.commit()
                self._audit(
                    "memory.sqlite.sync_conflict_preserved",
                    peer_id,
                    correlation_id,
                    prec.memory_id,
                    "CONFLICT_PRESERVED",
                    details={"conflict_id": conflict_id},
                )
                conflicts += 1
        return {"imported": imported, "unchanged": unchanged, "conflicts": conflicts}

    def list_conflicts(self) -> List[Dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT conflict_id, memory_id, peer_id, local_version, local_content, peer_version, peer_content, detected_at FROM memory_sync_conflicts ORDER BY detected_at ASC"
        ).fetchall()
        return [
            {
                "conflict_id": r[0],
                "memory_id": r[1],
                "peer_id": r[2],
                "local_version": r[3],
                "local_content": r[4],
                "peer_version": r[5],
                "peer_content": r[6],
                "detected_at": r[7],
            }
            for r in rows
        ]
