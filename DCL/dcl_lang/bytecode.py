"""DCL Binary Bytecode (.dcb) compiler, decoder, and disassembler.

Binary layout (big-endian):
  [0..4)    Magic bytes: b"DCLB"
  [4..6)    Format version: uint8 major (0), uint8 minor (2)
  [6..10)   Constant pool length (uint32) + UTF-8 JSON constant pool
  [...]     Instruction stream length (uint32) + binary opcode stream
            Each instruction: uint8 opcode + uint16 const_idx
  [last 32] Raw SHA-256 digest over all preceding bytes
"""

from __future__ import annotations

import hashlib
import json
import struct
from dataclasses import dataclass
from enum import IntEnum
from typing import Any, Dict, List, Tuple

from .ir import CognitiveIR

DCB_MAGIC = b"DCLB"
DCB_VERSION_MAJOR = 3
DCB_VERSION_MINOR = 0


class DclOpcode(IntEnum):
    OP_REG_SIG = 0x10
    OP_NEW_CLM = 0x11
    OP_SET_AFF = 0x12
    OP_VER_CLM = 0x13
    OP_PROPOSE = 0x14
    OP_STG_CMD = 0x15
    OP_ING_MEM = 0x16
    OP_REG_RFX = 0x17
    OP_NEW_SBX = 0x18
    OP_REG_NOD = 0x19
    OP_ABSTAIN = 0x1A
    OP_USE_MOD = 0x1B
    OP_ROUTE = 0x1C
    OP_GUARD = 0x1D
    OP_REG_AGT = 0x1E
    OP_DELEGATE = 0x1F
    OP_DISPUTE = 0x20
    OP_RECALL = 0x21
    OP_PLAN = 0x22
    OP_REVOKE = 0x23
    OP_REFLECT = 0x24
    OP_HALT = 0xFF


_IR_TO_OPCODE: Dict[str, DclOpcode] = {
    "REGISTER_SIGNAL": DclOpcode.OP_REG_SIG,
    "CREATE_CLAIM": DclOpcode.OP_NEW_CLM,
    "ATTACH_AFFECT": DclOpcode.OP_SET_AFF,
    "VERIFY_CLAIM": DclOpcode.OP_VER_CLM,
    "PROPOSE_GOAL": DclOpcode.OP_PROPOSE,
    "STAGE_COMMAND": DclOpcode.OP_STG_CMD,
    "INGEST_MEMORY": DclOpcode.OP_ING_MEM,
    "REGISTER_REFLEX": DclOpcode.OP_REG_RFX,
    "DECLARE_SANDBOX": DclOpcode.OP_NEW_SBX,
    "DECLARE_NODE": DclOpcode.OP_REG_NOD,
    "RECORD_ABSTAIN": DclOpcode.OP_ABSTAIN,
    "USE_UNIT": DclOpcode.OP_USE_MOD,
    "ROUTE_SIGNAL": DclOpcode.OP_ROUTE,
    "EVAL_GUARD": DclOpcode.OP_GUARD,
    "REGISTER_AGENT": DclOpcode.OP_REG_AGT,
    "DELEGATE_TASK": DclOpcode.OP_DELEGATE,
    "DISPUTE_CLAIMS": DclOpcode.OP_DISPUTE,
    "RECALL_MEMORY": DclOpcode.OP_RECALL,
    "DECLARE_PLAN": DclOpcode.OP_PLAN,
    "REVOKE_TARGET": DclOpcode.OP_REVOKE,
    "REFLECT_STATE": DclOpcode.OP_REFLECT,
}


class DclBytecodeError(ValueError):
    """Raised when a .dcb binary artifact is malformed or fails integrity verification."""


@dataclass(frozen=True)
class DecodedDcb:
    version: Tuple[int, int]
    unit_name: str
    unit_version: str
    ir_digest: str
    constants: List[Any]
    instructions: List[Tuple[DclOpcode, int]]
    sha256_hex: str


