# HAI DAT DOTS — INTELLIGENCE Model Registry & Adaptation Gate (Written in DCL 0.2)
# Enforces Master Architecture §3.7:
# No model becomes official solely because it achieves a high benchmark score.

unit model_registry_gate v0.2.0 {
    signal license_audit : compliance from "hd-dots:service:license-checker" @internal;
    signal eval_report   : evaluation from "hd-dots:service:eval-harness"    @internal;

    sandbox model_eval_box
        branch "sandbox/model-candidate-v1"
        cpu 8.0
        mem 32768.0
        net isolated
        release_gate manager;

    claim provenance_obs := "Candidate model weights hash, tokenizer, and Apache-2.0 license verified"
        state observed
        from [license_audit]
        conf 1.0;

    claim candidate_eligible := "Candidate model passed provenance, safety, and reproducible evaluation checks"
        state inferred
        from [provenance_obs, eval_report]
        conf uncalibrated;

    verify candidate_eligible via "model_registry_gate_v1" using [license_audit, eval_report];

    propose register_official_model
        outcome "Promote candidate model to official model registry"
        when "Manager approval recorded and rollback model reference pinned"
        risk R3
        evidence [candidate_eligible];

    command promote_model
        cap "intelligence.model.promote"
        on "hd-dots:model:candidate-v1"
        risk R3
        approval "hd-dots:approval:MGR-MDL-2026-01";

    memory model_provenance
        class semantic
        scope "scope:intelligence"
        important true
        := "Candidate model v1 audited for license, weights hash, and independent evaluation prior to manager review.";
}
