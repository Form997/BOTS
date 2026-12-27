"""DCVM — DOTS Cognitive Virtual Machine executing `.dcb` binary bytecode.

Architectural isolation inside the VM:
  - E_BANK: Epistemic & Evidence registers (signals, claims)
  - A_BANK: Computational Affect registers (V, R, I, N, S) — physically isolated from E_BANK
  - G_BANK: Governance registers (proposals, staged commands)
  - M_BANK: Memory registers

OP_VER_CLM can ONLY read evidence handles from E_BANK; it cannot address A_BANK.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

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

from .bytecode import DclBytecodeError, DclOpcode, decode_dcb, validate_decoded_program
from .validator import DclGovernanceError


def _iso_utc(delta_minutes: int = 0) -> str:
    return (
        (datetime.now(timezone.utc) + timedelta(minutes=delta_minutes))
        .isoformat()
        .replace("+00:00", "Z")
    )


class DclVmTrap(RuntimeError):
    """Raised when DCVM traps a governance, epistemic, or register-bank violation."""


@dataclass
class VmRegisterBanks:
    """Physically separated cognitive register banks inside DCVM."""

    e_bank_signals: Dict[str, str] = field(default_factory=dict)
    e_bank_claims: Dict[str, EvidenceClaim] = field(default_factory=dict)
    a_bank_affects: Dict[str, AffectVector] = field(default_factory=dict)
    g_bank_proposals: Dict[str, GoalProposal] = field(default_factory=dict)
    g_bank_commands: Dict[str, Command] = field(default_factory=dict)
    g_bank_reflexes: Dict[str, Dict[str, object]] = field(default_factory=dict)
    g_bank_sandboxes: Dict[str, Dict[str, object]] = field(default_factory=dict)
    g_bank_nodes: Dict[str, Dict[str, object]] = field(default_factory=dict)
    g_bank_imports: Dict[str, str] = field(default_factory=dict)
    g_bank_routes: Dict[str, Dict[str, str]] = field(default_factory=dict)
    g_bank_guards: Dict[str, Dict[str, object]] = field(default_factory=dict)
    g_bank_agents: Dict[str, Dict[str, object]] = field(default_factory=dict)
    g_bank_delegations: Dict[str, Dict[str, object]] = field(default_factory=dict)
    g_bank_plans: Dict[str, Dict[str, object]] = field(default_factory=dict)
    g_bank_revocations: Dict[str, Dict[str, object]] = field(default_factory=dict)
    a_bank_reflections: Dict[str, Dict[str, object]] = field(default_factory=dict)
    e_bank_disputes: Dict[str, Dict[str, str]] = field(default_factory=dict)
    e_bank_abstentions: Dict[str, Dict[str, str]] = field(default_factory=dict)
    m_bank_memories: Dict[str, MemoryRecord] = field(default_factory=dict)
    m_bank_recalls: Dict[str, List[str]] = field(default_factory=dict)


@dataclass(frozen=True)
class VmTraceStep:
    pc: int
    opcode: str
    summary: str


@dataclass(frozen=True)
class VmExecutionReport:
    unit_name: str
    unit_version: str
    dcb_sha256: str
    instructions_executed: int
    halted_cleanly: bool
    correlation_id: str
    banks: VmRegisterBanks
    trace: Tuple[VmTraceStep, ...] = field(default_factory=tuple)


class DclVirtualMachine:
    """Executes sealed `.dcb` bytecode directly against DOTS Foundation/CNS/Memory services."""

    VM_ACTOR_ID = "hd-dots:vm:dcvm-2.0"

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

    def execute_dcb(
        self,
        bytecode: bytes,
        *,
        correlation_id: Optional[str] = None,
        trace: bool = False,
    ) -> VmExecutionReport:
        decoded = decode_dcb(bytecode)
        try:
            validate_decoded_program(decoded)
        except DclGovernanceError as exc:
            raise DclVmTrap(f"DCVM admission rejected: {exc}") from exc
        corr = correlation_id or generate_canonical_id("workflow")
        banks = VmRegisterBanks()
        executed = 0
        halted = False
        trace_steps: List[VmTraceStep] = []

        for pc, (op, const_idx) in enumerate(decoded.instructions):
            arg = decoded.constants[const_idx]
            executed += 1

            if op == DclOpcode.OP_REG_SIG:
                banks.e_bank_signals[arg["name"]] = arg["source_id"]

            elif op == DclOpcode.OP_NEW_CLM:
                if arg["epistemic_state"] == "verified":
                    raise DclVmTrap("VM Trap: OP_NEW_CLM forbids direct VERIFIED state.")
                resolved = []
                parents = []
                for src in arg["sources"]:
                    if src in banks.e_bank_signals:
                        resolved.append(banks.e_bank_signals[src])
                    elif src in banks.e_bank_claims:
                        cid = banks.e_bank_claims[src].claim_id
                        resolved.append(cid)
                        parents.append(cid)
                    else:
                        raise DclVmTrap(f"VM Trap: source '{src}' not found in E_BANK.")
                claim = EvidenceClaim.create(
                    proposition=arg["proposition"],
                    initial_state=EpistemicState(arg["epistemic_state"]),
                    source_ids=resolved,
                    confidence=arg["confidence"],
                    confidence_calibrated=False,
                    parent_claim_ids=parents,
                    transformations=[f"dcvm:{decoded.unit_name}:{decoded.unit_version}"],
                )
                self.evidence.register(claim)
                banks.e_bank_claims[arg["name"]] = claim

            elif op == DclOpcode.OP_SET_AFF:
                comp = arg["components"]
                vec = AffectVector(
                    valence=comp.get("V"),
                    arousal=comp.get("R"),
                    importance=comp.get("I"),
                    novelty=comp.get("N"),
                    significance=comp.get("S"),
                    source=f"dcvm:{decoded.unit_name}",
                )
                banks.a_bank_affects[arg["name"]] = vec
                if arg["target"] in banks.e_bank_claims:
                    banks.e_bank_claims[arg["target"]].attach_affect(vec)

            elif op == DclOpcode.OP_VER_CLM:
                # Hardware-style register-bank boundary: OP_VER_CLM reads ONLY E_BANK.
                claim = banks.e_bank_claims.get(arg["claim_name"])
                if claim is None:
                    raise DclVmTrap(f"VM Trap: claim '{arg['claim_name']}' not in E_BANK.")
                ev_ids = []
                for ev in arg["evidence_names"]:
                    if ev in banks.a_bank_affects:
                        raise DclVmTrap(
                            f"VM Trap: A_BANK affect register '{ev}' cannot address OP_VER_CLM."
                        )
                    if ev in banks.e_bank_signals:
                        ev_ids.append(banks.e_bank_signals[ev])
                    elif ev in banks.e_bank_claims:
                        ev_ids.append(banks.e_bank_claims[ev].claim_id)
                    else:
                        raise DclVmTrap(f"VM Trap: evidence '{ev}' not in E_BANK.")
                claim.transition(
                    to_state=EpistemicState.VERIFIED,
                    initiated_by=self.VM_ACTOR_ID,
                    reason=f"Verified by DCVM unit '{decoded.unit_name}'",
                    evidence_ids=ev_ids,
                    policy_version=self.policy_version,
                    verification_procedure=arg["procedure"],
                )

            elif op == DclOpcode.OP_PROPOSE:
                ev_claims = []
                for ev in arg["evidence_names"]:
                    if ev not in banks.e_bank_claims:
                        raise DclVmTrap(
                            f"VM Trap: OP_PROPOSE evidence '{ev}' must be a Claim in E_BANK."
                        )
                    ev_claims.append(banks.e_bank_claims[ev].claim_id)
                proposal = GoalProposal.create(
                    proposer_service=self.VM_ACTOR_ID,
                    origin_signal_ids=list(banks.e_bank_signals.values())
                    or [generate_canonical_id("signal")],
                    desired_outcome=arg["outcome"],
                    completion_conditions=[arg["when_condition"]],
                    evidence_claim_ids=ev_claims,
                    risk_class=RiskClass(arg["risk_class"]),
                )
                proposal.transition(
                    to_status=GoalStatus.DRAFT, actor_id=self.VM_ACTOR_ID, reason="DCVM draft"
                )
                proposal.transition(
                    to_status=GoalStatus.EVIDENCE_REVIEW,
                    actor_id=self.VM_ACTOR_ID,
                    reason="DCVM evidence bound",
                )
                proposal.transition(
                    to_status=GoalStatus.PROPOSED,
                    actor_id=self.VM_ACTOR_ID,
                    reason="Awaiting manager authorization",
                )
                banks.g_bank_proposals[arg["goal_name"]] = proposal

            elif op == DclOpcode.OP_STG_CMD:
                if arg["risk_class"] == "R3" and not arg["approval_ref"]:
                    raise DclVmTrap("VM Trap: R3 command without approval_ref rejected.")
                cmd = Command(
                    command_id=generate_canonical_id("command"),
                    command_type=arg["capability"],
                    requester_id=self.VM_ACTOR_ID,
                    target=arg["target"],
                    scope=arg["target"],
                    required_capability=arg["capability"],
                    risk_class=RiskClass(arg["risk_class"]),
                    policy_version=self.policy_version,
                    idempotency_key=f"dcvm:{decoded.unit_name}:{arg['command_name']}:{decoded.sha256_hex[:12]}",
                    issued_at=_iso_utc(0),
                    expires_at=_iso_utc(15),
                    correlation_id=corr,
                    approval_id=arg["approval_ref"],
                )
                banks.g_bank_commands[arg["command_name"]] = cmd

            elif op == DclOpcode.OP_ING_MEM:
                rec = MemoryRecord(
                    memory_id=generate_canonical_id("memory"),
                    memory_class=MemoryClass(arg["memory_class"]),
                    content=arg["content"],
                    source_id=self.VM_ACTOR_ID,
                    owner_scope=arg["scope"],
                    allowed_scopes=set(),
                    classification=DataClassification.INTERNAL,
                    epistemic_state=EpistemicState.OBSERVED,
                    important=bool(arg["important"]),
                )
                self.memory.ingest(rec, correlation_id=corr)
                banks.m_bank_memories[arg["name"]] = rec

            elif op == DclOpcode.OP_REG_RFX:
                if arg["risk_class"] != "R4":
                    raise DclVmTrap("VM Trap: OP_REG_RFX requires risk R4.")
                banks.g_bank_reflexes[arg["name"]] = dict(arg)

            elif op == DclOpcode.OP_NEW_SBX:
                if arg["release_gate"] != "manager":
                    raise DclVmTrap("VM Trap: OP_NEW_SBX requires release_gate=manager.")
                banks.g_bank_sandboxes[arg["name"]] = dict(arg)

            elif op == DclOpcode.OP_REG_NOD:
                if not set(arg["granted_caps"]).issubset(set(arg["declared_caps"])):
                    raise DclVmTrap("VM Trap: OP_REG_NOD granted_caps exceeds declared_caps.")
                banks.g_bank_nodes[arg["name"]] = dict(arg)

            elif op == DclOpcode.OP_ABSTAIN:
                banks.e_bank_abstentions[arg["name"]] = {
                    "missing_evidence": arg["missing_evidence"],
                    "reason": arg["reason"],
                }

            elif op == DclOpcode.OP_USE_MOD:
                banks.g_bank_imports[arg["alias"]] = arg["unit_name"]

            elif op == DclOpcode.OP_ROUTE:
                src = arg["source_name"]
                if src not in banks.e_bank_signals and src not in banks.e_bank_claims:
                    raise DclVmTrap(f"VM Trap: OP_ROUTE source '{src}' not in E_BANK.")
                banks.g_bank_routes[arg["name"]] = {
                    "source": src,
                    "target_unit": arg["target_unit"],
                    "classification": arg["classification"],
                }

            elif op == DclOpcode.OP_GUARD:
                claim = banks.e_bank_claims.get(arg["claim_name"])
                if claim is None:
                    raise DclVmTrap(f"VM Trap: OP_GUARD claim '{arg['claim_name']}' not in E_BANK.")
                action = arg["action_name"]
                if action not in banks.g_bank_proposals and action not in banks.e_bank_abstentions:
                    raise DclVmTrap(
                        f"VM Trap: OP_GUARD action '{action}' must be a Proposal or Abstain."
                    )
                triggered = claim.epistemic_state.value == arg["expected_state"]
                banks.g_bank_guards[arg["name"]] = {
                    "claim_name": arg["claim_name"],
                    "actual_state": claim.epistemic_state.value,
                    "expected_state": arg["expected_state"],
                    "action_name": action,
                    "triggered": triggered,
                }

            elif op == DclOpcode.OP_REG_AGT:
                if arg["budget"] <= 0 or arg["sandbox"] not in {"isolated", "restricted"}:
                    raise DclVmTrap("VM Trap: OP_REG_AGT requires positive budget and isolated/restricted sandbox.")
                banks.g_bank_agents[arg["name"]] = dict(arg)

            elif op == DclOpcode.OP_DELEGATE:
                if arg["agent_name"] not in banks.g_bank_agents:
                    raise DclVmTrap(f"VM Trap: OP_DELEGATE target '{arg['agent_name']}' not in G_BANK.")
                if arg["risk_class"] == "R3":
                    raise DclVmTrap("VM Trap: OP_DELEGATE cannot delegate R3 autonomously.")
                for ev in arg["evidence_names"]:
                    if ev not in banks.e_bank_claims:
                        raise DclVmTrap(f"VM Trap: OP_DELEGATE evidence '{ev}' not in E_BANK.")
                banks.g_bank_delegations[arg["name"]] = dict(arg)

            elif op == DclOpcode.OP_DISPUTE:
                ca = banks.e_bank_claims.get(arg["claim_a"])
                cb = banks.e_bank_claims.get(arg["claim_b"])
                if ca is None or cb is None:
                    raise DclVmTrap("VM Trap: OP_DISPUTE requires two Claims in E_BANK.")
                self.evidence.mark_contradiction(
                    ca.claim_id,
                    cb.claim_id,
                    initiated_by=self.VM_ACTOR_ID,
                    policy_version=self.policy_version,
                )
                banks.e_bank_disputes[arg["name"]] = {
                    "claim_a": ca.claim_id,
                    "claim_b": cb.claim_id,
                    "reason": arg["reason"],
                }

            elif op == DclOpcode.OP_RECALL:
                recalled = self.memory.retrieve(
                    requester_scope=arg["scope"],
                    memory_class=MemoryClass(arg["memory_class"]),
                )
                banks.m_bank_recalls[arg["name"]] = [r.memory_id for r in recalled]

            elif op == DclOpcode.OP_PLAN:
                if arg["goal_name"] not in banks.g_bank_proposals:
                    raise DclVmTrap(f"VM Trap: OP_PLAN goal '{arg['goal_name']}' not in G_BANK.")
                if not arg["steps"] or not str(arg["rollback"]).strip():
                    raise DclVmTrap("VM Trap: OP_PLAN requires non-empty steps and rollback policy.")
                banks.g_bank_plans[arg["name"]] = dict(arg)

            elif op == DclOpcode.OP_REVOKE:
                target = arg["target_name"]
                if target in banks.g_bank_nodes:
                    banks.g_bank_nodes[target]["trust_status"] = "revoked"
                elif target not in banks.e_bank_claims:
                    raise DclVmTrap(f"VM Trap: OP_REVOKE target '{target}' not found in E_BANK/G_BANK.")
                banks.g_bank_revocations[arg["name"]] = dict(arg)
                if self.audit.available:
                    self.audit.append(
                        event_type="dcvm.v3.revoked",
                        actor_id=arg["authority"],
                        correlation_id=corr,
                        target_id=target,
                        outcome="REVOKED",
                        policy_version=self.policy_version,
                        details={"reason": arg["reason"]},
                    )

            elif op == DclOpcode.OP_REFLECT:
                if arg["claim_name"] not in banks.e_bank_claims:
                    raise DclVmTrap(f"VM Trap: OP_REFLECT target '{arg['claim_name']}' not in E_BANK.")
                comps = arg["components"]
                vec = AffectVector(
                    valence=comps.get("V"),
                    arousal=comps.get("R"),
                    importance=comps.get("I"),
                    novelty=comps.get("N"),
                    significance=comps.get("S"),
                    source=f"dcvm:{decoded.unit_name}",
                )
                banks.a_bank_affects[arg["name"]] = vec
                banks.a_bank_reflections[arg["name"]] = {
                    "claim_name": arg["claim_name"],
                    "summary": arg["summary"],
                    "affect": dict(comps),
                }

            elif op == DclOpcode.OP_HALT:
                halted = True
                if trace:
                    trace_steps.append(
                        VmTraceStep(
                            pc=pc,
                            opcode=op.name,
                            summary=f"HALT E={len(banks.e_bank_claims)} A={len(banks.a_bank_affects)} G={len(banks.g_bank_proposals)+len(banks.g_bank_commands)} M={len(banks.m_bank_memories)}",
                        )
                    )
                break
            else:
                raise DclBytecodeError(f"Unhandled opcode in DCVM: {op}")

            if trace:
                trace_steps.append(
                    VmTraceStep(
                        pc=pc,
                        opcode=op.name,
                        summary=f"E={len(banks.e_bank_claims)} A={len(banks.a_bank_affects)} G={len(banks.g_bank_proposals)+len(banks.g_bank_commands)+len(banks.g_bank_guards)} M={len(banks.m_bank_memories)}",
                    )
                )

        if self.audit.available:
            self.audit.append(
                event_type="dcvm.bytecode.executed",
                actor_id=self.VM_ACTOR_ID,
                correlation_id=corr,
                target_id=f"hd-dots:dcb:{decoded.unit_name}",
                outcome="HALTED" if halted else "INCOMPLETE",
                policy_version=self.policy_version,
                details={
                    "dcb_sha256": decoded.sha256_hex,
                    "instructions_executed": executed,
                },
            )

        return VmExecutionReport(
            unit_name=decoded.unit_name,
            unit_version=decoded.unit_version,
            dcb_sha256=decoded.sha256_hex,
            instructions_executed=executed,
            halted_cleanly=halted,
            correlation_id=corr,
            banks=banks,
            trace=tuple(trace_steps),
        )
