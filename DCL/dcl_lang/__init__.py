"""DCL 0.1 (DOTS Cognitive Language) bootstrap compiler frontend, IR, and runtime."""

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
from .ir import CognitiveIR, IrInstruction, lower_to_ir
from .lexer import DclLexError, Token, TokenKind, tokenize
from .parser import DclParseError, parse_dcl
from .runtime import DclExecutionContext, DclRuntime
from .validator import DclGovernanceError, ValidationDiagnostic, validate_unit

__all__ = [
    "AffectDecl",
    "ClaimDecl",
    "CognitiveIR",
    "CommandStmt",
    "DclExecutionContext",
    "DclGovernanceError",
    "DclLexError",
    "DclParseError",
    "DclRuntime",
    "IrInstruction",
    "MemoryDecl",
    "ProposeStmt",
    "SignalDecl",
    "Token",
    "TokenKind",
    "UnitDecl",
    "ValidationDiagnostic",
    "VerifyStmt",
    "lower_to_ir",
    "parse_dcl",
    "tokenize",
    "validate_unit",
]
