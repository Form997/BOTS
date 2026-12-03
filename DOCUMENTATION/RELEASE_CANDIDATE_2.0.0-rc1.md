# HAI ĐẤT DOTS — Release Candidate Dossier `2.0.0-rc1`

- **Repository:** `Form997/BOTS`
- **Release Line:** **V2 (`DCL 2.0.0` / `DCLB/2.0` / `DCVM/2.0` / `dcvm-rs 2.0.0`)**
- **Profile:** Development / Local-First Edge Baseline
- **Approval State:** **APPROVED BY HUMAN MANAGER (HAI ĐẤT) — Development / Local-First Edge Baseline (`v2.0.0`)**
- **Rollback Reference:** Approved V1 tag `v0.1.0-rc1` (`f0a7d15`) or prior `main` commit `ee5be96`.

---

## 1. What Is New in V2 (`2.0.0-rc1`)

| Pillar / Subsystem | V2 Capability | Status |
|---|---|---|
| **DCL 2.0 Language & Bytecode** | `DCL 2.0.0`, `DCLB/2.0` (19 opcodes `0x10..0x21`, `0xFF`), `DCLM/0.1` sealed mesh bundles, multi-agent `channel` / `send` / `recv`, `world` / `entity` / `pose` spatial primitives, strict governance rules `DCL-G-01..15` | **TESTED** |
| **Stage-0 Python VM (`DCVM/2.0`)** | 4 physically separated banks (`E_BANK`, `A_BANK`, `G_BANK`, `M_BANK`), step-by-step `trace`, `DclMesh` cross-module linker, SQLite WAL persistence (`SqliteAuditLog` + `SqliteMemoryStore`), zero external Python packages | **TESTED** |
| **Stage-1 Native Rust (`dcvm-rs 2.0.0`)** | Zero-dependency native Rust compiler (`.dcog → .dcb`), verifier, disassembler, VM, and `.dcogm` mesh boot (`DCL/dcvm-rs/`). Cross-verified in GitHub Actions `rust-dcvm` CI job (`ubuntu-latest`) | **IMPLEMENTED** (CI-verified; local Windows host has no `cargo` installed) |
| **24 Pure `.dcog` Modules** | Full DOTS cognitive, governance, security, memory, affect, infrastructure, sandbox, avatar embodiment, multilingual voice, and V2 multi-agent/VR world modules declared in `dots.dcog.json` | **TESTED** |
| **3D/VR Embodied Avatar + Live Bridge** | Self-contained 3D/VR stereo avatar (`INTERFACE/avatar_studio/index.html`) with 6-language speech synthesis + loopback-only (`127.0.0.1:8765`) live `DCVM/2.0` + `ManagerGovernanceConsole` + SQLite bridge (`INTERFACE/avatar_bridge.py`) | **TESTED** |
| **6-Pillar Conformance & Benchmark** | Conformance report (`DOCUMENTATION/DCL_6_PILLARS_CONFORMANCE.md`), 6-pillar automated test suite (`TESTS/test_dcl_6_pillars.py`), reproducible benchmark (`TESTS/dcl_benchmark.py`) | **TESTED** |
| **DCL Textbook & DCL-First Rule** | Complete basic-to-advanced DCL textbook (`DOCUMENTATION/DCL_TEXTBOOK/README.md`, Chapters 1–4) and standing rule (`DOCUMENTATION/DCL_FIRST_RULE.md`) | **IMPLEMENTED** |

---

## 2. Recorded Local Verification Evidence (Windows AMD64, Python 3.11.9)

- **Automated Security & SBOM Release Gate (`python SECURITY/release_gate.py`):**
  - `modules=24`, `secrets=CLEAN`, `automated_gate_passed=True`, `manager_approval=PENDING`
- **Full Executable Test Suite (`python -m unittest discover -s TESTS -v`):**
  - **76/76 tests PASS** (including Foundation 0.1, CNS 0.1, DCL V2 compiler/VM/mesh/bundle, SQLite WAL backup/restore, 6-pillar conformance, Rust parity checks, security release gate, and live 3D/VR Avatar bridge integration tests).
- **Deterministic Performance Benchmark (`python TESTS/dcl_benchmark.py`):**
  - `modules=24`, `ops=261`, `compile_avg=501.968ms`, `boot_avg=99.102ms`, `peak_ram=602.58KiB`, `deterministic=True`.
- **Stage-1 Rust (`DCL/dcvm-rs/`):**
  - Executed via `.github/workflows/ci.yml` (`rust-dcvm` job: `cargo test`, `dcvm-rs check`, `dcvm-rs compile`, `dcvm-rs verify`, `dcvm-rs boot`). Not executed locally on this Windows machine because `rustc`/`cargo` is not installed.

## 3. Reproducible Verification Commands

```bash
python SECURITY/release_gate.py
python -m unittest discover -s TESTS -v
python TESTS/dcl_benchmark.py
```

Native Rust verification (on any machine with Rust toolchain / GitHub Actions):

```bash
cd DCL/dcvm-rs
cargo test --verbose
```

## 4. Explicit Scope & Non-Claims

- This Release Candidate (`2.0.0-rc1`) is for **Development & Local-First Edge** use only.
- Production deployment remains **BLOCKED** until `ODR-001` (multi-node DB), `ODR-004` (MFA), `ODR-005` (KMS), `ODR-006` (asymmetric artifact signing), and `ODR-007` (mTLS/PKI enrollment) are resolved and approved by the Human Manager.
- Automated gates never self-approve releases (`FOUNDATION_SPEC_0.1.md §16`, `ADR-004`). Git tag `v2.0.0` must **not** be created until the Manager Decision Record below is explicitly signed off by HAI ĐẤT.

## 5. Manager Decision Record

| Field | Value |
|---|---|
| Reviewer / Authority | HAI ĐẤT (Human Manager) |
| Decision | `APPROVED` (Development / Local-First Edge Baseline) |
| Date | `2026-12-03T16:06:08+07:00` |
| Approval Reference | `hd-dots:approval:MGR-RC-200-APPROVED-2026-12-03` |
| Notes | Approved for Development & Local-First Edge baseline and promoted to Git tag `v2.0.0`. Production deployment remains gated on `ODR-001/004/005/006/007`. |
