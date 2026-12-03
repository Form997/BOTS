# ADR-008 — Local-First Durable Persistence Profile (ODR-001 / ODR-002 / ODR-003)

- **Document ID:** `ADR-008`
- **Status:** **PROPOSED** (Development & Edge-Node Profile **TESTED**; Production adoption requires Manager approval)
- **Addresses:** `ODR-001` (Primary relational database), `ODR-002` (Vector retrieval), `ODR-003` (Event transport)
- **Normative basis:** `ARCHITECTURE/FOUNDATION_SPEC_0.1.md` §10.3, §11, §13, §19

---

## 1. Context and Problem

Stage 1 and Stage 2 validated all Foundation (`G-FND-01..12`), CNS (`CNS-AC-01..16`), and DCL (`DCL-AC-01..06`) contracts using in-memory stores. To advance HAI ĐẤT DOTS toward durable local-first and edge-node execution, `DCVM` and `MemoryStore` require ACID persistence, tamper-evident audit storage on disk, and verifiable backup/restore across process restarts without introducing unreviewed external infrastructure dependencies.

## 2. Decision (Development & Edge Profile)

1. **Primary local-first store (`ODR-001`):** Adopt **SQLite 3 (WAL mode, foreign keys enabled)** as the standard durable store for **Development** and **Edge-Node** deployment profiles (`MEMORY/dots_memory/sqlite_store.py`). Multi-node **Production** deployments remain open pending PostgreSQL vs. distributed consensus evaluation.
2. **Audit log durability:** Persist hash-chained SHA-256 `AuditRecord` entries in an append-only SQLite table (`audit_records`). Tampering with any row directly via SQL invalidates `verify_integrity()`.
3. **Vector retrieval (`ODR-002`) & Event transport (`ODR-003`):** Remain **OPEN** for production; local-first development uses structured provenance filtering and deterministic `.dcb` / `IdempotencyLedger` queues.

## 3. Alternatives Considered

| Option | Pros | Cons | Decision |
|---|---|---|---|
| **SQLite 3 (WAL)** | Zero external daemon, ACID, stdlib support, single-file backup/restore, ideal for local/edge | Single-writer concurrency ceiling for large multi-node production | **Selected for Dev & Edge** |
| **PostgreSQL** | High concurrency, mature replication, row-level security | Requires external server operations and secret management | **Deferred to Production ODR-001** |
| **Flat JSON files** | Simple | No ACID transactions, fragile under crash/concurrency | **Rejected** |

## 4. Security, Data, and Operational Impact

- Secrets remain forbidden in audit records (`_assert_no_secrets` enforced before SQL insert).
- Important long-term memories remain protected against autonomous purge (ADR-002).
- Database files must never be committed to Git (`*.sqlite`, `*.db` excluded in `.gitignore`).

## 5. Migration, Tests, and Rollback Plan

- **Migration:** `SqliteAuditLog` and `SqliteMemoryStore` implement the same contract methods as in-memory `AuditLog` and `MemoryStore`, allowing drop-in substitution into `DclVirtualMachine` and `CnsCoordinator`.
- **Tests:** `TESTS/test_stage3_persistence.py` verifies persistence across reopen, SQL tamper detection, backup/restore (`G-FND-10`), and `DCVM` execution against SQLite.
- **Rollback:** Revert to in-memory stores or restore a prior manager-created SQLite backup file via `restore_backup_file()`.
