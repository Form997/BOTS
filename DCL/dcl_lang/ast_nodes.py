"""Typed AST nodes for DCL 0.1."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple, Union


@dataclass(frozen=True)
class SignalDecl:
    name: str
    modality: str
    source_id: str
    classification: str
    line: int


@dataclass(frozen=True)
class ClaimDecl:
    name: str
    proposition: str
    epistemic_state: str
    sources: Tuple[str, ...]
    confidence: Optional[float]  # None means 'uncalibrated'
    line: int


@dataclass(frozen=True)
class AffectDecl:
    name: str
    components: Dict[str, float]  # keys in {'V', 'R', 'I', 'N', 'S'}
    target: str
    line: int


@dataclass(frozen=True)
class VerifyStmt:
    claim_name: str
    procedure: str
    evidence_names: Tuple[str, ...]
    line: int


@dataclass(frozen=True)
class ProposeStmt:
    goal_name: str
    outcome: str
    when_condition: str
    risk_class: str
    evidence_names: Tuple[str, ...]
    line: int


@dataclass(frozen=True)
class CommandStmt:
    command_name: str
    capability: str
    target: str
    risk_class: str
    approval_ref: Optional[str]  # None if 'approval none'
    line: int


@dataclass(frozen=True)
class MemoryDecl:
    name: str
    memory_class: str
    scope: str
    important: bool
    content: str
    line: int


@dataclass(frozen=True)
class ReflexDecl:
    name: str
    trigger: str
    limit: float
    capability: str
    risk_class: str
    line: int


@dataclass(frozen=True)
class SandboxDecl:
    name: str
    branch: str
    cpu_limit: float
    mem_limit: float
    net_policy: str
    release_gate: str
    line: int


@dataclass(frozen=True)
class NodeDecl:
    name: str
    node_class: str
    declared_caps: Tuple[str, ...]
    granted_caps: Tuple[str, ...]
    trust_status: str
    line: int


@dataclass(frozen=True)
class AbstainStmt:
    name: str
    missing_evidence: str
    reason: str
    line: int


@dataclass(frozen=True)
class UseDecl:
    unit_name: str
    alias: str
    line: int


@dataclass(frozen=True)
class RouteStmt:
    name: str
    source_name: str
    target_unit: str
    classification: str
    line: int


@dataclass(frozen=True)
class GuardStmt:
    name: str
    claim_name: str
    expected_state: str
    action_name: str
    line: int


@dataclass(frozen=True)
class AgentDecl:
    name: str
    role: str
    capabilities: Tuple[str, ...]
    budget: float
    sandbox: str
    line: int


@dataclass(frozen=True)
class DelegateStmt:
    name: str
    agent_name: str
    task: str
    evidence_names: Tuple[str, ...]
    risk_class: str
    line: int


@dataclass(frozen=True)
class DisputeStmt:
    name: str
    claim_a: str
    claim_b: str
    reason: str
    line: int


@dataclass(frozen=True)
class RecallStmt:
    name: str
    scope: str
    memory_class: str
    line: int


@dataclass(frozen=True)
class PlanStmt:
    name: str
    goal_name: str
    steps: Tuple[str, ...]
    rollback: str
    risk_class: str
    line: int


@dataclass(frozen=True)
class RevokeStmt:
    name: str
    target_name: str
    reason: str
    authority: str
    line: int


@dataclass(frozen=True)
class ReflectStmt:
    name: str
    claim_name: str
    components: Dict[str, float]
    summary: str
    line: int


Statement = Union[
    SignalDecl,
    ClaimDecl,
    AffectDecl,
    VerifyStmt,
    ProposeStmt,
    CommandStmt,
    MemoryDecl,
    ReflexDecl,
    SandboxDecl,
    NodeDecl,
    AbstainStmt,
    UseDecl,
    RouteStmt,
    GuardStmt,
    AgentDecl,
    DelegateStmt,
    DisputeStmt,
    RecallStmt,
    PlanStmt,
    RevokeStmt,
    ReflectStmt,
]


@dataclass(frozen=True)
class UnitDecl:
    name: str
    version: str
    statements: Tuple[Statement, ...]
    line: int
