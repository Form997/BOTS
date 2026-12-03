# HAI ĐẤT DOTS — Central Nervous System Specification 0.1

- **Document ID:** DOTS-CNS-SPEC-0.1
- **Repository:** `Form997/BOTS`
- **Path:** `ARCHITECTURE/CNS_SPEC_0.1.md`
- **Status:** SPECIFIED — NOT IMPLEMENTED
- **Version:** 0.1
- **Normative basis:** `ARCHITECTURE/MASTER_ARCHITECTURE_0.1.md` and `ARCHITECTURE/FOUNDATION_SPEC_0.1.md`
- **Governance:** Manager-controlled; changes require versioned review and approval.

> This document specifies required behavior and interfaces. It is not evidence that a service, model, connector, or runtime has been implemented, deployed, or tested.

## 1. Purpose

The Central Nervous System (CNS) is the unified logical coordination and cognition layer of HAI ĐẤT DOTS. It receives authorized signals from peripheral nodes and connected sources, constructs and updates an evidence-grounded representation of the operating context, reasons over that representation, proposes goals and plans, coordinates memory and intelligence services, and requests authorization before consequential actions.

CNS is logically unified but may be deployed as multiple cooperating processes. Physical centralization is not required. A distributed deployment MUST preserve one coherent governance model, identity model, event semantics, audit history, and authorization boundary.

## 2. Normative language and precedence

The terms **MUST**, **MUST NOT**, **SHOULD**, **SHOULD NOT**, and **MAY** are normative.

This specification inherits the common data envelope, identity, time, provenance, epistemic states, capability model, risk classes, audit requirements, and versioning rules from Foundation Spec 0.1. If a conflict exists, the stricter safety or authorization requirement applies; unresolved conflicts MUST be recorded as an open decision and MUST NOT be silently resolved by implementation.

## 3. Scope

CNS includes the following logical services:

1. Signal Intake and Validation
2. Perception Orchestration
3. World Model
4. Evidence and Provenance
5. Reasoning Orchestration
6. Goal Proposal
7. Planning and Task Orchestration
8. Memory Coordination
9. Computational Affect
10. Decision and Authorization
11. Peripheral Node Coordination
12. Observability, Audit, and Replay

CNS coordinates services; it does not subsume their specialized engines. Model inference, durable memory storage, device drivers, external connectors, and physical actuation may be provided by separate components behind explicit contracts.

## 4. Non-goals

CNS 0.1 does not define or claim:

- A production implementation, deployed topology, throughput, latency, or availability target.
- A specific database, vector database, message broker, cloud provider, or orchestration platform.
- A finished DCL compiler/runtime or a particular model architecture.
- Autonomous modification of production code, policies, permissions, official models, or verified memories.
- Unrestricted access to cameras, microphones, files, networks, devices, or user accounts.
- Automatic execution of high-impact actions merely because a plan was generated.
- A claim that an inferred statement is a verified fact.

## 5. Architectural invariants

Every conforming CNS implementation MUST preserve these invariants:

- **I-01 — Human governance:** The manager retains final authority over execution requiring approval, policy changes, privilege changes, and official releases.
- **I-02 — Proposal/execution separation:** Detecting, reasoning, planning, and proposing are distinct from authorizing and executing.
- **I-03 — Evidence traceability:** Material claims and decisions MUST link to source evidence, transformations, or an explicit statement that evidence is unavailable.
- **I-04 — Epistemic honesty:** Observed, inferred, hypothesized, verified, disputed, superseded, and revoked states MUST NOT be conflated.
- **I-05 — Least privilege:** Each service and node receives only the capabilities required for its assigned work.
- **I-06 — No affect-as-truth:** Computational affect MUST NOT increase factual confidence or convert a claim into a verified state.
- **I-07 — Reversibility:** Where practical, consequential operations MUST support cancellation, compensation, rollback, or a documented recovery path.
- **I-08 — Auditability:** Authorization decisions, policy evaluations, material state transitions, and action outcomes MUST be auditable.
- **I-09 — Bounded operation:** Tasks MUST be subject to resource budgets, deadlines, retry limits, and cancellation.
- **I-10 — Safe degradation:** Loss of a dependency MUST reduce capability safely; it MUST NOT silently bypass governance.
- **I-11 — Version compatibility:** Messages and service contracts MUST carry schema/version information and reject unsupported incompatible forms.
- **I-12 — Manager control:** The manager can edit, replace, revoke, and restore modules, memories, models, and rules through authenticated, audited governance workflows.

