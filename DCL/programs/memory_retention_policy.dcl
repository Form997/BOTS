# DCL 0.2 Program: Governed Memory Retention Policy Check
# Records a verified procedural rule into important long-term memory.

unit memory_retention_policy v0.2.0 {
    signal policy_doc : document from "hd-dots:manager:haidat" @internal;

    claim policy_obs := "Received ADR-002 memory governance policy from manager"
        state observed
        from [policy_doc]
        conf 1.0;

    claim retention_rule := "Important long-term memories must never be autonomously purged"
        state inferred
        from [policy_obs]
        conf 1.0;

    verify retention_rule via "adr_002_governance_attestation" using [policy_doc, policy_obs];

    memory adr_002_rule
        class procedural
        scope "scope:governance"
        important true
        := "ADR-002: Long-term memory accumulates; important memories require manager-governed lifecycle.";
}
