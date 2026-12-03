"""Cognitive IR (dcl-ir/0.1) lowering and deterministic SHA-256 digest."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Dict, Tuple

from .ast_nodes import (
    AbstainStmt,
    AffectDecl,
    AgentDecl,
    ClaimDecl,
    CommandStmt,
    DelegateStmt,
    DisputeStmt,
    GuardStmt,
    MemoryDecl,
    NodeDecl,
    PlanStmt,
    ProposeStmt,
    RecallStmt,
    ReflectStmt,
    ReflexDecl,
    RevokeStmt,
    RouteStmt,
    SandboxDecl,
    SignalDecl,
    UnitDecl,
    UseDecl,
    VerifyStmt,
)
from .validator import validate_unit


@dataclass(frozen=True)
class IrInstruction:
    opcode: str
    args: Dict[str, Any]


@dataclass(frozen=True)
class CognitiveIR:
    ir_version: str
    unit_name: str
    unit_version: str
    instructions: Tuple[IrInstruction, ...]
    ir_digest: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ir_version": self.ir_version,
            "unit_name": self.unit_name,
            "unit_version": self.unit_version,
            "instructions": [
                {"opcode": inst.opcode, "args": inst.args} for inst in self.instructions
            ],
            "ir_digest": self.ir_digest,
        }


def lower_to_ir(unit: UnitDecl) -> CognitiveIR:
    """Validate a DCL AST and lower it to deterministic Cognitive IR."""
    validate_unit(unit)
    insts = []
    for stmt in unit.statements:
        if isinstance(stmt, SignalDecl):
            insts.append(
                IrInstruction(
                    "REGISTER_SIGNAL",
                    {
                        "name": stmt.name,
                        "modality": stmt.modality,
                        "source_id": stmt.source_id,
                        "classification": stmt.classification,
                    },
                )
            )
        elif isinstance(stmt, ClaimDecl):
            insts.append(
                IrInstruction(
                    "CREATE_CLAIM",
                    {
                        "name": stmt.name,
                        "proposition": stmt.proposition,
                        "epistemic_state": stmt.epistemic_state,
                        "sources": list(stmt.sources),
                        "confidence": stmt.confidence,
                    },
                )
            )
        elif isinstance(stmt, AffectDecl):
            insts.append(
                IrInstruction(
                    "ATTACH_AFFECT",
                    {
                        "name": stmt.name,
                        "components": dict(sorted(stmt.components.items())),
                        "target": stmt.target,
                    },
                )
            )
        elif isinstance(stmt, VerifyStmt):
            insts.append(
                IrInstruction(
                    "VERIFY_CLAIM",
                    {
                        "claim_name": stmt.claim_name,
                        "procedure": stmt.procedure,
                        "evidence_names": list(stmt.evidence_names),
                    },
                )
            )
        elif isinstance(stmt, ProposeStmt):
            insts.append(
                IrInstruction(
                    "PROPOSE_GOAL",
                    {
                        "goal_name": stmt.goal_name,
                        "outcome": stmt.outcome,
                        "when_condition": stmt.when_condition,
                        "risk_class": stmt.risk_class,
                        "evidence_names": list(stmt.evidence_names),
                    },
                )
            )
        elif isinstance(stmt, CommandStmt):
            insts.append(
                IrInstruction(
                    "STAGE_COMMAND",
                    {
                        "command_name": stmt.command_name,
                        "capability": stmt.capability,
                        "target": stmt.target,
                        "risk_class": stmt.risk_class,
                        "approval_ref": stmt.approval_ref,
                    },
                )
            )
        elif isinstance(stmt, MemoryDecl):
            insts.append(
                IrInstruction(
                    "INGEST_MEMORY",
                    {
                        "name": stmt.name,
                        "memory_class": stmt.memory_class,
                        "scope": stmt.scope,
                        "important": stmt.important,
                        "content": stmt.content,
                    },
                )
            )
        elif isinstance(stmt, ReflexDecl):
            insts.append(
                IrInstruction(
                    "REGISTER_REFLEX",
                    {
                        "name": stmt.name,
                        "trigger": stmt.trigger,
                        "limit": stmt.limit,
                        "capability": stmt.capability,
                        "risk_class": stmt.risk_class,
                    },
                )
            )
        elif isinstance(stmt, SandboxDecl):
            insts.append(
                IrInstruction(
                    "DECLARE_SANDBOX",
                    {
                        "name": stmt.name,
                        "branch": stmt.branch,
                        "cpu_limit": stmt.cpu_limit,
                        "mem_limit": stmt.mem_limit,
                        "net_policy": stmt.net_policy,
                        "release_gate": stmt.release_gate,
                    },
                )
            )
        elif isinstance(stmt, NodeDecl):
            insts.append(
                IrInstruction(
                    "DECLARE_NODE",
                    {
                        "name": stmt.name,
                        "node_class": stmt.node_class,
                        "declared_caps": list(stmt.declared_caps),
                        "granted_caps": list(stmt.granted_caps),
                        "trust_status": stmt.trust_status,
                    },
                )
            )
        elif isinstance(stmt, AbstainStmt):
            insts.append(
                IrInstruction(
                    "RECORD_ABSTAIN",
                    {
                        "name": stmt.name,
                        "missing_evidence": stmt.missing_evidence,
                        "reason": stmt.reason,
                    },
                )
            )
        elif isinstance(stmt, UseDecl):
            insts.append(
                IrInstruction(
                    "USE_UNIT",
                    {
                        "unit_name": stmt.unit_name,
                        "alias": stmt.alias,
                    },
                )
            )
        elif isinstance(stmt, RouteStmt):
            insts.append(
                IrInstruction(
                    "ROUTE_SIGNAL",
                    {
                        "name": stmt.name,
                        "source_name": stmt.source_name,
                        "target_unit": stmt.target_unit,
                        "classification": stmt.classification,
                    },
                )
            )
        elif isinstance(stmt, GuardStmt):
            insts.append(
                IrInstruction(
                    "EVAL_GUARD",
                    {
                        "name": stmt.name,
                        "claim_name": stmt.claim_name,
                        "expected_state": stmt.expected_state,
                        "action_name": stmt.action_name,
                    },
                )
            )
        elif isinstance(stmt, AgentDecl):
            insts.append(
                IrInstruction(
                    "REGISTER_AGENT",
                    {
                        "name": stmt.name,
                        "role": stmt.role,
                        "capabilities": list(stmt.capabilities),
                        "budget": stmt.budget,
                        "sandbox": stmt.sandbox,
                    },
                )
            )
        elif isinstance(stmt, DelegateStmt):
            insts.append(
                IrInstruction(
                    "DELEGATE_TASK",
                    {
                        "name": stmt.name,
                        "agent_name": stmt.agent_name,
                        "task": stmt.task,
                        "evidence_names": list(stmt.evidence_names),
                        "risk_class": stmt.risk_class,
                    },
                )
            )
        elif isinstance(stmt, DisputeStmt):
            insts.append(
                IrInstruction(
                    "DISPUTE_CLAIMS",
                    {
                        "name": stmt.name,
                        "claim_a": stmt.claim_a,
                        "claim_b": stmt.claim_b,
                        "reason": stmt.reason,
                    },
                )
            )
        elif isinstance(stmt, RecallStmt):
            insts.append(
                IrInstruction(
                    "RECALL_MEMORY",
                    {
                        "name": stmt.name,
                        "scope": stmt.scope,
                        "memory_class": stmt.memory_class,
                    },
                )
            )
        elif isinstance(stmt, PlanStmt):
            insts.append(
                IrInstruction(
                    "DECLARE_PLAN",
                    {
                        "name": stmt.name,
                        "goal_name": stmt.goal_name,
                        "steps": list(stmt.steps),
                        "rollback": stmt.rollback,
                        "risk_class": stmt.risk_class,
                    },
                )
            )
        elif isinstance(stmt, RevokeStmt):
            insts.append(
                IrInstruction(
                    "REVOKE_TARGET",
                    {
                        "name": stmt.name,
                        "target_name": stmt.target_name,
                        "reason": stmt.reason,
                        "authority": stmt.authority,
                    },
                )
            )
        elif isinstance(stmt, ReflectStmt):
            insts.append(
                IrInstruction(
                    "REFLECT_STATE",
                    {
                        "name": stmt.name,
                        "claim_name": stmt.claim_name,
                        "components": dict(stmt.components),
                        "summary": stmt.summary,
                    },
                )
            )

    canonical_payload = {
        "ir_version": "dcl-ir/0.1",
        "unit_name": unit.name,
        "unit_version": unit.version,
        "instructions": [{"opcode": i.opcode, "args": i.args} for i in insts],
    }
    digest = hashlib.sha256(
        json.dumps(canonical_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    return CognitiveIR(
        ir_version="dcl-ir/0.1",
        unit_name=unit.name,
        unit_version=unit.version,
        instructions=tuple(insts),
        ir_digest=digest,
    )