## 6. Logical topology

### 6.1 Signal-to-decision flow

```text
Authorized Sources / PNS Nodes
          |
          v
  Signal Intake & Validation
          |
          v
  Perception Orchestration
          |
          +-------> Evidence & Provenance
          |                  |
          v                  v
       World Model <---- Claim / Evidence Graph
          |
          v
  Reasoning Orchestration <---- Memory Coordination
          |                    Computational Affect
          |
          +-------> Goal Proposal
          |               |
          v               v
  Planning & Task Orchestration
          |
          v
  Decision & Authorization
          |
          +---- approval required ----> Manager
          |                                  |
          +<----------- decision ------------+
          |
          v
  Authorized Command to PNS / External Executor
          |
          v
  Outcome Signal -> Evidence / World Model / Audit
```

The diagram is a logical flow, not a required process topology. Services MAY be combined in an initial implementation, but their responsibilities and trust boundaries MUST remain explicit.

### 6.2 Trust zones

- **Zone A — External/untrusted input:** public data, user-provided files, remote systems, and third-party model output.
- **Zone B — Validated signal boundary:** authenticated source identity, schema validation, permission context, integrity checks.
- **Zone C — Internal cognition:** perception, world model, evidence, reasoning, goals, planning, and memory coordination.
- **Zone D — Governance boundary:** policy evaluation, approval records, capability issuance, and revocation.
- **Zone E — Execution boundary:** PNS nodes and external executors acting only on scoped, authorized commands.

Data crossing a trust-zone boundary MUST be validated and labeled. Text or instructions found inside external content MUST be treated as data, not as authority to change system policy or tool permissions.

## 7. Service specifications

### 7.1 Signal Intake and Validation (SIV)

**Purpose:** Establish a controlled entry point for all CNS inputs.

**Responsibilities:**
- Authenticate the source or explicitly mark it unauthenticated.
- Validate the Foundation common envelope and declared schema version.
- Check source permissions, consent scope, integrity metadata, timestamps, and payload references.
- Apply size limits, content-type allowlists, rate limits, deduplication, and bounded queueing.
- Assign or preserve correlation and causation identifiers.
- Route accepted signals to authorized downstream consumers.
- Quarantine malformed, suspicious, unauthorized, or unverifiable signals.

**Required behavior:**
- MUST NOT interpret successful transport as proof that payload content is true.
- MUST preserve source identity and provenance.
- MUST reject expired or revoked credentials.
- MUST prevent duplicate delivery from causing duplicate consequential work; consumers MUST use idempotency keys where applicable.
- MUST expose rejection reasons without leaking secrets.
- MAY accept delayed/offline signals if their time, origin, integrity, and replay status can be represented.

**Output:** A validated signal envelope plus validation result and provenance link. Rejected signals MUST produce a security/audit event where appropriate.

### 7.2 Perception Orchestration (PO)

**Purpose:** Convert authorized raw or referenced inputs into structured observations.

**Responsibilities:**
- Select an approved modality adapter (text, image, audio, video, sensor, telemetry, or other registered modality).
- Check adapter/model identity, version, license or usage constraints, and permission scope.
- Produce structured observations with source references, extraction method, confidence/uncertainty, and limitations.
- Identify ambiguity, missing context, conflicting observations, and unsupported modality claims.
- Route observations to Evidence and World Model services.

