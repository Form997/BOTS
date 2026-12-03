# HAI DAT DOTS — CNS Inter-Unit Orchestrator (Written in DCL 0.3)
# Demonstrates Stage 2 constructs: `use` module imports, classification-safe `route`,
# and conditional epistemic `guard` dispatching only to Proposal or Abstain.

unit cns_orchestrator v0.3.0 {
    use cns_signal_guard as sec_guard;
    use resource_governor as infra_gov;

    signal sec_event  : security  from "hd-dots:node:edge-gateway-04" @confidential;
    signal peer_probe : telemetry from "hd-dots:node:net-monitor-01"  @internal;

    # Route preserves @confidential classification (downgrading to @public is a compile-time DCL-G-11 error).
    route sec_to_audit from sec_event to "hd-dots:unit:audit-collector" @confidential;

    claim breach_obs := "Repeated invalid signatures observed on edge-gateway-04"
        state observed
        from [sec_event]
        conf 0.97;

    claim breach_confirmed := "Edge gateway 04 exhibits verified credential anomaly"
        state inferred
        from [breach_obs, peer_probe]
        conf uncalibrated;

    verify breach_confirmed via "multi_probe_signature_audit_v2" using [sec_event, peer_probe];

    propose escalate_manager
        outcome "Escalate verified credential anomaly to Human Manager for quarantine decision"
        when "Manager decision recorded in audit log"
        risk R3
        evidence [breach_confirmed];

    abstain hold_without_proof
        when "breach_confirmed != verified"
        reason "Do not escalate R3 quarantine if anomaly remains unverified.";

    # Epistemic guards evaluate live E_BANK state on DCVM.
    guard on_verified_breach when breach_confirmed is verified then escalate_manager;
    guard on_unverified_hold when breach_obs is verified then hold_without_proof;

    memory cns_route_log
        class episodic
        scope "scope:cns"
        important true
        := "CNS orchestrator routed confidential security event and evaluated epistemic guards on DCVM.";
}
