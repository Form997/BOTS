"""HAI DAT DOTS — INTEGRATION 0.1 Unified 8-Step Cognitive & Governance Loop (INTEGRATION_SPEC_0.1).

Unifies all six roadmap stages into a single end-to-end audited flow:
  1. Signal (PNS 0.1 PnsGateway)
  2. Perception (PERCEPTION 0.1 MultimodalPerceptionPipeline)
  3. Memory (MEMORY 0.2 SqliteMemoryStore WAL)
  4. Reasoning (REASONING 0.1 ReasoningEngine — conclude or self-aware abstain)
  5. Proposal (Stage command on GovernedApprovalBoard)
  6. Manager Approval (GOVERNANCE & SECURITY 0.2 — TOTP MFA for R3 + payload binding)
  7. Execution (PNS 0.1 PnsGateway idempotent dispatch)
  8. Post-Execution Verification & SHA-256 Audit Chain Integrity
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Set

from CORE.dots_foundation import (
    DataClassification,
    EpistemicState,
    EvidenceRegistry,
    RiskClass,
    generate_canonical_id,
)
from INTELLIGENCE.reasoning_core import ReasoningEngine, ReasoningOutcome, ReasoningTrace
from MEMORY.dots_memory import MemoryClass, MemoryRecord, SqliteAuditLog, SqliteMemoryStore
from NEURAL_SYSTEM.perception_core import MultimodalPerceptionPipeline, PerceptRecord
from NEURAL_SYSTEM.pns_core import PnsCommandResult, PnsGateway, PnsInputFrame, PnsOutputCommand
from SECURITY.security_core import (
    ArtifactSigner,
    GovernedApprovalBoard,
    InternalPkiAuthority,
    StagedBoardCommand,
    TotpMfaProvider,
)


@dataclass(frozen=True)
class SenseToProposeResult:
    percept: PerceptRecord
    memory_id: str
    reasoning: ReasoningTrace
    staged_command: Optional[StagedBoardCommand]


@dataclass(frozen=True)
class ExecuteAndVerifyResult:
    executed: bool
    command_result: Optional[PnsCommandResult]
    verification_passed: bool
    verification_memory_id: Optional[str]
    audit_integrity_ok: bool
    reason: str


class DotsUnifiedSystem:
    """Single unified runtime wiring PNS 0.1, PERCEPTION 0.1, MEMORY 0.2, REASONING 0.1, and SECURITY 0.2."""

    def __init__(
        self,
        *,
        db_path: str | Path,
        manager_ids: Set[str],
        policy_version: str = "0.1.0",
    ) -> None:
        self.db_path = Path(db_path)
        self.manager_ids = set(manager_ids)
        self.policy_version = policy_version

        self.audit = SqliteAuditLog(self.db_path)
        self.memory = SqliteMemoryStore(
            self.db_path, manager_ids=self.manager_ids, audit_log=self.audit, policy_version=policy_version
        )
        self.evidence = EvidenceRegistry()
        self.pns = PnsGateway(manager_ids=self.manager_ids, audit_log=self.audit, policy_version=policy_version)
        self.perception = MultimodalPerceptionPipeline(
            evidence=self.evidence, audit_log=self.audit, policy_version=policy_version
        )
        self.reasoning = ReasoningEngine(
            evidence=self.evidence, memory=self.memory, audit_log=self.audit, policy_version=policy_version
        )
        self.mfa = TotpMfaProvider()
        self.pki = InternalPkiAuthority(audit_log=self.audit, policy_version=policy_version)
        self.signer = ArtifactSigner()
        self.approval_board = GovernedApprovalBoard(
            manager_ids=self.manager_ids, mfa=self.mfa, audit_log=self.audit, policy_version=policy_version
        )

    def close(self) -> None:
        self.memory.close()
        self.audit.close()

    def run_sense_to_propose(
        self,
        *,
        frame: PnsInputFrame,
        question: str,
        proposed_action: str,
        proposed_capability: str,
        proposed_risk: RiskClass,
        proposed_payload: Dict[str, Any],
        corroborating_evidence_id: Optional[str] = None,
        require_verified: bool = True,
        memory_scope: str = "scope:integration",
    ) -> SenseToProposeResult:
        """Execute Steps 1 -> 5: Signal -> Perception -> Memory -> Reasoning -> Proposal."""
        corr = generate_canonical_id("corr")

        # Step 1: Receive signal through PNS 0.1
        pns_obs = self.pns.ingest_input(frame)

        # Step 2: Normalize via PERCEPTION 0.1 with provenance & SHA-256
        if frame.modality == "sensor":
            percept = self.perception.ingest_sensor(
                metric=str(pns_obs["payload"].get("metric", "signal")),
                value=float(pns_obs["payload"].get("value", 0.0)),
                unit=str(pns_obs["payload"].get("unit", "")),
                source_id=frame.node_id,
                classification=frame.classification,
            )
        else:
            percept = self.perception.ingest_text(
                str(pns_obs["payload"].get("text", pns_obs["payload"])),
                source_id=frame.node_id,
                classification=frame.classification,
            )

        if corroborating_evidence_id:
            self.perception.verify_percept(
                percept.percept_id,
                verifier_id="hd-dots:service:integration-01",
                supporting_evidence_ids=[corroborating_evidence_id],
                verification_method="integration_corroboration",
            )

        # Step 3: Persist observation durably in MEMORY 0.2 (SQLite WAL)
        mem_rec = MemoryRecord(
            memory_id=generate_canonical_id("mem"),
            memory_class=MemoryClass.EPISODIC,
            content=f"Perceived [{percept.modality.value}] {percept.summary} (sha256={percept.content_sha256[:12]})",
            source_id=frame.node_id,
            owner_scope=memory_scope,
            allowed_scopes={memory_scope, "scope:cns"},
            classification=frame.classification,
            epistemic_state=percept.epistemic_state,
            important=False,
            confidence=0.95,
        )
        self.memory.ingest(mem_rec, correlation_id=corr)

        # Step 4: Reason over evidence + durable memory (may ABSTAIN safely!)
        trace = self.reasoning.reason(
            question,
            claim_ids=[percept.claim_id],
            memory_scope=memory_scope,
            min_evidence=1,
            require_verified=require_verified,
        )

        # Step 5: Stage proposal ONLY if reasoning concluded (never auto-executes!)
        staged: Optional[StagedBoardCommand] = None
        if trace.outcome == ReasoningOutcome.CONCLUDED:
            staged = self.approval_board.stage_command(
                action=proposed_action,
                target=frame.node_id,
                risk_class=proposed_risk,
                payload={
                    "capability": proposed_capability,
                    "conclusion_claim_id": trace.conclusion_claim_id,
                    **proposed_payload,
                },
            )

        return SenseToProposeResult(
            percept=percept,
            memory_id=mem_rec.memory_id,
            reasoning=trace,
            staged_command=staged,
        )

    def approve_staged_command(
        self,
        command_id: str,
        *,
        manager_id: str,
        mfa_code: Optional[str] = None,
        timestamp: Optional[float] = None,
    ) -> StagedBoardCommand:
        """Step 6: Explicit Human Manager approval (TOTP MFA mandatory for R3)."""
        return self.approval_board.approve_command(
            command_id,
            manager_id=manager_id,
            mfa_code=mfa_code,
            timestamp=timestamp,
        )

    def execute_and_verify(
        self,
        command_id: str,
        *,
        executor: Callable[[PnsOutputCommand], Any],
        post_check: Callable[[Any], bool],
        memory_scope: str = "scope:integration",
    ) -> ExecuteAndVerifyResult:
        """Execute Steps 7 -> 8: Governed PNS Dispatch -> Post-Execution Verification -> Audit Check."""
        ok, reason = self.approval_board.can_execute(command_id)
        if not ok:
            return ExecuteAndVerifyResult(
                executed=False,
                command_result=None,
                verification_passed=False,
                verification_memory_id=None,
                audit_integrity_ok=self.audit.verify_integrity(),
                reason=reason,
            )

        staged = self.approval_board._commands[command_id]
        pns_cmd = PnsOutputCommand(
            node_id=staged.target,
            capability=str(staged.payload["capability"]),
            risk_class=staged.risk_class,
            payload=dict(staged.payload),
            idempotency_key=f"idem:{staged.command_id}",
            approval_id=staged.approval_id,
            command_id=staged.command_id,
        )

        # Step 7: Execute through PNS 0.1
        cmd_res = self.pns.dispatch_command(pns_cmd, executor)
        if not cmd_res.executed:
            return ExecuteAndVerifyResult(
                executed=False,
                command_result=cmd_res,
                verification_passed=False,
                verification_memory_id=None,
                audit_integrity_ok=self.audit.verify_integrity(),
                reason=cmd_res.reason,
            )

        # Step 8: Verify outcome, persist outcome memory, and verify SHA-256 audit chain
        verified = bool(post_check(cmd_res.output))
        out_mem = MemoryRecord(
            memory_id=generate_canonical_id("mem"),
            memory_class=MemoryClass.EPISODIC,
            content=f"Executed {staged.action} -> output={cmd_res.output} | verified={verified}",
            source_id="hd-dots:service:integration-01",
            owner_scope=memory_scope,
            allowed_scopes={memory_scope, "scope:cns"},
            classification=DataClassification.INTERNAL,
            epistemic_state=EpistemicState.OBSERVED,
            important=True,
            confidence=1.0,
        )
        self.memory.ingest(out_mem, correlation_id=generate_canonical_id("corr"))

        audit_ok = self.audit.verify_integrity()
        self.audit.append(
            event_type="integration.post_execution.verified",
            actor_id="hd-dots:service:integration-01",
            correlation_id=generate_canonical_id("corr"),
            target_id=command_id,
            outcome="VERIFIED_OK" if (verified and audit_ok) else "VERIFICATION_FAILED",
            policy_version=self.policy_version,
            details={"verification_passed": verified, "audit_integrity_ok": audit_ok},
        )
        return ExecuteAndVerifyResult(
            executed=True,
            command_result=cmd_res,
            verification_passed=verified,
            verification_memory_id=out_mem.memory_id,
            audit_integrity_ok=self.audit.verify_integrity(),
            reason="VERIFIED_OK" if verified else "POST_CHECK_FAILED",
        )