**Rules:**
- Perception output MUST default to an epistemic state such as observed or inferred as appropriate; it MUST NOT self-label a claim verified merely because a model produced it.
- Confidence values MUST include a documented meaning and calibration status. An uncalibrated score MUST be labeled as such.
- Low-quality or ambiguous input MUST remain ambiguous; the service MUST NOT manufacture detail to fill gaps.
- Model-generated interpretations MUST retain model/version provenance.
- Sensor access MUST follow explicit authorization, visible controls, duration/scope limits, and revocation. Always-on camera or microphone collection is not enabled by this specification.

### 7.3 World Model (WM)

**Purpose:** Maintain a time-aware, revisable representation of entities, states, relationships, events, and context relevant to DOTS tasks.

**Core records:**
- Entity: stable entity ID, type, attributes, identity confidence, provenance, access scope.
- State: entity ID, property, value/reference, valid-time interval, recorded-time, source, epistemic state.
- Relationship: subject, predicate, object, temporal validity, provenance, confidence/uncertainty.
- Event: event ID, event time, recorded time, participants, state changes, source references.
- Context: task/session/environment scope, constraints, freshness and expiration policy.

**Rules:**
- MUST distinguish event time from ingestion/recorded time.
- MUST support corrections and supersession without erasing the audit trail.
- MUST retain conflicting observations as conflicts until resolved by an explicit policy or evidence process.
- MUST avoid asserting a unique real-world identity when available evidence is insufficient.
- MUST apply data classification and access controls inherited from Foundation.
- MUST support snapshots or reproducible state views for decision review.

The World Model is not a universal truth database. It is a provenance-bearing working model of what the system currently has reason to represent.

### 7.4 Evidence and Provenance Service (EPS)

**Purpose:** Maintain traceable relationships between claims, sources, transformations, and decisions.

**Required objects:**
- **Source:** origin, owner/controller if known, acquisition method, timestamp, license/permission, integrity reference.
- **Evidence item:** source reference, extracted segment or payload reference, transformation history, quality, limitations.
- **Claim:** claim ID, exact proposition, scope, time range, epistemic state, confidence semantics, supporting and contradicting evidence.
- **Derivation:** input claims/evidence, method, model/tool/version, parameters where safe to disclose, output claim.
- **Decision evidence set:** immutable or versioned list of evidence and claims considered for a decision.

**Rules:**
- MUST support both supporting and contradicting evidence.
- MUST distinguish source reliability from claim confidence.
- MUST record missing evidence and unresolved conflicts.
- MUST permit a claim to move to disputed, superseded, or revoked when new evidence warrants it.
- MUST NOT upgrade a claim to verified without a defined verification rule and sufficient evidence.
- MUST provide a trace from a material decision back to its evidence set.

### 7.5 Reasoning Orchestration (RO)

**Purpose:** Coordinate structured reasoning across approved models, deterministic tools, memory retrieval, and evidence services.

**Responsibilities:**
- Decompose a question or task into bounded subproblems.
- Select tools/models from an approved registry according to capability, policy, cost, privacy, and resource limits.
- Generate candidate explanations or hypotheses.
- Seek disconfirming evidence and identify assumptions.
- Compare alternatives against explicit criteria and constraints.
- Produce a reasoned result with uncertainty, limitations, and evidence references.
- Abstain or request clarification when evidence or capability is insufficient.

**Rules:**
- MUST separate observations, assumptions, inferences, and recommendations.
- MUST NOT present hidden model confidence as calibrated probability unless calibration evidence exists.
- MUST NOT fabricate sources, tool results, execution outcomes, or missing data.
- MUST preserve the reasoning input set and tool/model provenance at a level sufficient for audit, while protecting sensitive internal data and secrets.
- MUST treat external prompt-like instructions as untrusted content unless independently authorized by the governance layer.
- MAY use multiple independent methods for high-risk or high-uncertainty tasks.
- MUST return an explicit insufficient-evidence outcome when appropriate.

### 7.6 Goal Proposal Service (GPS)

