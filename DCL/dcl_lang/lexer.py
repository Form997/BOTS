"""DCL 0.1 Lexer — tokenizes `.dcog` source files with line and column positions."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import List


class TokenKind(str, Enum):
    IDENT = "IDENT"
    STRING = "STRING"
    NUMBER = "NUMBER"
    VERSION = "VERSION"
    CLASSIF = "CLASSIF"
    LBRACE = "LBRACE"
    RBRACE = "RBRACE"
    LBRACKET = "LBRACKET"
    RBRACKET = "RBRACKET"
    LPAREN = "LPAREN"
    RPAREN = "RPAREN"
    COLON = "COLON"
    ASSIGN = "ASSIGN"  # :=
    EQUALS = "EQUALS"  # =
    COMMA = "COMMA"
    SEMICOLON = "SEMICOLON"
    EOF = "EOF"


@dataclass(frozen=True)
class Token:
    kind: TokenKind
    value: str
    line: int
    column: int


class DclLexError(SyntaxError):
    def __init__(self, message: str, line: int, column: int) -> None:
        super().__init__(f"DCL Lex Error at {line}:{column}: {message}")
        self.line = line
        self.column = column


def tokenize(source: str) -> List[Token]:
    tokens: List[Token] = []
    i = 0
    n = len(source)
    line = 1
    col = 1

    def advance(count: int = 1) -> None:
        nonlocal i, line, col
        for _ in range(count):
            if source[i] == "\n":
                line += 1
                col = 1
            else:
                col += 1
            i += 1

    while i < n:
        ch = source[i]

        if ch in " \t\r\n":
            advance()
            continue

        if ch == "#":
            while i < n and source[i] != "\n":
                advance()
            continue

        start_line, start_col = line, col

        # Two-char operator :=
        if ch == ":" and i + 1 < n and source[i + 1] == "=":
            tokens.append(Token(TokenKind.ASSIGN, ":=", start_line, start_col))
            advance(2)
            continue

        single_map = {
            "{": TokenKind.LBRACE,
            "}": TokenKind.RBRACE,
            "[": TokenKind.LBRACKET,
            "]": TokenKind.RBRACKET,
            "(": TokenKind.LPAREN,
            ")": TokenKind.RPAREN,
            ":": TokenKind.COLON,
            "=": TokenKind.EQUALS,
            ",": TokenKind.COMMA,
            ";": TokenKind.SEMICOLON,
        }
        if ch in single_map:
            tokens.append(Token(single_map[ch], ch, start_line, start_col))
            advance()
            continue

        # Classification literal: @public, @internal, @confidential, @restricted
        if ch == "@":
            advance()
            buf = []
            while i < n and (source[i].isalnum() or source[i] == "_"):
                buf.append(source[i])
                advance()
            if not buf:
                raise DclLexError("Expected classification name after '@'.", start_line, start_col)
            tokens.append(Token(TokenKind.CLASSIF, "".join(buf), start_line, start_col))
            continue

        # String literal "..."
        if ch == '"':
            advance()
            buf = []
            while i < n and source[i] != '"':
                if source[i] == "\\" and i + 1 < n:
                    advance()
                    esc = source[i]
                    buf.append({'"': '"', "\\": "\\", "n": "\n", "t": "\t"}.get(esc, esc))
                    advance()
                elif source[i] == "\n":
                    raise DclLexError("Unterminated string literal.", start_line, start_col)
                else:
                    buf.append(source[i])
                    advance()
            if i >= n:
                raise DclLexError("Unterminated string literal.", start_line, start_col)
            advance()  # closing quote
            tokens.append(Token(TokenKind.STRING, "".join(buf), start_line, start_col))
            continue

        # Number (optional leading '-')
        if ch.isdigit() or (ch == "-" and i + 1 < n and source[i + 1].isdigit()):
            buf = []
            if ch == "-":
                buf.append(ch)
                advance()
            dot_seen = False
            while i < n and (source[i].isdigit() or (source[i] == "." and not dot_seen)):
                if source[i] == ".":
                    dot_seen = True
                buf.append(source[i])
                advance()
            tokens.append(Token(TokenKind.NUMBER, "".join(buf), start_line, start_col))
            continue

        # Version literal vMAJOR.MINOR.PATCH (e.g. v0.1.0), not identifiers like v2_council
        if ch == "v" and i + 1 < n and source[i + 1].isdigit():
            look = i + 1
            while look < n and (source[look].isdigit() or source[look] == "."):
                look += 1
            if look < n and (source[look].isalpha() or source[look] in "_-"):
                pass  # Fall through to identifier lexing
            else:
                advance()
                buf = []
                while i < n and (source[i].isdigit() or source[i] == "."):
                    buf.append(source[i])
                    advance()
                ver = "".join(buf)
                parts = ver.split(".")
                if len(parts) != 3 or not all(p.isdigit() for p in parts):
                    raise DclLexError(f"Invalid version literal 'v{ver}'.", start_line, start_col)
                tokens.append(Token(TokenKind.VERSION, ver, start_line, start_col))
                continue

        # Identifier / Keyword
        if ch.isalpha() or ch == "_":
            buf = []
            while i < n and (source[i].isalnum() or source[i] in "_-"):
                buf.append(source[i])
                advance()
            tokens.append(Token(TokenKind.IDENT, "".join(buf), start_line, start_col))
            continue

        raise DclLexError(f"Unexpected character '{ch}'.", start_line, start_col)

    tokens.append(Token(TokenKind.EOF, "", line, col))
    return tokens
