# HAI DAT DOTS — SANDBOX Self-Improvement Guard (Written in DCL 0.2)
# Enforces Master Architecture §3.11 and ADR-004:
# Isolated sandbox branch, bounded quotas, and mandatory manager release gate.

unit self_improve_guard v0.2.0 {
    signal bench_report : evaluation from "hd-dots:service:eval-harness" @internal;
    signal sec_scan     : security   from "hd-dots:service:sec-scanner"  @internal;

    sandbox exp_branch
        branch "sandbox/dcl-optimizer-exp01"
        cpu 4.0
        mem 8192.0
        net isolated
        release_gate manager;

    claim bench_obs := "Candidate optimizer reduced IR lowering latency by 18 percent in sandbox"
        state observed
        from [bench_report]
        conf 0.95;

    claim release_ready := "Candidate optimizer passed deterministic and security checks in sandbox"
        state inferred
        from [bench_obs, sec_scan]
        conf uncalibrated;

    verify release_ready via "independent_sandbox_eval_v1" using [bench_report, sec_scan];

    propose promote_optimizer
        outcome "Release dcl-optimizer-exp01 to staging after manager review"
        when "Manager approval recorded and rollback tag created"
        risk R3
        evidence [release_ready];

    command promote_release
        cap "release.promote.staging"
        on "hd-dots:artifact:dcl-optimizer-exp01"
        risk R3
        approval "hd-dots:approval:MGR-REL-2026-01";

    memory sandbox_log
        class episodic
        scope "scope:sandbox"
        important true
        := "Sandbox experiment dcl-optimizer-exp01 evaluated under isolated net and manager release gate.";
}
