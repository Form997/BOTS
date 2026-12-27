"""DCL Binary Bytecode (.dcb) compiler, decoder, and disassembler.

Binary layout (big-endian):
  [0..4)    Magic bytes: b"DCLB"
  [4..6)    Format version: uint8 major (3), uint8 minor (0)
  [6..10)   Constant pool length (uint32) + UTF-8 JSON constant pool
  [...]     Instruction stream length (uint32) + binary opcode stream
            Each instruction: uint8 opcode + uint16 const_idx
  [last 32] Raw SHA-256 digest over all preceding bytes
"""

from __future__ import annotations

import hashlib
import json
import math
import struct
from dataclasses import dataclass, fields
from enum import IntEnum
from typing import Any, Dict, List, Tuple, get_args, get_origin, get_type_hints, Union

from . import ast_nodes as ast
from .validator import validate_unit
from .lexer import tokenize, TokenKind, DclLexError

from .ir import CognitiveIR

DCB_MAGIC = b"DCLB"
DCB_VERSION_MAJOR = 3
DCB_VERSION_MINOR = 0
MAX_DCB_BYTES = 16 * 1024 * 1024
MAX_STATEMENTS = 65535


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


# Opcode operands map back to the existing, normative DCL AST. No parallel
# general-purpose language or duplicate governance rules are introduced.
_OPCODE_AST = {
    DclOpcode.OP_REG_SIG: ast.SignalDecl,
    DclOpcode.OP_NEW_CLM: ast.ClaimDecl,
    DclOpcode.OP_SET_AFF: ast.AffectDecl,
    DclOpcode.OP_VER_CLM: ast.VerifyStmt,
    DclOpcode.OP_PROPOSE: ast.ProposeStmt,
    DclOpcode.OP_STG_CMD: ast.CommandStmt,
    DclOpcode.OP_ING_MEM: ast.MemoryDecl,
    DclOpcode.OP_REG_RFX: ast.ReflexDecl,
    DclOpcode.OP_NEW_SBX: ast.SandboxDecl,
    DclOpcode.OP_REG_NOD: ast.NodeDecl,
    DclOpcode.OP_ABSTAIN: ast.AbstainStmt,
    DclOpcode.OP_USE_MOD: ast.UseDecl,
    DclOpcode.OP_ROUTE: ast.RouteStmt,
    DclOpcode.OP_GUARD: ast.GuardStmt,
    DclOpcode.OP_REG_AGT: ast.AgentDecl,
    DclOpcode.OP_DELEGATE: ast.DelegateStmt,
    DclOpcode.OP_DISPUTE: ast.DisputeStmt,
    DclOpcode.OP_RECALL: ast.RecallStmt,
    DclOpcode.OP_PLAN: ast.PlanStmt,
    DclOpcode.OP_REVOKE: ast.RevokeStmt,
    DclOpcode.OP_REFLECT: ast.ReflectStmt,
}
_OPERAND_TYPES = {op: get_type_hints(cls) for op, cls in _OPCODE_AST.items()}


def _typed_operand(value: Any, kind: Any) -> bool:
    origin = get_origin(kind)
    args = get_args(kind)
    if origin is Union:
        return any(_typed_operand(value, t) for t in args)
    if origin is tuple:
        return isinstance(value, list) and all(_typed_operand(v, args[0]) for v in value)
    if origin is dict:
        return isinstance(value, dict) and all(
            _typed_operand(k, args[0]) and _typed_operand(v, args[1])
            for k, v in value.items()
        )
    if kind is float:
        try:
            return type(value) in (int, float) and math.isfinite(value)
        except OverflowError:
            return False
    return type(value) is kind


_IDENT_FIELDS = {"name", "modality", "epistemic_state", "claim_name", "goal_name", "command_name",
                 "risk_class", "memory_class", "net_policy", "release_gate", "trust_status",
                 "unit_name", "alias", "source_name", "classification", "expected_state",
                 "action_name", "agent_name", "sandbox", "claim_a", "claim_b", "target_name"}
_IDENT_LIST_FIELDS = {"sources", "evidence_names"}


def _valid_ident(value: str) -> bool:
    try:
        tokens = tokenize(value)
        return len(tokens) == 2 and tokens[0].kind == TokenKind.IDENT and tokens[0].value == value
    except DclLexError:
        return False


def _statement(op: DclOpcode, arg: Dict[str, Any], pc: int) -> ast.Statement:
    cls = _OPCODE_AST[op]
    types = _OPERAND_TYPES[op]
    expected = {f.name for f in fields(cls)} - {"line"}
    if not isinstance(arg, dict) or set(arg) != expected:
        raise DclBytecodeError(f"Invalid operand fields for {op.name} at instruction {pc}.")
    for key in expected:
        if not _typed_operand(arg[key], types[key]):
            raise DclBytecodeError(f"Invalid operand type for {op.name}.{key} at instruction {pc}.")
        if (key in _IDENT_FIELDS or (key == "target" and op == DclOpcode.OP_SET_AFF)) and not _valid_ident(arg[key]):
            raise DclBytecodeError(f"Invalid DCL identifier {op.name}.{key} at instruction {pc}.")
        if key in _IDENT_LIST_FIELDS and not all(_valid_ident(v) for v in arg[key]):
            raise DclBytecodeError(f"Invalid DCL reference list {op.name}.{key} at instruction {pc}.")
    return cls(**arg, line=pc + 1)


