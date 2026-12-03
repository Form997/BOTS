# HAI DAT DOTS — Example DCL 0.1 Cognitive Unit
# Demonstrates epistemic grounding, affect isolation, goal proposal, and governed command staging.

unit thermal_guard v0.1.0 {
    signal rack_temp : telemetry from "hd-dots:node:sensor-rack-01" @internal;
    signal fan_rpm   : telemetry from "hd-dots:node:fan-ctrl-01" @internal;

    claim temp_spike := "Rack 01 temperature exceeded 85C"
        state observed
        from [rack_temp]
        conf 0.92;

    claim overheat_risk := "Rack 01 is at imminent thermal throttle risk"
        state inferred
        from [temp_spike, fan_rpm]
        conf uncalibrated;

    # Computational affect influences priority only; statically forbidden from verify/propose.
    affect urgency := (V=-0.8, R=0.95, I=0.9, N=0.4, S=0.85) on overheat_risk;

    # Explicit verification procedure backed by real sensor evidence.
    verify overheat_risk via "dual_sensor_crosscheck_v1" using [rack_temp, fan_rpm];

    # Goal proposal is separate from command execution.
    propose cool_rack
        outcome "Reduce Rack 01 temperature below 70C"
        when "Rack 01 temperature < 70C for 5 minutes"
        risk R2
        evidence [overheat_risk];

    # Staged command still requires live AuthorizationEngine check before execution.
    command throttle_job
        cap "compute.throttle"
        on "rack-01"
        risk R2
        approval "hd-dots:approval:MGR-2026-001";

    # Record incident in governed episodic memory.
    memory incident_note
        class episodic
        scope "scope:ops"
        important true
        := "Rack 01 crossed 85C; dual-sensor verification confirmed overheat risk.";
}
