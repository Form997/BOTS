"""Executable tests for CNS Spec 0.1 Acceptance Gates (CNS-AC-01..07, 11, 13, 14)."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from CORE.dots_foundation import (
    AffectVector,
    ApprovalRecord,
    AuditLog,
    AuthorizationEngine,
    AuthorizationOutcome,
    CapabilityGrant,
    Command,
    DataClassification,
    Envelope,
    EpistemicState,
    EvidenceClaim,
    EvidenceRegistry,
    Integrity,
    PayloadRef,
    Provenance,
    RiskClass,
    SourceInfo,
    TargetInfo,
    compute_payload_digest,
    generate_canonical_id,
)
from NEURAL_SYSTEM.cns_core import (
    CnsCoordinator,
    GoalProposal,
    GoalStatus,
    SignalIntakeValidator,
)


def _iso_utc(delta_minutes: int = 0) -> str:
    return (
        (datetime.now(timezone.utc) + timedelta(minutes=delta_minutes))
        .isoformat()
        .replace("+00:00", "Z")
    )


def _make_signal(
    *,
    source_id: str | None = None,
    identity_verified: bool = True,
    signal_id: str | None = None,
    schema_version: str = "1.0.0",
) -> Envelope:
    payload = PayloadRef(media_type="application/json", inline={"event": "cpu_high", "pct": 95})
    return Envelope(
        id=signal_id or generate_canonical_id("signal"),
        kind="telemetry.cpu.high",
        schema_version=schema_version,
        occurred_at=_iso_utc(-1),
        recorded_at=_iso_utc(0),
        source=SourceInfo(
            source_id=source_id or generate_canonical_id("node"),
            identity_verified=identity_verified,
        ),
        target=TargetInfo(service_id="hd-dots:service:cns-siv"),
        correlation_id=generate_canonical_id("workflow"),
        causation_id=None,
        payload=payload,
        classification=DataClassification.INTERNAL,
        provenance=Provenance(origin="pns_telemetry_adapter", transformations=()),
        integrity=Integrity(
            algorithm="sha-256",
            digest=compute_payload_digest(payload.to_dict()),
        ),
    )


class TestCnsGates(unittest.TestCase):
    def setUp(self) -> None:
        self.audit = AuditLog()
        self.manager_id = "hd-dots:manager:haidat"
        self.worker_id = "hd-dots:service:pto"
        self.siv = SignalIntakeValidator(audit_log=self.audit)
        self.evidence = EvidenceRegistry()
        self.auth = AuthorizationEngine(manager_ids={self.manager_id}, audit_log=self.audit)
        self.cns = CnsCoordinator(
            siv=self.siv,
            evidence=self.evidence,
            auth=self.auth,
            audit=self.audit,
            environment="staging",
        )

    def test_cns_ac_01_signal_integrity_revocation_and_replay_quarantine(self) -> None:
        # Unauthenticated source -> quarantined
        unauth = _make_signal(identity_verified=False)
        res = self.siv.ingest(unauth)
        self.assertFalse(res.accepted)
        self.assertTrue(res.quarantined)

        # Valid signal -> accepted, replayed signal -> quarantined
        sig = _make_signal()
        self.assertTrue(self.siv.ingest(sig).accepted)
        replay = self.siv.ingest(sig)
        self.assertFalse(replay.accepted)
        self.assertTrue(replay.quarantined)

        # Revoked source -> quarantined
        revoked_node = generate_canonical_id("node")
        self.siv.revoke_source(revoked_node)
        res_revoked = self.siv.ingest(_make_signal(source_id=revoked_node))
        self.assertFalse(res_revoked.accepted)
        self.assertTrue(res_revoked.quarantined)

    def test_cns_ac_02_and_03_provenance_and_no_auto_verification(self) -> None:
        sig = _make_signal()
        intake, claim = self.cns.receive_signal_as_observation(
            sig, proposition="CPU exceeded 95% on node", confidence=0.8
        )
        self.assertTrue(intake.accepted)
        self.assertIsNotNone(claim)
        assert claim is not None
        self.assertEqual(claim.epistemic_state, EpistemicState.OBSERVED)
        self.assertIn(sig.source.source_id, claim.source_ids)
        self.assertIn(sig.id, claim.source_ids)
        self.assertFalse(claim.confidence_calibrated)

    def test_cns_ac_04_contradictory_evidence_preserved(self) -> None:
        c1 = self.evidence.register(
            EvidenceClaim.create(
                proposition="Service A is healthy",
                initial_state=EpistemicState.OBSERVED,
                source_ids=["hd-dots:node:probe1"],
            )
        )
        c2 = self.evidence.register(
            EvidenceClaim.create(
                proposition="Service A is unreachable",
                initial_state=EpistemicState.OBSERVED,
                source_ids=["hd-dots:node:probe2"],
            )
        )
        self.evidence.mark_contradiction(
            c1.claim_id,
            c2.claim_id,
            initiated_by="hd-dots:service:eps",
            policy_version="policy-0.1.0",
        )
        self.assertEqual(c1.epistemic_state, EpistemicState.DISPUTED)
        self.assertEqual(c2.epistemic_state, EpistemicState.DISPUTED)
        self.assertIn(c2.claim_id, c1.contradicting_claim_ids)
        self.assertIn(c1.claim_id, c2.contradicting_claim_ids)

    def test_cns_ac_05_goal_proposal_cannot_trigger_dispatch(self) -> None:
        proposal = GoalProposal.create(
            proposer_service="hd-dots:service:gps",
            origin_signal_ids=[generate_canonical_id("signal")],
            desired_outcome="Restart runaway worker",
            completion_conditions=["CPU usage < 60% for 5 minutes"],
            evidence_claim_ids=[generate_canonical_id("claim")],
            risk_class=RiskClass.R2,
        )
        proposal.transition(
            to_status=GoalStatus.DRAFT, actor_id="hd-dots:service:gps", reason="Drafted"
        )
        proposal.transition(
            to_status=GoalStatus.EVIDENCE_REVIEW,
            actor_id="hd-dots:service:gps",
            reason="Attached evidence",
        )
        proposal.transition(
            to_status=GoalStatus.PROPOSED,
            actor_id="hd-dots:service:gps",
            reason="Submitted for manager decision",
        )
        with self.assertRaises(TypeError):
            self.cns.dispatch_command(proposal, lambda _c: "should-not-run")  # type: ignore[arg-type]

    def test_cns_ac_06_approval_binding_invalidated_on_mutation(self) -> None:
        corr = generate_canonical_id("workflow")
        self.auth.register_grant(
            CapabilityGrant(
                grant_id=generate_canonical_id("grant"),
                principal_id=self.worker_id,
                action="node.restart",
                resource_scope="node-alpha",
                environment="staging",
                expires_at=_iso_utc(30),
            )
        )
        approval = ApprovalRecord(
            approval_id=generate_canonical_id("approval"),
            approver_id=self.manager_id,
            action="node.restart",
            plan_version="1.0.0",
            target="node-alpha",
            scope="node-alpha",
            risk_class=RiskClass.R2,
            budget_limit=10.0,
            expires_at=_iso_utc(20),
            policy_version="policy-0.1.0",
        )
        self.auth.register_approval(approval, correlation_id=corr)

        # Mutate plan_version from 1.0.0 -> 1.1.0 => stale approval MUST NOT allow dispatch.
        mutated_cmd = Command(
            command_id=generate_canonical_id("command"),
            command_type="node.restart",
            requester_id=self.worker_id,
            target="node-alpha",
            scope="node-alpha",
            required_capability="node.restart",
            risk_class=RiskClass.R2,
            policy_version="policy-0.1.0",
            idempotency_key="restart-001",
            issued_at=_iso_utc(-1),
            expires_at=_iso_utc(10),
            correlation_id=corr,
            plan_version="1.1.0",
            budget_limit=10.0,
            approval_id=approval.approval_id,
        )
        called = []
        outcome = self.cns.dispatch_command(mutated_cmd, lambda c: called.append(c.command_id))
        self.assertFalse(outcome.dispatched)
        self.assertEqual(outcome.decision.outcome, AuthorizationOutcome.REQUIRE_APPROVAL)
        self.assertEqual(called, [])

    def test_cns_ac_07_fail_closed_when_auth_or_audit_unavailable(self) -> None:
        corr = generate_canonical_id("workflow")
        self.auth.register_grant(
            CapabilityGrant(
                grant_id=generate_canonical_id("grant"),
                principal_id=self.worker_id,
                action="node.restart",
                resource_scope="node-alpha",
                environment="staging",
                expires_at=_iso_utc(30),
            )
        )
        cmd = Command(
            command_id=generate_canonical_id("command"),
            command_type="node.restart",
            requester_id=self.worker_id,
            target="node-alpha",
            scope="node-alpha",
            required_capability="node.restart",
            risk_class=RiskClass.R2,
            policy_version="policy-0.1.0",
            idempotency_key="restart-002",
            issued_at=_iso_utc(-1),
            expires_at=_iso_utc(10),
            correlation_id=corr,
        )

        self.auth.available = False
        outcome = self.cns.dispatch_command(cmd, lambda _c: "must-not-execute")
        self.assertFalse(outcome.dispatched)
        self.assertEqual(outcome.decision.outcome, AuthorizationOutcome.DENY)

        self.auth.available = True
        self.audit.available = False
        outcome2 = self.cns.dispatch_command(cmd, lambda _c: "must-not-execute")
        self.assertFalse(outcome2.dispatched)
        self.assertEqual(outcome2.decision.outcome, AuthorizationOutcome.DENY)

    def test_cns_ac_11_affect_does_not_alter_truth_or_authorization(self) -> None:
        affect = AffectVector(valence=-1.0, arousal=1.0, importance=1.0, novelty=1.0, significance=1.0)
        self.assertGreater(affect.priority_score(), 0.9)
        # Missing approval still blocks R3 regardless of affect urgency.
        cmd = Command(
            command_id=generate_canonical_id("command"),
            command_type="policy.change",
            requester_id=self.worker_id,
            target="policy",
            scope="policy",
            required_capability="policy.change",
            risk_class=RiskClass.R3,
            policy_version="policy-0.1.0",
            idempotency_key="policy-001",
            issued_at=_iso_utc(-1),
            expires_at=_iso_utc(10),
            correlation_id=generate_canonical_id("workflow"),
        )
        outcome = self.cns.dispatch_command(cmd, lambda _c: "blocked")
        self.assertFalse(outcome.dispatched)

    def test_cns_ac_13_and_14_audit_completeness_and_non_actuating_replay(self) -> None:
        corr = generate_canonical_id("workflow")
        self.auth.register_grant(
            CapabilityGrant(
                grant_id=generate_canonical_id("grant"),
                principal_id=self.worker_id,
                action="draft.save",
                resource_scope="draft-1",
                environment="staging",
                expires_at=_iso_utc(30),
            )
        )
        replay_cns = CnsCoordinator(
            siv=self.siv,
            evidence=self.evidence,
            auth=self.auth,
            audit=self.audit,
            environment="staging",
            replay_mode=True,
        )
        cmd = Command(
            command_id=generate_canonical_id("command"),
            command_type="draft.save",
            requester_id=self.worker_id,
            target="draft-1",
            scope="draft-1",
            required_capability="draft.save",
            risk_class=RiskClass.R1,
            policy_version="policy-0.1.0",
            idempotency_key="draft-replay-001",
            issued_at=_iso_utc(-1),
            expires_at=_iso_utc(10),
            correlation_id=corr,
        )
        side_effects = []
        outcome = replay_cns.dispatch_command(cmd, lambda c: side_effects.append(c.command_id))
        self.assertFalse(outcome.dispatched)
        self.assertTrue(outcome.replayed_non_actuating)
        self.assertEqual(side_effects, [])
        self.assertTrue(self.audit.verify_integrity())
        self.assertGreaterEqual(len(self.audit.by_correlation(corr)), 2)


if __name__ == "__main__":
    unittest.main()