def compile_to_dcb(ir: CognitiveIR) -> bytes:
    """Compile validated CognitiveIR into a sealed `.dcb` binary bytecode artifact."""
    constants: List[Any] = [
        {
            "unit_name": ir.unit_name,
            "unit_version": ir.unit_version,
            "ir_digest": ir.ir_digest,
        }
    ]
    code_buf = bytearray()

    for inst in ir.instructions:
        opcode = _IR_TO_OPCODE.get(inst.opcode)
        if opcode is None:
            raise DclBytecodeError(f"Unsupported IR opcode for .dcb: {inst.opcode}")
        const_idx = len(constants)
        constants.append(inst.args)
        code_buf.extend(struct.pack(">BH", int(opcode), const_idx))

    # Append explicit HALT instruction pointing to metadata constant 0.
    code_buf.extend(struct.pack(">BH", int(DclOpcode.OP_HALT), 0))

    const_bytes = json.dumps(constants, sort_keys=True, separators=(",", ":")).encode("utf-8")

    body = bytearray()
    body.extend(DCB_MAGIC)
    body.extend(struct.pack(">BB", DCB_VERSION_MAJOR, DCB_VERSION_MINOR))
    body.extend(struct.pack(">I", len(const_bytes)))
    body.extend(const_bytes)
    body.extend(struct.pack(">I", len(code_buf)))
    body.extend(code_buf)

    digest = hashlib.sha256(bytes(body)).digest()
    body.extend(digest)
    return bytes(body)


def decode_dcb(blob: bytes) -> DecodedDcb:
    """Verify `.dcb` magic header and SHA-256 trailer, then decode instructions."""
    if len(blob) < 4 + 2 + 4 + 4 + 32:
        raise DclBytecodeError("Bytecode artifact is too short to be valid .dcb.")
    if blob[:4] != DCB_MAGIC:
        raise DclBytecodeError("Invalid .dcb magic header (expected 'DCLB').")

    payload = blob[:-32]
    claimed_digest = blob[-32:]
    actual_digest = hashlib.sha256(payload).digest()
    if actual_digest != claimed_digest:
        raise DclBytecodeError("Bytecode SHA-256 integrity check failed (tampered .dcb).")

    offset = 4
    ver_major, ver_minor = struct.unpack_from(">BB", payload, offset)
    offset += 2

    (const_len,) = struct.unpack_from(">I", payload, offset)
    offset += 4
    const_raw = payload[offset : offset + const_len]
    offset += const_len
    constants = json.loads(const_raw.decode("utf-8"))
    if not isinstance(constants, list) or not constants:
        raise DclBytecodeError("Corrupted .dcb constant pool.")

    (code_len,) = struct.unpack_from(">I", payload, offset)
    offset += 4
    code_raw = payload[offset : offset + code_len]
    if len(code_raw) != code_len or code_len % 3 != 0:
        raise DclBytecodeError("Corrupted .dcb instruction stream length.")

    instructions: List[Tuple[DclOpcode, int]] = []
    for pos in range(0, code_len, 3):
        op_byte, const_idx = struct.unpack_from(">BH", code_raw, pos)
        try:
            op = DclOpcode(op_byte)
        except ValueError as exc:
            raise DclBytecodeError(f"Unknown DCL opcode: 0x{op_byte:02X}") from exc
        if const_idx >= len(constants):
            raise DclBytecodeError(f"Constant index {const_idx} out of bounds.")
        instructions.append((op, const_idx))

    meta = constants[0]
    return DecodedDcb(
        version=(ver_major, ver_minor),
        unit_name=meta["unit_name"],
        unit_version=meta["unit_version"],
        ir_digest=meta["ir_digest"],
        constants=constants,
        instructions=instructions,
        sha256_hex=actual_digest.hex(),
    )


def disassemble_dcb(blob: bytes) -> List[str]:
    """Produce human-readable disassembly of a `.dcb` binary."""
    decoded = decode_dcb(blob)
    lines = [
        f"; DCLB v{decoded.version[0]}.{decoded.version[1]} unit={decoded.unit_name} v{decoded.unit_version} sha256={decoded.sha256_hex[:16]}..."
    ]
    for pc, (op, idx) in enumerate(decoded.instructions):
        lines.append(f"{pc:04d}  {op.name:<12}  #{idx}")
    return lines
