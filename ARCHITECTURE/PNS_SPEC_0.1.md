# HAI ĐẤT DOTS — Peripheral Nervous System Specification (`PNS_SPEC_0.1`)

- **Version:** `0.1.0`
- **Status:** `SPECIFIED` + `IMPLEMENTED` (Development / Local-First Edge reference)
- **Depends On:** `MASTER_ARCHITECTURE_0.1.md`, `FOUNDATION_SPEC_0.1.md`, `CNS_SPEC_0.1.md`, `DCL 3.0.0`
- **DCL Reference Module:** `NEURAL_SYSTEM/pns_protocol_0_1.dcog`

---

## 1. Purpose & Boundary

The Peripheral Nervous System (**PNS**) is the strictly governed boundary between the DOTS Central Nervous System (**CNS / DCVM**) and external devices, sensors, UIs, microphones, cameras, and actuators.

Core invariants:
1. **Least Privilege & Explicit Activation:** Newly enrolled nodes start in `PENDING` state and cannot emit trusted inputs or receive commands until explicitly activated by the Human Manager.
2. **No Always-On Camera/Microphone (Governance Principle #6):** Sensor capabilities `sensor.camera` and `sensor.microphone` are **denied by default** unless explicitly granted by the Human Manager with visible status.
3. **Replay Protection:** Every `PnsInputFrame` carries a unique `(node_id, nonce)` pair; duplicate nonces are quarantined and rejected.
4. **Command Authorization & Idempotency:** Every `PnsOutputCommand` is checked against the node's granted capabilities, risk class (`R0..R4`), `approval_id` (mandatory for `R3`), and `idempotency_key`.
5. **Immediate Revocation & Fail-Closed:** Revoking a node or triggering `emergency_stop()` immediately blocks all further inputs and commands, recording an immutable SHA-256 audit entry.

## 2. Node Trust Lifecycle

```text
PENDING ──(Manager activate)──► ACTIVE ──(anomaly)──► QUARANTINED
   │                              │                        │
   └──────────────(Manager revoke)┴────────────────────────┴──► REVOKED (terminal)
```

## 3. Protocol Contracts

- **`PnsNodeDescriptor`:** `node_id`, `node_class`, `declared_capabilities`, `granted_capabilities`, `trust_status`, `classification_ceiling`.
- **`PnsInputFrame`:** `frame_id`, `node_id`, `modality`, `payload`, `classification`, `nonce`, `occurred_at` → ingested into CNS as `EpistemicState.OBSERVED` (never auto-verified).
- **`PnsOutputCommand`:** `command_id`, `node_id`, `capability`, `risk_class`, `payload`, `idempotency_key`, `approval_id`.
- **`PnsGateway`:** Authoritative runtime router enforcing enrollment, replay protection, sensor privacy, command authorization, revocation, and audit logging.
