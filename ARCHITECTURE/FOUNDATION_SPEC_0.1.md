# HAI ĐẤT DOTS — FOUNDATION SPECIFICATION 0.1

- Document ID: `HD-DOTS-FOUNDATION-SPEC`
- Version: `0.1.0`
- Status: **SPECIFIED — foundational baseline**
- Authority: Human Manager
- Repository: `Form997/BOTS`
- Applies to: Every module, service, node, model adapter, data store, tool and deployment in HAI ĐẤT DOTS
- Normative language: **MUST**, **MUST NOT**, **SHOULD**, **SHOULD NOT**, **MAY** are requirement terms.

> This specification defines contracts and acceptance requirements. It does not claim that the corresponding runtime, services or tests have already been implemented.

---

## 1. Executive purpose

The Foundation is the shared technical constitution of HAI ĐẤT DOTS. It establishes the minimum contracts that every subsystem must obey so that independently developed modules can interoperate without weakening safety, provenance, auditability or manager authority.

The Foundation is deliberately smaller than any individual module specification. It defines common rules; CNS, PNS, Memory, DCL, Intelligence, Infrastructure, Sandbox and Security specifications define their own internal behavior within these rules.

### 1.1 Primary objectives

1. Interoperability through versioned, typed and validated contracts.
2. Traceability from input signal to inference, proposal, authorization and outcome.
3. Explicit separation of evidence, inference, hypothesis and verified knowledge.
4. Least-privilege access and human-governed consequential actions.
5. Reproducible operation, audit, recovery and safe upgrades.
6. Portability across local devices, servers and distributed peripheral nodes.
7. Testable requirements with objective pass/fail criteria.

### 1.2 Non-goals

This specification does not define:
- A claim that DOTS is conscious or has subjective feelings.
- A production database, message broker, vector index or cloud vendor.
- A final DCL grammar or programming-language implementation.
- A particular foundation model or training recipe.
- Permission for unrestricted autonomous execution.
- A guarantee of real-time behavior before a deployment profile is measured.

---

## 2. Normative principles

Every implementation MUST preserve these invariants:

| ID | Invariant | Required behavior |
|---|---|---|
| FND-001 | Human authority | The manager retains final authority over policy, permissions and release. |
| FND-002 | Proposal/execution separation | Autonomous goal proposals do not authorize execution. |
| FND-003 | Least privilege | A component receives only the capabilities required for its declared task. |
| FND-004 | Provenance | Material claims and consequential actions retain source and lineage information. |
| FND-005 | Epistemic separation | Observation, inference, hypothesis and verification are never silently conflated. |
| FND-006 | Affect is not truth | Computational affect cannot raise confidence or verification state. |
| FND-007 | No silent mutation | Official policy, models, memory schemas and production state cannot be silently replaced. |
| FND-008 | Auditability | Security-relevant and consequential events are attributable and reviewable. |
| FND-009 | Recoverability | Persistent state changes have an explicit backup, restore or rollback strategy. |
| FND-010 | Safe failure | Uncertainty, malformed input or authorization failure defaults to deny or safe degradation. |
| FND-011 | Explicit sensing | Camera, microphone and other sensitive sensors are disabled unless explicitly authorized. |
| FND-012 | Reproducibility | Released artifacts identify their source revision, build inputs and validation evidence. |

A module MUST NOT claim compliance by documentation alone where executable verification is required.

---

## 3. System identity and canonical naming

### 3.1 Stable identifiers

Every persistent or distributed object MUST have a stable identifier that is unique within its declared namespace.

Recommended canonical form:

`<namespace>:<object-type>:<identifier>`

Examples:
- `hd-dots:node:01J...`
- `hd-dots:memory:01J...`
- `hd-dots:signal:01J...`
- `hd-dots:proposal:01J...`
- `hd-dots:artifact:01J...`

Implementation MAY use UUIDv7 or another collision-resistant, sortable identifier format. The chosen generator and encoding MUST be documented per implementation profile. Human-readable names are labels, not identifiers.

Identifiers MUST NOT contain secrets, access tokens, personal data or mutable business meaning.

### 3.2 Names and module identity

Every module MUST declare:
- `module_id`
- `module_name`
- `module_version`
- `contract_versions`
- `owner`
- `lifecycle_state`
- `capabilities`
- `required_permissions`
- `build_artifact_digest` when built
- `source_revision`

Module names MAY change; stable IDs MUST remain stable across renames unless a manager-approved migration explicitly replaces the module identity.

