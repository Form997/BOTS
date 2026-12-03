# HAI DAT DOTS — Computational Affect Salience Prioritizer (Written in DCL 0.2)
# Enforces Master Architecture §3.9 and FND-006:
# Affect prioritizes attention/proposals only and is structurally isolated from truth verification.

unit salience_prioritizer v0.2.0 {
    signal disk_warn : telemetry from "hd-dots:node:storage-03" @internal;

    claim disk_latency := "Storage node 03 p99 write latency increased 3x over baseline"
        state observed
        from [disk_warn]
        conf 0.88;

    claim degradation_hyp := "Storage node 03 may experience degraded throughput under peak load"
        state hypothesized
        from [disk_latency]
        conf uncalibrated;

    # High arousal/importance prioritizes manager review without changing epistemic state.
    affect disk_salience := (V=-0.6, R=0.85, I=0.9, N=0.7, S=0.8) on degradation_hyp;

    propose inspect_storage
        outcome "Run read-only SMART diagnostics on storage-03"
        when "Diagnostic report archived with provenance"
        risk R1
        evidence [degradation_hyp];

    memory salience_trace
        class affective
        scope "scope:ops"
        important false
        := "Prioritized storage-03 inspection via computational affect (V=-0.6, R=0.85, I=0.9); claim remains hypothesized.";
}