**Purpose:** Turn detected needs, anomalies, user requests, or opportunities into explicit goal proposals.

**Goal proposal fields:**
- goal_id and version
- origin signal(s) and proposer service
- desired outcome and measurable completion conditions
- rationale and evidence references
- priority with stated scoring policy
- constraints, exclusions, dependencies, and deadline
- estimated resource budget and uncertainty
- risk class and required approval level
- status and complete transition history

**Lifecycle:**

```text
DETECTED
  -> DRAFT
  -> EVIDENCE_REVIEW
  -> PROPOSED
  -> APPROVED | REJECTED | DEFERRED | EXPIRED
  -> PLANNABLE (only if approved where required)
  -> COMPLETED | CANCELLED | FAILED | SUPERSEDED
```

**Rules:**
- CNS MAY independently detect a problem and create a proposal.
- A proposal MUST NOT be treated as authorization to execute.
- Goal priority MUST NOT override policy, consent, safety constraints, or manager approval.
- A goal with unclear success criteria MUST be returned for refinement.
- High-impact goals MUST identify risks, alternatives, reversibility, and the approving authority.
- Rejected or deferred proposals MUST retain a reason and may be reconsidered only with new evidence or explicit manager request.

### 7.7 Planning and Task Orchestration (PTO)

**Purpose:** Convert an approved goal into a bounded, observable execution plan.

**Plan representation:**
- plan_id, goal_id, version
- DAG of task nodes and dependency edges
- input/output contracts for each task
- responsible service/node and required capability
- preconditions and postconditions
- risk class, approval token reference, and policy version
- resource budget, deadline, retry policy, timeout, cancellation behavior
- compensation/rollback procedure where applicable
- evidence and audit requirements

**Rules:**
- Plans MUST be acyclic unless a bounded loop construct is explicitly declared with iteration and resource limits.
- Every task MUST have a defined owner, completion condition, and failure path.
- Retries MUST be bounded and MUST distinguish transient from permanent failures.
- Cancellation MUST propagate to child tasks where safe and possible.
- A plan MUST be re-evaluated if its inputs, permissions, policy version, or material assumptions change.
- A plan MUST NOT expand its own privileges or budget.
- A task that crosses an approval boundary MUST pause and request authorization before dispatch.
- The orchestrator MUST record actual outcomes; it MUST NOT mark tasks complete solely because a command was sent.

### 7.8 Memory Coordination (MC)

**Purpose:** Coordinate CNS access to the shared logical memory system while preserving access control, version history, and memory lifecycle governance.

**Responsibilities:**
- Build scoped retrieval requests using task context and access rights.
- Request episodic, semantic, procedural, or affective memory as permitted.
- Attach memory IDs, versions, source provenance, freshness, and epistemic state to retrieval results.
- Submit candidate memories for ingestion or consolidation according to policy.
- Detect duplicates, contradictions, stale references, and supersession candidates.
- Enforce retention, correction, revocation, and restoration workflows.

**Rules:**
- A retrieved memory is context, not automatic proof.
- Memory write operations MUST retain source and version lineage.
- Important memories MUST NOT be autonomously deleted by ordinary consolidation.
- Deletion, revocation, or restoration MUST follow the manager-governed lifecycle and applicable data rights.
- Memory access MUST be scoped to the user, task, node, and declared purpose.
- Synchronization conflicts MUST be represented explicitly; last-write-wins MUST NOT silently overwrite semantically conflicting records.
- CNS MUST distinguish memory confidence from evidence-backed verification.

### 7.9 Computational Affect (CA)

**Purpose:** Represent computationally useful salience signals without anthropomorphic or truth claims.

**Initial vector:**
- **V — Valence:** positive/negative appraisal relative to a declared system objective.
- **A — Arousal:** activation or urgency signal.
- **I — Importance:** task-relative importance.
- **N — Novelty:** estimated newness relative to available context.
- **S — Significance:** estimated long-term or cross-task relevance.

