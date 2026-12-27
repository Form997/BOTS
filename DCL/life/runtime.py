"""DCL-Life/0.1: deterministic, bounded, resource-conserving transition VM.

All entity policies live in .dclife sources, not Python. No eval, exec,
network, filesystem, device control, wall clock, or privileged instruction.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

MAX_SOURCE = 64 * 1024
MAX_BYTECODE = 1024 * 1024
MAX_VALUE = 1_000_000_000
MAX_TICKS = 1000
MAX_TRACE = 32 * 1024 * 1024
MAGIC = b"DCLL/0.1\n"
NAME = r"[a-zA-Z_][a-zA-Z0-9_]{0,31}"
NUM = r"-?[0-9]{1,10}"
TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|[0-9]+|==|!=|<=|>=|[()+,*<>-]")
RESERVED = set("life resource state sense invariant rule when end transfer set emit halt known min max and or not true false tick".split())


class LifeError(ValueError):
    """A program, input, or transition cannot be admitted."""


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def strict_json(raw: bytes) -> Any:
    def unique(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise LifeError("duplicate JSON key")
            out[key] = value
        return out

    def reject(_):
        raise LifeError("nonfinite JSON value")

    try:
        return json.loads(raw, object_pairs_hook=unique, parse_constant=reject)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise LifeError("invalid JSON") from exc


def bounded(n: Any) -> int:
    if type(n) is not int or abs(n) > MAX_VALUE:
        raise LifeError("integer outside DCL-Life range")
    return n


def identifier(name: str) -> str:
    if not re.fullmatch(NAME, name) or name in RESERVED:
        raise LifeError(f"invalid identifier: {name}")
    return name


class Expression:
    """Pratt parser that constructs typed, small expression instructions."""

    BIND = {"or": 1, "and": 2, "==": 3, "!=": 3, "<": 3, "<=": 3, ">": 3, ">=": 3,
            "+": 4, "-": 4, "*": 5}

    def __init__(self, text: str, symbols: dict):
        self.tokens = []
        pos = 0
        while pos < len(text):
            if text[pos].isspace():
                pos += 1
                continue
            m = TOKEN.match(text, pos)
            if m is None:
                raise LifeError("invalid expression token")
            self.tokens.append(m.group())
            pos = m.end()
            if len(self.tokens) > 96:
                raise LifeError("expression too long")
        self.i = 0
        self.symbols = symbols

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def take(self, expected=None):
        token = self.peek()
        if token is None or (expected is not None and token != expected):
            raise LifeError(f"expected {expected or 'expression'}")
        self.i += 1
        return token

    def parse(self, floor=1, depth=0):
        if depth > 16:
            raise LifeError("expression nesting too deep")
        token = self.take()
        if token == "(":
            lhs, kind = self.parse(1, depth + 1)
            self.take(")")
        elif token in ("-", "not"):
            lhs, kind = self.parse(6 if token == "-" else 3, depth + 1)
            expected = "int" if token == "-" else "bool"
            if kind != expected:
                raise LifeError("invalid unary operand")
            lhs = ["neg" if token == "-" else "not", lhs]
        elif token.isdigit():
            if len(token) > 10:
                raise LifeError("integer literal too long")
            lhs, kind = ["const", bounded(int(token))], "int"
        elif token in ("true", "false"):
            lhs, kind = ["const", token == "true"], "bool"
        elif token == "known":
            self.take("(")
            name = self.take()
            self.take(")")
            if self.symbols.get(name) != "sense":
                raise LifeError("known() requires a declared sensor")
            lhs, kind = ["known", name], "bool"
        elif token in ("min", "max"):
            self.take("(")
            a, ak = self.parse(1, depth + 1)
            self.take(",")
            b, bk = self.parse(1, depth + 1)
            self.take(")")
            if ak != "int" or bk != "int":
                raise LifeError("min/max require integers")
            lhs, kind = [token, a, b], "int"
        elif token in self.symbols or token == "tick":
            lhs, kind = ["load", token], "int"
        else:
            raise LifeError(f"undeclared symbol: {token}")
        while self.peek() in self.BIND and self.BIND[self.peek()] >= floor:
            op = self.take()
            rhs, rk = self.parse(self.BIND[op] + 1, depth + 1)
            expected = "bool" if op in ("and", "or") else "int"
            if kind != expected or rk != expected:
                raise LifeError(f"invalid operands for {op}")
            lhs = [op, lhs, rhs]
            kind = "int" if op in ("+", "-", "*") else "bool"
        return lhs, kind

    def finish(self, kind):
        value, got = self.parse()
        if self.peek() is not None or got != kind:
            raise LifeError(f"expected complete {kind} expression")
        return value


def _compile(source: str) -> dict:
    if not isinstance(source, str) or len(source.encode("utf-8")) > MAX_SOURCE:
        raise LifeError("source exceeds limit")
    prog = {"name": "", "resources": {}, "states": {}, "senses": {}, "invariants": [], "rules": []}
    symbols = {}
    current = None
    rule_names = set()
    body_started = False

    def expr(s, kind):
        return Expression(s, symbols).finish(kind)

    def declare(name, kind):
        identifier(name)
        if name in symbols or len(symbols) >= 64:
            raise LifeError("duplicate or too many declarations")
        symbols[name] = kind

    for number, line in enumerate(source.splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        try:
            if not prog["name"]:
                m = re.fullmatch(rf"life 0\.1 ({NAME})", line)
                if not m:
                    raise LifeError("first declaration must be life 0.1 NAME")
                prog["name"] = identifier(m[1])
                continue
            if current is not None:
                if line == "end":
                    if not current["actions"]:
                        raise LifeError("empty rule")
                    current = None
                    continue
                if len(current["actions"]) >= 16:
                    raise LifeError("too many actions")
                m = re.fullmatch(rf"transfer (.+) from ({NAME}) to ({NAME})", line)
                if m:
                    amount, a, b = m.groups()
                    resources = prog["resources"]
                    if a == b or a not in resources or b not in resources or resources[a][0] != resources[b][0]:
                        raise LifeError("transfer requires distinct pools of the same resource family")
                    action = ["transfer", expr(amount, "int"), a, b]
                elif (m := re.fullmatch(rf"set ({NAME}) = (.+)", line)):
                    if symbols.get(m[1]) != "state":
                        raise LifeError("set may modify only declared state")
                    action = ["set", m[1], expr(m[2], "int")]
                elif (m := re.fullmatch(rf"emit ({NAME})", line)):
                    action = ["emit", identifier(m[1])]
                elif line == "halt":
                    action = ["halt"]
                else:
                    raise LifeError("unknown action")
                if current["actions"] and current["actions"][-1][0] == "halt":
                    raise LifeError("halt must be last action")
                current["actions"].append(action)
                continue
            if (m := re.fullmatch(rf"resource ({NAME}) ({NAME}) = ({NUM})", line)):
                if body_started:
                    raise LifeError("declarations must precede invariants/rules")
                family, name, raw = m.groups()
                identifier(family)
                declare(name, "resource")
                value = bounded(int(raw))
                if value < 0:
                    raise LifeError("negative resource")
                prog["resources"][name] = [family, value]
            elif (m := re.fullmatch(rf"(state|sense) ({NAME}) ({NUM})\.\.({NUM})(?: = ({NUM}))?", line)):
                if body_started:
                    raise LifeError("declarations must precede invariants/rules")
                kind, name, lo, hi, initial = m.groups()
                declare(name, kind)
                lo, hi = bounded(int(lo)), bounded(int(hi))
                if lo > hi or (kind == "state") != (initial is not None):
                    raise LifeError("invalid range or initializer")
                if kind == "state":
                    value = bounded(int(initial))
                    if not lo <= value <= hi:
                        raise LifeError("initial state outside bounds")
                    prog["states"][name] = [lo, hi, value]
                else:
                    prog["senses"][name] = [lo, hi]
            elif (m := re.fullmatch(r"invariant (.+)", line)):
                body_started = True
                if len(prog["invariants"]) >= 16:
                    raise LifeError("too many invariants")
                prog["invariants"].append(expr(m[1], "bool"))
            elif (m := re.fullmatch(rf"rule ({NAME}) when (.+):", line)):
                body_started = True
                name = identifier(m[1])
                if name in rule_names or len(rule_names) >= 32:
                    raise LifeError("duplicate or too many rules")
                rule_names.add(name)
                current = {"name": name, "guard": expr(m[2], "bool"), "actions": []}
                prog["rules"].append(current)
            else:
                raise LifeError("unknown declaration")
        except LifeError as exc:
            raise LifeError(f"line {number}: {exc}") from exc
    if current is not None or not prog["name"] or not prog["rules"]:
        raise LifeError("missing program or rule end")
    return prog


def compile_source(source: str) -> bytes:
    program = _compile(source)
    payload = canonical({"source": source, "program": program})
    if len(payload) > MAX_BYTECODE:
        raise LifeError("compiled program exceeds limit")
    return MAGIC + hashlib.sha256(payload).hexdigest().encode("ascii") + b"\n" + payload


def inspect_bytecode(blob: bytes) -> dict:
    if not isinstance(blob, bytes) or len(blob) > MAX_BYTECODE + 128 or not blob.startswith(MAGIC):
        raise LifeError("invalid DCLL framing/version")
    seal, sep, payload = blob[len(MAGIC):].partition(b"\n")
    if not sep or seal != hashlib.sha256(payload).hexdigest().encode("ascii"):
        raise LifeError("bytecode checksum mismatch")
    obj = strict_json(payload)
    if not isinstance(obj, dict) or not isinstance(obj.get("source"), str):
        raise LifeError("invalid bytecode source")
    # Even a recomputed checksum cannot admit modified or noncanonical IR.
    if compile_source(obj["source"]) != blob:
        raise LifeError("bytecode differs from canonical compiler output")
    return obj["program"]


def evaluate(node, values):
    op = node[0]
    if op == "const":
        return node[1]
    if op == "load":
        return values[node[1]]
    if op == "known":
        return values[node[1]] is not None
    a = evaluate(node[1], values)
    if op == "not":
        return None if a is None else not a
    if op == "neg":
        return None if a is None else bounded(-a)
    if op == "and" and a is False:
        return False
    if op == "or" and a is True:
        return True
    b = evaluate(node[2], values)
    if op == "and":
        return False if b is False else (None if a is None or b is None else True)
    if op == "or":
        return True if b is True else (None if a is None or b is None else False)
    if a is None or b is None:
        return None
    if op == "+":
        return bounded(a + b)
    if op == "-":
        return bounded(a - b)
    if op == "*":
        return bounded(a * b)
    if op == "min":
        return min(a, b)
    if op == "max":
        return max(a, b)
    if op == "==":
        return a == b
    if op == "!=":
        return a != b
    if op == "<":
        return a < b
    if op == "<=":
        return a <= b
    if op == ">":
        return a > b
    if op == ">=":
        return a >= b
    raise LifeError("unknown expression instruction")


class LifeVM:
    """Runs a verified artifact. A complete tick commits or rolls back."""
    def __init__(self, blob: bytes):
        self._program = inspect_bytecode(blob)
        self._program_hash = hashlib.sha256(blob).hexdigest()
        p = self._program
        self._values = {k: v[1] for k, v in p["resources"].items()}
        self._values.update({k: v[2] for k, v in p["states"].items()})
        self._values.update({k: None for k in p["senses"]})
        self._values["tick"] = 0
        self._stopped = False
        self._totals = self._resource_totals(self._values)
        self._check(self._values)

    def _resource_totals(self, values):
        totals = {}
        for k, (family, _) in self._program["resources"].items():
            totals[family] = totals.get(family, 0) + values[k]
        return totals

    def _check(self, values):
        if self._resource_totals(values) != self._totals:
            raise LifeError("resource budget violated")
        if any(values[k] is None or not 0 <= values[k] <= MAX_VALUE for k in self._program["resources"]):
            raise LifeError("resource bounds violated")
        for k, (lo, hi, _) in self._program["states"].items():
            if values[k] is None or not lo <= values[k] <= hi:
                raise LifeError(f"state bounds violated: {k}")
        for node in self._program["invariants"]:
            if evaluate(node, values) is not True:
                raise LifeError("invariant not established")

    def snapshot(self) -> dict:
        p = self._program
        return {"entity": p["name"], "program_sha256": self._program_hash,
                "tick": self._values["tick"], "stopped": self._stopped,
                "resources": {k: self._values[k] for k in p["resources"]},
                "totals": dict(self._totals),
                "states": {k: self._values[k] for k in p["states"]},
                "senses": {k: self._values[k] for k in p["senses"]}}

    def stop(self):
        """Host-side irreversible stop for this instance; code cannot override it."""
        self._stopped = True

    def step(self, inputs: dict) -> dict:
        if self._stopped or self._values["tick"] >= MAX_TICKS:
            raise LifeError("entity stopped or tick budget exhausted")
        p = self._program
        if not isinstance(inputs, dict) or not inputs.keys() <= p["senses"].keys():
            raise LifeError("unknown or malformed sensor input")
        work = dict(self._values)
        for k, (lo, hi) in p["senses"].items():
            v = inputs.get(k)
            if v is not None and not lo <= bounded(v) <= hi:
                raise LifeError(f"sensor bounds violated: {k}")
            work[k] = v
        work["tick"] += 1
        emitted, fired, halted = [], [], False
        for rule in p["rules"]:
            if evaluate(rule["guard"], work) is not True:
                continue
            fired.append(rule["name"])
            for action in rule["actions"]:
                op = action[0]
                if op == "set":
                    value = bounded(evaluate(action[2], work))
                    lo, hi, _ = p["states"][action[1]]
                    if not lo <= value <= hi:
                        raise LifeError("set outside declared range")
                    work[action[1]] = value
                elif op == "transfer":
                    amount = bounded(evaluate(action[1], work))
                    a, b = action[2:]
                    if amount < 0 or work[a] < amount:
                        raise LifeError("invalid transfer amount or insufficient resource")
                    work[a] -= amount
                    work[b] = bounded(work[b] + amount)
                elif op == "emit":
                    emitted.append(action[1])
                elif op == "halt":
                    halted = True
            if halted:
                break
        self._check(work)
        self._values = work
        self._stopped = halted
        return {"fired": fired, "events": emitted, "snapshot": self.snapshot()}


def run_scenario(blob: bytes, inputs: list) -> dict:
    if not isinstance(inputs, list) or len(inputs) > MAX_TICKS:
        raise LifeError("scenario must be a bounded array of sensor frames")
    vm = LifeVM(blob)
    first = vm.snapshot()
    # Validate all frames upfront, even after a possible halt, so replay never
    # accepts malformed data hidden in an unexecuted tail.
    senses = vm._program["senses"]
    for frame in inputs:
        if not isinstance(frame, dict) or not frame.keys() <= senses.keys():
            raise LifeError("invalid scenario sensor")
        for k, v in frame.items():
            if v is not None and not senses[k][0] <= bounded(v) <= senses[k][1]:
                raise LifeError("invalid scenario value")
    frames = []
    for frame in inputs:
        if vm.snapshot()["stopped"]:
            break
        frames.append(vm.step(frame))
    trace = {"format": "DCLL-TRACE/0.1", "initial": first, "inputs": inputs,
             "frames": frames, "final": vm.snapshot(), "unused_frames": len(inputs) - len(frames)}
    trace["sha256"] = digest(trace)
    if len(canonical(trace)) > MAX_TRACE:
        raise LifeError("trace exceeds budget")
    return trace