### 3.3 Correlation and causation

Distributed operations MUST carry:
- `correlation_id`: groups work belonging to one user request, event or workflow.
- `causation_id`: identifies the immediate event that caused this event, where applicable.
- `parent_id`: identifies a parent object or workflow, where applicable.

A correlation ID MUST NOT be treated as proof that two claims share the same cause.

---

## 4. Common data envelope

All inter-module messages MUST use a versioned envelope. A transport adapter MAY encode the envelope as JSON, MessagePack, Protocol Buffers or another reviewed format, but semantic field meanings MUST remain consistent.

### 4.1 Required envelope fields

| Field | Type | Requirement |
|---|---|---|
| `id` | Identifier | Unique message/event ID |
| `kind` | String | Stable event or command type |
| `schema_version` | Version | Version of the payload schema |
| `occurred_at` | Timestamp | Time the event occurred, if known |
| `recorded_at` | Timestamp | Time the system recorded it |
| `source` | Object | Authenticated producer identity |
| `target` | Object or null | Intended recipient/routing scope |
| `correlation_id` | Identifier | Workflow correlation |
| `causation_id` | Identifier or null | Immediate causal event |
| `payload` | Object/reference | Typed content or protected payload reference |
| `classification` | Enum | Data sensitivity classification |
| `provenance` | Object | Origin and transformation lineage |
| `integrity` | Object | Digest/signature metadata as applicable |

### 4.2 Timestamp rules

- Timestamps MUST use RFC 3339 / ISO 8601 with an explicit UTC offset; UTC `Z` is preferred for interchange.
- The original local timezone SHOULD be retained when it materially matters.
- Systems MUST distinguish event time from ingestion/recording time.
- Clock uncertainty and source clock quality SHOULD be recorded for distributed or sensor-derived events.
- A timestamp MUST NOT be interpreted as proof of causal ordering across unsynchronized clocks.

### 4.3 Payload rules

- Payloads MUST be validated against the declared schema before use.
- Large or sensitive payloads SHOULD be stored by protected reference rather than copied into every message.
- Payload references MUST include access policy and integrity metadata.
- Unknown fields MAY be preserved for forward compatibility, but MUST NOT be executed as instructions.
- Untrusted payload content is data. It MUST NOT override system policy, developer policy, manager instructions or permission checks.

### 4.4 Example envelope (illustrative only)

```json
{
  "id": "hd-dots:signal:01JEXAMPLE0000000000000000",
  "kind": "sensor.reading.received",
  "schema_version": "1.0.0",
  "occurred_at": "2026-12-03T02:00:00Z",
  "recorded_at": "2026-12-03T02:00:01Z",
  "source": {
    "source_id": "hd-dots:node:01JNODEEXAMPLE0000000000000",
    "identity_verified": true
  },
  "target": {
    "service_id": "hd-dots:service:signal-ingest"
  },
  "correlation_id": "hd-dots:workflow:01JWORKFLOWEXAMPLE000000000",
  "causation_id": null,
  "payload": {
    "media_type": "application/json",
    "reference": "protected://payload/opaque-reference"
  },
  "classification": "internal",
  "provenance": {
    "origin": "authorized_sensor_adapter",
    "transformations": []
  },
  "integrity": {
    "algorithm": "sha-256",
    "digest": "REPLACE_WITH_REAL_DIGEST",
    "signature": null
  }
}
```

This is a schema illustration, not a live signal or cryptographic proof. The example digest is intentionally a placeholder.

---

## 5. Data classification and handling

Every persisted object and message MUST declare a classification.

| Classification | Meaning | Minimum handling |
|---|---|---|
| `public` | Approved for public release | Integrity and publication review |
| `internal` | Ordinary project/system information | Authenticated access and audit |
| `confidential` | Sensitive project, operational or user data | Least privilege, protected storage and controlled export |
| `restricted` | Credentials, keys, highly sensitive records or critical security material | Dedicated secret controls; never commit to source control |

Rules:
1. Classification MUST propagate to derived copies unless a documented review authorizes downgrading.
2. A module MUST NOT downgrade classification on its own.
3. Logs MUST NOT expose secrets or restricted payloads.
4. Export, sharing and deletion MUST follow the data owner's permissions and retention policy.
5. Training or evaluation datasets MUST carry provenance, license and permitted-use metadata.
6. Public repository content MUST contain no live secrets, private keys, access tokens or unapproved personal data.

---

