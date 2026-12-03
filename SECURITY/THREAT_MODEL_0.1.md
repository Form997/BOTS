# HAI ĐẤT DOTS — Security Threat Model 0.1

- **Document ID:** `DOTS-SEC-TM-0.1`
- **Repository:** `Form997/BOTS`
- **Status:** **SPECIFIED** (Development-profile mitigations **TESTED**; Production adoption requires independent security review and Manager approval)
- **Normative basis:** `ARCHITECTURE/MASTER_ARCHITECTURE_0.1.md` §3.12, `ARCHITECTURE/FOUNDATION_SPEC_0.1.md` §14, `ARCHITECTURE/CNS_SPEC_0.1.md` §11

---

## 1. Trust Boundaries

1. **Zone 1 — Human Manager Plane:** Final authority over policy, R3 approvals, revocations, backups, and releases.
2. **Zone 2 — Governance & Authorization (`AuthorizationEngine`, `AuditLog`):** Independent of proposing models; fails closed on outage.
3. **Zone 3 — Cognitive Core & VM (`CnsCoordinator`, `DCVM`, `dcvm-rs`, `MemoryStore`):** Physically separated `E_BANK` (Evidence) and `A_BANK` (Affect).
4. **Zone 4 — Peripheral Nodes (`NodeCoordinator`):** Enrolled with least-privilege `granted_capabilities ⊆ declared_capabilities`.
5. **Zone 5 — Sandbox (`SANDBOX/`):** Isolated compute/memory/network quotas with mandatory `release_gate manager`.
6. **Zone 6 — Untrusted External Inputs:** Signals, files, sensor payloads, and external model outputs (`MODEL_GATEWAY/`).

---

## 2. Threat Matrix & Verified Controls (Development Profile)

| Threat ID | Category | Attack Vector | Mitigation Implemented | Executable Evidence |
|---|---|---|---|---|
| TM-01 | Spoofing | Unauthenticated or revoked peripheral node injects signals | SIV verifies `identity_verified` and `revoked_sources`, quarantines rejects | `test_cns_gates.py` (`CNS-AC-01`) |
| TM-02 | Tampering | Attacker modifies `.dcb` binary bytecode or envelope payload in transit | SHA-256 integrity digest on `Envelope` and 32-byte SHA-256 trailer on `.dcb` (`DCLB/0.3`) | `test_foundation_gates.py`, `test_dcl_vm.py` |
| TM-03 | Tampering | Attacker alters historical audit records directly in SQLite | Append-only SHA-256 hash chain in `SqliteAuditLog.verify_integrity()` | `test_stage3_persistence.py` |
| TM-04 | Privilege Escalation | Model or service self-approves an R3 action or reuses stale approval after mutating plan/target/budget | Separation of duties + strict `ApprovalRecord` binding + compile-time `DCL-G-06` | `test_foundation_gates.py`, `test_cns_gates.py`, `test_dcl.py` |
| TM-05 | Epistemic Poisoning | Prompt injection, LLM output, or high Affect urgency forces unverified claim to `VERIFIED` | `FORBIDDEN_SOLE_VERIFICATION_BASES`, compile-time `DCL-G-03/04`, `DCVM` `E_BANK`/`A_BANK` trap | `test_foundation_gates.py`, `test_dcl.py`, `test_dcl_vm.py` |
| TM-06 | Replay | Duplicate signal or replayed command triggers repeated side effects | SIV signal dedup, `IdempotencyLedger`, `NodeCoordinator` command-ID tracking | `test_foundation_gates.py`, `test_memory_and_nodes.py` |
| TM-07 | Data Leakage | Confidential signal routed to public unit, or secrets written to logs/errors/Git | Compile-time `DCL-G-11`, `propagate_classification`, `_assert_no_secrets`, `release_gate.py` scanner | `test_dcl_stage2.py`, `test_stage5_security_and_release.py` |
| TM-08 | Unauthorized Release | Sandbox experiment attempts autonomous production release | Compile-time `DCL-G-09` (`release_gate manager`) + `DCVM` trap | `test_dcl_subsystems.py` |
| TM-09 | Denial / Unsafe Degrade | Auth or Audit outage, or offline peripheral node | Fail-closed denial for R2/R3 and offline node commands; bounded retries/deadlines | `test_cns_gates.py`, `test_world_model_and_planner.py`, `test_memory_and_nodes.py` |

---

## 3. Open Production Blockers (Must Resolve Before `RELEASED`)

- `ODR-004` Authentication / MFA for Manager authority plane.
- `ODR-005` Dedicated secret management / KMS with key rotation.
- `ODR-006` Asymmetric cryptographic signing for `.dcb` release artifacts and SBOMs.
- `ODR-007` Mutual TLS / PKI node enrollment protocol.
- Independent third-party security review of `DCL/dcvm-rs` and deployment infrastructure.