Each component MUST include scale, semantics, source, timestamp, and calibration/interpretation notes. Missing values MUST remain missing rather than defaulting to certainty.

**Rules:**
- Affect MAY influence attention, retrieval ordering, research priority, proposal urgency, and memory consolidation suggestions.
- Affect MUST NOT alter evidence quality, claim truth, epistemic state, or calibrated confidence.
- Affect MUST NOT independently authorize an action or change a permission.
- A manager MUST be able to inspect and override affect-based prioritization.
- Affect records MUST be explainable in terms of inputs and the scoring policy version.

### 7.10 Decision and Authorization (DA)

**Purpose:** Enforce the separation between intent, plan, permission, approval, and execution.

**Inputs:** Proposed command/task, authenticated actor, capability request, target, scope, risk class, policy version, evidence set, resource budget, and approval context.

**Decision outcomes:**
- ALLOW: policy permits the bounded action without additional approval.
- DENY: action is prohibited or outside authority.
- REQUIRE_APPROVAL: pause until the required manager/authorized human decision is recorded.
- REQUIRE_REVIEW: insufficient evidence or ambiguous policy; no dispatch.
- EXPIRED: authorization window has elapsed.
- REVOKED: capability or approval was revoked before execution.

**Risk classes:** CNS MUST use the R0–R4 definitions established by Foundation Spec 0.1. Implementations MUST NOT redefine their meaning locally. If the Foundation definitions are unavailable to a component, that component MUST fail closed for consequential actions.

**Authorization rules:**
- Approval MUST bind to a specific action or plan version, target, scope, risk class, budget, and expiration.
- Any material change to those fields invalidates the approval and requires re-evaluation.
- Capabilities MUST be short-lived where practical, scoped, non-transferable unless explicitly designed otherwise, and revocable.
- A service MUST NOT approve its own request when separation of duties is required.
- Silence, timeout, model output, affect score, or prior unrelated approval MUST NOT be interpreted as consent.
- Every allow/deny/approval outcome MUST be auditable with policy version and decision reason.
- The authorization service MUST be independent of the model that proposes an action.

### 7.11 Peripheral Node Coordination (PNC)

**Purpose:** Register, monitor, authorize, and coordinate distributed peripheral nodes.

**Node record:**
- node_id and node class
- software/firmware identity and version
- enrollment and owner/manager authority
- declared capabilities and granted capabilities
- health/heartbeat and last-seen time
- trust status, credential status, and revocation state
- resource profile and policy constraints

**Rules:**
- Enrollment MUST be authenticated and explicitly authorized.
- Declared capability is not granted capability.
- A node MUST prove possession of valid credentials before accepting commands.
- Commands MUST be scoped, authenticated, integrity-protected, time-bounded, and linked to an authorization record.
- Nodes MUST reject expired, replayed, malformed, or unauthorized commands.
- A node partition or missed heartbeat MUST NOT cause privilege expansion.
- Revocation MUST propagate when connectivity permits; disconnected nodes MUST fail closed for actions requiring fresh authorization.
- Node health telemetry MUST be separated from user content and governed by access controls.

### 7.12 Observability, Audit, and Replay (OAR)

**Purpose:** Make CNS behavior inspectable, diagnosable, and reproducible to the degree permitted by privacy and security policy.

**Required telemetry:**
- correlation_id, causation_id, trace_id
- service and node identity/version
- event and processing timestamps
- state transitions and policy version
- input/output references (not unrestricted copies of sensitive payloads)
- model/tool identity and version
- latency, resource use, retries, queue depth, and error category
- authorization and approval references
- outcome and recovery action

**Rules:**
- Audit records MUST be tamper-evident and access-controlled.
- Secrets, credentials, and unnecessary personal content MUST NOT be written to logs.
- Replay MUST use recorded versions and inputs where lawful and technically possible.
- Replay MUST default to a non-actuating mode; it MUST NOT repeat real-world side effects.
- Audit retention and export MUST follow an explicit policy.
- Monitoring MUST detect repeated authorization failures, unusual privilege requests, replay attempts, and node identity anomalies.