## 6. Epistemic and evidence contract

All claims used for reasoning or memory MUST expose their epistemic state.

### 6.1 Required epistemic states

| State | Meaning | Allowed transition examples |
|---|---|---|
| `observed` | Directly received or measured observation | inferred, disputed, revoked |
| `inferred` | Derived from observations or prior knowledge | hypothesized, verified, disputed, superseded |
| `hypothesized` | Candidate explanation not yet established | tested, verified, disputed, superseded |
| `verified` | Passed a declared verification procedure | disputed, superseded, revoked |
| `disputed` | Conflicting or inadequate evidence exists | verified, superseded, revoked |
| `superseded` | Replaced by a newer or more appropriate record | retained for history |
| `revoked` | Withdrawn by an authorized process | retained as an audit tombstone |

A transition MUST record who or what initiated it, when, why, which evidence supports it and the applicable policy.

### 6.2 Evidence record

An evidence-bearing claim SHOULD include:
- Stable claim ID.
- Claim text or typed value.
- Subject, predicate and object where structured.
- Epistemic state.
- Source IDs and source snapshots/references.
- Collection time and relevant context.
- Method, instrument or transformation details.
- Confidence and uncertainty with defined semantics.
- Verification procedure and result.
- Contradicting evidence links.
- Reviewer/authority and review time.
- Version and supersession links.

### 6.3 Confidence and uncertainty

Confidence MUST have a documented meaning, calibration method and applicable scope. A numeric confidence value MUST NOT be presented as a probability unless it is calibrated and interpreted as such.

Uncertainty SHOULD identify its type, such as:
- measurement uncertainty
- sampling uncertainty
- model uncertainty
- missing-context uncertainty
- source reliability uncertainty
- temporal uncertainty

Affect values MUST be stored separately from epistemic confidence.

### 6.4 Provenance lineage

Derived claims MUST retain links to their inputs and transformations. If an upstream source is revoked or materially corrected, dependent claims MUST be discoverable for re-evaluation.

No claim may be marked `verified` solely because:
- a language model stated it;
- several unverified sources repeated it;
- it has a high affect or salience score;
- it is present in long-term memory;
- it was generated by an internal module.

---

## 7. Authorization and capability model

### 7.1 Capability-based access

Every module and node MUST declare capabilities and receive explicit grants. Permissions MUST be scoped by:
- principal/module identity;
- action;
- resource;
- environment;
- time or expiry where applicable;
- usage limits;
- approval reference.

A module MUST NOT infer permission from network reachability, file visibility or possession of an identifier.

### 7.2 Action risk classes

| Class | Examples | Default authorization |
|---|---|---|
| R0 — Read-only | Read approved public/internal knowledge | Granted scoped access |
| R1 — Reversible local | Create draft, run bounded local analysis | Scoped grant and audit |
| R2 — External or consequential | Send message, publish, modify shared data | Explicit approval or narrowly preapproved policy |
| R3 — Critical | Change permissions, spend money, deploy production, modify security policy, delete critical data | Manager approval required |
| R4 — Emergency safety | Stop a runaway job, isolate a compromised node | Only preapproved bounded reflex rules; audit and notify |

An operation MUST be assigned the highest applicable risk class. A lower-level tool call MUST NOT be used to bypass a higher-level approval requirement.

### 7.3 Authorization decision

Before a consequential action, the executor MUST evaluate:
1. Authenticated principal.
2. Requested capability.
3. Resource scope.
4. Risk class.
5. Current policy version.
6. Approval evidence, if required.
7. Expiry, quota and environment.
8. Safety and system health preconditions.

Missing, invalid or ambiguous authorization MUST result in denial or safe deferral.

### 7.4 Manager control

The manager MUST have a documented mechanism to:
- inspect current permissions;
- grant and revoke capabilities;
- pause or isolate a node;
- stop active work;
- approve or reject proposals;
- approve or reject releases;
- restore a prior approved version.

Emergency stop MUST NOT depend on the subsystem being stopped for its own authorization.

---

## 8. Event and command semantics

Events describe facts that have occurred. Commands request an action. They MUST be distinct types.

### 8.1 Event rules

- Events SHOULD be immutable once accepted.
- Corrections SHOULD be represented by new events referencing the corrected event.
- Consumers MUST tolerate duplicate delivery.
- Consumers MUST validate event identity and schema version.
- Ordering guarantees MUST be explicitly declared by each transport or workflow.
- Event replay MUST NOT repeat unsafe external side effects.

