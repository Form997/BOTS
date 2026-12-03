# HAI ĐẤT DOTS — Release Candidate Dossier `3.0.0-rc1`

- **Repository:** `Form997/BOTS`
- **Release Line:** **V3 (`DCL 3.0.0` / `DCLB/3.0` / `DCVM/3.0` / `dcvm-rs 3.0.0`)**
- **Profile:** Development / Local-First Edge Baseline
- **Approval State:** **APPROVED BY HUMAN MANAGER (HAI ĐẤT) — Development / Local-First Edge Baseline (`v3.0.0`)**
- **Rollback Reference:** Approved V2 tag `v2.0.0` (`df0b372`) or V1 tag `v0.1.0-rc1` (`f0a7d15`).

---

## 1. What Is New in V3 (`3.0.0-rc1`)

| Pillar / Subsystem | V3 Capability | Status |
|---|---|---|
| **DCL 3.0 Language & Bytecode** | `DCL 3.0.0`, `DCLB/3.0` (22 opcodes `0x10..0x24`, `0xFF`), new first-class statements `plan` (`OP_PLAN 0x22`, `DCL-G-16`), `revoke` (`OP_REVOKE 0x23`, `DCL-G-17`), and `reflect` (`OP_REFLECT 0x24`, `DCL-G-18`) | **TESTED** |
| **Stage-1 Native Rust (`dcvm-rs 3.0.0`)** | Zero-dependency native Rust compiler, parser (`DCL-G-01..18`), verifier, VM, and `.dcogm` mesh boot with byte-for-byte opcode parity (`0x10..0x24`, `0xFF`). Verified via GitHub Actions `rust-dcvm` CI job (`ubuntu-latest`) | **IMPLEMENTED** (CI-verified; local Windows host has no `cargo` installed) |
| **27 Pure `.dcog` Modules** | Adds V3 pure `.dcog` modules `NEURAL_SYSTEM/autonomous_dialogue.dcog`, `AFFECT/autonomous_affect_engine.dcog`, and `NEURAL_SYSTEM/v3_autonomous_planner.dcog` (`dots.dcog.json`) | **TESTED** |
| **Autonomous Thinking & Persistent SQLite Memory** | `MODEL_GATEWAY/cognitive_chat.py` + live bridge `POST /api/chat` & `GET /api/memories`: saves episodic/semantic facts to WAL SQLite, recalls across turns, updates bounded `A_BANK` (preserving `Affect ≠ Truth`), optional `DOTS_LLM_URL` gateway | **TESTED** |
| **VIP 3D/VR Virtual Human Studio & 2-Way Voice** | Fixed-corner VIP stylized human avatar (`INTERFACE/avatar_studio/index.html`, 3 couture outfits, full articulated body + walking gait), bottom-left cinematic subtitle frame (`#subtitleBox`), and opt-in governed Microphone input (`Micro: TẮT` by default per Governance Principle #6) | **TESTED** |
| **DCL Textbook V3 (Chapters 1–5)** | Complete basic-to-advanced DCL textbook including new Chapter 5 (`05_V3_LAP_KE_HOACH_THU_HOI_VA_PHAN_TU.md`) | **IMPLEMENTED** |

---

## 2. Recorded Local Verification Evidence (Windows AMD64, Python 3.11.9)

- **Automated Security & SBOM Release Gate (`python SECURITY/release_gate.py`):**
  - `modules=27`, `secrets=CLEAN`, `automated_gate_passed=True`, `manager_approval=PENDING`
- **Full Executable Test Suite (`python -m unittest discover -s TESTS -v`):**
  - **79/79 tests PASS** (`OK`, `8.072s`), including `TESTS/test_dcl_v3.py`, `TESTS/test_avatar_live_bridge.py` (`/api/chat` + `/api/memories`), and `TESTS/test_stage4_rust_parity.py` (byte-parity across all 22 opcodes).
- **Deterministic Performance Benchmark (`python TESTS/dcl_benchmark.py`):**
  - `modules=27`, `ops=305`, `compile_avg=588.779ms`, `boot_avg=116.277ms`, `peak_ram=705.96KiB`, `deterministic=True`.
- **Stage-1 Rust (`DCL/dcvm-rs/`):**
  - Executed via `.github/workflows/ci.yml` (`rust-dcvm` job). Not executed locally on this Windows host because `rustc`/`cargo` is not installed.

## 3. Reproducible Verification Commands

```bash
python SECURITY/release_gate.py
python -m unittest discover -s TESTS -v
python TESTS/dcl_benchmark.py
```

## 4. Explicit Scope & Non-Claims

- This Release Candidate (`3.0.0-rc1`) is for **Development & Local-First Edge** use only.
- Production deployment remains **BLOCKED** until `ODR-001` (multi-node DB), `ODR-004` (MFA), `ODR-005` (KMS), `ODR-006` (asymmetric artifact signing), and `ODR-007` (mTLS/PKI enrollment) are resolved and approved by the Human Manager.
- Automated gates never self-approve releases (`FOUNDATION_SPEC_0.1.md §16`, `ADR-004`). Git tag `v3.0.0` must **not** be created until the Manager Decision Record below is explicitly signed off by HAI ĐẤT.

## 5. Manager Decision Record

| Field | Value |
|---|---|
| Reviewer / Authority | HAI ĐẤT (Human Manager) |
| Decision | `APPROVED` (Development / Local-First Edge Baseline) |
| Date | `2026-12-03T17:02:34+07:00` |
| Approval Reference | `hd-dots:approval:MGR-RC-300-APPROVED-2026-12-03` |
| Notes | Approved for Development & Local-First Edge baseline and promoted to Git tag `v3.0.0`. Production deployment remains gated on `ODR-001/004/005/006/007`. |
