"""Interactive DCL (`.dcog`) Cognitive REPL backed by DCVM."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Optional

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from CORE.dots_foundation import AuditLog, EvidenceRegistry
from DCL.dcl_lang import (
    DclGovernanceError,
    DclLexError,
    DclParseError,
    DclVirtualMachine,
    VmExecutionReport,
    compile_to_dcb,
    lower_to_ir,
    parse_dcl,
)
from MEMORY.dots_memory import MemoryStore


class DclReplSession:
    """Stateful interactive DCL session that validates & executes statements on DCVM."""

    def __init__(self, unit_name: str = "repl_session") -> None:
        self.unit_name = unit_name
        self.statements: List[str] = []
        self.last_report: Optional[VmExecutionReport] = None

    def _build_source(self, candidate: Optional[str] = None) -> str:
        lines = list(self.statements)
        if candidate is not None:
            lines.append(candidate)
        body = "\n    ".join(lines)
        return f"unit {self.unit_name} v0.3.0 {{\n    {body}\n}}\n"

    def eval_line(self, raw_line: str) -> str:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            return ""
        if line == ":reset":
            self.statements.clear()
            self.last_report = None
            return "Session reset."
        if line == ":source":
            return self._build_source()
        if line == ":banks":
            if self.last_report is None:
                return "No statements executed yet."
            b = self.last_report.banks
            return (
                f"E_BANK(signals={len(b.e_bank_signals)}, claims={len(b.e_bank_claims)}, abstentions={len(b.e_bank_abstentions)}) "
                f"A_BANK(affects={len(b.a_bank_affects)}) "
                f"G_BANK(proposals={len(b.g_bank_proposals)}, commands={len(b.g_bank_commands)}, guards={len(b.g_bank_guards)}) "
                f"M_BANK(memories={len(b.m_bank_memories)})"
            )

        candidate_src = self._build_source(line)
        try:
            ir = lower_to_ir(parse_dcl(candidate_src))
            dcb = compile_to_dcb(ir)
            audit = AuditLog()
            vm = DclVirtualMachine(
                evidence=EvidenceRegistry(),
                memory=MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit),
                audit=audit,
            )
            report = vm.execute_dcb(dcb)
        except (DclLexError, DclParseError, DclGovernanceError, ValueError, PermissionError) as exc:
            return f"REJECTED: {exc}"

        self.statements.append(line)
        self.last_report = report
        return f"OK (ops={report.instructions_executed}, dcb={len(dcb)} bytes)"


def main() -> int:
    session = DclReplSession()
    print("HAI DAT DOTS — DCL Interactive REPL (.dcog -> .dcb -> DCVM)")
    print("Commands: :banks, :source, :reset, :quit")
    while True:
        try:
            line = input("dcog> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if line.strip() in {":quit", ":exit"}:
            break
        out = session.eval_line(line)
        if out:
            print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