### 8.2 Command rules

A command MUST declare:
- command ID;
- requester identity;
- target;
- requested operation;
- arguments/schema version;
- authorization context;
- expiry/deadline where applicable;
- idempotency key where side effects are possible.

A command response MUST distinguish accepted, rejected, queued, running, succeeded, failed, cancelled and expired.

### 8.3 Idempotency

Operations with external or persistent side effects MUST define idempotency behavior. Repeated delivery of the same command MUST NOT create duplicate irreversible effects.

If idempotency cannot be guaranteed, the system MUST use a reconciliation procedure before retrying.

---

## 9. Error model and safe degradation

Errors MUST be machine-readable and safe to expose.

### 9.1 Canonical error fields

- `code`: stable error code.
- `category`: validation, authorization, not_found, conflict, unavailable, timeout, integrity, resource_limit, internal.
- `message`: concise human-readable explanation.
- `retryable`: boolean.
- `correlation_id`: workflow correlation.
- `component_id`: originating component.
- `occurred_at`: timestamp.
- `details_reference`: protected diagnostic reference, when necessary.

Secrets, private payloads and stack traces MUST NOT appear in user-facing errors.

### 9.2 Failure behavior

- Authorization failure: deny; do not attempt alternate privilege paths.
- Invalid schema: quarantine or reject; do not silently coerce critical fields.
- Integrity failure: quarantine the object and alert.
- Resource exhaustion: apply bounded backpressure or safe stop.
- Dependency outage: use only explicitly approved degraded behavior.
- Uncertain action outcome: reconcile before retrying.
- Audit subsystem failure: high-risk actions MUST fail closed unless a separately approved emergency policy applies.

---

## 10. Versioning and compatibility

### 10.1 Version format

Public contracts MUST use semantic versioning: `MAJOR.MINOR.PATCH`.

- MAJOR: incompatible contract change.
- MINOR: backward-compatible capability or field addition.
- PATCH: backward-compatible correction or clarification.

Pre-release versions MUST be clearly marked and MUST NOT be treated as production-approved.

### 10.2 Compatibility rules

- Producers MUST declare the schema version they emit.
- Consumers MUST declare supported schema ranges.
- Unknown major versions MUST be rejected or quarantined.
- Unknown optional fields SHOULD be ignored safely and preserved where required.
- Removing or changing field semantics requires a major version.
- Migration MUST define rollback and data compatibility.
- A version upgrade MUST NOT silently change permissions or retention behavior.

### 10.3 Decision records

Any change to a locked architecture decision requires a manager-approved Architecture Decision Record (ADR) containing:
- context and problem;
- decision and authority;
- alternatives considered;
- security, data and operational impact;
- migration and compatibility plan;
- tests and acceptance criteria;
- rollback plan.

---

## 11. Persistence, memory and lifecycle

This section defines shared persistence principles, not a database selection.

### 11.1 Persistence contract

Persistent records MUST provide:
- stable identity;
- schema version;
- creation and update metadata;
- owner/access policy;
- provenance;
- integrity metadata where appropriate;
- lifecycle state;
- version history or an equivalent recoverable change record.

### 11.2 Memory protection

Important long-term memories MUST NOT be autonomously purged by an ordinary consolidation process. Retention, archival, correction, revocation and deletion MUST follow a manager-controlled lifecycle policy.

A memory correction SHOULD preserve the prior version and explain the correction. A revocation MUST leave an audit record or tombstone unless a legally required erasure process dictates otherwise.

### 11.3 Synchronization

Shared memory synchronization MUST define:
- authoritative version;
- conflict detection;
- conflict resolution authority;
- offline queue behavior;
- retry and deduplication;
- integrity verification;
- access control during synchronization;
- recovery after partial failure.

A last-write-wins policy MUST NOT be assumed safe for critical memory, permissions or governance state.

---

## 12. Time, ordering and scheduling

- Systems MUST store unambiguous timestamps.
- Local timezone MUST be explicit when used for human schedules.
- Clock source and synchronization health SHOULD be observable.
- Monotonic clocks SHOULD be used for elapsed durations and timeout measurement.
- Wall-clock timestamps MUST NOT be used alone to prove causality.
- Scheduled tasks MUST declare owner, trigger, timezone, expiry, retry policy, cancellation behavior and required permissions.

A task that misses its deadline MUST follow its declared expiry behavior; it MUST NOT silently execute later if that could cause harm.

---

## 13. Observability and audit

