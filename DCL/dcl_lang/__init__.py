"""DCL 0.2 (DOTS Cognitive Language) compiler frontend, .dcb bytecode, and DCVM."""

from .ast_nodes import (
    AffectDecl,
    ClaimDecl,
    CommandStmt,
    MemoryDecl,
    ProposeStmt,
    SignalDecl,
    UnitDecl,
    VerifyStmt,
)
from .bytecode import (
    DCB_MAGIC,
    DclBytecodeError,
    DclOpcode,
    DecodedDcb,
    compile_to_dcb,
    decode_dcb,
    disassemble_dcb,
)
from .ir import CognitiveIR, IrInstruction, lower_to_ir
from .lexer import DclLexError, Token, TokenKind, tokenize
from .linker import (
    DclLinkError,
    DclMesh,
    MeshExecutionReport,
    MeshRouteDelivery,
    resolve_link_order,
)
from .parser import DclParseError, parse_dcl
from .runtime import DclExecutionContext, DclRuntime
from .validator import DclGovernanceError, ValidationDiagnostic, validate_unit
from .vm import DclVirtualMachine, DclVmTrap, VmExecutionReport, VmRegisterBanks

__all__ = [
    "AffectDecl",
    "ClaimDecl",
    "CognitiveIR",
    "CommandStmt",
    "DCB_MAGIC",
    "DclBytecodeError",
    "DclExecutionContext",
    "DclGovernanceError",
    "DclLexError",
    "DclLinkError",
    "DclMesh",
    "DclOpcode",
    "DclParseError",
    "DclRuntime",
    "DclVirtualMachine",
    "DclVmTrap",
    "DecodedDcb",
    "IrInstruction",
    "MemoryDecl",
    "MeshExecutionReport",
    "MeshRouteDelivery",
    "ProposeStmt",
    "SignalDecl",
    "Token",
    "TokenKind",
    "UnitDecl",
    "ValidationDiagnostic",
    "VerifyStmt",
    "VmExecutionReport",
    "VmRegisterBanks",
    "compile_to_dcb",
    "decode_dcb",
    "disassemble_dcb",
    "lower_to_ir",
    "parse_dcl",
    "resolve_link_order",
    "tokenize",
    "validate_unit",
]
