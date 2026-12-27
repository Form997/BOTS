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
    prepared = []
    seen_paths = set()
    seen_units = set()
    for rel_path in config["modules"]:
        src_path = (repo_root / rel_path).resolve()
        if (not src_path.is_relative_to(repo_root.resolve()) or src_path.suffix != ".dcog"
                or src_path in seen_paths):
            raise ValueError(f"Invalid or duplicate DCL manifest path: {rel_path}")
        seen_paths.add(src_path)
        src_bytes = src_path.read_bytes()
        src_sha256 = hashlib.sha256(src_bytes).hexdigest()

        unit = parse_dcl(src_bytes.decode("utf-8"))
        ir = lower_to_ir(unit)
        dcb_bytes = compile_to_dcb(ir)
        dcb_sha256 = hashlib.sha256(dcb_bytes).hexdigest()

        if unit.name in seen_units:
            raise ValueError(f"Duplicate DCL unit in manifest: {unit.name}")
        seen_units.add(unit.name)
        prepared.append((rel_path, src_sha256, unit, ir, dcb_bytes, dcb_sha256))

    # Validate the complete manifest before touching any artifact on disk.
    from DCL.dcl_lang import resolve_link_order
    if not prepared:
        raise ValueError("DCL manifest must list at least one module.")
    resolve_link_order([row[4] for row in prepared])
    for rel_path, src_sha256, unit, ir, dcb_bytes, dcb_sha256 in prepared:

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
    for _, _, unit, _, dcb_bytes, _ in prepared:
        out_file = target_dir / f"{unit.name}.dcb"
        if out_file.is_symlink():
            raise ValueError("Refusing to overwrite a symlinked DCL artifact.")
        out_file.write_bytes(dcb_bytes)

    manifest_path = target_dir.parent / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def load_manifest_artifacts(dcb_dir: Path, manifest: Dict[str, Any]) -> List[bytes]:
    """Read only registered build artifacts and require their recorded SHA-256."""
    result = []
    for artifact in manifest["artifacts"]:
        name = artifact["unit_name"]
        path = dcb_dir / f"{name}.dcb"
        if path.parent != dcb_dir or path.is_symlink() or not path.is_file():
            raise ValueError(f"Invalid DCL artifact path: {name}")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != artifact["dcb_sha256"]:
            raise ValueError(f"DCL artifact digest mismatch: {name}")
        result.append(data)
    if not result or len(result) != manifest["module_count"]:
        raise ValueError("Manifest artifact count mismatch.")
    return result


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
