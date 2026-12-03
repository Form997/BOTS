# MEMORY — Governed Memory Subsystem 0.1

- **Owner:** HAI ĐẤT
- **Normative basis:** `ARCHITECTURE/MASTER_ARCHITECTURE_0.1.md` §3.8, `ARCHITECTURE/FOUNDATION_SPEC_0.1.md` §11, `ARCHITECTURE/CNS_SPEC_0.1.md` §7.8
- **Profile:** Development (in-memory deterministic reference store, Python 3.11 stdlib only)
- **Status:** **TESTED** (unit and governance tests executed in development profile; NOT production-validated or released)

## Implemented components (`dots_memory/`)

- `store.py` — `MemoryStore`, `MemoryRecord`, `MemoryClass` (`episodic`, `semantic`, `procedural`, `affective`), `MemoryVersion`, `MemorySyncConflict`, `MemoryBackup`:
  - Permission-scoped retrieval (`CNS-AC-10`)
  - Protection preventing autonomous consolidation from purging important long-term memories (ADR-002)
  - Conflict-preserving synchronization (rejects silent last-write-wins overwrites)
  - Manager-authenticated correction (preserves prior versions), revocation (audit tombstone), backup, and rollback/restore (`G-FND-10`, `CNS-AC-16`)

## Explicit limitations

- In-memory store only; durable storage (`ODR-001`) and vector retrieval (`ODR-002`) remain open decisions.
