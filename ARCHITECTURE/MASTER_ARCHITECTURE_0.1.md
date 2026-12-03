# HAI ĐẤT DOTS — Master Architecture 0.1

- Status: **SPECIFIED — architecture baseline**
- Version: 0.1
- Repository: `Form997/BOTS`
- Authority: Human manager (HAI ĐẤT)
- Scope: Complete HAI ĐẤT DOTS system

## 1. Purpose and non-goals

This document establishes the top-level architecture and governance boundaries for HAI ĐẤT DOTS.

DOTS is intended to be a modular, evidence-aware, human-governed AI system. It can detect signals and problems, form hypotheses, propose goals, plan work, conduct approved experiments, and operate authorized interfaces.

This specification does not claim that DOTS is conscious, sentient, or capable of subjective human emotion. Computational affect is an engineered prioritization mechanism.

## 2. Locked governance decisions

The following decisions are approved and must be treated as architectural constraints:

1. **Goal autonomy:** DOTS can independently detect problems and propose goals. The manager approves execution.
2. **Long-term memory:** Memory accumulates over time. Important memories are not autonomously discarded; lifecycle and retention are governed.
3. **Nervous system:** One unified logical central nervous system coordinates distributed peripheral nodes.
4. **Self-development:** Improvement occurs in a sandbox/lab; manager approval is required before release.
5. **Memory synchronization:** A shared logical memory store uses access controls and version history.
6. **Manager authority:** The manager can edit, replace, revoke and restore modules, memories, models and rules.

## 3. System architecture

### 3.1 Human Governance Plane

Owns:
- Identity and authority of the manager.
- Approval queues and change authorization.
- Policy, permission and budget boundaries.
- Release decisions, rollback and emergency stop.
- Audit review and dispute resolution.

No autonomous subsystem may grant itself higher authority.

### 3.2 Central Nervous System (CNS)

The CNS is the unified logical coordinator. Its logical services are:

1. Signal Integration
2. Perception and Classification
3. World Model
4. Evidence and Provenance
5. Reasoning and Hypothesis Management
6. Goal Proposal and Planning
7. Memory Coordination
8. Computational Affect
9. Decision and Authorization Request
10. Governance Enforcement
11. Distributed Node Coordination
12. Observability and Audit

The CNS may be physically distributed, but its contracts and governance remain logically unified.

### 3.3 Peripheral Nervous System (PNS)

PNS nodes connect the CNS to external sources and actuators.

**Afferent/input adapters:** digital events, files, authorized vision/audio, environment sensors, device state and infrastructure telemetry.

**Efferent/output adapters:** display, audio, software operations, device commands and server operations.

Every adapter must declare identity, capabilities, permissions, data types, limits, health state and audit behavior. Output actions pass through authorization and policy checks before execution.

### 3.4 Neural Signal Envelope

Every signal exchanged between nodes must carry, at minimum:

- `signal_id`
- `source_id`
- `modality`
- `timestamp` with timezone/clock provenance
- `schema_version`
- `payload_reference`
- `quality`
- `confidence`
- `provenance`
- `permission_context`
- `integrity_check`

Transport requirements: authenticated sources, encrypted transport where applicable, schema validation, routing, priority, TTL, deduplication, bounded retries, offline queue policy and audit trail.

Payloads must be size-limited and validated. Untrusted content is data, never executable instruction.

### 3.5 Reflex and safety layer

A reflex layer may execute only narrowly defined, preapproved safety actions, such as stopping a compute job when a verified thermal limit is exceeded.

It must not:
- Modify governance policy.
- Grant or elevate privileges.
- Change official models or memory.
- Disable audit or safety controls.
- Trigger unbounded external actions.

### 3.6 Cognitive language: DCL

DCL is the proposed language for representing DOTS cognitive structures and operations. Its specification must define its own grammar, type system, semantics, AST, Cognitive IR, compiler/runtime boundary, memory connector, neural connector and governance validator.

DCL is not merely a renamed version of AL, Python or Rust. AL remains a separate general-purpose AI programming/execution-language effort. Interoperability must be explicit and typed.

DCL is currently an architectural design target; no compiler/runtime implementation is implied by this document.

### 3.7 Intelligence subsystem

Two controlled tracks are defined:

- **Native Intelligence:** research and training of models from scratch, subject to data rights, compute feasibility, evaluation and governance.
- **Model Adaptation:** ingestion and adaptation of external models, with license/source checks, format validation, evaluation, versioning and rollback.

A model registry must record origin, license, architecture, weights hash, tokenizer, training/adaptation data provenance, evaluation reports, limitations and approval state.

