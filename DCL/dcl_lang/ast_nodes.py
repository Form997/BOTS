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


Statement = Union[
    SignalDecl,
    ClaimDecl,
    AffectDecl,
    VerifyStmt,
    ProposeStmt,
    CommandStmt,
    MemoryDecl,
]


@dataclass(frozen=True)
class UnitDecl:
    name: str
    version: str
    statements: Tuple[Statement, ...]
    line: int
