"""Tests for Roadmap Stage 2: MEMORY 0.2 (Durable Versioning, Verified Snapshot, Conflict-Safe Sync)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from CORE.dots_foundation import (
    AuditLog,
    DataClassification,
    EpistemicState,
    EvidenceRegistry,
    generate_canonical_id,
)
from DCL.dcl_lang import DclVirtualMachine, compile_to_dcb, lower_to_ir, parse_dcl
from MEMORY.dots_memory import MemoryClass, MemoryRecord, MemoryStore, SqliteAuditLog, SqliteMemoryStore

REPO_ROOT = Path(__file__).resolve().parents[1]
MANAGER_ID = "hd-dots:manager:haidat"


class TestMemory02(unittest.TestCase):
    def test_memory_0_2_sync_dcog_runs_on_dcvm3(self) -> None:
        src = (REPO_ROOT / "MEMORY" / "memory_0_2_sync.dcog").read_text(encoding="utf-8")
        dcb = compile_to_dcb(lower_to_ir(parse_dcl(src)))
        audit = AuditLog()
        vm = DclVirtualMachine(
            evidence=EvidenceRegistry(),
            memory=MemoryStore(manager_ids={MANAGER_ID}, audit_log=audit),
            audit=audit,
        )
        rep = vm.execute_dcb(dcb)
        self.assertTrue(rep.halted_cleanly)
        self.assertIn("memory_0_2_sync_dag", rep.banks.g_bank_plans)
        self.assertIn("memory_stewardship", rep.banks.a_bank_reflections)
        self.assertTrue(audit.verify_integrity())

    def test_version_rollback_and_verified_snapshot_tamper_rejection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "mem02.sqlite"
            snap = Path(tmp) / "mem02.snap.sqlite"
            audit = SqliteAuditLog(db)
            store = SqliteMemoryStore(db, manager_ids={MANAGER_ID}, audit_log=audit)
            try:
                rec = MemoryRecord(
                    memory_id="hd-dots:mem:pref-001",
                    memory_class=MemoryClass.SEMANTIC,
                    content="Manager prefers Mekong Delta purple Ao Ba Ba theme",
                    source_id="hd-dots:unit:autonomous-dialogue",
                    owner_scope="scope:dialogue:v3",
                    allowed_scopes={"scope:dialogue:v3"},
                    classification=DataClassification.INTERNAL,
                    epistemic_state=EpistemicState.OBSERVED,
                    important=True,
                    confidence=0.95,
                )
                store.ingest(rec, correlation_id=generate_canonical_id("corr"))
                store.correct(
                    rec.memory_id,
                    new_content="Temporarily changed theme",
                    actor_id=MANAGER_ID,
                    reason="A/B test",
                    correlation_id=generate_canonical_id("corr"),
                )

                # Rollback to version 1 appends version 3 with original content
                rolled = store.rollback_memory(
                    rec.memory_id,
                    target_version=1,
                    actor_id=MANAGER_ID,
                    reason="Restore original preference",
                    correlation_id=generate_canonical_id("corr"),
                )
                self.assertEqual(rolled.version, 3)
                self.assertEqual(rolled.content, "Manager prefers Mekong Delta purple Ao Ba Ba theme")
                self.assertEqual(len(rolled.history), 3)

                # Create SHA-256 verified snapshot
                meta = store.create_verified_snapshot(
                    snap, actor_id=MANAGER_ID, correlation_id=generate_canonical_id("corr")
                )
                self.assertEqual(meta["record_count"], 1)
                self.assertTrue(Path(f"{snap}.sha256.json").is_file())

                # Valid SHA-256 restore succeeds
                store.restore_verified_snapshot(
                    snap,
                    expected_sha256=meta["sha256"],
                    actor_id=MANAGER_ID,
                    correlation_id=generate_canonical_id("corr"),
                )

                # Tampered backup file MUST be rejected fail-closed
                with snap.open("ab") as fh:
                    fh.write(b"TAMPER")
                with self.assertRaises(ValueError):
                    store.restore_verified_snapshot(
                        snap,
                        expected_sha256=meta["sha256"],
                        actor_id=MANAGER_ID,
                        correlation_id=generate_canonical_id("corr"),
                    )
                self.assertTrue(audit.verify_integrity())
            finally:
                store.close()
                audit.close()

    def test_peer_sync_imports_new_records_and_preserves_conflicts_without_silent_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_a = Path(tmp) / "node_a.sqlite"
            db_b = Path(tmp) / "node_b.sqlite"
            audit_a = SqliteAuditLog(db_a)
            store_a = SqliteMemoryStore(db_a, manager_ids={MANAGER_ID}, audit_log=audit_a)
            audit_b = SqliteAuditLog(db_b)
            store_b = SqliteMemoryStore(db_b, manager_ids={MANAGER_ID}, audit_log=audit_b)
            try:
                shared_a = MemoryRecord(
                    memory_id="hd-dots:mem:shared-1",
                    memory_class=MemoryClass.SEMANTIC,
                    content="Node A truth: river water level 1.2m",
                    source_id="hd-dots:node:a",
                    owner_scope="scope:cns",
                    allowed_scopes={"scope:cns"},
                    classification=DataClassification.INTERNAL,
                    epistemic_state=EpistemicState.OBSERVED,
                    important=True,
                )
                shared_b = MemoryRecord(
                    memory_id="hd-dots:mem:shared-1",
                    memory_class=MemoryClass.SEMANTIC,
                    content="Node B divergent: river water level 1.8m",
                    source_id="hd-dots:node:b",
                    owner_scope="scope:cns",
                    allowed_scopes={"scope:cns"},
                    classification=DataClassification.INTERNAL,
                    epistemic_state=EpistemicState.OBSERVED,
                    important=True,
                )
                only_b = MemoryRecord(
                    memory_id="hd-dots:mem:only-b",
                    memory_class=MemoryClass.EPISODIC,
                    content="Node B logged sunset boat crossing",
                    source_id="hd-dots:node:b",
                    owner_scope="scope:cns",
                    allowed_scopes={"scope:cns"},
                    classification=DataClassification.INTERNAL,
                    epistemic_state=EpistemicState.OBSERVED,
                    important=False,
                )
                store_a.ingest(shared_a, correlation_id=generate_canonical_id("corr"))
                store_b.ingest(shared_b, correlation_id=generate_canonical_id("corr"))
                store_b.ingest(only_b, correlation_id=generate_canonical_id("corr"))

                summary = store_a.sync_from_peer(
                    store_b.export_records(),
                    peer_id="hd-dots:node:b",
                    correlation_id=generate_canonical_id("corr"),
                )
                self.assertEqual(summary, {"imported": 1, "unchanged": 0, "conflicts": 1})
                # Local record was NOT silently overwritten
                self.assertEqual(store_a.get("hd-dots:mem:shared-1").content, shared_a.content)
                # New record was imported
                self.assertIsNotNone(store_a.get("hd-dots:mem:only-b"))
                # Conflict preserved durably in SQLite
                conflicts = store_a.list_conflicts()
                self.assertEqual(len(conflicts), 1)
                self.assertEqual(conflicts[0]["peer_content"], shared_b.content)
                self.assertTrue(audit_a.verify_integrity())
            finally:
                store_a.close()
                audit_a.close()
                store_b.close()
                audit_b.close()


if __name__ == "__main__":
    unittest.main()