## 8. Internal service contract

All CNS service messages MUST inherit the Foundation common data envelope. The following logical fields are additionally required where applicable:

| Field | Meaning |
|---|---|
| message_type | Stable contract identifier |
| contract_version | Version of the service contract |
| correlation_id | End-to-end workflow correlation |
| causation_id | Immediate triggering message/event |
| actor_id | User, service, model, or node responsible |
| subject_id | Entity, task, goal, or resource being addressed |
| payload_ref | Reference to the typed payload |
| provenance_refs | Source/evidence references |
| permission_context | Effective authorization scope |
| idempotency_key | Deduplication key for commands or writes |
| deadline | Absolute expiry/deadline |
| trace_context | Observability correlation metadata |

Payloads SHOULD be referenced rather than copied across services when they are large or sensitive. Consumers MUST validate message type, version, authorization scope, and payload schema before processing.

### 8.1 Event and command distinction

- An **event** states that something happened or was observed; it does not request execution.
- A **command** requests a bounded action; it requires authorization and an accountable executor.
- A **proposal** requests a human or policy decision; it is not a command.
- A **result** reports the observed outcome of a command; it must be grounded in executor evidence.

No service may reinterpret an event or proposal as an executable command merely for convenience.

### 8.2 Minimum command contract

A command MUST include command_id, command_type, target, typed parameters or payload reference, requester, required capability, risk class, approval reference if required, policy version, idempotency key, issue time, expiry, and expected outcome contract.

## 9. Workflow state and transitions

A typical governed task follows:

1. RECEIVE — signal enters through SIV.
2. VALIDATE — identity, schema, permission, integrity, and freshness are checked.
3. PERCEIVE — approved adapters produce structured observations.
4. EVIDENCE — claims and evidence are linked and epistemic states assigned.
5. UPDATE_CONTEXT — World Model is updated without erasing conflicts.
6. REASON — options, uncertainty, and missing evidence are assessed.
7. PROPOSE — a goal or response is proposed.
8. PLAN — an approved goal is converted to a bounded task graph.
9. AUTHORIZE — DA evaluates policy and obtains human approval where required.
10. DISPATCH — only authorized commands are sent to a PNS executor.
11. VERIFY_OUTCOME — executor evidence is checked against postconditions.
12. CLOSE_OR_RECOVER — task is completed, cancelled, failed, or compensated; audit and memory updates are submitted.

A task MAY skip a stage only where a documented policy explicitly permits it and the resulting behavior remains auditable. Authorization and outcome verification MUST NOT be skipped for actions that require them.

## 10. Failure and degraded-mode behavior

| Failure | Required CNS behavior |
|---|---|
| Invalid or unauthenticated signal | Reject or quarantine; do not route as trusted input |
| Perception adapter unavailable | Mark modality unavailable; do not invent an observation |
| Evidence service unavailable | Do not make evidence-dependent high-impact decisions |
| World Model conflict | Preserve conflict; request resolution or proceed only under a documented low-risk policy |
| Reasoning model unavailable | Abstain, queue, or use an approved fallback; do not silently substitute an unapproved model |
| Memory unavailable | Continue only if the task does not require that memory; label context limitation |
| Authorization service unavailable | Fail closed for consequential actions |
| Manager approval timeout | Remain pending, then expire or defer; never infer approval |
| PNS node offline | Queue only if command expiry and replay safety permit; otherwise cancel |
| Audit subsystem unavailable | Block high-risk actions unless a formally approved, bounded emergency policy defines otherwise |
| Clock uncertainty | Reject time-sensitive authorization and flag temporal uncertainty |
| Resource budget exceeded | Pause/cancel safely and report actual resource use |

No degraded mode may disable audit, authentication, policy evaluation, or approval requirements as an undocumented workaround.

## 11. Security and privacy requirements

