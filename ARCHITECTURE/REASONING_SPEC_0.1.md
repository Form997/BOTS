# HAI ĐẤT DOTS — Governed Reasoning Engine Specification (`REASONING_SPEC_0.1`)

- **Version:** `0.1.0`
- **Status:** `SPECIFIED` + `IMPLEMENTED` (Development / Local-First Edge reference)
- **Depends On:** `FOUNDATION_SPEC_0.1.md`, `MEMORY_SPEC_0.2.md`, `PERCEPTION_SPEC_0.1.md`, `DCL 3.0.0`
- **DCL Reference Module:** `INTELLIGENCE/reasoning_engine_0_1.dcog`

---

## 1. Purpose & Core Invariants

`REASONING 0.1` binds together **Evidence (`EvidenceRegistry`)**, **Memory (`MemoryStore` / `SqliteMemoryStore`)**, **Pluggable Models (`MODEL_GATEWAY`)**, and **Epistemic Abstention**:

1. **Evidence-Grounded Inference:** Every conclusion emitted by `ReasoningEngine` MUST cite `evidence_ids` and `memory_ids` and register as `EpistemicState.INFERRED` (never directly `VERIFIED`).
2. **Self-Aware Abstention (`ABSTAINED`):** When relevant evidence is insufficient (`< min_evidence`) or unverified when `require_verified=True`, the engine MUST return `ReasoningOutcome.ABSTAINED` with explicit `missing_evidence` rather than fabricating an answer.
3. **Contradiction Escalation (`DISPUTED_ESCALATION`):** When relevant claims are `DISPUTED`, the engine MUST refuse to silently pick a side and instead escalate the conflict for verification or Human Manager review.
4. **Affect Separation:** Computational affect never alters conclusion truth or bypasses abstention.
5. **Immutable Audit Trail:** Every reasoning turn (concluded, abstained, or escalated) appends a SHA-256 hash-chained record to `AuditLog`.
