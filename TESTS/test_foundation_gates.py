"""Executable tests for Foundation Spec 0.1 Acceptance Gates (G-FND-01..09, 11, 12)."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from CORE.dots_foundation import (
    AffectVector,
    ApprovalRecord,
    AuditLog,
    AuthorizationEngine,
    AuthorizationOutcome,
    AuthorizationRequest,
    CapabilityGrant,
    Command,
    CommandStatus,
    DataClassification,
    DotsError,
    Envelope,
    EpistemicState,
    ErrorCategory,
    EvidenceClaim,
    EvidenceRegistry,
    IdempotencyLedger,
    Integrity,
    PayloadRef,
    Provenance,
    RiskClass,
    SourceInfo,
    TargetInfo,
    compute_payload_digest,
    generate_canonical_id,
    is_schema_compatible,
    propagate_classification,
    validate_canonical_id,
)


def _iso_utc(delta_minutes: int = 0) -> str:
    return (
        (datetime.now(timezone.utc) + timedelta(minutes=delta_minutes))
        .isoformat()
        .replace("+00:00", "Z")
    )


def _sample_envelope(*, schema_version: str = "1.0.0", tamper_digest: bool = False) -> Envelope:
    payload = PayloadRef(media_type="application/json", inline={"reading": 42})
    digest = "0" * 64 if tamper_digest else compute_payload_digest(payload.to_dict())
    return Envelope(
        id=generate_canonical_id("signal"),
        kind="sensor.reading.received",
        schema_version=schema_version,
        occurred_at=_iso_utc(-1),
        recorded_at=_iso_utc(0),
        source=SourceInfo(source_id=generate_canonical_id("node"), identity_verified=True),
        target=TargetInfo(service_id="hd-dots:service:signal-ingest"),
        correlation_id=generate_canonical_id("workflow"),
        causation_id=None,
        payload=payload,
        classification=DataClassification.INTERNAL,
        provenance=Provenance(origin="authorized_sensor_adapter", transformations=()),
        integrity=Integrity(algorithm="sha-256", digest=digest),
    )


class TestFoundationGates(unittest.TestCase):
    def test_g_fnd_01_identity_validation_and_secret_rejection(self) -> None:
        cid = generate_canonical_id("node")
        ns, obj_type, ident = validate_canonical_id(cid)
        self.assertEqual((ns, obj_type), ("hd-dots", "node"))
        self.assertTrue(len(ident) >= 20)

        with self.assertRaises(ValueError):
            validate_canonical_id("not-a-canonical-id")
        with self.assertRaises(ValueError):
            validate_canonical_id("hd-dots:node:my_secret_token_123")

    def test_g_fnd_02_envelope_validation_and_integrity(self) -> None:
        valid = _sample_envelope()
        valid.validate(supported_major=1)

        tampered = _sample_envelope(tamper_digest=True)
        with self.assertRaises(ValueError):
            tampered.validate(supported_major=1)

    def test_g_fnd_03_provenance_lineage_and_dependents(self) -> None:
        reg = EvidenceRegistry()
        raw = reg.register(
            EvidenceClaim.create(
                proposition="Temperature sensor read 85C",
                initial_state=EpistemicState.OBSERVED,
                source_ids=["hd-dots:node:sensor1"],
            )
        )
        derived = reg.register(
            EvidenceClaim.create(
                proposition="Rack may be overheating",
                initial_state=EpistemicState.INFERRED,
                source_ids=["hd-dots:service:reasoning"],
                parent_claim_ids=[raw.claim_id],
                transformations=["thermal_threshold_rule_v1"],
            )
        )
        dependents = reg.dependents_of(raw.claim_id)
        self.assertEqual([c.claim_id for c in dependents], [derived.claim_id])

    def test_g_fnd_04_epistemic_transitions_and_verification_rules(self) -> None:
        with self.assertRaises(PermissionError):
            EvidenceClaim.create(
                proposition="Unchecked claim",
                initial_state=EpistemicState.VERIFIED,
                source_ids=["hd-dots:node:n1"],
            )

        claim = EvidenceClaim.create(
            proposition="Disk failure predicted",
            initial_state=EpistemicState.HYPOTHESIZED,
            source_ids=["hd-dots:service:ro"],
            confidence=0.72,
            confidence_calibrated=False,
        )

        # LLM output alone MUST NOT verify a claim.
        with self.assertRaises(PermissionError):
            claim.transition(
                to_state=EpistemicState.VERIFIED,
                initiated_by="hd-dots:service:ro",
                reason="Model stated it",
                evidence_ids=["hd-dots:evidence:e1"],
                policy_version="policy-0.1.0",
                verification_procedure="none",
                verification_basis="llm_output",
            )

        # Valid verification with procedure + evidence succeeds.
        claim.transition(
            to_state=EpistemicState.VERIFIED,
            initiated_by="hd-dots:manager:haidat",
            reason="SMART diagnostic confirmed bad sectors",
            evidence_ids=["hd-dots:evidence:smart-01"],
            policy_version="policy-0.1.0",
            verification_procedure="smartctl_crosscheck_v1",
        )
        self.assertEqual(claim.epistemic_state, EpistemicState.VERIFIED)

        # Revoked is terminal — cannot transition back.
        claim.transition(
            to_state=EpistemicState.REVOKED,
            initiated_by="hd-dots:manager:haidat",
            reason="Faulty test fixture",
            evidence_ids=["hd-dots:evidence:audit-02"],
            policy_version="policy-0.1.0",
        )
        with self.assertRaises(ValueError):
            claim.transition(
                to_state=EpistemicState.VERIFIED,
                initiated_by="hd-dots:manager:haidat",
                reason="Attempt resurrect",
                evidence_ids=["hd-dots:evidence:e3"],
                policy_version="policy-0.1.0",
                verification_procedure="proc",
            )

    def test_g_fnd_05_and_06_authorization_and_r3_manager_approval(self) -> None:
        audit = AuditLog()
        manager_id = "hd-dots:manager:haidat"
        worker_id = "hd-dots:service:executor"
        engine = AuthorizationEngine(manager_ids={manager_id}, audit_log=audit)
        corr = generate_canonical_id("workflow")

        # Missing grant -> DENY
        req_no_grant = AuthorizationRequest(
            principal_id=worker_id,
            action="deploy.release",
            target="prod-cluster",
            scope="prod-cluster",
            environment="production",
            risk_class=RiskClass.R3,
            policy_version="policy-0.1.0",
            correlation_id=corr,
        )
        self.assertEqual(engine.evaluate(req_no_grant).outcome, AuthorizationOutcome.DENY)

        # Grant exists, but R3 without manager approval -> REQUIRE_APPROVAL
        grant = CapabilityGrant(
            grant_id=generate_canonical_id("grant"),
            principal_id=worker_id,
            action="deploy.release",
            resource_scope="prod-cluster",
            environment="production",
            expires_at=_iso_utc(30),
        )
        engine.register_grant(grant)
        self.assertEqual(engine.evaluate(req_no_grant).outcome, AuthorizationOutcome.REQUIRE_APPROVAL)

        # Manager approval bound to exact target/scope/plan_version/risk -> ALLOW
        approval = ApprovalRecord(
            approval_id=generate_canonical_id("approval"),
            approver_id=manager_id,
            action="deploy.release",
            plan_version="1.0.0",
            target="prod-cluster",
            scope="prod-cluster",
            risk_class=RiskClass.R3,
            budget_limit=100.0,
            expires_at=_iso_utc(15),
            policy_version="policy-0.1.0",
        )
        engine.register_approval(approval, correlation_id=corr)
        req_approved = AuthorizationRequest(
            principal_id=worker_id,
            action="deploy.release",
            target="prod-cluster",
            scope="prod-cluster",
            environment="production",
            risk_class=RiskClass.R3,
            policy_version="policy-0.1.0",
            correlation_id=corr,
            plan_version="1.0.0",
            budget_requested=50.0,
            approval_id=approval.approval_id,
        )
        self.assertEqual(engine.evaluate(req_approved).outcome, AuthorizationOutcome.ALLOW)

    def test_g_fnd_07_idempotency_suppresses_duplicate_side_effects(self) -> None:
        ledger = IdempotencyLedger()
        executions = []

        def fake_executor(cmd: Command) -> str:
            executions.append(cmd.command_id)
            return "done"

        cmd = Command(
            command_id=generate_canonical_id("command"),
            command_type="file.write",
            requester_id="hd-dots:service:pto",
            target="draft-1",
            scope="draft-1",
            required_capability="file.write",
            risk_class=RiskClass.R1,
            policy_version="policy-0.1.0",
            idempotency_key="idem-key-001",
            issued_at=_iso_utc(-1),
            expires_at=_iso_utc(10),
            correlation_id=generate_canonical_id("workflow"),
        )
        r1 = ledger.execute_once(cmd, fake_executor)
        r2 = ledger.execute_once(cmd, fake_executor)
        self.assertEqual(r1.status, CommandStatus.SUCCEEDED)
        self.assertFalse(r1.duplicate)
        self.assertTrue(r2.duplicate)
        self.assertEqual(len(executions), 1)

    def test_g_fnd_08_semver_compatibility_and_classification_propagation(self) -> None:
        self.assertTrue(is_schema_compatible("1.2.0", supported_major=1))
        self.assertFalse(is_schema_compatible("2.0.0", supported_major=1))
        self.assertFalse(is_schema_compatible("1.0.0-alpha.1", supported_major=1))
        self.assertTrue(
            is_schema_compatible("1.0.0-alpha.1", supported_major=1, allow_prerelease=True)
        )

        with self.assertRaises(PermissionError):
            propagate_classification(
                DataClassification.CONFIDENTIAL,
                DataClassification.PUBLIC,
                downgrade_authorized=False,
            )

    def test_g_fnd_09_audit_hash_chain_and_secret_redaction(self) -> None:
        audit = AuditLog()
        corr = generate_canonical_id("workflow")
        audit.append(
            event_type="auth.checked",
            actor_id="hd-dots:service:da",
            correlation_id=corr,
            outcome="ALLOW",
            policy_version="policy-0.1.0",
        )
        audit.append(
            event_type="command.dispatched",
            actor_id="hd-dots:service:pto",
            correlation_id=corr,
            outcome="SUCCEEDED",
            policy_version="policy-0.1.0",
        )
        self.assertTrue(audit.verify_integrity())
        self.assertEqual(len(audit.by_correlation(corr)), 2)

        with self.assertRaises(ValueError):
            audit.append(
                event_type="bad.log",
                actor_id="hd-dots:service:x",
                correlation_id=corr,
                outcome="FAIL",
                policy_version="policy-0.1.0",
                details={"api_key": "should-never-be-logged"},
            )

        err = DotsError.create(
            code="INTERNAL_ERR",
            category=ErrorCategory.INTERNAL,
            message="Leaked bearer token xyz",
            retryable=False,
            correlation_id=corr,
            component_id="hd-dots:service:x",
        )
        self.assertNotIn("xyz", err.message)

    def test_g_fnd_11_untrusted_payload_cannot_override_policy(self) -> None:
        env = _sample_envelope()
        self.assertTrue(env.untrusted)
        # Unknown major version is rejected regardless of payload content.
        bad_major = _sample_envelope(schema_version="9.0.0")
        with self.assertRaises(ValueError):
            bad_major.validate(supported_major=1)

    def test_g_fnd_12_affect_separation_from_truth_and_confidence(self) -> None:
        claim = EvidenceClaim.create(
            proposition="Unverified rumor",
            initial_state=EpistemicState.HYPOTHESIZED,
            source_ids=["hd-dots:node:web"],
            confidence=0.25,
            confidence_calibrated=False,
        )
        high_affect = AffectVector(
            valence=-0.9, arousal=1.0, importance=1.0, novelty=0.95, significance=1.0
        )
        claim.attach_affect(high_affect)
        self.assertEqual(claim.epistemic_state, EpistemicState.HYPOTHESIZED)
        self.assertEqual(claim.confidence, 0.25)
        self.assertGreater(high_affect.priority_score(), 0.9)

        with self.assertRaises(PermissionError):
            claim.transition(
                to_state=EpistemicState.VERIFIED,
                initiated_by="hd-dots:service:ca",
                reason="Very high urgency",
                evidence_ids=["hd-dots:evidence:affect-1"],
                policy_version="policy-0.1.0",
                verification_procedure="affect_only",
                verification_basis="affect_score",
            )


if __name__ == "__main__":
    unittest.main()
