# DCL — DOTS Cognitive Language 0.1

- **Owner:** HAI ĐẤT
- **Normative basis:** `ARCHITECTURE/DCL_SPEC_0.1.md` and `ARCHITECTURE/MASTER_ARCHITECTURE_0.1.md` §3.6
- **Status:** **TESTED** (bootstrap compiler frontend, static governance validator, Cognitive IR, and deterministic runtime bridge tested in development profile; native Rust compiler/runtime remains **PLANNED**)

## Why DCL is original

DCL (`.dcl`) is a domain-specific cognitive and governance-native language created for HAI ĐẤT DOTS rather than a renamed general-purpose language. Its syntax and static validator enforce DOTS invariants at compile time:
- Claims cannot be declared directly as `verified` (`DCL-G-03`).
- Computational `affect` vectors (`V, R, I, N, S`) cannot be used as verification or proposal evidence (`DCL-G-04`).
- `propose` and `command` are distinct typed constructs (`DCL-G-05`).
- `R3` commands with `approval none` are rejected at compile time (`DCL-G-06`).

## Layout

- `dcl_lang/lexer.py` — Tokenizer with line/column diagnostics
- `dcl_lang/ast_nodes.py` — Typed AST nodes
- `dcl_lang/parser.py` — Recursive-descent parser
- `dcl_lang/validator.py` — Static type & governance validator (`DCL-G-01`..`DCL-G-07`)
- `dcl_lang/ir.py` — Deterministic Cognitive IR (`dcl-ir/0.1`) with SHA-256 digest
- `dcl_lang/runtime.py` — Deterministic runtime bridge to `CORE`, `NEURAL_SYSTEM`, and `MEMORY`
- `examples/thermal_guard.dcl` — Executable example cognitive unit written in DCL 0.1