def validate_decoded_program(decoded: DecodedDcb) -> None:
    """Reuse DCL-G-01..18 on decoded operands before any runtime side effect."""
    statements = tuple(_statement(op, decoded.constants[idx], pc)
                       for pc, (op, idx) in enumerate(decoded.instructions)
                       if op != DclOpcode.OP_HALT)
    validate_unit(ast.UnitDecl(decoded.unit_name, decoded.unit_version, statements, 1))


def _object_no_duplicates(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DclBytecodeError(f"Duplicate JSON member in constant pool: {key!r}.")
        result[key] = value
    return result


def _reject_nonfinite(value: str) -> Any:
    raise DclBytecodeError(f"Non-finite JSON number in constant pool: {value}.")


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
    if len(ir.instructions) > MAX_STATEMENTS:
        raise DclBytecodeError("Too many DCL statements for uint16 constant indices.")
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

    const_bytes = json.dumps(constants, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")

    body = bytearray()
    body.extend(DCB_MAGIC)
    body.extend(struct.pack(">BB", DCB_VERSION_MAJOR, DCB_VERSION_MINOR))
    body.extend(struct.pack(">I", len(const_bytes)))
    body.extend(const_bytes)
    body.extend(struct.pack(">I", len(code_buf)))
    body.extend(code_buf)

    if len(body) + 32 > MAX_DCB_BYTES:
        raise DclBytecodeError("Bytecode exceeds the development profile size limit.")
    digest = hashlib.sha256(bytes(body)).digest()
    body.extend(digest)
    return bytes(body)


def decode_dcb(blob: bytes) -> DecodedDcb:
    """Verify `.dcb` magic header and SHA-256 trailer, then decode instructions."""
    if len(blob) > MAX_DCB_BYTES:
        raise DclBytecodeError("Bytecode exceeds the development profile size limit.")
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
    if (ver_major, ver_minor) != (DCB_VERSION_MAJOR, DCB_VERSION_MINOR):
        raise DclBytecodeError("Unsupported DCLB version; recompile .dcog to DCLB/3.0.")

    (const_len,) = struct.unpack_from(">I", payload, offset)
    offset += 4
    if offset + const_len + 4 > len(payload):
        raise DclBytecodeError("Corrupted .dcb constant pool length.")
    const_raw = payload[offset : offset + const_len]
    offset += const_len
    try:
        constants = json.loads(const_raw.decode("utf-8"), object_pairs_hook=_object_no_duplicates,
                               parse_constant=_reject_nonfinite)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise DclBytecodeError(f"Invalid .dcb constant pool JSON: {exc}") from exc
    if not isinstance(constants, list) or not constants or len(constants) > MAX_STATEMENTS + 1:
        raise DclBytecodeError("Corrupted .dcb constant pool.")

    (code_len,) = struct.unpack_from(">I", payload, offset)
    offset += 4
    code_raw = payload[offset : offset + code_len]
    if offset + code_len != len(payload) or code_len == 0 or code_len % 3 != 0:
        raise DclBytecodeError("Corrupted .dcb instruction stream length.")

    if code_len // 3 != len(constants):
        raise DclBytecodeError("DCLB/3.0 requires one constant per statement plus metadata and HALT.")
    instructions: List[Tuple[DclOpcode, int]] = []
    for pos in range(0, code_len, 3):
        op_byte, const_idx = struct.unpack_from(">BH", code_raw, pos)
        try:
            op = DclOpcode(op_byte)
        except ValueError as exc:
            raise DclBytecodeError(f"Unknown DCL opcode: 0x{op_byte:02X}") from exc
        if const_idx >= len(constants):
            raise DclBytecodeError(f"Constant index {const_idx} out of bounds.")
        pc = pos // 3
        if pos == code_len - 3:
            if op != DclOpcode.OP_HALT or const_idx != 0:
                raise DclBytecodeError("Final instruction must be OP_HALT with constant 0.")
        else:
            if op == DclOpcode.OP_HALT or const_idx != pc + 1:
                raise DclBytecodeError("Noncanonical instruction order or premature OP_HALT.")
            _statement(op, constants[const_idx], pc)
        instructions.append((op, const_idx))

    meta = constants[0]
    if (not isinstance(meta, dict) or set(meta) != {"unit_name", "unit_version", "ir_digest"}
            or not all(isinstance(v, str) for v in meta.values())
            or not _valid_ident(meta["unit_name"])
            or len(meta["unit_version"].split(".")) != 3
            or not all(p.isascii() and p.isdigit() for p in meta["unit_version"].split("."))
            or len(meta["ir_digest"]) != 64
            or any(c not in "0123456789abcdef" for c in meta["ir_digest"])):
        raise DclBytecodeError("Invalid .dcb unit metadata.")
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
