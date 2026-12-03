# HAI ĐẤT DOTS — Durable Memory Governance Specification (`MEMORY_SPEC_0.2`)

- **Version:** `0.2.0`
- **Status:** `SPECIFIED` + `IMPLEMENTED` (Development / Local-First Edge SQLite WAL)
- **Depends On:** `FOUNDATION_SPEC_0.1.md`, `ADR-008-PERSISTENCE-PROFILE.md`, `DCL 3.0.0`
- **DCL Reference Module:** `MEMORY/memory_0_2_sync.dcog`

---

## 1. Objectives

Upgrade DOTS memory from ephemeral RAM reference stores to a durable, versioned, integrity-verified, and conflict-preserving persistence layer (`SqliteMemoryStore` in WAL mode):

1. **Full Version History & Manager Rollback (`rollback_memory`):**
   - Every mutation (`correct` or `rollback_memory`) increments `version` and appends an immutable `MemoryVersion` entry into `history_json`.
   - Only an authorized Human Manager can correct or roll back a memory to an earlier version; non-manager actors are denied fail-closed.
2. **SHA-256 Verified Snapshots & Atomic Restore (`create_verified_snapshot` / `restore_verified_snapshot`):**
   - Backups are created atomically using SQLite's online backup API and sealed with a SHA-256 digest.
   - Before restoring, `restore_verified_snapshot` verifies the actual SHA-256 of the backup file against `expected_sha256`; any tampered backup is rejected immediately before touching the live database.
3. **Conflict-Preserving Peer Synchronization (`export_records` / `sync_from_peer`):**
   - Multi-node synchronization imports unseen records cleanly.
   - When a peer delivers a record with the same `memory_id` as a local record but divergent content, **silent last-write-wins overwrite is forbidden**: the store preserves the local record and logs both versions into durable table `memory_sync_conflicts` for explicit Human Manager resolution.
4. **Important Memory Protection & Audit Trail:**
   - Memories marked `important=True` can never be autonomously purged.
   - Every ingestion, correction, rollback, snapshot, restore, and sync conflict appends a SHA-256 hash-chained `AuditLog` record.
