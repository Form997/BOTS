"""DCL 0.4 Multi-Unit Linker & Cognitive Mesh (resolves `use` graphs and executes linked `.dcb` units)."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from CORE.dots_foundation import AuditLog, EvidenceRegistry, generate_canonical_id
from MEMORY.dots_memory import MemoryStore

from .bytecode import DclOpcode, DecodedDcb, decode_dcb, validate_decoded_program
from .vm import DclVirtualMachine, VmExecutionReport


class DclLinkError(ValueError):
    """Raised when unit dependencies are missing or form a circular import cycle."""


@dataclass(frozen=True)
class MeshRouteDelivery:
    from_unit: str
    route_name: str
    target_unit: str
    classification: str


@dataclass
class MeshExecutionReport:
    correlation_id: str
    execution_order: Tuple[str, ...]
    unit_reports: Dict[str, VmExecutionReport] = field(default_factory=dict)
    routed_messages: List[MeshRouteDelivery] = field(default_factory=list)
    total_instructions: int = 0


def resolve_link_order(dcb_blobs: List[bytes]) -> List[Tuple[str, bytes, DecodedDcb]]:
    """Topologically sort `.dcb` units by their `OP_USE_MOD` dependencies; reject cycles/missing units."""
    by_name: Dict[str, Tuple[bytes, DecodedDcb]] = {}
    deps: Dict[str, List[str]] = {}

    for blob in dcb_blobs:
        decoded = decode_dcb(blob)
        validate_decoded_program(decoded)
        if decoded.unit_name in by_name:
            raise DclLinkError(f"Duplicate unit '{decoded.unit_name}' in DCL mesh.")
        by_name[decoded.unit_name] = (blob, decoded)
        unit_deps: List[str] = []
        for op, idx in decoded.instructions:
            if op == DclOpcode.OP_USE_MOD:
                unit_deps.append(decoded.constants[idx]["unit_name"])
        deps[decoded.unit_name] = unit_deps

    # Verify every imported unit exists in the mesh.
    for unit_name, unit_deps in deps.items():
        for dep in unit_deps:
            if dep not in by_name:
                raise DclLinkError(
                    f"Unit '{unit_name}' imports missing unit '{dep}' (unresolved `use`)."
                )

    in_degree: Dict[str, int] = {u: len(d) for u, d in deps.items()}
    dependents: Dict[str, List[str]] = {u: [] for u in by_name}
    for u, unit_deps in deps.items():
        for d in unit_deps:
            dependents[d].append(u)

    queue = deque(sorted(u for u, deg in in_degree.items() if deg == 0))
    ordered_names: List[str] = []
    while queue:
        curr = queue.popleft()
        ordered_names.append(curr)
        for child in sorted(dependents[curr]):
            in_degree[child] -= 1
            if in_degree[child] == 0:
                queue.append(child)

    if len(ordered_names) != len(by_name):
        raise DclLinkError("Circular `use` dependency detected across DCL units.")

    return [(name, by_name[name][0], by_name[name][1]) for name in ordered_names]


class DclMesh:
    """Executes a linked graph of `.dcb` bytecode units on shared Evidence, Memory, and Audit services."""

    def __init__(
        self,
        *,
        evidence: EvidenceRegistry,
        memory: MemoryStore,
        audit: AuditLog,
        policy_version: str = "policy-0.1.0",
    ) -> None:
        self.vm = DclVirtualMachine(
            evidence=evidence,
            memory=memory,
            audit=audit,
            policy_version=policy_version,
        )
        self.audit = audit
        self.policy_version = policy_version

    def execute_mesh(
        self,
        dcb_blobs: List[bytes],
        *,
        correlation_id: Optional[str] = None,
    ) -> MeshExecutionReport:
        corr = correlation_id or generate_canonical_id("workflow")
        ordered = resolve_link_order(dcb_blobs)

        report = MeshExecutionReport(
            correlation_id=corr,
            execution_order=tuple(name for name, _, _ in ordered),
        )

        for unit_name, blob, _decoded in ordered:
            unit_rep = self.vm.execute_dcb(blob, correlation_id=corr)
            report.unit_reports[unit_name] = unit_rep
            report.total_instructions += unit_rep.instructions_executed
            for r_name, r_meta in unit_rep.banks.g_bank_routes.items():
                report.routed_messages.append(
                    MeshRouteDelivery(
                        from_unit=unit_name,
                        route_name=r_name,
                        target_unit=r_meta["target_unit"],
                        classification=r_meta["classification"],
                    )
                )

        if self.audit.available:
            self.audit.append(
                event_type="dcvm.mesh.executed",
                actor_id=self.vm.VM_ACTOR_ID,
                correlation_id=corr,
                target_id="hd-dots:mesh:primary",
                outcome="COMPLETED",
                policy_version=self.policy_version,
                details={
                    "units": len(ordered),
                    "total_instructions": report.total_instructions,
                    "routes": len(report.routed_messages),
                },
            )
        return report
