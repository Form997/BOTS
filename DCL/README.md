# DCL — DOTS Cognitive Language (`.dcog` / `.dcb` / `DCVM`)

- **Owner:** HAI ĐẤT
- **Current artifact profile:** DCLB/3.0 and DCLM/0.1; see [admission rules](../ARCHITECTURE/DCL_ADMISSION_3.0.md).
- **Normative basis:** `ARCHITECTURE/DCL_SPEC_0.1.md` and `ARCHITECTURE/MASTER_ARCHITECTURE_0.1.md` §3.6
- **Status:** **TESTED** (Stage-0 bootstrap compiler, `.dcb` binary bytecode format, and `DCVM` tested in development profile; native Rust Stage-1 compiler/verifier and counter VM are implemented; full stateful parity is not yet established)

## DCL is NOT Python

DCL (`.dcog`) is an original cognitive and governance-native programming language designed specifically for HAI ĐẤT DOTS.
- Python 3.11 is **only** the Stage-0 bootstrap host used to run the initial compiler and virtual machine (just as Rust was originally bootstrapped in OCaml and Go was bootstrapped in C).
- `.dcog` programs are compiled into DCL's own binary bytecode format **`.dcb` (DOTS Cognitive Bytecode, magic `DCLB`, SHA-256 sealed)** and executed directly by **`DCVM` (DOTS Cognitive Virtual Machine)** — never via Python `eval`/`exec`.
- Inside `DCVM`, **Evidence (`E_BANK`)** and **Affect (`A_BANK`)** live in physically separated register banks so affect registers can never be addressed by `OP_VER_CLM` at the VM instruction level.

## Toolchain CLI (`dclc.py`)

```bash
python DCL/dclc.py compile DCL/programs/cns_signal_guard.dcog -o cns_signal_guard.dcb
python DCL/dclc.py disasm cns_signal_guard.dcb
python DCL/dclc.py run cns_signal_guard.dcb
```

## Layout

- `dcl_lang/lexer.py`, `ast_nodes.py`, `parser.py` — `.dcog` frontend
- `dcl_lang/validator.py` — Static type & governance validator (`DCL-G-01`..`DCL-G-07`)
- `dcl_lang/ir.py` — Deterministic Cognitive IR (`dcl-ir/0.1`)
- `dcl_lang/bytecode.py` — `.dcb` binary bytecode compiler, integrity verifier, and disassembler
- `dcl_lang/vm.py` — `DCVM` virtual machine with separated `E_BANK`, `A_BANK`, `G_BANK`, `M_BANK`
- `dclc.py` — Stage-0 CLI driver (`compile`, `disasm`, `run`)
- `examples/thermal_guard.dcog`, `programs/cns_signal_guard.dcog`, `programs/memory_retention_policy.dcog` — Executable `.dcog` programs

## DCL-Life 0.1 (experimental)

A separate, headless life-state language prototype for the entity **Sun**:
[DCL-Life README](life/README.md) · [Language specification](../ARCHITECTURE/DCL_LIFE_SPEC_0.1.md).
Its `.dclife` programs compile to DCLL/0.1 and run in the reference VM with
resource conservation and replay. It does not change DCLB/3.0 or the existing DCVM,
does not depict a 3D/video avatar, and does not claim biological life or consciousness.
