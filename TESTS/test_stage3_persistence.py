"""Stage 3 tests: Durable SQLite WAL AuditLog, Governed MemoryStore, Backup/Restore, and DCVM."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from CORE.dots_foundation import EvidenceRegistry, generate_canonical_id
from DCL.dcl_lang import DclVirtualMachine, compile_to_dcb, lower_to_ir, parse_dcl
from MEMORY.dots_memory import SqliteAuditLog, SqliteMemoryStore

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestStage3Persistence(unittest.TestCase):
    def test_dcvm_persists_dcl_memories_and_audit_chain_across_sqlite_reopen(self) -> None:
        src = (REPO_ROOT / "MEMORY" / "durable_backup_policy.dcog").read_text(encoding="utf-8")
        dcb = compile_to_dcb(lower_to_ir(parse_dcl(src)))
        manager = "hd-dots:manager:haidat"

        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "dots_stage3.sqlite"

            # Session 1: Run compiled .dcb on DCVM backed by SQLite.
            audit1 = SqliteAuditLog(db_path)
            mem1 = SqliteMemoryStore(db_path, manager_ids={manager}, audit_log=audit1)
            vm = DclVirtualMachine(evidence=EvidenceRegistry(), memory=mem1, audit=audit1)
            report = vm.execute_dcb(dcb)
            self.assertTrue(report.halted_cleanly)
            self.assertTrue(report.banks.g_bank_guards["on_backup_verified"]["triggered"])
            mem1.close()
            audit1.close()

            # Session 2: Reopen SQLite from disk and verify memory + audit chain survived.
            audit2 = SqliteAuditLog(db_path)
            mem2 = SqliteMemoryStore(db_path, manager_ids={manager}, audit_log=audit2)
            try:
                self.assertTrue(audit2.verify_integrity())
                self.assertGreaterEqual(len(audit2.records()), 2)
                stored = mem2.retrieve(requester_scope="scope:memory")
                self.assertEqual(len(stored), 1)
                self.assertTrue(stored[0].important)
                # Unauthorized scope sees nothing.
                self.assertEqual(len(mem2.retrieve(requester_scope="scope:untrusted")), 0)
            finally:
                mem2.close()
                audit2.close()

    def test_sqlite_audit_detects_direct_sql_row_tampering(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "tamper.sqlite"
            audit = SqliteAuditLog(db_path)
            corr = generate_canonical_id("workflow")
            audit.append(
                event_type="auth.checked",
                actor_id="hd-dots:service:da",
                correlation_id=corr,
                outcome="ALLOW",
                policy_version="policy-0.1.0",
            )
            audit.append(
                event_type="command.dispatched",
                actor_id="hd-dots:service:pto",
                correlation_id=corr,
                outcome="SUCCEEDED",
                policy_version="policy-0.1.0",
            )
            self.assertTrue(audit.verify_integrity())
            audit.close()

            # Simulate attacker mutating row directly in SQLite.
            raw = sqlite3.connect(str(db_path))
            raw.execute("UPDATE audit_records SET outcome = 'DENY' WHERE sequence = 0")
            raw.commit()
            raw.close()

            reopened = SqliteAuditLog(db_path)
            try:
                self.assertFalse(reopened.verify_integrity())
            finally:
                reopened.close()

    def test_sqlite_memory_backup_and_restore_drill_g_fnd_10(self) -> None:
        src = (REPO_ROOT / "MEMORY" / "durable_backup_policy.dcog").read_text(encoding="utf-8")
        dcb = compile_to_dcb(lower_to_ir(parse_dcl(src)))
        manager = "hd-dots:manager:haidat"
        corr = generate_canonical_id("workflow")

        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "live.sqlite"
            backup_path = Path(tmp) / "backup.sqlite"

            audit = SqliteAuditLog(db_path)
            mem = SqliteMemoryStore(db_path, manager_ids={manager}, audit_log=audit)
            try:
                vm = DclVirtualMachine(evidence=EvidenceRegistry(), memory=mem, audit=audit)
                vm.execute_dcb(dcb)

                rec = mem.retrieve(requester_scope="scope:memory")[0]
                original_content = rec.content

                # Important memory cannot be autonomously purged.
                with self.assertRaises(PermissionError):
                    mem.autonomous_consolidate_purge(
                        rec.memory_id, actor_id="hd-dots:service:gc", correlation_id=corr
                    )

                # Manager creates SHA-256 verified backup.
                digest = mem.create_backup_file(backup_path, actor_id=manager, correlation_id=corr)
                self.assertEqual(len(digest), 64)

                # Manager corrects memory (version 2).
                mem.correct(
                    rec.memory_id,
                    new_content="Temporary draft change",
                    actor_id=manager,
                    reason="Testing rollback",
                    correlation_id=corr,
                )
                self.assertEqual(
                    mem.retrieve(requester_scope="scope:memory")[0].content,
                    "Temporary draft change",
                )

                # Manager restores backup -> original content returns cleanly.
                mem.restore_backup_file(backup_path, actor_id=manager, correlation_id=corr)
                restored = mem.retrieve(requester_scope="scope:memory")[0]
                self.assertEqual(restored.content, original_content)
                self.assertEqual(restored.version, 1)
            finally:
                mem.close()
                audit.close()


if __name__ == "__main__":
    unittest.main()
