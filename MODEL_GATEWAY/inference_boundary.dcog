# HAI DAT DOTS — MODEL_GATEWAY Untrusted Model Output Boundary (Written in DCL 0.2)
# Enforces Foundation Spec §14.2 & §6.4:
# Model outputs are untrusted data, never auto-verified facts or executable authority.

unit inference_boundary v0.2.0 {
    signal model_reply : text from "hd-dots:service:model-gateway" @internal;

    claim raw_model_claim := "External model suggested restarting database node"
        state hypothesized
        from [model_reply]
        conf uncalibrated;

    # Model output alone is insufficient to authorize or verify; abstain until telemetry confirms.
    abstain model_action_abstain
        when "independent_health_telemetry == missing"
        reason "Model output alone cannot verify a claim or authorize infrastructure action (Foundation §6.4, §14.2).";

    memory gateway_boundary_rule
        class procedural
        scope "scope:model_gateway"
        important true
        := "All model gateway responses enter as untrusted data and require independent evidence before verification.";
}