### 13.1 Operational telemetry

Services SHOULD expose health, readiness, resource use, queue depth, latency, error rates and dependency status without exposing protected content.

### 13.2 Audit events

The system MUST audit:
- authentication and authorization decisions;
- manager approvals and rejections;
- permission grants and revocations;
- model, policy and schema changes;
- memory corrections, revocations and lifecycle actions;
- external side effects;
- deployments and rollbacks;
- emergency stops and isolation events;
- security-relevant failures.

Audit records SHOULD be append-only or tamper-evident, access-controlled and time-synchronized. Audit retention MUST be defined by policy.

### 13.3 Traceability

A consequential action MUST be traceable to:
- originating request or event;
- reasoning/proposal record where applicable;
- policy and permission decision;
- approval identity and evidence;
- executor and tool version;
- outcome and external reference;
- rollback or compensation result, if any.

Logs are not a substitute for evidence provenance or authorization records.

---

## 14. Security and trust boundaries

### 14.1 Trust zones

At minimum, implementations MUST distinguish:
1. Human manager interface.
2. Trusted governance and authorization services.
3. Core services.
4. Peripheral nodes and adapters.
5. Sandbox and experimental workloads.
6. External systems and untrusted content.

Cross-zone communication MUST be authenticated, authorized and validated.

### 14.2 Untrusted input

Files, web pages, messages, model outputs, sensor payloads and external tool responses MUST be treated as untrusted until validated for the intended use.

Untrusted content MUST NOT:
- change system or developer policy;
- grant permissions;
- authorize an action;
- redefine a trusted identity;
- disable audit or safety controls;
- execute as code without explicit sandboxed validation and approval.

### 14.3 Secrets

Secrets MUST be supplied through an approved secret-management mechanism or protected runtime configuration. They MUST NOT be committed to Git, written into ordinary logs, embedded in public model prompts or exposed in error messages.

### 14.4 Node isolation

Nodes MUST be independently identifiable and revocable. A compromised peripheral node MUST NOT automatically compromise the CNS, other nodes or the manager authority plane.

---

## 15. Resource and deployment profiles

The Foundation MUST support multiple deployment profiles without changing semantic contracts:

- **Development:** local implementation and automated tests using synthetic or approved test data.
- **Sandbox:** isolated experiments with explicit compute, storage and network quotas.
- **Staging:** production-like validation with non-production credentials and controlled data.
- **Production:** approved artifacts, monitored operation, backup and rollback.
- **Edge node:** constrained device with bounded local functions and secure synchronization.

Each deployment profile MUST specify:
- supported hardware and operating systems;
- memory, CPU, storage and network limits;
- dependencies and versions;
- security controls;
- data residency and retention requirements;
- backup/restore objectives;
- service-level expectations, if any.

No performance or hardware compatibility claim is valid until measured on a named configuration.

---

## 16. Build, artifact and release integrity

Every release candidate MUST identify:
- source commit;
- module and contract versions;
- build toolchain and dependency lock state;
- artifact digest;
- software bill of materials (SBOM), where supported;
- test results;
- security scan results;
- evaluation report;
- approver and approval time;
- deployment target and rollback reference.

Builds SHOULD be reproducible. Release artifacts MUST be immutable after approval; a changed artifact requires a new digest and approval.

---

## 17. Testing and conformance

A module is not Foundation-conformant merely because it compiles.

### 17.1 Required test layers

1. Schema and type validation.
2. Unit tests for invariants.
3. Contract tests between producer and consumer.
4. Authorization and negative-permission tests.
5. Duplicate delivery and idempotency tests.
6. Failure injection and degraded-mode tests.
7. Provenance and epistemic-transition tests.
8. Audit and traceability tests.
9. Backup, restore and rollback tests.
10. Security tests for untrusted input and trust boundaries.

### 17.2 Foundation acceptance gates

| Gate | Pass condition |
|---|---|
| G-FND-01 Identity | IDs are stable, unique within the declared scope and validated. |
| G-FND-02 Envelope | Invalid or unsupported message schemas are rejected safely. |
| G-FND-03 Provenance | Derived claims retain input and transformation lineage. |
| G-FND-04 Epistemics | Invalid state transitions are blocked and audited. |
| G-FND-05 Authorization | Missing or insufficient permission blocks the operation. |
| G-FND-06 Risk | R3 actions cannot execute without manager approval. |
| G-FND-07 Idempotency | Duplicate commands do not duplicate side effects. |
| G-FND-08 Versioning | Incompatible contracts are rejected or explicitly migrated. |
| G-FND-09 Audit | Consequential operations have complete trace records. |
| G-FND-10 Recovery | Approved backup and rollback procedures are demonstrated. |
| G-FND-11 Security | Untrusted payloads cannot override policy or permissions. |
| G-FND-12 Affect separation | Affect changes cannot alter truth state or confidence. |

