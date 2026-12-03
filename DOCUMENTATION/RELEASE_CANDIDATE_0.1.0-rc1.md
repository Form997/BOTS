# HAI ĐẤT DOTS — Release Candidate Dossier `0.1.0-rc1`

- **Repository:** `Form997/BOTS`
- **Profile:** Development / Local-First Edge Baseline
- **Approval State:** **APPROVED BY HUMAN MANAGER (HAI ĐẤT) — Development / Local-First Edge Baseline**
- **Rollback Reference:** Prior baseline tag/commit `9cb1eaa` (specifications only) or any intermediate stage commit (`6666fbd`, `34e6fe6`, `3618b84`, `655f721`, `04d5f47`, `f0493a1`, `1406695`, `b97459a`, `cbb5b7a`).

---

## 1. Completed Project Stages (1 → 5)

| Stage | Scope | Status |
|---|---|---|
| Stage 1 | Foundation 0.1 schemas/primitives, CNS 0.1 core, Memory Governance, 10 `.dcog` subsystem units, reproducible builder & CI | **TESTED** |
| Stage 2 | DCL 0.3 (`use`, classification-safe `route`, epistemic `guard`), `DCLB/0.3`, `DCVM/0.3` step-by-step `trace` debugger | **TESTED** |
| Stage 3 | `ADR-008`, durable SQLite WAL `SqliteAuditLog` & `SqliteMemoryStore`, atomic backup/restore, `dclc --db` | **TESTED** |
| Stage 4 | Zero-dependency native Rust Stage-1 VM (`DCL/dcvm-rs/`), opcode byte-parity tests, GitHub Actions `rust-dcvm` cross-verification | **IMPLEMENTED** (CI-verified) |
| Stage 5 | `SECURITY/THREAT_MODEL_0.1.md`, `SECURITY/release_gate_policy.dcog`, automated secret/SBOM release gate (`SECURITY/release_gate.py`) | **TESTED** |

## 2. Verification Commands

```bash
python SECURITY/release_gate.py
python -m unittest discover -s TESTS -v
```

## 3. Explicit Scope & Non-Claims

- This Release Candidate is for **Development & Local-First Edge evaluation** only.
- Production deployment remains blocked until `ODR-001` (multi-node DB), `ODR-004` (MFA), `ODR-005` (KMS), `ODR-006` (asymmetric artifact signing), and `ODR-007` (mTLS/PKI enrollment) are resolved and approved by the Human Manager.

## 4. Manager Decision Record

| Field | Value |
|---|---|
| Reviewer / Authority | HAI ĐẤT (Human Manager) |
| Decision | `APPROVED` (Development / Local-First Edge Baseline) |
| Date | `2026-12-03T11:43:23+07:00` |
| Approval Reference | `hd-dots:approval:MGR-RC-010-APPROVED-2026-12-03` |
| Notes | Approved for Development & Local-First Edge baseline (`v0.1.0-rc1`). Production deployment remains gated on `ODR-001/004/005/006/007`. |
