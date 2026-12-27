"""Static Type & Governance Validator for DCL 0.1 (DCL-G-01..DCL-G-07)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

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

VALID_CLASSIFICATIONS = {"public", "internal", "confidential", "restricted"}
CLASSIF_RANK = {"public": 0, "internal": 1, "confidential": 2, "restricted": 3}
VALID_EPISTEMIC = {
    "observed",
    "inferred",
    "hypothesized",
    "verified",
    "disputed",
    "superseded",
    "revoked",
}
VALID_RISKS = {"R0", "R1", "R2", "R3", "R4"}
VALID_MEM_CLASSES = {"episodic", "semantic", "procedural", "affective"}
VALID_AFFECT_AXES = {"V", "R", "I", "N", "S"}


@dataclass(frozen=True)
class ValidationDiagnostic:
    rule_id: str
    line: int
    message: str


class DclGovernanceError(ValueError):
    def __init__(self, diagnostics: List[ValidationDiagnostic]) -> None:
        formatted = "; ".join(
            f"[{d.rule_id} line {d.line}] {d.message}" for d in diagnostics
        )
        super().__init__(f"DCL Governance/Type Validation Failed: {formatted}")
        self.diagnostics = diagnostics


def validate_unit(unit: UnitDecl) -> Dict[str, str]:
    """Validate DCL unit and return symbol table mapping ident -> DCL type."""
    symbols: Dict[str, str] = {}
    signal_classif: Dict[str, str] = {}
    claim_states: Dict[str, str] = {}
    diagnostics: List[ValidationDiagnostic] = []

    def declare(name: str, sym_type: str, line: int) -> None:
        if name in symbols:
            diagnostics.append(
                ValidationDiagnostic(
                    "DCL-G-01", line, f"Duplicate symbol declaration '{name}'."
                )
            )
        else:
            symbols[name] = sym_type

    for stmt in unit.statements:
        if isinstance(stmt, SignalDecl):
            if stmt.classification not in VALID_CLASSIFICATIONS:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-02",
                        stmt.line,
                        f"Invalid data classification '@{stmt.classification}'.",
                    )
                )
            else:
                signal_classif[stmt.name] = stmt.classification
            declare(stmt.name, "Signal", stmt.line)

        elif isinstance(stmt, ClaimDecl):
            if stmt.epistemic_state not in VALID_EPISTEMIC:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-02",
                        stmt.line,
                        f"Unknown epistemic state '{stmt.epistemic_state}'.",
                    )
                )
            # DCL-G-03: No direct verification at declaration time.
            if stmt.epistemic_state == "verified":
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-03",
                        stmt.line,
                        f"Claim '{stmt.name}' cannot be declared directly as 'verified'.",
                    )
                )
            if not stmt.sources:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-02",
                        stmt.line,
                        f"Claim '{stmt.name}' must reference at least one source.",
                    )
                )
            for src in stmt.sources:
                if src not in symbols:
                    diagnostics.append(
                        ValidationDiagnostic(
                            "DCL-G-02", stmt.line, f"Undeclared source '{src}'."
                        )
                    )
                elif symbols[src] not in {"Signal", "Claim"}:
                    diagnostics.append(
                        ValidationDiagnostic(
                            "DCL-G-04",
                            stmt.line,
                            f"Symbol '{src}' of type '{symbols[src]}' cannot be a claim source.",
                        )
                    )
            if stmt.confidence is not None and not (0.0 <= stmt.confidence <= 1.0):
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-02",
                        stmt.line,
                        f"Confidence {stmt.confidence} out of [0.0, 1.0].",
                    )
                )
            declare(stmt.name, "Claim", stmt.line)
            claim_states[stmt.name] = stmt.epistemic_state

        elif isinstance(stmt, AffectDecl):
            if stmt.target not in symbols:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-02", stmt.line, f"Undeclared affect target '{stmt.target}'."
                    )
                )
            for axis, val in stmt.components.items():
                if axis not in VALID_AFFECT_AXES:
                    diagnostics.append(
                        ValidationDiagnostic(
                            "DCL-G-07", stmt.line, f"Unknown affect axis '{axis}'."
                        )
                    )
                elif axis == "V" and not (-1.0 <= val <= 1.0):
                    diagnostics.append(
                        ValidationDiagnostic(
                            "DCL-G-07", stmt.line, f"Valence V={val} out of [-1.0, 1.0]."
                        )
                    )
                elif axis != "V" and not (0.0 <= val <= 1.0):
                    diagnostics.append(
                        ValidationDiagnostic(
                            "DCL-G-07", stmt.line, f"Affect {axis}={val} out of [0.0, 1.0]."
                        )
                    )
            declare(stmt.name, "Affect", stmt.line)

        elif isinstance(stmt, VerifyStmt):
            if stmt.claim_name not in symbols:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-02", stmt.line, f"Undeclared claim '{stmt.claim_name}'."
                    )
                )
            elif symbols[stmt.claim_name] != "Claim":
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-02",
                        stmt.line,
                        f"Only Claim symbols can be verified; '{stmt.claim_name}' is '{symbols[stmt.claim_name]}'.",
                    )
                )
            if stmt.claim_name in claim_states:
                if claim_states[stmt.claim_name] not in {"inferred", "hypothesized", "disputed"}:
                    diagnostics.append(ValidationDiagnostic("DCL-G-03", stmt.line, "Invalid transition to verified."))
                else:
                    claim_states[stmt.claim_name] = "verified"
            if not stmt.procedure.strip():
                diagnostics.append(ValidationDiagnostic("DCL-G-03", stmt.line, "Verification requires a named procedure."))
            if not stmt.evidence_names:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-03",
                        stmt.line,
                        "verify statement requires at least one evidence symbol.",
                    )
                )
            for ev in stmt.evidence_names:
                if ev not in symbols:
                    diagnostics.append(
                        ValidationDiagnostic(
                            "DCL-G-02", stmt.line, f"Undeclared evidence '{ev}'."
                        )
                    )
                elif symbols[ev] == "Affect":
                    # DCL-G-04: Affect is NEVER truth or verification evidence!
                    diagnostics.append(
                        ValidationDiagnostic(
                            "DCL-G-04",
                            stmt.line,
                            f"Affect symbol '{ev}' cannot be used as verification evidence.",
                        )
                    )
                elif symbols[ev] not in {"Signal", "Claim"}:
                    diagnostics.append(
                        ValidationDiagnostic(
                            "DCL-G-04",
                            stmt.line,
                            f"Symbol '{ev}' of type '{symbols[ev]}' is not valid evidence.",
                        )
                    )

        elif isinstance(stmt, ProposeStmt):
            if stmt.risk_class not in VALID_RISKS:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-02", stmt.line, f"Invalid risk class '{stmt.risk_class}'."
                    )
                )
            if not stmt.evidence_names:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-05",
                        stmt.line,
                        f"Proposal '{stmt.goal_name}' must cite at least one Claim as evidence.",
                    )
                )
            for ev in stmt.evidence_names:
                if ev not in symbols:
                    diagnostics.append(
                        ValidationDiagnostic(
                            "DCL-G-02", stmt.line, f"Undeclared evidence '{ev}'."
                        )
                    )
                elif symbols[ev] != "Claim":
                    diagnostics.append(
                        ValidationDiagnostic(
                            "DCL-G-05",
                            stmt.line,
                            f"Proposal evidence '{ev}' must be a Claim, got '{symbols[ev]}'.",
                        )
                    )
            declare(stmt.goal_name, "Proposal", stmt.line)

        elif isinstance(stmt, CommandStmt):
            if stmt.risk_class not in VALID_RISKS:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-02", stmt.line, f"Invalid risk class '{stmt.risk_class}'."
                    )
                )
            # DCL-G-06: R3 commands MUST declare an approval reference.
            if stmt.risk_class == "R3" and not (stmt.approval_ref or "").strip():
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-06",
                        stmt.line,
                        f"R3 command '{stmt.command_name}' cannot specify 'approval none'.",
                    )
                )
            declare(stmt.command_name, "Command", stmt.line)

        elif isinstance(stmt, MemoryDecl):
            if stmt.memory_class not in VALID_MEM_CLASSES:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-02",
                        stmt.line,
                        f"Invalid memory class '{stmt.memory_class}'.",
                    )
                )
            declare(stmt.name, "Memory", stmt.line)

        elif isinstance(stmt, ReflexDecl):
            forbidden_prefixes = ("policy.", "privilege.", "audit.disable", "memory.delete")
            if stmt.risk_class != "R4":
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-08",
                        stmt.line,
                        f"Reflex '{stmt.name}' must declare risk R4, got '{stmt.risk_class}'.",
                    )
                )
            if any(stmt.capability.startswith(p) for p in forbidden_prefixes):
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-08",
                        stmt.line,
                        f"Reflex '{stmt.name}' cannot invoke forbidden capability '{stmt.capability}'.",
                    )
                )
            declare(stmt.name, "Reflex", stmt.line)

        elif isinstance(stmt, SandboxDecl):
            if stmt.release_gate != "manager":
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-09",
                        stmt.line,
                        f"Sandbox '{stmt.name}' must set release_gate manager (got '{stmt.release_gate}').",
                    )
                )
            if stmt.net_policy not in {"isolated", "restricted"}:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-09",
                        stmt.line,
                        f"Sandbox '{stmt.name}' net policy must be 'isolated' or 'restricted'.",
                    )
                )
            if stmt.cpu_limit <= 0 or stmt.mem_limit <= 0:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-09",
                        stmt.line,
                        f"Sandbox '{stmt.name}' must declare positive cpu and mem quotas.",
                    )
                )
            declare(stmt.name, "Sandbox", stmt.line)

        elif isinstance(stmt, NodeDecl):
            if not set(stmt.granted_caps).issubset(set(stmt.declared_caps)):
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-10",
                        stmt.line,
                        f"Node '{stmt.name}' granted capabilities must be a subset of declared capabilities.",
                    )
                )
            if stmt.trust_status not in {"active", "offline", "quarantined", "revoked"}:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-10",
                        stmt.line,
                        f"Invalid node trust status '{stmt.trust_status}'.",
                    )
                )
            declare(stmt.name, "Node", stmt.line)

        elif isinstance(stmt, AbstainStmt):
            declare(stmt.name, "Abstain", stmt.line)

        elif isinstance(stmt, UseDecl):
            declare(stmt.alias, "UnitImport", stmt.line)

        elif isinstance(stmt, RouteStmt):
            if stmt.classification not in VALID_CLASSIFICATIONS:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-11",
                        stmt.line,
                        f"Invalid route classification '@{stmt.classification}'.",
                    )
                )
            if stmt.source_name not in symbols:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-02",
                        stmt.line,
                        f"Undeclared route source '{stmt.source_name}'.",
                    )
                )
            elif symbols[stmt.source_name] not in {"Signal", "Claim"}:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-11",
                        stmt.line,
                        f"Route source '{stmt.source_name}' must be Signal or Claim, got '{symbols[stmt.source_name]}'.",
                    )
                )
            elif stmt.source_name in signal_classif and stmt.classification in CLASSIF_RANK:
                src_cls = signal_classif[stmt.source_name]
                if CLASSIF_RANK[stmt.classification] < CLASSIF_RANK[src_cls]:
                    diagnostics.append(
                        ValidationDiagnostic(
                            "DCL-G-11",
                            stmt.line,
                            f"Route '{stmt.name}' cannot downgrade classification from '@{src_cls}' to '@{stmt.classification}'.",
                        )
                    )
            declare(stmt.name, "Route", stmt.line)

        elif isinstance(stmt, GuardStmt):
            if stmt.claim_name not in symbols:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-02",
                        stmt.line,
                        f"Undeclared guard claim '{stmt.claim_name}'.",
                    )
                )
            elif symbols[stmt.claim_name] != "Claim":
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-12",
                        stmt.line,
                        f"Guard condition '{stmt.claim_name}' must be a Claim (never '{symbols[stmt.claim_name]}').",
                    )
                )
            if stmt.expected_state not in VALID_EPISTEMIC:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-12",
                        stmt.line,
                        f"Invalid epistemic state '{stmt.expected_state}' in guard.",
                    )
                )
            if stmt.action_name not in symbols:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-02",
                        stmt.line,
                        f"Undeclared guard action '{stmt.action_name}'.",
                    )
                )
            elif symbols[stmt.action_name] not in {"Proposal", "Abstain"}:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-12",
                        stmt.line,
                        f"Guard action '{stmt.action_name}' must be Proposal or Abstain, never '{symbols[stmt.action_name]}'.",
                    )
                )
            declare(stmt.name, "Guard", stmt.line)

        elif isinstance(stmt, AgentDecl):
            forbidden_prefixes = ("policy.", "privilege.", "audit.disable", "memory.delete")
            if stmt.budget <= 0:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-13", stmt.line, f"Agent '{stmt.name}' must declare positive budget."
                    )
                )
            if stmt.sandbox not in {"isolated", "restricted"}:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-13",
                        stmt.line,
                        f"Agent '{stmt.name}' sandbox must be 'isolated' or 'restricted'.",
                    )
                )
            for cap in stmt.capabilities:
                if any(cap.startswith(p) for p in forbidden_prefixes):
                    diagnostics.append(
                        ValidationDiagnostic(
                            "DCL-G-13",
                            stmt.line,
                            f"Agent '{stmt.name}' cannot declare forbidden capability '{cap}'.",
                        )
                    )
            declare(stmt.name, "Agent", stmt.line)

        elif isinstance(stmt, DelegateStmt):
            if stmt.agent_name not in symbols or symbols[stmt.agent_name] != "Agent":
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-14",
                        stmt.line,
                        f"Delegate '{stmt.name}' target '{stmt.agent_name}' must be a declared Agent.",
                    )
                )
            if not stmt.evidence_names:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-14",
                        stmt.line,
                        f"Delegate '{stmt.name}' must reference at least one Claim as evidence.",
                    )
                )
            for ev in stmt.evidence_names:
                if ev not in symbols or symbols[ev] != "Claim":
                    diagnostics.append(
                        ValidationDiagnostic(
                            "DCL-G-14",
                            stmt.line,
                            f"Delegate evidence '{ev}' must be a declared Claim.",
                        )
                    )
            if stmt.risk_class not in VALID_RISKS:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-02", stmt.line, f"Invalid risk class '{stmt.risk_class}'."
                    )
                )
            elif stmt.risk_class == "R3":
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-14",
                        stmt.line,
                        f"Delegate '{stmt.name}' cannot autonomously delegate R3 work; use 'propose' for Manager approval.",
                    )
                )
            declare(stmt.name, "Delegation", stmt.line)

        elif isinstance(stmt, DisputeStmt):
            for c_name in (stmt.claim_a, stmt.claim_b):
                if c_name not in symbols or symbols[c_name] != "Claim":
                    diagnostics.append(
                        ValidationDiagnostic(
                            "DCL-G-15",
                            stmt.line,
                            f"Dispute '{stmt.name}' operand '{c_name}' must be a declared Claim.",
                        )
                    )
            if stmt.claim_a == stmt.claim_b:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-15",
                        stmt.line,
                        f"Dispute '{stmt.name}' requires two distinct Claim identifiers.",
                    )
                )
            for name in (stmt.claim_a, stmt.claim_b):
                if claim_states.get(name) in {"observed", "inferred", "hypothesized", "verified"}:
                    claim_states[name] = "disputed"
            declare(stmt.name, "Dispute", stmt.line)

        elif isinstance(stmt, RecallStmt):
            if stmt.memory_class not in VALID_MEM_CLASSES:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-02",
                        stmt.line,
                        f"Invalid recall memory class '{stmt.memory_class}'.",
                    )
                )
            declare(stmt.name, "Recall", stmt.line)

        elif isinstance(stmt, PlanStmt):
            # DCL-G-16: Bounded DAG plan must reference a declared Proposal, non-empty steps & rollback.
            if stmt.goal_name not in symbols or symbols[stmt.goal_name] != "Proposal":
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-16",
                        stmt.line,
                        f"Plan '{stmt.name}' goal '{stmt.goal_name}' must be a declared Proposal.",
                    )
                )
            if not stmt.steps:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-16",
                        stmt.line,
                        f"Plan '{stmt.name}' must declare at least one step.",
                    )
                )
            if not stmt.rollback.strip():
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-16",
                        stmt.line,
                        f"Plan '{stmt.name}' must declare a non-empty rollback strategy.",
                    )
                )
            if stmt.risk_class not in VALID_RISKS:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-02", stmt.line, f"Invalid plan risk class '{stmt.risk_class}'."
                    )
                )
            declare(stmt.name, "Plan", stmt.line)

        elif isinstance(stmt, RevokeStmt):
            # DCL-G-17: Revoke must target a declared Claim or Node with valid authority & reason.
            if stmt.target_name not in symbols or symbols[stmt.target_name] not in {"Claim", "Node"}:
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-17",
                        stmt.line,
                        f"Revoke '{stmt.name}' target '{stmt.target_name}' must be a declared Claim or Node.",
                    )
                )
            if not stmt.reason.strip():
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-17",
                        stmt.line,
                        f"Revoke '{stmt.name}' requires a non-empty reason.",
                    )
                )
            if not (
                stmt.authority.startswith("hd-dots:manager:")
                or stmt.authority.startswith("hd-dots:service:")
            ):
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-17",
                        stmt.line,
                        f"Revoke '{stmt.name}' authority '{stmt.authority}' must be a canonical manager/service ID.",
                    )
                )
            declare(stmt.name, "Revocation", stmt.line)

        elif isinstance(stmt, ReflectStmt):
            # DCL-G-18: Self-reflection must reference a declared Claim and bounded A=(V,R,I,N,S); Affect != Truth.
            if stmt.claim_name not in symbols or symbols[stmt.claim_name] != "Claim":
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-18",
                        stmt.line,
                        f"Reflect '{stmt.name}' target '{stmt.claim_name}' must be a declared Claim.",
                    )
                )
            for key, val in stmt.components.items():
                if key not in VALID_AFFECT_AXES:
                    diagnostics.append(
                        ValidationDiagnostic(
                            "DCL-G-18", stmt.line, f"Invalid reflect affect key '{key}'."
                        )
                    )
                elif key == "V" and not (-1.0 <= val <= 1.0):
                    diagnostics.append(
                        ValidationDiagnostic(
                            "DCL-G-18", stmt.line, f"Reflect Valence V={val} out of range [-1.0, 1.0]."
                        )
                    )
                elif key != "V" and not (0.0 <= val <= 1.0):
                    diagnostics.append(
                        ValidationDiagnostic(
                            "DCL-G-18", stmt.line, f"Reflect component {key}={val} out of range [0.0, 1.0]."
                        )
                    )
            if not stmt.summary.strip():
                diagnostics.append(
                    ValidationDiagnostic(
                        "DCL-G-18", stmt.line, f"Reflect '{stmt.name}' requires a non-empty summary."
                    )
                )
            declare(stmt.name, "Affect", stmt.line)

    if diagnostics:
        raise DclGovernanceError(diagnostics)
    return symbols
