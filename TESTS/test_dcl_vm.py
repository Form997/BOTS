"""Executable tests for DCL .dcb binary bytecode format and DCVM register-bank isolation."""

from __future__ import annotations

import hashlib
import json
import struct
import unittest
from pathlib import Path

from CORE.dots_foundation import AuditLog, EpistemicState, EvidenceRegistry
from DCL.dcl_lang import (
    DCB_MAGIC,
    DclBytecodeError,
    DclOpcode,
    DclVirtualMachine,
    DclVmTrap,
    compile_to_dcb,
    decode_dcb,
    disassemble_dcb,
    lower_to_ir,
    parse_dcl,
)
from MEMORY.dots_memory import MemoryStore
from NEURAL_SYSTEM.cns_core import GoalStatus

REPO_ROOT = Path(__file__).resolve().parents[1]
PROGRAMS = [
    REPO_ROOT / "DCL" / "examples" / "thermal_guard.dcog",
    REPO_ROOT / "DCL" / "programs" / "cns_signal_guard.dcog",
    REPO_ROOT / "DCL" / "programs" / "memory_retention_policy.dcog",
]


class TestDclBytecodeAndVm(unittest.TestCase):
    def test_compile_decode_disassemble_and_execute_all_dcl_programs(self) -> None:
        for path in PROGRAMS:
            source = path.read_text(encoding="utf-8")
            ir = lower_to_ir(parse_dcl(source))
            dcb = compile_to_dcb(ir)

            # Magic header & deterministic binary output.
            self.assertTrue(dcb.startswith(DCB_MAGIC))
            self.assertEqual(dcb, compile_to_dcb(ir))

            decoded = decode_dcb(dcb)
            self.assertEqual(decoded.unit_name, ir.unit_name)
            self.assertEqual(decoded.instructions[-1][0], DclOpcode.OP_HALT)

            disasm = disassemble_dcb(dcb)
            self.assertTrue(any("OP_HALT" in line for line in disasm))

            # Execute directly on DCVM.
            audit = AuditLog()
            evidence = EvidenceRegistry()
            memory = MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit)
            vm = DclVirtualMachine(evidence=evidence, memory=memory, audit=audit)
            report = vm.execute_dcb(dcb)

            self.assertTrue(report.halted_cleanly)
            self.assertGreaterEqual(len(report.banks.e_bank_claims), 1)
            self.assertTrue(audit.verify_integrity())

    def test_cns_signal_guard_dcl_executes_governed_r3_flow_on_dcvm(self) -> None:
        src = (REPO_ROOT / "DCL" / "programs" / "cns_signal_guard.dcog").read_text(encoding="utf-8")
        dcb = compile_to_dcb(lower_to_ir(parse_dcl(src)))

        audit = AuditLog()
        evidence = EvidenceRegistry()
        memory = MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit)
        vm = DclVirtualMachine(evidence=evidence, memory=memory, audit=audit)
        report = vm.execute_dcb(dcb)

        self.assertEqual(
            report.banks.e_bank_claims["compromise_hyp"].epistemic_state,
            EpistemicState.VERIFIED,
        )
        self.assertIn("alert_salience", report.banks.a_bank_affects)
        self.assertEqual(
            report.banks.g_bank_proposals["isolate_gateway"].status,
            GoalStatus.PROPOSED,
        )
        self.assertEqual(
            report.banks.g_bank_commands["quarantine_node"].approval_id,
            "hd-dots:approval:MGR-SEC-2026-04",
        )
        self.assertEqual(len(memory.retrieve(requester_scope="scope:security")), 1)

    def test_tampered_dcb_bytecode_rejected_before_execution(self) -> None:
        src = PROGRAMS[0].read_text(encoding="utf-8")
        dcb = bytearray(compile_to_dcb(lower_to_ir(parse_dcl(src))))
        dcb[10] ^= 0xFF  # Flip a byte inside the binary

        with self.assertRaises(DclBytecodeError):
            decode_dcb(bytes(dcb))

    def test_dcvm_traps_if_handcrafted_bytecode_addresses_affect_bank_in_verify(self) -> None:
        """Even bypassing the compiler, DCVM enforces E_BANK / A_BANK isolation at opcode level."""
        constants = [
            {"unit_name": "crafted_attack", "unit_version": "0.2.0", "ir_digest": "0" * 64},
            {"name": "s1", "modality": "text", "source_id": "hd-dots:node:n1", "classification": "internal"},
            {"name": "c1", "proposition": "Rumor", "epistemic_state": "hypothesized", "sources": ["s1"], "confidence": 0.2},
            {"name": "panic", "components": {"V": -1.0, "R": 1.0, "I": 1.0, "N": 1.0, "S": 1.0}, "target": "c1"},
            {"claim_name": "c1", "procedure": "bypass", "evidence_names": ["panic"]},
        ]
        code = bytearray()
        code.extend(struct.pack(">BH", int(DclOpcode.OP_REG_SIG), 1))
        code.extend(struct.pack(">BH", int(DclOpcode.OP_NEW_CLM), 2))
        code.extend(struct.pack(">BH", int(DclOpcode.OP_SET_AFF), 3))
        code.extend(struct.pack(">BH", int(DclOpcode.OP_VER_CLM), 4))
        code.extend(struct.pack(">BH", int(DclOpcode.OP_HALT), 0))

        const_bytes = json.dumps(constants, sort_keys=True, separators=(",", ":")).encode("utf-8")
        body = bytearray(DCB_MAGIC)
        body.extend(struct.pack(">BB", 0, 2))
        body.extend(struct.pack(">I", len(const_bytes)))
        body.extend(const_bytes)
        body.extend(struct.pack(">I", len(code)))
        body.extend(code)
        body.extend(hashlib.sha256(bytes(body)).digest())

        audit = AuditLog()
        vm = DclVirtualMachine(
            evidence=EvidenceRegistry(),
            memory=MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit),
            audit=audit,
        )
        with self.assertRaises(DclVmTrap):
            vm.execute_dcb(bytes(body))


if __name__ == "__main__":
    unittest.main()
