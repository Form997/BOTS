"""DCL Pillar 2 & Pillar 5 Benchmark Harness: Determinism, Compile/Run Latency, Peak RAM, Portability.

Measures real wall-clock compile time, DCVM mesh boot time, peak heap RAM (tracemalloc),
and byte-for-byte determinism across repeated runs on the current hardware/OS.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import sys
import time
import tracemalloc
from pathlib import Path
from typing import Any, Dict, List

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from CORE.dots_foundation import AuditLog, EvidenceRegistry
from DCL.dcl_lang import (
    DclMesh,
    compile_to_dcb,
    lower_to_ir,
    pack_mesh_bundle,
    parse_dcl,
    unpack_mesh_bundle,
)
from MEMORY.dots_memory import MemoryStore


def run_benchmark(repo_root: Path = _REPO_ROOT, *, runs: int = 5) -> Dict[str, Any]:
    config = json.loads((repo_root / "dots.dcog.json").read_text(encoding="utf-8"))
    sources = [
        (rel, (repo_root / rel).read_text(encoding="utf-8"))
        for rel in config["modules"]
    ]

    compile_times_ms: List[float] = []
    boot_times_ms: List[float] = []
    peak_ram_kib: List[float] = []
    bundle_digests: List[str] = []
    bundle_bytes_len = 0
    total_ops = 0

    for _ in range(runs):
        tracemalloc.start()
        t0 = time.perf_counter()
        dcb_blobs = [compile_to_dcb(lower_to_ir(parse_dcl(src))) for _, src in sources]
        bundle = pack_mesh_bundle(dcb_blobs)
        t1 = time.perf_counter()

        decoded = unpack_mesh_bundle(bundle)
        audit = AuditLog()
        mesh = DclMesh(
            evidence=EvidenceRegistry(),
            memory=MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit),
            audit=audit,
        )
        rep = mesh.execute_mesh(list(decoded.dcb_blobs))
        t2 = time.perf_counter()
        _curr, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        if not audit.verify_integrity():
            raise RuntimeError("Audit integrity failed during benchmark.")

        compile_times_ms.append((t1 - t0) * 1000.0)
        boot_times_ms.append((t2 - t1) * 1000.0)
        peak_ram_kib.append(peak / 1024.0)
        bundle_digests.append(hashlib.sha256(bundle).hexdigest())
        bundle_bytes_len = len(bundle)
        total_ops = rep.total_instructions

    deterministic = len(set(bundle_digests)) == 1
    report: Dict[str, Any] = {
        "environment": {
            "os": platform.system(),
            "os_release": platform.release(),
            "machine": platform.machine(),
            "cpu_count": os.cpu_count(),
            "python_version": platform.python_version(),
        },
        "corpus": {
            "module_count": len(sources),
            "bundle_bytes": bundle_bytes_len,
            "total_dcvm_ops": total_ops,
        },
        "determinism": {
            "runs": runs,
            "byte_identical": deterministic,
            "bundle_sha256": bundle_digests[0],
        },
        "performance": {
            "compile_ms_avg": round(sum(compile_times_ms) / runs, 3),
            "compile_ms_min": round(min(compile_times_ms), 3),
            "compile_ms_max": round(max(compile_times_ms), 3),
            "dcvm_boot_ms_avg": round(sum(boot_times_ms) / runs, 3),
            "dcvm_boot_ms_min": round(min(boot_times_ms), 3),
            "dcvm_boot_ms_max": round(max(boot_times_ms), 3),
            "peak_heap_kib_max": round(max(peak_ram_kib), 2),
        },
    }

    out_path = repo_root / "build" / "dcl_benchmark_report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main() -> int:
    rep = run_benchmark(runs=5)
    p = rep["performance"]
    e = rep["environment"]
    print(
        f"DCL Benchmark ({e['os']} {e['machine']}, Python {e['python_version']}): "
        f"modules={rep['corpus']['module_count']} ops={rep['corpus']['total_dcvm_ops']} "
        f"compile_avg={p['compile_ms_avg']}ms boot_avg={p['dcvm_boot_ms_avg']}ms "
        f"peak_ram={p['peak_heap_kib_max']}KiB deterministic={rep['determinism']['byte_identical']}"
    )
    return 0 if rep["determinism"]["byte_identical"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
