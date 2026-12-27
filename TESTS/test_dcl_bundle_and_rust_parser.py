"""Tests for sealed .dcm Mesh Bundles and native Rust Stage-1 parser governance parity."""

from __future__ import annotations

import tempfile
import unittest
import json
from pathlib import Path

from CORE.dots_foundation import EvidenceRegistry
from DCL.dcl_build import build_workspace
from DCL.dcl_lang import (
    DCM_MAGIC,
    DclBundleError,
    DclMesh,
    pack_mesh_bundle,
    unpack_mesh_bundle,
)
from MEMORY.dots_memory import SqliteAuditLog, SqliteMemoryStore

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestDclBundleAndRustParser(unittest.TestCase):
    def test_pack_unpack_tamper_detect_and_boot_single_dcm_bundle_to_sqlite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dcb_dir = Path(tmp) / "dcb"
            db_path = Path(tmp) / "mesh_boot.sqlite"
            build_workspace(repo_root=REPO_ROOT, out_dir=dcb_dir, verify_on_vm=False)

            blobs = [p.read_bytes() for p in sorted(dcb_dir.glob("*.dcb"))]
            dcm = pack_mesh_bundle(blobs)
            self.assertTrue(dcm.startswith(DCM_MAGIC))
            # Deterministic packing
            self.assertEqual(dcm, pack_mesh_bundle(blobs))

            decoded = unpack_mesh_bundle(dcm)
            self.assertEqual(len(decoded.unit_names), len(json.loads((Path(__file__).resolve().parents[1] / "dots.dcog.json").read_text(encoding="utf-8"))["modules"]))
            self.assertEqual(decoded.unit_names[-1], "dots_mesh_boot")

            # Tamper detection on .dcm bundle
            tampered = bytearray(dcm)
            tampered[12] ^= 0xFF
            with self.assertRaises(DclBundleError):
                unpack_mesh_bundle(bytes(tampered))

            # Boot entire 14-unit system from single .dcm binary into durable SQLite.
            audit = SqliteAuditLog(db_path)
            mem = SqliteMemoryStore(
                db_path, manager_ids={"hd-dots:manager:haidat"}, audit_log=audit
            )
            try:
                mesh = DclMesh(evidence=EvidenceRegistry(), memory=mem, audit=audit)
                report = mesh.execute_mesh(list(decoded.dcb_blobs))
                self.assertEqual(len(report.execution_order), len(json.loads((Path(__file__).resolve().parents[1] / "dots.dcog.json").read_text(encoding="utf-8"))["modules"]))
                self.assertGreaterEqual(report.total_instructions, 130)
                self.assertTrue(audit.verify_integrity())
            finally:
                mem.close()
                audit.close()

    def test_rust_stage1_parser_covers_all_12_governance_rules(self) -> None:
        parser_rs = (REPO_ROOT / "DCL" / "dcvm-rs" / "src" / "parser.rs").read_text(encoding="utf-8")
        for idx in range(1, 13):
            rule = f"DCL-G-{idx:02d}"
            self.assertIn(rule, parser_rs, f"Rust Stage-1 parser missing {rule}")


if __name__ == "__main__":
    unittest.main()
