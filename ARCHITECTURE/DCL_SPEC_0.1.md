# HAI ĐẤT DOTS — DCL (DOTS Cognitive Language) Specification 0.1

- **Document ID:** `DOTS-DCL-SPEC-0.1`
- **Repository:** `Form997/BOTS`
- **Path:** `ARCHITECTURE/DCL_SPEC_0.1.md`
- **Version:** `0.1.0`
- **Status:** **SPECIFIED** (bootstrap reference frontend/validator/IR/runtime in `DCL/` for development profile)
- **Normative basis:** `ARCHITECTURE/MASTER_ARCHITECTURE_0.1.md` §3.6, `ARCHITECTURE/FOUNDATION_SPEC_0.1.md`, `ARCHITECTURE/CNS_SPEC_0.1.md`

---

## 1. Purpose and Originality

**DCL (DOTS Cognitive Language)** is an original, domain-specific cognitive and governance-native programming language designed exclusively for HAI ĐẤT DOTS.

Unlike general-purpose languages (Python, Rust, C, JavaScript, or AL), DCL embeds DOTS invariants directly into its **syntax, static type system, Cognitive IR, and compile-time governance validator**:

1. **Epistemic states are language-level types** — a claim cannot be declared directly as `verified`.
2. **Computational affect (`V, R, I, N, S`) is statically isolated from truth** — referencing an `affect` symbol inside a `verify` statement is a **compile-time error**.
3. **Proposal/Execution separation is syntactic and typed** — `propose` and `command` are distinct constructs; a proposal cannot be executed as a command.
4. **Risk classes (`R0`–`R4`) and manager approval bindings are checked statically** — an `R3` command with `approval none` fails governance validation before execution.

DCL is **not** a renamed version of AL, Python, or Rust. The initial bootstrap toolchain in `DCL/dcl_lang/` is hosted in Python 3.11 (stdlib only) to provide an executable reference compiler frontend, IR emitter, and deterministic runtime bridge for the development profile; a native Rust compiler/runtime remains planned.

---

## 2. Lexical Structure

- File extension: `.dcog`
- Encoding: UTF-8
- Comments: `# ...` to end of line
- Keywords:
  `unit`, `signal`, `from`, `claim`, `state`, `conf`, `uncalibrated`, `affect`, `on`, `verify`, `via`, `using`, `propose`, `outcome`, `when`, `risk`, `evidence`, `command`, `cap`, `approval`, `none`, `memory`, `class`, `scope`, `important`, `true`, `false`
- Epistemic state literals: `observed`, `inferred`, `hypothesized`, `verified`, `disputed`, `superseded`, `revoked`
- Risk class literals: `R0`, `R1`, `R2`, `R3`, `R4`
- Classification literals: `@public`, `@internal`, `@confidential`, `@restricted`
- Memory class literals: `episodic`, `semantic`, `procedural`, `affective`

---

## 3. Core Grammar (EBNF)

```ebnf
program        = unit_decl ;
unit_decl      = "unit" IDENT version "{" { statement } "}" ;
version        = "v" INT "." INT "." INT ;

statement      = signal_decl
               | claim_decl
               | affect_decl
               | verify_stmt
               | propose_stmt
               | command_stmt
               | memory_decl ;

signal_decl    = "signal" IDENT ":" IDENT "from" STRING "@" CLASSIF ";" ;

claim_decl     = "claim" IDENT ":=" STRING
                 "state" EPISTEMIC
                 "from" "[" ident_list "]"
                 "conf" ( FLOAT | "uncalibrated" ) ";" ;

affect_decl    = "affect" IDENT ":=" "(" affect_fields ")" "on" IDENT ";" ;
affect_fields  = affect_field { "," affect_field } ;
affect_field   = ("V" | "R" | "I" | "N" | "S") "=" NUMBER ;

verify_stmt    = "verify" IDENT "via" STRING "using" "[" ident_list "]" ";" ;

propose_stmt   = "propose" IDENT
                 "outcome" STRING
                 "when" STRING
                 "risk" RISK
                 "evidence" "[" ident_list "]" ";" ;

command_stmt   = "command" IDENT
                 "cap" STRING
                 "on" STRING
                 "risk" RISK
                 "approval" ( STRING | "none" ) ";" ;

memory_decl    = "memory" IDENT
                 "class" MEM_CLASS
                 "scope" STRING
                 "important" BOOL
                 ":=" STRING ";" ;

ident_list     = IDENT { "," IDENT } ;
```

---

## 4. Static Type & Governance Validation Rules

A `.dcog` unit MUST fail compilation if any of the following rules are violated:

| Rule ID | Normative Constraint | Compile-Time Enforcement |
|---|---|---|
| DCL-G-01 | Unique symbol binding | Duplicate declarations in the same unit are rejected. |
| DCL-G-02 | Reference integrity | Every referenced signal, claim, or target identifier MUST be declared prior to use. |
| DCL-G-03 | No direct verification (FND-005, CNS-AC-03) | `claim ... state verified` is statically rejected; claims must start as `observed`, `inferred`, or `hypothesized` and pass `verify`. |
| DCL-G-04 | Affect is not truth (FND-006, CNS-AC-11) | `verify ... using [...]` MUST NOT reference any `affect` symbol; only `signal` or `claim` evidence symbols are permitted. |
| DCL-G-05 | Proposal evidence grounding | `propose ... evidence [...]` MUST reference at least one `claim` symbol (never an `affect` or `command`). |
| DCL-G-06 | R3 approval requirement (G-FND-06) | `command ... risk R3 approval none` is statically rejected; an explicit approval reference is mandatory. |
| DCL-G-07 | Affect vector bounds | Affect components `V` in `[-1.0, 1.0]` and `R, I, N, S` in `[0.0, 1.0]`. |

---

## 5. Cognitive IR & Runtime Boundary

Validated DCL ASTs lower into **Cognitive IR (`dcl-ir/0.1`)**:
- Deterministic, JSON-serializable instruction list (`REGISTER_SIGNAL`, `CREATE_CLAIM`, `ATTACH_AFFECT`, `VERIFY_CLAIM`, `PROPOSE_GOAL`, `STAGE_COMMAND`, `INGEST_MEMORY`).
- Carries a canonical SHA-256 `ir_digest` for reproducibility (FND-012).
- The runtime bridge executes Cognitive IR deterministically against `CORE.dots_foundation`, `NEURAL_SYSTEM.cns_core`, and `MEMORY.dots_memory`.
- `STAGE_COMMAND` never bypasses `AuthorizationEngine`; commands still pass live runtime capability, approval-binding, idempotency, and audit checks.

---

## 6. Acceptance Gates (`DCL-AC-01`..`DCL-AC-06`)

| Gate | Pass Condition |
|---|---|
| DCL-AC-01 Lex/Parse | Valid `.dcog` units parse into typed ASTs; malformed syntax reports line/column errors. |
| DCL-AC-02 Epistemic safety | Direct `state verified` declarations are rejected at compile time. |
| DCL-AC-03 Affect isolation | Using an `affect` symbol as evidence in `verify` or `propose` is rejected at compile time. |
| DCL-AC-04 Governance static gate | `R3` commands with `approval none` are rejected at compile time. |
| DCL-AC-05 Deterministic IR | Identical `.dcog` units produce identical Cognitive IR and SHA-256 digests. |
| DCL-AC-06 Runtime bridge | Executing Cognitive IR populates `EvidenceRegistry`, `GoalProposal`, `MemoryStore`, and `AuditLog` without bypassing authorization. |
