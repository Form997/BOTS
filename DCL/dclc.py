"""DCL Stage-0 Toolchain CLI (`dclc`): compile .dcog -> .dcb, disassemble, and run on DCVM."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Allow direct execution from repository root.
_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from CORE.dots_foundation import AuditLog, EvidenceRegistry
from DCL.dcl_lang import (
    DclMesh,
    DclVirtualMachine,
    compile_to_dcb,
    disassemble_dcb,
    lower_to_ir,
    pack_mesh_bundle,
    parse_dcl,
    unpack_mesh_bundle,
)
from MEMORY.dots_memory import MemoryStore, SqliteAuditLog, SqliteMemoryStore


def cmd_compile(src_path: Path, out_path: Path) -> int:
    source = src_path.read_text(encoding="utf-8")
    unit = parse_dcl(source)
    ir = lower_to_ir(unit)
    dcb = compile_to_dcb(ir)
    out_path.write_bytes(dcb)
    print(f"Compiled {src_path} -> {out_path} ({len(dcb)} bytes, ir_digest={ir.ir_digest[:16]}...)")
    return 0


def cmd_disasm(dcb_path: Path) -> int:
    for line in disassemble_dcb(dcb_path.read_bytes()):
        print(line)
    return 0


def cmd_run(dcb_path: Path, *, trace: bool = False, db_path: Path | None = None) -> int:
    evidence = EvidenceRegistry()
    if db_path is not None:
        audit = SqliteAuditLog(db_path)
        memory = SqliteMemoryStore(
            db_path, manager_ids={"hd-dots:manager:haidat"}, audit_log=audit
        )
    else:
        audit = AuditLog()
        memory = MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit)
    try:
        vm = DclVirtualMachine(evidence=evidence, memory=memory, audit=audit)
        report = vm.execute_dcb(dcb_path.read_bytes(), trace=trace)
        if trace:
            for step in report.trace:
                print(f"[{step.pc:04d}] {step.opcode:<12} | {step.summary}")
        print(
            f"DCVM halted={report.halted_cleanly} unit={report.unit_name} v{report.unit_version} "
            f"ops={report.instructions_executed} claims={len(report.banks.e_bank_claims)} "
            f"proposals={len(report.banks.g_bank_proposals)} guards={len(report.banks.g_bank_guards)} "
            f"staged_cmds={len(report.banks.g_bank_commands)} memories={len(report.banks.m_bank_memories)}"
        )
        return 0
    finally:
        if db_path is not None:
            memory.close()  # type: ignore[union-attr]
            audit.close()  # type: ignore[union-attr]


def cmd_mesh(dcb_dir: Path, *, db_path: Path | None = None) -> int:
    blobs = [p.read_bytes() for p in sorted(dcb_dir.glob("*.dcb"))]
    if not blobs:
        print(f"No .dcb files found in {dcb_dir}", file=sys.stderr)
        return 1
    evidence = EvidenceRegistry()
    if db_path is not None:
        audit = SqliteAuditLog(db_path)
        memory = SqliteMemoryStore(
            db_path, manager_ids={"hd-dots:manager:haidat"}, audit_log=audit
        )
    else:
        audit = AuditLog()
        memory = MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit)
    try:
        mesh = DclMesh(evidence=evidence, memory=memory, audit=audit)
        report = mesh.execute_mesh(blobs)
        print(
            f"DCVM Mesh OK units={len(report.execution_order)} total_ops={report.total_instructions} "
            f"routes={len(report.routed_messages)} order={','.join(report.execution_order)}"
        )
        return 0
    finally:
        if db_path is not None:
            memory.close()  # type: ignore[union-attr]
            audit.close()  # type: ignore[union-attr]


def cmd_bundle(dcb_dir: Path, out_path: Path) -> int:
    blobs = [p.read_bytes() for p in sorted(dcb_dir.glob("*.dcb"))]
    if not blobs:
        print(f"No .dcb files found in {dcb_dir}", file=sys.stderr)
        return 1
    dcm = pack_mesh_bundle(blobs)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(dcm)
    decoded = unpack_mesh_bundle(dcm)
    print(
        f"Bundled {len(decoded.unit_names)} units -> {out_path} ({len(dcm)} bytes, "
        f"DCLM/{decoded.version[0]}.{decoded.version[1]}, sha256={decoded.sha256_hex[:16]}...)"
    )
    return 0


def cmd_boot(dcm_path: Path, *, db_path: Path | None = None) -> int:
    decoded = unpack_mesh_bundle(dcm_path.read_bytes())
    evidence = EvidenceRegistry()
    if db_path is not None:
        audit = SqliteAuditLog(db_path)
        memory = SqliteMemoryStore(
            db_path, manager_ids={"hd-dots:manager:haidat"}, audit_log=audit
        )
    else:
        audit = AuditLog()
        memory = MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit)
    try:
        mesh = DclMesh(evidence=evidence, memory=memory, audit=audit)
        report = mesh.execute_mesh(list(decoded.dcb_blobs))
        print(
            f"DCVM Boot OK bundle={dcm_path.name} sha256={decoded.sha256_hex[:16]}... "
            f"units={len(report.execution_order)} total_ops={report.total_instructions} "
            f"routes={len(report.routed_messages)}"
        )
        return 0
    finally:
        if db_path is not None:
            memory.close()  # type: ignore[union-attr]
            audit.close()  # type: ignore[union-attr]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dclc", description="HAI DAT DOTS DCL Stage-0 Toolchain")
    sub = parser.add_subparsers(dest="command", required=True)

    p_comp = sub.add_parser("compile", help="Compile a .dcog source file into .dcb binary bytecode")
    p_comp.add_argument("source", type=Path)
    p_comp.add_argument("-o", "--output", type=Path, required=True)

    p_dis = sub.add_parser("disasm", help="Disassemble a .dcb binary bytecode file")
    p_dis.add_argument("bytecode", type=Path)

    p_run = sub.add_parser("run", help="Execute a .dcb binary bytecode file on DCVM")
    p_run.add_argument("bytecode", type=Path)
    p_run.add_argument("--db", type=Path, default=None, help="Optional SQLite DB for durable persistence")

    p_trace = sub.add_parser("trace", help="Step-by-step DCVM register trace debugger")
    p_trace.add_argument("bytecode", type=Path)
    p_trace.add_argument("--db", type=Path, default=None, help="Optional SQLite DB for durable persistence")

    p_mesh = sub.add_parser("mesh", help="Link and execute a directory of .dcb units in dependency order")
    p_mesh.add_argument("dcb_dir", type=Path)
    p_mesh.add_argument("--db", type=Path, default=None, help="Optional SQLite DB for durable persistence")

    p_bundle = sub.add_parser("bundle", help="Pack linked .dcb units into a single sealed .dcogm bundle")
    p_bundle.add_argument("dcb_dir", type=Path)
    p_bundle.add_argument("-o", "--output", type=Path, required=True)

    p_boot = sub.add_parser("boot", help="Verify and boot a single sealed .dcogm mesh bundle on DCVM")
    p_boot.add_argument("bundle", type=Path)
    p_boot.add_argument("--db", type=Path, default=None, help="Optional SQLite DB for durable persistence")

    args = parser.parse_args(argv)
    if args.command == "compile":
        return cmd_compile(args.source, args.output)
    if args.command == "disasm":
        return cmd_disasm(args.bytecode)
    if args.command == "run":
        return cmd_run(args.bytecode, trace=False, db_path=args.db)
    if args.command == "trace":
        return cmd_run(args.bytecode, trace=True, db_path=args.db)
    if args.command == "mesh":
        return cmd_mesh(args.dcb_dir, db_path=args.db)
    if args.command == "bundle":
        return cmd_bundle(args.dcb_dir, args.output)
    if args.command == "boot":
        return cmd_boot(args.bundle, db_path=args.db)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
