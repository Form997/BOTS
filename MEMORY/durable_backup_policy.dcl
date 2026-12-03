# HAI DAT DOTS — Durable Storage & Backup Drill Policy (Written in DCL 0.3)
# Enforces ADR-008 & G-FND-10: verifiable SHA-256 backups and manager-approved restore drills.

unit durable_backup_policy v0.3.0 {
    use memory_retention_policy as mem_policy;

    signal backup_digest : integrity from "hd-dots:service:sqlite-backup" @internal;
    signal audit_chain   : audit     from "hd-dots:service:audit-verifier" @internal;

    route backup_to_audit from backup_digest to "hd-dots:unit:audit-collector" @internal;

    claim backup_obs := "SQLite WAL backup completed with verified SHA-256 checksum"
        state observed
        from [backup_digest]
        conf 1.0;

    claim restore_ready := "Backup artifact and audit hash chain are verified for rollback readiness"
        state inferred
        from [backup_obs, audit_chain]
        conf uncalibrated;

    verify restore_ready via "sqlite_restore_drill_v1" using [backup_digest, audit_chain];

    propose schedule_restore_drill
        outcome "Execute non-destructive restore verification drill in staging"
        when "Restored database passes audit verify_integrity and record count matches"
        risk R2
        evidence [restore_ready];

    guard on_backup_verified when restore_ready is verified then schedule_restore_drill;

    memory durable_policy_record
        class procedural
        scope "scope:memory"
        important true
        := "ADR-008: Local-first SQLite WAL persistence requires SHA-256 verified backups and manager-authorized restores.";
}
