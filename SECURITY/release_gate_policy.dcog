# HAI DAT DOTS — Release Candidate Gate Policy (Written in DCL 0.3)
# Enforces Foundation Spec §16-17: No release becomes official without passing
# security scan, reproducible DCL build, full test gates, and explicit Manager approval.

unit release_gate_policy v0.3.0 {
    use self_improve_guard as sandbox_guard;
    use durable_backup_policy as backup_guard;

    signal sec_scan_sig  : security   from "hd-dots:service:secret-scanner" @internal;
    signal test_suite    : evaluation from "hd-dots:service:gate-runner"    @internal;
    signal sbom_manifest : integrity  from "hd-dots:service:dcl-builder"    @internal;

    route sbom_to_audit from sbom_manifest to "hd-dots:unit:audit-collector" @internal;

    claim gates_obs := "All Foundation, CNS, Memory, and DCL acceptance gate tests passed with zero secret findings"
        state observed
        from [sec_scan_sig, test_suite]
        conf 1.0;

    claim rc_verified := "Release candidate 0.1.0-rc1 meets development-profile integrity and security gates"
        state inferred
        from [gates_obs, sbom_manifest]
        conf uncalibrated;

    verify rc_verified via "release_gate_verification_v1" using [sec_scan_sig, test_suite, sbom_manifest];

    propose approve_rc_010
        outcome "Submit HAI DAT DOTS 0.1.0-rc1 dossier for Human Manager release decision"
        when "Manager signs release approval and tags immutable release commit"
        risk R3
        evidence [rc_verified];

    abstain block_rc_on_missing_evidence
        when "sec_scan_sig != clean or test_suite != pass"
        reason "Critical security or test gate failure blocks release regardless of aggregate score.";

    guard on_rc_ready when rc_verified is verified then approve_rc_010;

    command publish_rc_tag
        cap "release.tag.publish"
        on "hd-dots:release:0.1.0-rc1"
        risk R3
        approval "hd-dots:approval:MGR-RC-010-APPROVED-2026-12-03";

    memory rc_audit_entry
        class episodic
        scope "scope:release"
        important true
        := "Prepared 0.1.0-rc1 release candidate with verified SBOM and test evidence; awaiting Human Manager sign-off.";
}
