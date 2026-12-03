# TESTS — Executable Acceptance Gate Test Suite

- **Owner:** HAI ĐẤT
- **Status:** **TESTED** (development profile; zero third-party runtime dependencies)

## How to run

From the repository root:

```bash
python -m unittest discover -s TESTS -v
```

## Gate coverage

| Test module | Gates exercised (development profile) |
|---|---|
| `test_schemas.py` | Foundation §20 Step 1–2 schema structure validation |
| `test_foundation_gates.py` | `G-FND-01`..`G-FND-09`, `G-FND-11`, `G-FND-12` |
| `test_cns_gates.py` | `CNS-AC-01`..`CNS-AC-07`, `CNS-AC-11`, `CNS-AC-13`, `CNS-AC-14` |

Gates requiring external persistence, distributed transport, DAG orchestration, or production deployment (`G-FND-10`, `CNS-AC-08`..`10`, `CNS-AC-12`, `CNS-AC-15`, `CNS-AC-16`) remain **NOT VERIFIED** pending corresponding module implementations and resolved ODRs.
