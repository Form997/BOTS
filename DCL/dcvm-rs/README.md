# `dcvm-rs` — Stage-1 Native Rust DCL Bytecode Verifier & VM

- **Owner:** HAI ĐẤT
- **Target format:** `DCLB/0.3` (`.dcb` sealed binary bytecode)
- **Dependencies:** **Zero external crates** (pure Rust 2021 standard library, including built-in FIPS 180-4 SHA-256)
- **Status:** **IMPLEMENTED** (native Rust tests and cross-verification against all 12 `.dcb` binaries run automatically in GitHub Actions `.github/workflows/ci.yml` `rust-dcvm` job)

## Build & Run (requires Rust / Cargo)

```bash
cargo test --manifest-path DCL/dcvm-rs/Cargo.toml
cargo run --manifest-path DCL/dcvm-rs/Cargo.toml -- verify build/dcb/cns_orchestrator.dcb
cargo run --manifest-path DCL/dcvm-rs/Cargo.toml -- disasm build/dcb/cns_orchestrator.dcb
```
