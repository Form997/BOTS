# HAI ĐẤT DOTS — DCL 6-Pillar Conformance & Independent Reproducibility Guide

- **Repository:** `https://github.com/Form997/BOTS`
- **Language:** **DCL 0.3 (`.dcog` → `.dcb` → `.dcogm` → `DCVM` / `dcvm-rs`)**
- **Runtime Dependencies:** **Zero external packages** (Python 3.11 stdlib for Stage-0 host; zero-crate Rust 2021 stdlib for Stage-1 `dcvm-rs`)

## The 6 Conformance Pillars

| # | Pillar | Enforcement & Verification |
|---|---|---|
| 1 | **Language Conformance** | Formal EBNF grammar (`ARCHITECTURE/DCL_SPEC_0.1.md`), positive/negative lex/parse/type vectors (`TESTS/test_dcl.py`, `TESTS/test_dcl_6_pillars.py`) |
| 2 | **Semantic Correctness** | 100% deterministic execution with zero LLM randomness; byte-identical `.dcb` & `.dcogm` SHA-256 across repeated runs (`TESTS/dcl_benchmark.py`) |
| 3 | **Cognitive Representation** | Explicit epistemic states (`observed`, `inferred`, `hypothesized`, `verified`, `disputed`, `superseded`, `revoked`), `uncalibrated` confidence preservation, provenance lineage, `abstain`, and 4 memory classes |
| 4 | **Safety & Governance** | 12 compile-time governance rules (`DCL-G-01..12`), `DCVM` opcode-level `E_BANK`/`A_BANK` register isolation, R3 approval binding, fail-closed `emergency_stop` |
| 5 | **Performance & Portability** | Measured compile latency (ms), DCVM mesh boot latency (ms), peak heap RAM (`tracemalloc` KiB), and bundle size via `python TESTS/dcl_benchmark.py` on Windows & Linux CI |
| 6 | **Independent Reproducibility** | Zero external dependencies; anyone can clone and reproduce identical SHA-256 digests and test passes with the commands below |

## Independent Reproduction Steps

```bash
git clone https://github.com/Form997/BOTS.git
cd BOTS

# 1. Secret scan + compile & verify all 22 .dcog modules on DCVM
python SECURITY/release_gate.py

# 2. Pack single sealed .dcogm mesh bundle and boot all 22 units
python DCL/dclc.py bundle build/dcb -o build/dots.dcogm
python DCL/dclc.py boot build/dots.dcogm

# 3. Run 6-Pillar determinism & performance benchmark (latency + peak RAM)
python TESTS/dcl_benchmark.py

# 4. Run full conformance test suite
python -m unittest discover -s TESTS -v

# 5. (Optional, if Rust/Cargo is installed) Run native Stage-1 Rust compiler & VM
cargo test --manifest-path DCL/dcvm-rs/Cargo.toml
cargo run --release --manifest-path DCL/dcvm-rs/Cargo.toml -- boot build/dots.dcogm
```
