# NEURAL_SYSTEM — CNS 0.1 Deterministic Core Services

- **Owner:** HAI ĐẤT
- **Normative basis:** `ARCHITECTURE/CNS_SPEC_0.1.md` and `ARCHITECTURE/FOUNDATION_SPEC_0.1.md`
- **Profile:** Development (deterministic in-memory core services & test doubles per CNS Spec §14)
- **Status:** **TESTED** (initial deterministic pipeline tested in development profile; NOT production-validated or released)

## Implemented components (`cns_core/`)

- `siv.py` — Signal Intake and Validation (`SignalIntakeValidator`): source authentication, revocation checks, replay detection, envelope/semver/digest validation, media-type allowlist, payload size ceiling, quarantine, and audit logging.
- `pipeline.py` — `GoalProposal` lifecycle (`DETECTED` -> `DRAFT` -> `EVIDENCE_REVIEW` -> `PROPOSED` -> ...), strict proposal/execution separation, and `CnsCoordinator` wiring SIV -> Evidence -> Authorization (fail-closed) -> Idempotency -> Executor with non-actuating `replay_mode`.

## Not yet implemented (still SPECIFIED / PLANNED)

- Perception modality adapters (text/image/audio/video/sensor)
- Durable World Model temporal store (`ODR-CNS-03`)
- Reasoning model/tool registry integration
- Distributed PNS node enrollment and transport (`ODR-CNS-01`, `ODR-CNS-11`)
- Memory subsystem persistence and conflict-aware sync
