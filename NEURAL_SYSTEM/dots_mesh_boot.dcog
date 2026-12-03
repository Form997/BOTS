# HAI DAT DOTS — Top-Level Cognitive Mesh Boot Unit (Written in DCL 0.3)
# Links CNS orchestration, security reflexes, PNS enrollment, affect salience, and release gate
# into a single topologically ordered DOTS Cognitive Mesh on DCVM.

unit dots_mesh_boot v0.3.0 {
    use cns_orchestrator as cns;
    use reflex_thermal_cutoff as reflex_sec;
    use pns_node_enrollment as pns;
    use salience_prioritizer as affect_prio;
    use release_gate_policy as rel_gate;

    signal boot_heartbeat : telemetry from "hd-dots:service:mesh-boot" @internal;

    route boot_to_audit from boot_heartbeat to "hd-dots:unit:audit-collector" @internal;

    claim boot_obs := "All linked HAI DAT DOTS cognitive units loaded in topological dependency order"
        state observed
        from [boot_heartbeat]
        conf 1.0;

    claim mesh_ready := "DOTS Cognitive Mesh passed dependency link and integrity verification"
        state inferred
        from [boot_obs]
        conf uncalibrated;

    verify mesh_ready via "dcvm_mesh_boot_check_v1" using [boot_heartbeat, boot_obs];

    propose enter_governed_standby
        outcome "Enter governed standby awaiting authorized signals and manager commands"
        when "All subsystem units halted cleanly and audit hash chain verified"
        risk R1
        evidence [mesh_ready];

    guard on_mesh_ready when mesh_ready is verified then enter_governed_standby;

    memory mesh_boot_record
        class episodic
        scope "scope:cns"
        important true
        := "HAI DAT DOTS Cognitive Mesh booted cleanly across all linked DCL units.";
}
