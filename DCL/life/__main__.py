"""CLI for the standalone DCL-Life language and deterministic replay."""
import argparse
import sys
from pathlib import Path

from .runtime import (LifeError, MAX_BYTECODE, MAX_SOURCE, MAX_TRACE, canonical,
                      compile_source, inspect_bytecode, run_scenario, strict_json)


def read(path, maximum):
    with open(path, "rb") as stream:
        result = stream.read(maximum + 1)
    if len(result) > maximum:
        raise LifeError(f"input exceeds {maximum} bytes")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    compile_cmd = commands.add_parser("compile", help="compile .dclife into sealed .dcll")
    compile_cmd.add_argument("source")
    compile_cmd.add_argument("-o", "--output", required=True)
    for cmd in ("verify", "inspect", "run", "replay", "resume"):
        sub = commands.add_parser(cmd)
        sub.add_argument("bytecode")
        if cmd == "run":
            sub.add_argument("scenario")
            sub.add_argument("-o", "--output", required=True)
        elif cmd in ("replay", "resume"):
            sub.add_argument("trace")
            if cmd == "resume":
                sub.add_argument("scenario")
                sub.add_argument("-o", "--output", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "compile":
            blob = compile_source(read(args.source, MAX_SOURCE).decode("utf-8"))
            Path(args.output).write_bytes(blob)
            print(f"Compiled DCLL/0.1: {len(blob)} bytes")
            return 0
        blob = read(args.bytecode, MAX_BYTECODE + 128)
        if args.command == "inspect":
            print(canonical(inspect_bytecode(blob)).decode("ascii"))
        elif args.command == "verify":
            p = inspect_bytecode(blob)
            print(f"Verified DCLL/0.1: {p['name']}, {len(p['rules'])} rules")
        elif args.command == "run":
            inputs = strict_json(read(args.scenario, MAX_SOURCE))
            trace = run_scenario(blob, inputs)
            Path(args.output).write_bytes(canonical(trace) + b"\n")
            print(canonical(trace["final"]).decode("ascii"))
            print(f"Trace: {trace['sha256']}")
        elif args.command in ("replay", "resume"):
            trace = strict_json(read(args.trace, MAX_TRACE + 1))
            if not isinstance(trace, dict) or not isinstance(trace.get("inputs"), list):
                raise LifeError("invalid trace")
            if canonical(run_scenario(blob, trace["inputs"])) != canonical(trace):
                raise LifeError("trace differs from deterministic replay")
            if args.command == "replay":
                print(f"Replay verified: {trace['sha256']}")
            else:
                if trace["final"]["stopped"]:
                    raise LifeError("cannot resume a halted entity")
                more = strict_json(read(args.scenario, MAX_SOURCE))
                if not isinstance(more, list):
                    raise LifeError("continuation must be an array of sensor frames")
                resumed = run_scenario(blob, trace["inputs"] + more)
                Path(args.output).write_bytes(canonical(resumed) + b"\n")
                print(canonical(resumed["final"]).decode("ascii"))
                print(f"Continued trace: {resumed['sha256']}")
        return 0
    except (LifeError, OSError, UnicodeError, RecursionError) as exc:
        print(f"DCL-Life: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
