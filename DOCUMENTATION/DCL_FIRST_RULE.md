# DCL-First Development Rule (Manager Directive)

- **Authority:** Human Manager (HAI ĐẤT)
- **Effective:** `2026-12-03`

## Standing Rule

1. **Default to DCL (`.dcog`):** All new cognitive, reasoning, governance, policy, memory-lifecycle, reflex, sandbox, and subsystem logic in `Form997/BOTS` MUST be authored in **DCL (`.dcog`)** first.
2. **Legacy host languages (Python / Rust) only when strictly necessary:** Use Python or Rust **only** when extending the compiler, bytecode format (`.dcb` / `.dcogm`), VM (`DCVM` / `dcvm-rs`), OS/storage driver boundary, or test harness — never to duplicate logic that can be expressed directly in `.dcog`.
3. **Every new `.dcog` module MUST be registered in `dots.dcog.json`**, compiled to `.dcb`, linked into `dots.dcogm`, and verified on `DCVM`.
