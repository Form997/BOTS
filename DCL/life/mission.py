"""DCL-Mission/0.1: bounded task contracts for committed DCL-Life observations.

Mission source declares the plan, gates and acceptance. This reference VM
cannot modify lifecycle state, access outside resources or issue commands.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

from .runtime import (Expression, LifeError, LifeVM, MAX_BYTECODE, MAX_SOURCE,
                      MAX_TICKS, MAX_TRACE, NAME, bounded, canonical, digest,
                      evaluate, identifier, inspect_bytecode, strict_json)

MAGIC = b"DCLT/0.1\n"
SCOPE = "local_observation"
MAX_STEPS = 16
TERMINAL = {"completed", "rejected", "timed_out", "stopped", "failed"}
MISSION_RESERVED = {"mission", "scope", "budget", "ticks", "work", "requires",
                    "step", "capture", "accept", "local_observation"}


def _name(name):
    if name in MISSION_RESERVED:
        raise LifeError("reserved mission identifier")
    return identifier(name)


def _compile(source, life):
    if not isinstance(source, str):
        raise LifeError("mission source must be text")
    try:
        if len(source.encode("utf-8")) > MAX_SOURCE:
            raise LifeError("mission source exceeds limit")
    except UnicodeError as exc:
        raise LifeError("invalid mission source encoding") from exc
    p = inspect_bytecode(life)
    # The first interoperability contract requires this explicit lifecycle
    # signal. It is mandatory and cannot be overridden by mission source.
    if p["states"].get("resting", [])[:2] != [0, 1]:
        raise LifeError("life contract requires state resting 0..1")
    symbols = {n: "resource" for n in p["resources"]}
    symbols.update({n: "state" for n in p["states"]})
    symbols.update({n: "sense" for n in p["senses"]})
    task = {"name": None, "scope": None, "ticks": None, "work": None,
            "requires": None, "steps": [], "accept": None}
    names = {}
    for line_no, line in enumerate(source.splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        try:
            if task["name"] is None:
                m = re.fullmatch(rf"mission 0\.1 ({NAME})", line)
                if not m:
                    raise LifeError("required mission 0.1 NAME")
                task["name"] = _name(m[1])
            elif task["scope"] is None:
                if line != "scope local_observation":
                    raise LifeError("only local_observation scope is admitted")
                task["scope"] = SCOPE
            elif task["ticks"] is None:
                m = re.fullmatch(r"budget ticks ([0-9]{1,4}) work ([0-9]{1,2})", line)
                if not m or not 1 <= int(m[1]) <= MAX_TICKS or not 1 <= int(m[2]) <= MAX_STEPS:
                    raise LifeError("invalid tick/work budget")
                task["ticks"], task["work"] = int(m[1]), int(m[2])
            elif task["requires"] is None:
                m = re.fullmatch(r"requires (.+)", line)
                if not m:
                    raise LifeError("missing readiness requirement")
                task["requires"] = Expression(m[1], symbols).finish("bool")
            elif task["accept"] is not None:
                raise LifeError("accept must be the final statement")
            elif (m := re.fullmatch(rf"step ({NAME}) when (.+) capture ({NAME})", line)):
                name, condition, field = m.groups()
                _name(name)
                if name in names or name in symbols or len(names) >= MAX_STEPS:
                    raise LifeError("duplicate, conflicting, or too many steps")
                # Restrict receipts to actual supplied synthetic observations.
                # Affect, life states, resource counters and conclusions are
                # not accepted as sensory evidence.
                if symbols.get(field) != "sense":
                    raise LifeError("capture requires a declared sensor")
                names[name] = "state"
                task["steps"].append({"id": name, "guard": Expression(condition, symbols).finish("bool"), "field": field})
            elif (m := re.fullmatch(r"accept when (.+)", line)):
                if not names:
                    raise LifeError("accept requires a nonempty plan")
                node = Expression(m[1], names).finish("bool")
                def loads(expr):
                    if expr[0] == "load":
                        return {expr[1]}
                    names_found = set()
                    for part in expr[1:]:
                        if isinstance(part, list):
                            names_found |= loads(part)
                    return names_found
                if loads(node) != set(names):
                    raise LifeError("accept must reference every captured step and only those steps")
                task["accept"] = node
            else:
                raise LifeError("unknown mission statement")
        except LifeError as exc:
            raise LifeError(f"mission line {line_no}: {exc}") from exc
    if (task["accept"] is None or not task["steps"] or
            len(task["steps"]) > task["work"] or len(task["steps"]) > task["ticks"]):
        raise LifeError("incomplete or insufficient-budget mission")
    return task


def compile_mission(source: str, life: bytes) -> bytes:
    program = _compile(source, life)
    payload = canonical({"source": source, "life_sha256": hashlib.sha256(life).hexdigest(),
                         "program": program})
    if len(payload) > MAX_BYTECODE:
        raise LifeError("mission artifact exceeds limit")
    return MAGIC + hashlib.sha256(payload).hexdigest().encode("ascii") + b"\n" + payload


def inspect_mission(blob: bytes, life: bytes) -> dict:
    if not isinstance(blob, bytes) or len(blob) > MAX_BYTECODE + 128 or not blob.startswith(MAGIC):
        raise LifeError("invalid DCLT artifact/version")
    seal, sep, payload = blob[len(MAGIC):].partition(b"\n")
    if not sep or seal != hashlib.sha256(payload).hexdigest().encode("ascii"):
        raise LifeError("mission checksum mismatch")
    obj = strict_json(payload)
    if not isinstance(obj, dict) or not isinstance(obj.get("source"), str):
        raise LifeError("invalid mission source")
    if compile_mission(obj["source"], life) != blob:
        raise LifeError("mission IR/source/lifecycle binding mismatch")
    return obj["program"]


def proposal(life: bytes, mission: bytes) -> dict:
    p = inspect_mission(mission, life)
    return {"format": "DCLT-PROPOSAL/0.1", "entity_program_sha256": hashlib.sha256(life).hexdigest(),
            "mission_sha256": hashlib.sha256(mission).hexdigest(), "mission": p["name"],
            "scope": SCOPE, "tick_budget": p["ticks"], "work_budget": p["work"],
            "steps": [s["id"] for s in p["steps"]]}


def local_approval(life: bytes, mission: bytes, operator: str) -> dict:
    """Explicit local demonstration consent, NOT authenticated Manager identity."""
    if not isinstance(operator, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", operator):
        raise LifeError("operator must be a short local demonstration label")
    record = {"format": "DCLT-LOCAL-APPROVAL/0.1", "proposal": proposal(life, mission),
              "operator": operator, "authority": "local-demo-only"}
    record["sha256"] = digest(record)
    return record


def verify_approval(approval, life, mission):
    if not isinstance(approval, dict):
        raise LifeError("explicit local approval required")
    expected = local_approval(life, mission, approval.get("operator"))
    if canonical(approval) != canonical(expected):
        raise LifeError("approval does not match exact proposal/scope/budget")


def _observation_values(snapshot):
    values = {"tick": snapshot["tick"]}
    for kind in ("resources", "states", "senses"):
        values.update(snapshot[kind])
    return values


class _MissionVM:
    """Receives committed snapshots only through the coordinator."""
    def __init__(self, program):
        self.p = program
        self.phase = "pending"
        self.reason = "awaiting_tick"
        self.receipts = []

    def snapshot(self):
        return {"mission": self.p["name"], "phase": self.phase, "reason": self.reason,
                "completed_steps": len(self.receipts), "total_steps": len(self.p["steps"]),
                "remaining_work": self.p["work"] - len(self.receipts),
                "receipts": [dict(r) for r in self.receipts]}

    def advance(self, snapshot):
        if self.phase in TERMINAL:
            return []
        events = []
        tick = snapshot["tick"]

        def event(kind, **details):
            events.append({"event": kind, "tick": tick, **details})

        def finish(phase, reason):
            self.phase, self.reason = phase, reason
            event("task_" + phase, reason=reason)
            return events

        if snapshot["stopped"]:
            return finish("stopped", "lifecycle_stopped")
        if tick > self.p["ticks"]:
            return finish("timed_out", "tick_budget")
        values = _observation_values(snapshot)
        try:
            reason = None
            if snapshot["states"]["resting"] == 1:
                reason = "lifecycle_resting"
            else:
                required = evaluate(self.p["requires"], values)
                if required is not True:
                    reason = "required_observation_unknown" if required is None else "requirements_not_met"
            if reason is not None:
                if self.phase != "paused":
                    event("task_paused", reason=reason)
                self.phase, self.reason = "paused", reason
            else:
                if self.phase == "paused":
                    event("task_resumed")
                step = self.p["steps"][len(self.receipts)]
                reading = values[step["field"]]
                if evaluate(step["guard"], values) is not True or reading is None:
                    self.phase, self.reason = "waiting", "step_condition_or_observation"
                else:
                    if not self.receipts:
                        event("task_started")
                    self.receipts.append({"step": step["id"], "tick": tick,
                                          "field": step["field"], "value": reading,
                                          "source": "synthetic_environment",
                                          "epistemic_state": "observed",
                                          "life_snapshot_sha256": digest(snapshot)})
                    self.phase, self.reason = "working", "step_captured"
                    event("task_step_completed", step=step["id"])
                    if len(self.receipts) == len(self.p["steps"]):
                        captured = {r["step"]: r["value"] for r in self.receipts}
                        accepted = evaluate(self.p["accept"], captured)
                        return finish("completed" if accepted is True else "rejected",
                                      "acceptance_satisfied" if accepted is True else "acceptance_not_satisfied")
        except LifeError:
            return finish("failed", "expression_error")
        # A final permissible tick can finish a task, but waiting at the
        # deadline is not success and can never silently resume.
        if tick >= self.p["ticks"]:
            return finish("timed_out", "tick_budget")
        return events


def _validate_frames(frames, senses):
    if not isinstance(frames, list) or len(frames) > MAX_TICKS:
        raise LifeError("scenario must be a bounded array")
    for frame in frames:
        if (not isinstance(frame, dict) or not frame.keys() <= {"senses", "manager_stop"}
                or type(frame.get("manager_stop", False)) is not bool):
            raise LifeError("invalid mission frame")
        data = frame.get("senses", {})
        if not isinstance(data, dict) or not data.keys() <= senses.keys():
            raise LifeError("unknown sensor in frame")
        if frame.get("manager_stop", False) and data:
            raise LifeError("stop frame cannot also contain observations")
        for field, v in data.items():
            if v is not None and not senses[field][0] <= bounded(v) <= senses[field][1]:
                raise LifeError("invalid sensor value")


def run_mission(life: bytes, mission: bytes, approval: dict, frames: list) -> dict:
    program = inspect_mission(mission, life)
    verify_approval(approval, life, mission)
    _validate_frames(frames, inspect_bytecode(life)["senses"])
    vm = LifeVM(life)
    task = _MissionVM(program)
    initial = {"life": vm.snapshot(), "task": task.snapshot()}
    history = []
    for item in frames:
        if vm.snapshot()["stopped"]:
            break
        if item.get("manager_stop", False):
            vm.stop()
            committed = vm.snapshot()
            lifecycle = {"fired": [], "events": ["manager_stop"], "snapshot": committed}
        else:
            lifecycle = vm.step(item.get("senses", {}))
            committed = lifecycle["snapshot"]
        events = task.advance(committed)
        history.append({"life": lifecycle, "task_events": events, "task": task.snapshot()})
    trace = {"format": "DCLT-TRACE/0.1", "approval": approval, "proposal": proposal(life, mission),
             "initial": initial, "inputs": frames, "frames": history,
             "final": {"life": vm.snapshot(), "task": task.snapshot()},
             "unused_frames": len(frames) - len(history)}
    trace["sha256"] = digest(trace)
    if len(canonical(trace)) > MAX_TRACE:
        raise LifeError("mission trace exceeds budget")
    return trace


def replay_mission(life, mission, approval, trace):
    if not isinstance(trace, dict) or not isinstance(trace.get("inputs"), list):
        raise LifeError("invalid mission trace")
    recalculated = run_mission(life, mission, approval, trace["inputs"])
    if canonical(recalculated) != canonical(trace):
        raise LifeError("mission trace differs from replay")
    return recalculated


def resume_mission(life, mission, approval, trace, more):
    previous = replay_mission(life, mission, approval, trace)
    if previous["final"]["life"]["stopped"]:
        raise LifeError("stopped entity cannot resume")
    if not isinstance(more, list):
        raise LifeError("continuation must be a frame array")
    return run_mission(life, mission, approval, previous["inputs"] + more)


def _read(path, maximum):
    with open(path, "rb") as stream:
        raw = stream.read(maximum + 1)
    if len(raw) > maximum:
        raise LifeError("file exceeds budget")
    return raw


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="command", required=True)
    for cmd in ("compile", "propose", "approve-local", "run", "replay", "resume"):
        sub = cmds.add_parser(cmd)
        sub.add_argument("life")
        sub.add_argument("source" if cmd == "compile" else "mission")
        if cmd == "approve-local":
            sub.add_argument("--operator", required=True)
        if cmd in ("run", "replay", "resume"):
            sub.add_argument("approval")
        if cmd in ("replay", "resume"):
            sub.add_argument("trace")
        if cmd in ("run", "resume"):
            sub.add_argument("scenario")
        if cmd in ("compile", "approve-local", "run", "resume"):
            sub.add_argument("-o", "--output", required=True)
    args = parser.parse_args(argv)
    try:
        life = _read(args.life, MAX_BYTECODE + 128)
        if args.command == "compile":
            blob = compile_mission(_read(args.source, MAX_SOURCE).decode("utf-8"), life)
            Path(args.output).write_bytes(blob)
            print(f"Compiled DCLT/0.1: {len(blob)} bytes")
            return 0
        mission = _read(args.mission, MAX_BYTECODE + 128)
        if args.command == "propose":
            print(canonical(proposal(life, mission)).decode("ascii"))
            return 0
        if args.command == "approve-local":
            record = local_approval(life, mission, args.operator)
            Path(args.output).write_bytes(canonical(record) + b"\n")
            print("Local demonstration consent recorded; not an authenticated Manager approval.")
            return 0
        approval = strict_json(_read(args.approval, MAX_SOURCE))
        if args.command == "run":
            result = run_mission(life, mission, approval, strict_json(_read(args.scenario, MAX_SOURCE)))
        else:
            trace = strict_json(_read(args.trace, MAX_TRACE + 1))
            if args.command == "replay":
                result = replay_mission(life, mission, approval, trace)
                print(f"Mission replay verified: {result['sha256']}")
                return 0
            result = resume_mission(life, mission, approval, trace, strict_json(_read(args.scenario, MAX_SOURCE)))
        Path(args.output).write_bytes(canonical(result) + b"\n")
        print(canonical(result["final"]["task"]).decode("ascii"))
        print(f"Trace: {result['sha256']}")
        return 0
    except (LifeError, OSError, UnicodeError, RecursionError) as exc:
        print(f"DCL-Mission: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
