# NEURAL_SYSTEM — CNS 0.1 Deterministic Core Services

- **Owner:** HAI ĐẤT
- **Normative basis:** `ARCHITECTURE/CNS_SPEC_0.1.md` and `ARCHITECTURE/FOUNDATION_SPEC_0.1.md`
- **Profile:** Development (deterministic in-memory core services & test doubles per CNS Spec §14)
- **Status:** **TESTED** (all 16 CNS acceptance gates exercised in development profile; NOT production-validated or released)

## Implemented components (`cns_core/`)

- `siv.py` — Signal Intake and Validation (`SignalIntakeValidator`): source authentication, revocation, replay detection, envelope/semver/digest validation, media-type allowlist, payload size limit, quarantine, and audit logging.
- `pipeline.py` — `GoalProposal` lifecycle (`DETECTED` -> `DRAFT` -> `EVIDENCE_REVIEW` -> `PROPOSED` -> ...), strict proposal/execution separation, and `CnsCoordinator` with fail-closed authorization and non-actuating `replay_mode`.
- `world_model.py` — Temporal `WorldModel` distinguishing event time (`valid_from`/`valid_until`) from `recorded_at`, preserving conflicting state observations explicitly, and supporting reproducible snapshots/restore.
- `planner.py` — Acyclic `ExecutionPlan` (DAG with cycle detection) and `TaskOrchestrator` enforcing wall-clock deadlines, retry limits, compute/cost budgets, approval boundary pauses, and downstream cancellation propagation.
- `node_coord.py` — `NodeCoordinator` enforcing manager-approved enrollment, declared vs. granted capabilities, HMAC-SHA256 command verification, expiry/replay rejection, quarantine/revocation, and offline fail-closed behavior.

## Not yet implemented (still SPECIFIED / PLANNED)

- Perception modality adapters (text/image/audio/video/sensor)
- Durable World Model temporal store (`ODR-CNS-03`)
- Reasoning model/tool registry integration
- Production PNS transport and PKI key rotation (`ODR-CNS-01`, `ODR-CNS-11`)
