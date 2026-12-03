"""HAI DAT DOTS Monorepo DCL Builder & Reproducible Manifest Generator (Foundation Spec §16).

Compiles every `.dcog` module declared in `dots.dcog.json` into sealed `.dcb` bytecode,
optionally executes each artifact on `DCVM`, and emits a deterministic build manifest.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from CORE.dots_foundation import AuditLog, EvidenceRegistry
from DCL.dcl_lang import DclVirtualMachine, compile_to_dcb, lower_to_ir, parse_dcl
from MEMORY.dots_memory import MemoryStore


def build_workspace(
    repo_root: Path = _REPO_ROOT,
    *,
    out_dir: Path | None = None,
    verify_on_vm: bool = True,
) -> Dict[str, Any]:
    config_path = repo_root / "dots.dcog.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    target_dir = out_dir or (repo_root / "build" / "dcb")
    target_dir.mkdir(parents=True, exist_ok=True)

    artifacts: List[Dict[str, Any]] = []

    for rel_path in config["modules"]:
        src_path = repo_root / rel_path
        src_bytes = src_path.read_bytes()
        src_sha256 = hashlib.sha256(src_bytes).hexdigest()

        unit = parse_dcl(src_bytes.decode("utf-8"))
        ir = lower_to_ir(unit)
        dcb_bytes = compile_to_dcb(ir)
        dcb_sha256 = hashlib.sha256(dcb_bytes).hexdigest()

        out_file = target_dir / f"{unit.name}.dcb"
        out_file.write_bytes(dcb_bytes)

        vm_verified = False
        vm_ops = 0
        if verify_on_vm:
            audit = AuditLog()
            vm = DclVirtualMachine(
                evidence=EvidenceRegistry(),
                memory=MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit),
                audit=audit,
            )
            report = vm.execute_dcb(dcb_bytes)
            if not report.halted_cleanly or not audit.verify_integrity():
                raise RuntimeError(f"DCVM verification failed for {rel_path}")
            vm_verified = True
            vm_ops = report.instructions_executed

        artifacts.append(
            {
                "source": rel_path,
                "unit_name": unit.name,
                "unit_version": unit.version,
                "source_sha256": src_sha256,
                "ir_digest": ir.ir_digest,
                "dcb_bytes": len(dcb_bytes),
                "dcb_sha256": dcb_sha256,
                "vm_verified": vm_verified,
                "vm_ops": vm_ops,
            }
        )

    manifest = {
        "project": config["project"],
        "dcl_version": config["dcl_version"],
        "bytecode_format": config["bytecode_format"],
        "vm": config["vm"],
        "module_count": len(artifacts),
        "artifacts": artifacts,
    }
    manifest_path = target_dir.parent / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build all HAI DAT DOTS .dcog modules")
    parser.add_argument(
        "--no-verify",
        action="store_true",
        help="Skip executing compiled .dcb artifacts on DCVM",
    )
    args = parser.parse_args(argv)
    manifest = build_workspace(verify_on_vm=not args.no_verify)
    print(
        f"Built {manifest['module_count']} DCL modules ({manifest['bytecode_format']}, "
        f"vm_verified={not args.no_verify})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