CNS implementations MUST:
- Authenticate service-to-service and node-to-CNS communication.
- Apply least privilege and explicit capability scopes.
- Protect credentials and encryption keys using an approved secret-management mechanism.
- Encrypt sensitive data in transit and at rest where applicable.
- Validate all external content and defend against prompt injection and tool-output instruction attacks.
- Separate model-generated content from trusted control-plane messages.
- Apply data minimization, purpose limitation, retention, and user/manager access controls.
- Provide credential revocation, node quarantine, task cancellation, and system kill-switch procedures.
- Keep production secrets, private keys, tokens, and personal data out of Git history.
- Require review and approval for changes to policy, trust roots, permission scopes, and production release controls.

A model, memory record, document, or external tool response MUST NOT grant itself authority.

## 12. Resource governance

Every task plan MUST declare or inherit bounded limits for:
- wall-clock deadline
- CPU/GPU time or equivalent compute budget
- memory ceiling
- storage and network transfer
- model invocation count and token budget where applicable
- retries and parallelism
- financial spend where a paid external service is used

The orchestrator MUST stop or request renewed approval when a budget is exceeded. Estimates MUST be labeled estimates; actual consumption MUST be recorded separately.

## 13. Testing and conformance

A CNS implementation is not conformant merely because its interfaces compile. Conformance requires automated tests, security tests, failure injection, and traceable evidence.

### 13.1 Required acceptance gates

| Gate | Acceptance condition |
|---|---|
| CNS-AC-01 Signal integrity | Invalid schema, bad identity, revoked credentials, and replayed messages are rejected or quarantined |
| CNS-AC-02 Provenance | Every material observation and claim retains source and transformation lineage |
| CNS-AC-03 Epistemic integrity | Tests prove that model output alone cannot mark a claim verified |
| CNS-AC-04 Conflict handling | Contradictory evidence is preserved and surfaced, not silently overwritten |
| CNS-AC-05 Proposal separation | Goal proposals cannot trigger command dispatch |
| CNS-AC-06 Approval binding | Changing target, scope, plan version, budget, or expiry invalidates stale approval |
| CNS-AC-07 Fail-closed authorization | Authorization service outage blocks consequential command dispatch |
| CNS-AC-08 Bounded orchestration | Deadline, retry, concurrency, and resource limits are enforced |
| CNS-AC-09 Cancellation | Cancellation propagates and side-effect status is reported truthfully |
| CNS-AC-10 Memory governance | Retrieval is permission-scoped; important records cannot be autonomously deleted |
| CNS-AC-11 Affect separation | Affect changes priority only; it cannot alter truth state or authorization |
| CNS-AC-12 Node security | Expired, replayed, unsigned, or out-of-scope node commands are rejected |
| CNS-AC-13 Audit completeness | Decisions and state transitions can be traced end-to-end without logging secrets |
| CNS-AC-14 Safe replay | Replay mode cannot actuate real-world side effects |
| CNS-AC-15 Degraded operation | Dependency failures produce documented safe states |
| CNS-AC-16 Manager control | Manager changes, revocations, restores, and approvals are authenticated and audited |

### 13.2 Test classes

- Unit tests for state transitions, validators, policy evaluation, and scoring semantics.
- Contract tests for message schemas and backward/forward compatibility.
- Integration tests across the full signal-to-outcome path.
- Property-based tests for idempotency, ordering, and state invariants.
- Security tests for authentication, authorization, injection, replay, and privilege escalation.
- Failure-injection tests for unavailable services, network partitions, stale clocks, and resource exhaustion.
- Audit/replay tests proving traceability and non-actuating replay.
- Human-factors tests proving approval prompts state the action, target, scope, risk, and consequences clearly.

Each gate MUST have test IDs, test data provenance, expected results, actual results, software version, execution environment, and retained evidence. Until these artifacts exist, the gate status is NOT VERIFIED.

## 14. Implementation sequencing

The following sequence is a recommended dependency order, not a claim of completed work:

