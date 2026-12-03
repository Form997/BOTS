# TESTS — Executable Acceptance Gate Test Suite

- **Owner:** HAI ĐẤT
- **Status:** **TESTED** (development profile; zero third-party runtime dependencies)

## How to run

From the repository root:

```bash
python -m unittest discover -s TESTS -v
```

## Gate coverage (development profile)

| Test module | Gates exercised |
|---|---|
| `test_schemas.py` | Foundation §20 Step 1–2 schema structure validation |
| `test_foundation_gates.py` | `G-FND-01`..`G-FND-09`, `G-FND-11`, `G-FND-12` |
| `test_cns_gates.py` | `CNS-AC-01`..`CNS-AC-07`, `CNS-AC-11`, `CNS-AC-13`, `CNS-AC-14` |
| `test_world_model_and_planner.py` | `CNS-AC-04` (World Model), `CNS-AC-08`, `CNS-AC-09`, `G-FND-10` (snapshot/restore) |
| `test_memory_and_nodes.py` | `G-FND-10` (backup/restore), `CNS-AC-10`, `CNS-AC-12`, `CNS-AC-15`, `CNS-AC-16` |
| `test_dcl.py` | `DCL-AC-01`..`DCL-AC-06` (lexer, parser, static governance validator, Cognitive IR, runtime bridge) |
| `test_dcl_vm.py` | `.dcb` binary bytecode format, SHA-256 sealing, and `DCVM` `E_BANK`/`A_BANK` register isolation |

> All 12 Foundation gates (`G-FND-01..12`) and all 16 CNS gates (`CNS-AC-01..16`) have executable unit/integration tests in the **development** profile. Production acceptance (`VALIDATED` / `RELEASED`) still requires resolving open decisions (`ODR-001..010`, `ODR-CNS-01..12`), independent security review, and manager approval.
