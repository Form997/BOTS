# HAI DAT DOTS — INFRASTRUCTURE Resource & Budget Governor (Written in DCL 0.2)
# Enforces Master Architecture §3.10: bounded compute, storage, network, and spend governance.

unit resource_governor v0.2.0 {
    signal cluster_metrics : telemetry from "hd-dots:node:infra-monitor-01" @internal;
    signal billing_meter   : telemetry from "hd-dots:service:budget-meter"   @confidential;

    claim budget_obs := "Monthly compute spend reached 82 percent of approved ceiling"
        state observed
        from [billing_meter]
        conf 1.0;

    claim overrun_risk := "Unbounded training jobs could exceed approved monthly budget"
        state inferred
        from [budget_obs, cluster_metrics]
        conf uncalibrated;

    affect budget_urgency := (V=-0.7, R=0.8, I=0.95, N=0.3, S=0.9) on overrun_risk;

    verify overrun_risk via "budget_projection_check_v1" using [billing_meter, cluster_metrics];

    propose cap_nonessential_jobs
        outcome "Throttle non-critical batch workloads until next billing cycle or manager budget increase"
        when "Projected monthly spend <= 95 percent of approved ceiling"
        risk R2
        evidence [overrun_risk];

    command enforce_quota
        cap "infra.quota.apply"
        on "hd-dots:cluster:compute-pool-01"
        risk R2
        approval "hd-dots:approval:MGR-INFRA-2026-01";

    memory infra_budget_note
        class procedural
        scope "scope:infrastructure"
        important true
        := "Infrastructure operates strictly within approved budgets; spend increases require manager approval.";
}
