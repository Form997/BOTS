# DCL — DOTS Cognitive Language (`.dcl` / `.dcb` / `DCVM`)

- **Owner:** HAI ĐẤT
- **Normative basis:** `ARCHITECTURE/DCL_SPEC_0.1.md` and `ARCHITECTURE/MASTER_ARCHITECTURE_0.1.md` §3.6
- **Status:** **TESTED** (Stage-0 bootstrap compiler, `.dcb` binary bytecode format, and `DCVM` tested in development profile; native Rust Stage-1 compiler/VM remains **PLANNED**)

## DCL is NOT Python

DCL (`.dcl`) is an original cognitive and governance-native programming language designed specifically for HAI ĐẤT DOTS.
- Python 3.11 is **only** the Stage-0 bootstrap host used to run the initial compiler and virtual machine (just as Rust was originally bootstrapped in OCaml and Go was bootstrapped in C).
- `.dcl` programs are compiled into DCL's own binary bytecode format **`.dcb` (DOTS Cognitive Bytecode, magic `DCLB`, SHA-256 sealed)** and executed directly by **`DCVM` (DOTS Cognitive Virtual Machine)** — never via Python `eval`/`exec`.
- Inside `DCVM`, **Evidence (`E_BANK`)** and **Affect (`A_BANK`)** live in physically separated register banks so affect registers can never be addressed by `OP_VER_CLM` at the VM instruction level.

## Toolchain CLI (`dclc.py`)

```bash
python DCL/dclc.py compile DCL/programs/cns_signal_guard.dcl -o cns_signal_guard.dcb
python DCL/dclc.py disasm cns_signal_guard.dcb
python DCL/dclc.py run cns_signal_guard.dcb
```

## Layout

- `dcl_lang/lexer.py`, `ast_nodes.py`, `parser.py` — `.dcl` frontend
- `dcl_lang/validator.py` — Static type & governance validator (`DCL-G-01`..`DCL-G-07`)
- `dcl_lang/ir.py` — Deterministic Cognitive IR (`dcl-ir/0.1`)
- `dcl_lang/bytecode.py` — `.dcb` binary bytecode compiler, integrity verifier, and disassembler
- `dcl_lang/vm.py` — `DCVM` virtual machine with separated `E_BANK`, `A_BANK`, `G_BANK`, `M_BANK`
- `dclc.py` — Stage-0 CLI driver (`compile`, `disasm`, `run`)
- `examples/thermal_guard.dcl`, `programs/cns_signal_guard.dcl`, `programs/memory_retention_policy.dcl` — Executable `.dcl` programs
