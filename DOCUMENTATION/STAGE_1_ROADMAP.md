# HAI ĐẤT DOTS — Project Execution Roadmap (Stage 1 Baseline)

- **Repository:** `Form997/BOTS`
- **Primary Cognitive Language:** **DCL (`.dcog` → `.dcb` → `DCVM`)**
- **Current Stage:** **Stage 1 — Complete (Development Profile, TESTED)**

## Stage 1 — Monorepo Foundation, DCL 0.2 Toolchain, and Full Subsystem `.dcog` Baseline (**TESTED**)

1. **Architecture & Contracts (`ARCHITECTURE/`, `CORE/`):**
   - Master Architecture 0.1, Foundation Spec 0.1, CNS Spec 0.1, DCL Spec 0.1.
   - Machine-readable JSON Schemas + Foundation primitives (`identity`, `envelope`, `errors`, `epistemics`, `authorization`, `idempotency`, `audit`).
2. **DCL 0.2 Original Language & VM (`DCL/`):**
   - Frontend (`lexer`, `parser`, `ast_nodes`), compile-time governance validator (`DCL-G-01..10`), Cognitive IR (`dcl-ir/0.1`), sealed binary bytecode `.dcb` (`DCLB/0.2`), and `DCVM` with physically separated `E_BANK` / `A_BANK` / `G_BANK` / `M_BANK`.
   - Monorepo manifest (`dots.dcog.json`) and reproducible builder (`DCL/dcl_build.py`).
3. **All 10 Subsystem `.dcog` Units Compiled & Verified on `DCVM`:**
   - `AFFECT/salience_prioritizer.dcog`
   - `DCL/examples/thermal_guard.dcog`
   - `DCL/programs/cns_signal_guard.dcog`
   - `DCL/programs/memory_retention_policy.dcog`
   - `INFRASTRUCTURE/resource_governor.dcog`
   - `INTELLIGENCE/model_registry_gate.dcog`
   - `MODEL_GATEWAY/inference_boundary.dcog`
   - `NEURAL_SYSTEM/pns_node_enrollment.dcog`
   - `SANDBOX/self_improve_guard.dcog`
   - `SECURITY/reflex_thermal_cutoff.dcog`
4. **Automated CI & Acceptance Gate Suite (`TESTS/`, `.github/workflows/ci.yml`):**
   - Covers `G-FND-01..12`, `CNS-AC-01..16`, and `DCL-AC-01..06` in development profile.

## Upcoming Stages (**PLANNED**)

- **Stage 2 — DCL 0.3 Expressiveness:** Control-flow rules (`when`/`match`), module imports (`use`), typed inter-unit signal routing, and interactive REPL/debugger for `DCVM`.
- **Stage 3 — Persistent Storage & Transport ADRs:** Resolve `ODR-001` (relational DB), `ODR-002` (vector store), and `ODR-003` (event transport) with benchmarked ADRs.
- **Stage 4 — Native Rust Stage-1 Compiler & VM (`dclc-rs` / `dcvm-rs`):** Replace the Python Stage-0 bootstrap host with a memory-safe native Rust compiler and sandboxed runtime.
- **Stage 5 — Security Review, Staging Drills & Manager Release Approval:** Independent security audit, backup/restore drills, and manager sign-off.
