# HAI DAT DOTS — SECURITY Bounded Safety Reflex & Epistemic Abstention (Written in DCL 0.2)
# Enforces Master Architecture §3.5 (R4 bounded reflex) and CNS §7.5 (explicit abstention).

unit reflex_thermal_cutoff v0.2.0 {
    signal gpu_temp : telemetry from "hd-dots:node:gpu-rig-02" @internal;

    # Preapproved bounded R4 reflex: stops runaway compute job when thermal ceiling is exceeded.
    # Cannot modify policy, elevate privileges, or disable audit (enforced by DCL-G-08).
    reflex thermal_cutoff
        on "gpu_temp_celsius > 92.0"
        limit 92.0
        cap "compute.job.stop"
        risk R4;

    claim high_temp_obs := "GPU rig 02 reported temperature 94.5C"
        state observed
        from [gpu_temp]
        conf 0.99;

    # Without a secondary hardware fault sensor, DOTS MUST abstain from diagnosing hardware failure.
    abstain hardware_fault_diag
        when "secondary_fan_tachometer_signal == missing"
        reason "Insufficient evidence to distinguish fan failure from ambient heat spike.";

    memory reflex_audit_note
        class episodic
        scope "scope:security"
        important true
        := "Bounded R4 thermal_cutoff reflex registered; hardware fault diagnosis abstained pending secondary telemetry.";
}
