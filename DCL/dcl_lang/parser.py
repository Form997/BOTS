"""Recursive-descent parser for DCL 0.1."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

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
    Statement,
    UnitDecl,
    UseDecl,
    VerifyStmt,
)
from .lexer import Token, TokenKind, tokenize


class DclParseError(SyntaxError):
    def __init__(self, message: str, token: Token) -> None:
        super().__init__(
            f"DCL Parse Error at {token.line}:{token.column} (got {token.kind.value} '{token.value}'): {message}"
        )
        self.token = token


class Parser:
    def __init__(self, tokens: List[Token]) -> None:
        self._tokens = tokens
        self._pos = 0

    def _peek(self) -> Token:
        return self._tokens[self._pos]

    def _advance(self) -> Token:
        tok = self._tokens[self._pos]
        self._pos += 1
        return tok

    def _expect(self, kind: TokenKind, value: Optional[str] = None) -> Token:
        tok = self._peek()
        if tok.kind != kind or (value is not None and tok.value != value):
            expected = f"{kind.value} '{value}'" if value is not None else kind.value
            raise DclParseError(f"Expected {expected}.", tok)
        return self._advance()

    def _parse_ident_list(self) -> Tuple[str, ...]:
        self._expect(TokenKind.LBRACKET)
        items: List[str] = []
        if self._peek().kind != TokenKind.RBRACKET:
            items.append(self._expect(TokenKind.IDENT).value)
            while self._peek().kind == TokenKind.COMMA:
                self._advance()
                items.append(self._expect(TokenKind.IDENT).value)
        self._expect(TokenKind.RBRACKET)
        return tuple(items)

    def parse_program(self) -> UnitDecl:
        unit_tok = self._expect(TokenKind.IDENT, "unit")
        name = self._expect(TokenKind.IDENT).value
        version = self._expect(TokenKind.VERSION).value
        self._expect(TokenKind.LBRACE)

        statements: List[Statement] = []
        while self._peek().kind != TokenKind.RBRACE:
            if self._peek().kind == TokenKind.EOF:
                raise DclParseError("Unexpected EOF inside unit block.", self._peek())
            statements.append(self._parse_statement())

        self._expect(TokenKind.RBRACE)
        self._expect(TokenKind.EOF)
        return UnitDecl(
            name=name,
            version=version,
            statements=tuple(statements),
            line=unit_tok.line,
        )

    def _parse_statement(self) -> Statement:
        tok = self._peek()
        if tok.kind != TokenKind.IDENT:
            raise DclParseError("Expected statement keyword.", tok)

        dispatch = {
            "signal": self._parse_signal,
            "claim": self._parse_claim,
            "affect": self._parse_affect,
            "verify": self._parse_verify,
            "propose": self._parse_propose,
            "command": self._parse_command,
            "memory": self._parse_memory,
            "reflex": self._parse_reflex,
            "sandbox": self._parse_sandbox,
            "node": self._parse_node,
            "abstain": self._parse_abstain,
            "use": self._parse_use,
            "route": self._parse_route,
            "guard": self._parse_guard,
            "agent": self._parse_agent,
            "delegate": self._parse_delegate,
            "dispute": self._parse_dispute,
            "recall": self._parse_recall,
            "plan": self._parse_plan,
            "revoke": self._parse_revoke,
            "reflect": self._parse_reflect,
        }
        handler = dispatch.get(tok.value)
        if handler is None:
            raise DclParseError(f"Unknown DCL statement keyword '{tok.value}'.", tok)
        return handler()

    def _parse_signal(self) -> SignalDecl:
        kw = self._expect(TokenKind.IDENT, "signal")
        name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.COLON)
        modality = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "from")
        source_id = self._expect(TokenKind.STRING).value
        classification = self._expect(TokenKind.CLASSIF).value
        self._expect(TokenKind.SEMICOLON)
        return SignalDecl(
            name=name,
            modality=modality,
            source_id=source_id,
            classification=classification,
            line=kw.line,
        )

    def _parse_claim(self) -> ClaimDecl:
        kw = self._expect(TokenKind.IDENT, "claim")
        name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.ASSIGN)
        proposition = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.IDENT, "state")
        epistemic_state = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "from")
        sources = self._parse_ident_list()
        self._expect(TokenKind.IDENT, "conf")
        if self._peek().kind == TokenKind.IDENT and self._peek().value == "uncalibrated":
            self._advance()
            conf: Optional[float] = None
        else:
            conf = float(self._expect(TokenKind.NUMBER).value)
        self._expect(TokenKind.SEMICOLON)
        return ClaimDecl(
            name=name,
            proposition=proposition,
            epistemic_state=epistemic_state,
            sources=sources,
            confidence=conf,
            line=kw.line,
        )

    def _parse_affect(self) -> AffectDecl:
        kw = self._expect(TokenKind.IDENT, "affect")
        name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.ASSIGN)
        self._expect(TokenKind.LPAREN)
        components: Dict[str, float] = {}
        while True:
            axis = self._expect(TokenKind.IDENT).value
            self._expect(TokenKind.EQUALS)
            val = float(self._expect(TokenKind.NUMBER).value)
            if axis in components:
                raise DclParseError(f"Duplicate affect axis {axis!r}.", kw)
            components[axis] = val
            if self._peek().kind == TokenKind.COMMA:
                self._advance()
                continue
            break
        self._expect(TokenKind.RPAREN)
        self._expect(TokenKind.IDENT, "on")
        target = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.SEMICOLON)
        return AffectDecl(name=name, components=components, target=target, line=kw.line)

    def _parse_verify(self) -> VerifyStmt:
        kw = self._expect(TokenKind.IDENT, "verify")
        claim_name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "via")
        procedure = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.IDENT, "using")
        evidence_names = self._parse_ident_list()
        self._expect(TokenKind.SEMICOLON)
        return VerifyStmt(
            claim_name=claim_name,
            procedure=procedure,
            evidence_names=evidence_names,
            line=kw.line,
        )

    def _parse_propose(self) -> ProposeStmt:
        kw = self._expect(TokenKind.IDENT, "propose")
        goal_name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "outcome")
        outcome = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.IDENT, "when")
        when_condition = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.IDENT, "risk")
        risk_class = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "evidence")
        evidence_names = self._parse_ident_list()
        self._expect(TokenKind.SEMICOLON)
        return ProposeStmt(
            goal_name=goal_name,
            outcome=outcome,
            when_condition=when_condition,
            risk_class=risk_class,
            evidence_names=evidence_names,
            line=kw.line,
        )

    def _parse_command(self) -> CommandStmt:
        kw = self._expect(TokenKind.IDENT, "command")
        command_name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "cap")
        capability = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.IDENT, "on")
        target = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.IDENT, "risk")
        risk_class = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "approval")
        if self._peek().kind == TokenKind.IDENT and self._peek().value == "none":
            self._advance()
            approval_ref: Optional[str] = None
        else:
            approval_ref = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.SEMICOLON)
        return CommandStmt(
            command_name=command_name,
            capability=capability,
            target=target,
            risk_class=risk_class,
            approval_ref=approval_ref,
            line=kw.line,
        )

    def _parse_memory(self) -> MemoryDecl:
        kw = self._expect(TokenKind.IDENT, "memory")
        name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "class")
        memory_class = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "scope")
        scope = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.IDENT, "important")
        imp_tok = self._expect(TokenKind.IDENT)
        if imp_tok.value not in {"true", "false"}:
            raise DclParseError("Expected 'true' or 'false' for important flag.", imp_tok)
        self._expect(TokenKind.ASSIGN)
        content = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.SEMICOLON)
        return MemoryDecl(
            name=name,
            memory_class=memory_class,
            scope=scope,
            important=(imp_tok.value == "true"),
            content=content,
            line=kw.line,
        )

    def _parse_string_list(self) -> Tuple[str, ...]:
        self._expect(TokenKind.LBRACKET)
        items: List[str] = []
        if self._peek().kind != TokenKind.RBRACKET:
            items.append(self._expect(TokenKind.STRING).value)
            while self._peek().kind == TokenKind.COMMA:
                self._advance()
                items.append(self._expect(TokenKind.STRING).value)
        self._expect(TokenKind.RBRACKET)
        return tuple(items)

    def _parse_reflex(self) -> ReflexDecl:
        kw = self._expect(TokenKind.IDENT, "reflex")
        name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "on")
        trigger = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.IDENT, "limit")
        limit = float(self._expect(TokenKind.NUMBER).value)
        self._expect(TokenKind.IDENT, "cap")
        capability = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.IDENT, "risk")
        risk_class = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.SEMICOLON)
        return ReflexDecl(
            name=name,
            trigger=trigger,
            limit=limit,
            capability=capability,
            risk_class=risk_class,
            line=kw.line,
        )

    def _parse_sandbox(self) -> SandboxDecl:
        kw = self._expect(TokenKind.IDENT, "sandbox")
        name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "branch")
        branch = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.IDENT, "cpu")
        cpu_limit = float(self._expect(TokenKind.NUMBER).value)
        self._expect(TokenKind.IDENT, "mem")
        mem_limit = float(self._expect(TokenKind.NUMBER).value)
        self._expect(TokenKind.IDENT, "net")
        net_policy = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "release_gate")
        release_gate = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.SEMICOLON)
        return SandboxDecl(
            name=name,
            branch=branch,
            cpu_limit=cpu_limit,
            mem_limit=mem_limit,
            net_policy=net_policy,
            release_gate=release_gate,
            line=kw.line,
        )

    def _parse_node(self) -> NodeDecl:
        kw = self._expect(TokenKind.IDENT, "node")
        name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "class")
        node_class = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.IDENT, "declare")
        declared_caps = self._parse_string_list()
        self._expect(TokenKind.IDENT, "grant")
        granted_caps = self._parse_string_list()
        self._expect(TokenKind.IDENT, "trust")
        trust_status = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.SEMICOLON)
        return NodeDecl(
            name=name,
            node_class=node_class,
            declared_caps=declared_caps,
            granted_caps=granted_caps,
            trust_status=trust_status,
            line=kw.line,
        )

    def _parse_abstain(self) -> AbstainStmt:
        kw = self._expect(TokenKind.IDENT, "abstain")
        name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "when")
        missing_evidence = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.IDENT, "reason")
        reason = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.SEMICOLON)
        return AbstainStmt(
            name=name,
            missing_evidence=missing_evidence,
            reason=reason,
            line=kw.line,
        )

    def _parse_use(self) -> UseDecl:
        kw = self._expect(TokenKind.IDENT, "use")
        unit_name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "as")
        alias = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.SEMICOLON)
        return UseDecl(unit_name=unit_name, alias=alias, line=kw.line)

    def _parse_route(self) -> RouteStmt:
        kw = self._expect(TokenKind.IDENT, "route")
        name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "from")
        source_name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "to")
        target_unit = self._expect(TokenKind.STRING).value
        classification = self._expect(TokenKind.CLASSIF).value
        self._expect(TokenKind.SEMICOLON)
        return RouteStmt(
            name=name,
            source_name=source_name,
            target_unit=target_unit,
            classification=classification,
            line=kw.line,
        )

    def _parse_guard(self) -> GuardStmt:
        kw = self._expect(TokenKind.IDENT, "guard")
        name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "when")
        claim_name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "is")
        expected_state = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "then")
        action_name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.SEMICOLON)
        return GuardStmt(
            name=name,
            claim_name=claim_name,
            expected_state=expected_state,
            action_name=action_name,
            line=kw.line,
        )

    def _parse_agent(self) -> AgentDecl:
        kw = self._expect(TokenKind.IDENT, "agent")
        name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "role")
        role = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.IDENT, "cap")
        capabilities = self._parse_string_list()
        self._expect(TokenKind.IDENT, "budget")
        budget = float(self._expect(TokenKind.NUMBER).value)
        self._expect(TokenKind.IDENT, "sandbox")
        sandbox = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.SEMICOLON)
        return AgentDecl(
            name=name,
            role=role,
            capabilities=capabilities,
            budget=budget,
            sandbox=sandbox,
            line=kw.line,
        )

    def _parse_delegate(self) -> DelegateStmt:
        kw = self._expect(TokenKind.IDENT, "delegate")
        name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "to")
        agent_name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "task")
        task = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.IDENT, "evidence")
        evidence_names = self._parse_ident_list()
        self._expect(TokenKind.IDENT, "risk")
        risk_class = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.SEMICOLON)
        return DelegateStmt(
            name=name,
            agent_name=agent_name,
            task=task,
            evidence_names=evidence_names,
            risk_class=risk_class,
            line=kw.line,
        )

    def _parse_dispute(self) -> DisputeStmt:
        kw = self._expect(TokenKind.IDENT, "dispute")
        name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "between")
        pair = self._parse_ident_list()
        if len(pair) != 2:
            raise DclParseError("dispute between [...] requires exactly 2 claim identifiers.", kw)
        self._expect(TokenKind.IDENT, "reason")
        reason = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.SEMICOLON)
        return DisputeStmt(
            name=name,
            claim_a=pair[0],
            claim_b=pair[1],
            reason=reason,
            line=kw.line,
        )

    def _parse_recall(self) -> RecallStmt:
        kw = self._expect(TokenKind.IDENT, "recall")
        name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "from")
        scope = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.IDENT, "class")
        memory_class = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.SEMICOLON)
        return RecallStmt(
            name=name,
            scope=scope,
            memory_class=memory_class,
            line=kw.line,
        )

    def _parse_plan(self) -> PlanStmt:
        kw = self._expect(TokenKind.IDENT, "plan")
        name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "goal")
        goal_name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "steps")
        steps = self._parse_string_list()
        self._expect(TokenKind.IDENT, "rollback")
        rollback = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.IDENT, "risk")
        risk_class = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.SEMICOLON)
        return PlanStmt(
            name=name,
            goal_name=goal_name,
            steps=steps,
            rollback=rollback,
            risk_class=risk_class,
            line=kw.line,
        )

    def _parse_revoke(self) -> RevokeStmt:
        kw = self._expect(TokenKind.IDENT, "revoke")
        name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "target")
        target_name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "reason")
        reason = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.IDENT, "authority")
        authority = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.SEMICOLON)
        return RevokeStmt(
            name=name,
            target_name=target_name,
            reason=reason,
            authority=authority,
            line=kw.line,
        )

    def _parse_reflect(self) -> ReflectStmt:
        kw = self._expect(TokenKind.IDENT, "reflect")
        name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "on")
        claim_name = self._expect(TokenKind.IDENT).value
        self._expect(TokenKind.IDENT, "affect")
        self._expect(TokenKind.LPAREN)
        components: Dict[str, float] = {}
        while self._peek().kind != TokenKind.RPAREN:
            key = self._expect(TokenKind.IDENT).value
            self._expect(TokenKind.EQUALS)
            val = float(self._expect(TokenKind.NUMBER).value)
            if key in components:
                raise DclParseError(f"Duplicate affect axis {key!r}.", kw)
            components[key] = val
            if self._peek().kind == TokenKind.COMMA:
                self._advance()
            else:
                break
        self._expect(TokenKind.RPAREN)
        self._expect(TokenKind.IDENT, "summary")
        summary = self._expect(TokenKind.STRING).value
        self._expect(TokenKind.SEMICOLON)
        return ReflectStmt(
            name=name,
            claim_name=claim_name,
            components=components,
            summary=summary,
            line=kw.line,
        )


def parse_dcl(source: str) -> UnitDecl:
    return Parser(tokenize(source)).parse_program()
