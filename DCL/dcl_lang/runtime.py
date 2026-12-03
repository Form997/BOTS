"""Deterministic DCL Runtime & CNS/Memory Bridge (DCL-AC-06)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional

from CORE.dots_foundation import (
    AffectVector,
    AuditLog,
    Command,
    DataClassification,
    EpistemicState,
    EvidenceClaim,
    EvidenceRegistry,
    RiskClass,
    generate_canonical_id,
)
from MEMORY.dots_memory import MemoryClass, MemoryRecord, MemoryStore
from NEURAL_SYSTEM.cns_core import GoalProposal, GoalStatus

from .ir import CognitiveIR, lower_to_ir
from .parser import parse_dcl


def _iso_utc(delta_minutes: int = 0) -> str:
    return (
        (datetime.now(timezone.utc) + timedelta(minutes=delta_minutes))
        .isoformat()
        .replace("+00:00", "Z")
    )


@dataclass
class DclExecutionContext:
    """Outputs produced by executing a validated DCL unit against DOTS services."""

    unit_name: str
    ir_digest: str
    correlation_id: str
    signals: Dict[str, str] = field(default_factory=dict)
    claims: Dict[str, EvidenceClaim] = field(default_factory=dict)
    affects: Dict[str, AffectVector] = field(default_factory=dict)
    proposals: Dict[str, GoalProposal] = field(default_factory=dict)
    staged_commands: Dict[str, Command] = field(default_factory=dict)
    memories: Dict[str, MemoryRecord] = field(default_factory=dict)


class DclRuntime:
    """Executes DCL Cognitive IR deterministically against Foundation, CNS, and Memory."""

    ACTOR_ID = "hd-dots:service:dcl-runtime"

    def __init__(
        self,
        *,
        evidence: EvidenceRegistry,
        memory: MemoryStore,
        audit: AuditLog,
        policy_version: str = "policy-0.1.0",
    ) -> None:
        self.evidence = evidence
        self.memory = memory
        self.audit = audit
        self.policy_version = policy_version

    def compile_and_run(
        self,
        source: str,
        *,
        correlation_id: Optional[str] = None,
    ) -> DclExecutionContext:
        unit = parse_dcl(source)
        ir = lower_to_ir(unit)
        return self.execute_ir(ir, correlation_id=correlation_id)

    def execute_ir(
        self,
        ir: CognitiveIR,
        *,
        correlation_id: Optional[str] = None,
    ) -> DclExecutionContext:
        corr = correlation_id or generate_canonical_id("workflow")
        ctx = DclExecutionContext(
            unit_name=ir.unit_name,
            ir_digest=ir.ir_digest,
            correlation_id=corr,
        )

        for inst in ir.instructions:
            op = inst.opcode
            args = inst.args

            if op == "REGISTER_SIGNAL":
                ctx.signals[args["name"]] = args["source_id"]

            elif op == "CREATE_CLAIM":
                resolved_sources = [
                    ctx.signals[s] if s in ctx.signals else ctx.claims[s].claim_id
                    for s in args["sources"]
                ]
                parent_claims = [
                    ctx.claims[s].claim_id for s in args["sources"] if s in ctx.claims
                ]
                claim = EvidenceClaim.create(
                    proposition=args["proposition"],
                    initial_state=EpistemicState(args["epistemic_state"]),
                    source_ids=resolved_sources,
                    confidence=args["confidence"],
                    confidence_calibrated=False,
                    parent_claim_ids=parent_claims,
                    transformations=[f"dcl:{ir.unit_name}:{ir.unit_version}"],
                )
                self.evidence.register(claim)
                ctx.claims[args["name"]] = claim

            elif op == "ATTACH_AFFECT":
                comp = args["components"]
                vec = AffectVector(
                    valence=comp.get("V"),
                    arousal=comp.get("R"),
                    importance=comp.get("I"),
                    novelty=comp.get("N"),
                    significance=comp.get("S"),
                    source=f"dcl:{ir.unit_name}",
                )
                ctx.affects[args["name"]] = vec
                if args["target"] in ctx.claims:
                    ctx.claims[args["target"]].attach_affect(vec)

            elif op == "VERIFY_CLAIM":
                claim = ctx.claims[args["claim_name"]]
                ev_ids = [
                    ctx.signals[e] if e in ctx.signals else ctx.claims[e].claim_id
                    for e in args["evidence_names"]
                ]
                claim.transition(
                    to_state=EpistemicState.VERIFIED,
                    initiated_by=self.ACTOR_ID,
                    reason=f"Verified by DCL unit '{ir.unit_name}'",
                    evidence_ids=ev_ids,
                    policy_version=self.policy_version,
                    verification_procedure=args["procedure"],
                )

            elif op == "PROPOSE_GOAL":
                ev_claim_ids = [ctx.claims[e].claim_id for e in args["evidence_names"]]
                proposal = GoalProposal.create(
                    proposer_service=self.ACTOR_ID,
                    origin_signal_ids=list(ctx.signals.values()) or [generate_canonical_id("signal")],
                    desired_outcome=args["outcome"],
                    completion_conditions=[args["when_condition"]],
                    evidence_claim_ids=ev_claim_ids,
                    risk_class=RiskClass(args["risk_class"]),
                )
                proposal.transition(
                    to_status=GoalStatus.DRAFT, actor_id=self.ACTOR_ID, reason="DCL proposal drafted"
                )
                proposal.transition(
                    to_status=GoalStatus.EVIDENCE_REVIEW,
                    actor_id=self.ACTOR_ID,
                    reason="Evidence claims linked",
                )
                proposal.transition(
                    to_status=GoalStatus.PROPOSED,
                    actor_id=self.ACTOR_ID,
                    reason="Awaiting manager authorization",
                )
                ctx.proposals[args["goal_name"]] = proposal

            elif op == "STAGE_COMMAND":
                # Staging a command NEVER bypasses AuthorizationEngine; caller must dispatch via CNS.
                cmd = Command(
                    command_id=generate_canonical_id("command"),
                    command_type=args["capability"],
                    requester_id=self.ACTOR_ID,
                    target=args["target"],
                    scope=args["target"],
                    required_capability=args["capability"],
                    risk_class=RiskClass(args["risk_class"]),
                    policy_version=self.policy_version,
                    idempotency_key=f"dcl:{ir.unit_name}:{args['command_name']}:{ir.ir_digest[:12]}",
                    issued_at=_iso_utc(0),
                    expires_at=_iso_utc(15),
                    correlation_id=corr,
                    approval_id=args["approval_ref"],
                )
                ctx.staged_commands[args["command_name"]] = cmd

            elif op == "INGEST_MEMORY":
                rec = MemoryRecord(
                    memory_id=generate_canonical_id("memory"),
                    memory_class=MemoryClass(args["memory_class"]),
                    content=args["content"],
                    source_id=self.ACTOR_ID,
                    owner_scope=args["scope"],
                    allowed_scopes=set(),
                    classification=DataClassification.INTERNAL,
                    epistemic_state=EpistemicState.OBSERVED,
                    important=bool(args["important"]),
                )
                self.memory.ingest(rec, correlation_id=corr)
                ctx.memories[args["name"]] = rec

        if self.audit.available:
            self.audit.append(
                event_type="dcl.unit.executed",
                actor_id=self.ACTOR_ID,
                correlation_id=corr,
                target_id=f"hd-dots:dcl:{ir.unit_name}",
                outcome="EXECUTED",
                policy_version=self.policy_version,
                details={"ir_digest": ir.ir_digest, "instructions": len(ir.instructions)},
            )
        return ctx
