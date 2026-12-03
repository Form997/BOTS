# CORE — Foundation 0.1 Contracts & Reference Primitives

- **Owner:** HAI ĐẤT
- **Normative basis:** `ARCHITECTURE/FOUNDATION_SPEC_0.1.md`
- **Profile:** Development (in-memory deterministic reference implementation, Python 3.11 stdlib only)
- **Status:** **TESTED** (unit and contract tests executed in development profile; NOT production-validated or released)

## Contents

- `schemas/` — Machine-readable JSON Schema (Draft 2020-12) definitions:
  - `envelope.schema.json`
  - `error.schema.json`
  - `epistemic_claim.schema.json`
  - `authorization.schema.json`
  - `audit_event.schema.json`
- `dots_foundation/` — Python reference primitives implementing Steps 1–5 of Foundation Spec §20:
  - `identity.py` — Canonical identifiers (`<namespace>:<object-type>:<identifier>`) and `ModuleIdentity`
  - `envelope.py` — Common data envelope, RFC 3339 timestamp checks, semver compatibility, SHA-256 digest, classification propagation
  - `errors.py` — Canonical `DotsError` with sensitive-message redaction
  - `epistemics.py` — Epistemic state machine, provenance lineage (`EvidenceRegistry`), and isolated `AffectVector`
  - `authorization.py` — Risk classes (`R0`–`R4`), capability grants, manager approval binding, fail-closed `AuthorizationEngine`
  - `idempotency.py` — `Command` contract and `IdempotencyLedger`
  - `audit.py` — Append-only SHA-256 hash-chained `AuditLog` with secret-field rejection

## Explicit limitations

- In-memory stores only; does not resolve Open Decisions `ODR-001` through `ODR-010` (database, transport, KMS, artifact signing, node enrollment, etc.).
- Rust safety-critical runtime/compiler components remain **PLANNED**.
