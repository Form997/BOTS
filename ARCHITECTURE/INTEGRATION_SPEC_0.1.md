# HAI ĐẤT DOTS — Unified End-to-End Integration Specification (`INTEGRATION_SPEC_0.1`)

- **Version:** `0.1.0`
- **Status:** `SPECIFIED` + `IMPLEMENTED` (Development / Local-First Edge reference)
- **Connects:** `PNS_SPEC_0.1`, `MEMORY_SPEC_0.2`, `PERCEPTION_SPEC_0.1`, `REASONING_SPEC_0.1`, `GOVERNANCE_SECURITY_SPEC_0.2`, `DCL 3.0.0`
- **DCL Reference Module:** `NEURAL_SYSTEM/integration_0_1_loop.dcog`

---

## 1. Unified 8-Step Cognitive & Governance Loop

```text
1. Signal (PNS 0.1)
   └─► 2. Perception (PERCEPTION 0.1)
          └─► 3. Memory (MEMORY 0.2 SQLite WAL)
                 └─► 4. Reasoning (REASONING 0.1 — Conclude or Abstain)
                        └─► 5. Proposal (Stage command, never auto-execute)
                               └─► 6. Manager Approval (GOVERNANCE 0.2 + TOTP MFA for R3)
                                      └─► 7. Execution (PNS 0.1 PnsGateway + Idempotency)
                                             └─► 8. Post-Execution Verification & SHA-256 Audit
```

## 2. Safety & Correctness Guarantees

1. **No Bypass:** A staged proposal cannot execute until `GovernedApprovalBoard.can_execute()` returns `ALLOW` (requiring valid TOTP MFA for `R3` and intact payload binding).
2. **Fail-Safe Abstention:** If `REASONING 0.1` returns `ABSTAINED` or `DISPUTED_ESCALATION`, the pipeline halts cleanly before staging any actuating command.
3. **End-to-End Auditability:** Every transition across all 8 steps is persisted into the same SHA-256 hash-chained `SqliteAuditLog` and verified at Step 8.