No model becomes official solely because it achieves a high benchmark score.

### 3.8 Memory subsystem

Memory classes:
- **Episodic:** events and interactions situated in time and context.
- **Semantic:** concepts, facts and relationships.
- **Procedural:** skills, workflows and operational procedures.
- **Affective:** computational salience metadata associated with experiences.

Required record fields include stable memory ID, content or payload reference, source/provenance, timestamp, memory type, context, confidence, verification state, relationships, affect metadata, version and access rights.

Knowledge states must distinguish:
- observed
- inferred
- hypothesized
- verified
- disputed
- superseded
- revoked

Memory services include ingestion, indexing, retrieval, consolidation, linking, verification, correction, lifecycle, synchronization and audit.

Affect must not decide whether a claim is true. Memory deletion, retention and restoration follow manager-controlled lifecycle rules.

### 3.9 Computational affect

The initial affect vector is:

`A = (V, R, I, N, S)`

where:
- `V`: valence
- `R`: arousal
- `I`: importance
- `N`: novelty
- `S`: significance

Confidence and uncertainty are separate epistemic values, not affect dimensions.

Affect may influence attention, retrieval ranking, research priority, proposal urgency and memory consolidation. It must never convert an unverified claim into verified knowledge or suppress scientifically important evidence merely because its affect score is low.

### 3.10 Infrastructure and autonomy

The infrastructure engine manages compute, storage, network and node health only within approved permissions and budgets.

Manager approval is required for production releases, increased spending, security-policy changes, new external ports, elevated privileges and other high-impact operations.

### 3.11 Sandbox and self-improvement

The self-improvement lifecycle is:

`Propose → Approve → Isolate → Experiment → Test → Independently evaluate → Approve release → Deploy → Monitor / rollback`

The sandbox must isolate credentials, network access, filesystem access, compute budgets and production data. Experiments cannot silently mutate official policy, models, memory or runtime.

### 3.12 Security and recovery

Baseline controls:
- Authentication and least-privilege authorization.
- Secret management; no credentials in source control.
- Encryption in transit and at rest where appropriate.
- Signed/versioned artifacts and integrity checks.
- Sandboxing and resource limits.
- Input validation and prompt-injection resistance.
- Immutable or tamper-evident audit records.
- Backup, restore drills and rollback.
- Emergency stop and safe degraded mode.
- Explicit consent and visible controls for sensors.

No always-on camera or microphone collection is enabled by default.

## 4. Technology direction

Provisional engineering direction:
- Rust: core services, runtime, compiler components, sandbox and safety-critical boundaries.
- Python: research, data preparation, training experiments and evaluation.
- Storage, message transport, vector index and deployment stack: undecided pending documented comparison and tests.

These are architectural directions, not implemented capabilities.

## 5. Required acceptance domains

The project must eventually have independently verifiable tests for:

1. CNS signal validation, routing, ordering and failure handling.
2. PNS identity, permissions and actuator authorization.
3. Evidence provenance and epistemic-state transitions.
4. Memory consistency, access control, versioning and recovery.
5. Affect separation from truth/confidence.
6. DCL parsing, typing, semantics and governance validation.
7. Model registry, license checks and reproducible evaluation.
8. Sandbox isolation and resource limits.
9. Infrastructure permission/budget enforcement.
10. Audit integrity, emergency stop and rollback.

A critical security or governance failure is a release blocker regardless of aggregate score.

## 6. Architecture decision record

| ID | Decision | State |
|---|---|---|
| ADR-001 | Goal proposal autonomous; execution requires manager approval | LOCKED |
| ADR-002 | Long-term memory accumulates; important memory lifecycle is governed | LOCKED |
| ADR-003 | Unified logical CNS with distributed PNS nodes | LOCKED |
| ADR-004 | Self-improvement in sandbox; manager approves release | LOCKED |
| ADR-005 | Shared logical memory with access control and version history | LOCKED |
| ADR-006 | Manager can edit, replace, revoke and restore all system components | LOCKED |
| ADR-007 | Monorepo `Form997/BOTS` is the sole official source of truth | LOCKED |

## 7. Explicit exclusions from this version

This document does not establish:
- A claim of consciousness or subjective feelings.
- Unrestricted autonomous execution.
- Automatic privilege escalation.
- Unbounded sensor surveillance.
- A production-ready distributed network.
- A completed DCL compiler/runtime.
- A trained native foundation model.
- A selected production database or vector store.
- Any claim that implementation or tests already exist.

## 8. Change control

Changes to locked decisions require a manager-approved, versioned architecture decision record. Every change must state motivation, alternatives, impact, migration plan, tests and rollback strategy.