All critical gates MUST pass before a production release. A failed critical gate cannot be offset by a high aggregate score.

### 17.3 Evidence required for a test claim

A test report MUST record:
- test ID and version;
- source revision;
- environment and dependencies;
- input/fixture references;
- command or procedure;
- expected and actual result;
- pass/fail status;
- logs or artifact references;
- tester/automation identity;
- timestamp.

No test is described as passed unless it has actually run and evidence is retained.

---

## 18. Repository and documentation rules

The official repository is `Form997/BOTS`. All authoritative DOTS specifications and implementation modules MUST be version-controlled there.

Repository requirements:
- Specifications use stable document IDs and semantic versions.
- Every module has an owner, purpose, public contract and status.
- Architectural decisions are recorded in ADRs.
- Breaking changes include migration notes.
- Generated artifacts are distinguished from source.
- Credentials, private keys, private datasets and unlicensed model weights are excluded.
- README status must match actual repository evidence.
- Planned folders or TODOs MUST NOT be reported as implemented features.

### 18.1 Module status vocabulary

- `PLANNED`: approved direction; no complete specification or implementation yet.
- `SPECIFIED`: reviewed specification exists.
- `IMPLEMENTED`: source implementation exists.
- `TESTED`: named tests have actually run with recorded results.
- `VALIDATED`: acceptance criteria and independent review passed.
- `RELEASED`: manager-approved for the declared environment.

A module MAY be implemented but not tested, or tested but not validated. Status MUST reflect evidence, not optimism.

---

## 19. Open decisions register

The following choices remain open and MUST be resolved through documented evaluation before production adoption:

| ID | Open decision | Required evaluation |
|---|---|---|
| ODR-001 | Primary relational database | Durability, migrations, concurrency, backup, portability |
| ODR-002 | Vector retrieval/index | Provenance, filtering, recall, deletion/retention behavior |
| ODR-003 | Event transport | Delivery semantics, offline nodes, security, observability |
| ODR-004 | Authentication/identity provider | Local-first operation, recovery, MFA and role model |
| ODR-005 | Secret management | Local and server deployment, rotation and audit |
| ODR-006 | Artifact signing | Key custody, verification and revocation |
| ODR-007 | Node enrollment | Identity bootstrap, revocation and recovery |
| ODR-008 | Backup topology | RPO/RTO targets, encryption and restore drills |
| ODR-009 | DCL execution contract | Runtime isolation, determinism and typed interfaces |
| ODR-010 | Deployment orchestration | Resource constraints, rollout, health and rollback |

No open decision is silently resolved by a library default or a model-generated suggestion.

---

## 20. Implementation sequence

The recommended sequence is:

1. Define machine-readable schemas for identifiers, envelopes, errors, provenance and authorization.
2. Implement schema validation and contract test harness.
3. Implement identity and capability authorization primitives.
4. Implement append-only audit and correlation tracing.
5. Implement event/command idempotency and failure semantics.
6. Implement persistence/versioning and recovery primitives.
7. Integrate CNS and PNS against these contracts.
8. Integrate Memory, DCL, Intelligence and Infrastructure.
9. Add security testing, independent evaluation and release gates.

This order is a dependency plan, not a statement that any step is complete.

---

## 21. Change control

This document is a foundational baseline. Changes MUST:
- preserve the six locked Master Architecture decisions unless the manager explicitly revises them;
- identify affected contracts and modules;
- state compatibility impact;
- include migration and rollback plans;
- add or update acceptance tests;
- be reviewed before becoming the official baseline.

A change to manager authority, autonomous execution boundaries, memory lifecycle, sandbox release control or security invariants is a critical architecture change.

---

## 22. Approval record

| Field | Value |
|---|---|
| Document | HAI ĐẤT DOTS Foundation Specification |
| Version | 0.1.0 |
| State | SPECIFIED — pending implementation conformance |
| Authority | Human Manager |
| Repository | `Form997/BOTS` |
| Approval | Requires explicit manager approval for adoption as a binding implementation baseline |

**End of Foundation Specification 0.1.**