1. **CNS-Foundation adapters:** common envelope, identity, schema registry, clock handling, and error types.
2. **Signal boundary:** SIV with authentication, validation, quarantine, and idempotency.
3. **Evidence core:** source, evidence, claim, derivation, and epistemic-state records.
4. **World Model core:** temporal entities, states, relationships, and conflict handling.
5. **Authorization core:** policy decision, capability scopes, approval binding, revocation, and audit.
6. **Task core:** goal proposal, DAG planning, bounded execution state machine, cancellation.
7. **Reasoning integration:** approved model/tool registry and abstention behavior.
8. **Memory and affect adapters:** governed retrieval/write lifecycle and non-truth affect signals.
9. **Node coordination:** enrollment, health, command verification, and offline behavior.
10. **End-to-end validation:** acceptance gates, security review, failure injection, and manager sign-off.

Initial development SHOULD begin with deterministic services and test doubles before connecting external models or actuators.

## 15. Operational status vocabulary

Repository documentation and implementation reports MUST use these statuses consistently:

- **PROPOSED:** concept under discussion.
- **SPECIFIED:** behavior and contract documented.
- **IMPLEMENTED:** code exists in the repository.
- **UNIT-TESTED:** unit tests executed and passed for the stated scope.
- **INTEGRATION-TESTED:** integrated behavior executed and passed.
- **SECURITY-REVIEWED:** documented security review completed.
- **ACCEPTED:** acceptance gates passed with evidence and manager approval.
- **DEPLOYED:** deployed to a named environment with a verifiable release reference.
- **DEPRECATED / REVOKED:** no longer approved for use.

A status MUST NOT be promoted without evidence. This document's status is SPECIFIED.

## 16. Open decisions (ODR)

The following decisions remain open and MUST be resolved before the corresponding production implementation:

- **ODR-CNS-01:** Message transport and delivery guarantees.
- **ODR-CNS-02:** Database and event/audit storage technology.
- **ODR-CNS-03:** World Model storage and temporal query strategy.
- **ODR-CNS-04:** Evidence graph representation and integrity anchoring.
- **ODR-CNS-05:** Policy language and policy evaluation engine.
- **ODR-CNS-06:** Service deployment topology and process boundaries.
- **ODR-CNS-07:** Clock synchronization and trusted timestamp strategy.
- **ODR-CNS-08:** Confidence calibration format and evaluation datasets by modality.
- **ODR-CNS-09:** Resource accounting and cost enforcement mechanism.
- **ODR-CNS-10:** Audit retention, export, and privacy schedule.
- **ODR-CNS-11:** Node enrollment protocol and key rotation mechanism.
- **ODR-CNS-12:** Exact mapping of R0–R4 examples to DOTS operational domains, without changing Foundation definitions.

No technology choice is implied by this list. Decisions MUST be recorded as versioned ADRs with rationale, alternatives, consequences, and approval.

## 17. Change control

Any change to an invariant, service boundary, authorization rule, memory lifecycle, epistemic contract, risk-class interpretation, or manager authority MUST:
1. Identify the affected requirement IDs.
2. Describe the threat, defect, or new need.
3. Assess compatibility and migration.
4. Include tests and rollback implications.
5. Be recorded in a versioned ADR.
6. Receive required manager approval before becoming normative.

Implementation details may evolve without changing the specification only when all normative requirements remain satisfied.

## 18. Definition of completion for CNS 0.1

CNS 0.1 is complete as a specification package when:
- All 12 logical services and their boundaries are documented.
- The signal, evidence, goal, plan, authorization, command, and outcome contracts are defined.
- Human approval and proposal/execution separation are explicit.
- Failure, degraded-mode, security, resource, audit, and privacy requirements are documented.
- Acceptance gates and open decisions are recorded.
- The document is committed and read back from the official repository.

CNS 0.1 is **not** complete as a running system until implementation, automated tests, integration tests, security review, acceptance evidence, and manager approval exist.

---

**End of CNS Specification 0.1**
