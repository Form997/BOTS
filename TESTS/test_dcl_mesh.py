"""Tests for DCL 0.4 Multi-Unit Linker, Cognitive Mesh, and Rust lexer presence."""

from __future__ import annotations

import tempfile
import unittest
import json
from pathlib import Path

from CORE.dots_foundation import AuditLog, EvidenceRegistry
from DCL.dcl_build import build_workspace
from DCL.dcl_lang import (
    DclLinkError,
    DclMesh,
    compile_to_dcb,
    lower_to_ir,
    parse_dcl,
    resolve_link_order,
)
from MEMORY.dots_memory import MemoryStore

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestDclMeshAndLinker(unittest.TestCase):
    def test_full_14_unit_cognitive_mesh_links_and_executes_in_topological_order(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dcb_dir = Path(tmp) / "dcb"
            manifest = build_workspace(repo_root=REPO_ROOT, out_dir=dcb_dir, verify_on_vm=False)
            self.assertEqual(manifest["module_count"], len(json.loads((Path(__file__).resolve().parents[1] / "dots.dcog.json").read_text(encoding="utf-8"))["modules"]))

            blobs = [p.read_bytes() for p in sorted(dcb_dir.glob("*.dcb"))]
            audit = AuditLog()
            evidence = EvidenceRegistry()
            memory = MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit)
            mesh = DclMesh(evidence=evidence, memory=memory, audit=audit)
            report = mesh.execute_mesh(blobs)

            order = list(report.execution_order)
            self.assertEqual(len(order), len(json.loads((Path(__file__).resolve().parents[1] / "dots.dcog.json").read_text(encoding="utf-8"))["modules"]))

            # Dependency ordering invariants:
            # cns_signal_guard and resource_governor MUST run before cns_orchestrator.
            self.assertLess(order.index("cns_signal_guard"), order.index("cns_orchestrator"))
            self.assertLess(order.index("resource_governor"), order.index("cns_orchestrator"))
            # memory_retention_policy -> durable_backup_policy -> release_gate_policy -> dots_mesh_boot.
            self.assertLess(order.index("memory_retention_policy"), order.index("durable_backup_policy"))
            self.assertLess(order.index("durable_backup_policy"), order.index("release_gate_policy"))
            self.assertLess(order.index("release_gate_policy"), order.index("dots_mesh_boot"))
            self.assertLess(order.index("cns_orchestrator"), order.index("dots_mesh_boot"))

            # Inter-unit routes captured and audit hash chain intact.
            self.assertGreaterEqual(len(report.routed_messages), 4)
            self.assertTrue(report.unit_reports["dots_mesh_boot"].banks.g_bank_guards["on_mesh_ready"]["triggered"])
            self.assertTrue(audit.verify_integrity())

    def test_linker_rejects_missing_unit_import(self) -> None:
        src = """
        unit orphan v0.3.0 {
            use nonexistent_unit as ghost;
        }
        """
        dcb = compile_to_dcb(lower_to_ir(parse_dcl(src)))
        with self.assertRaises(DclLinkError):
            resolve_link_order([dcb])

    def test_linker_rejects_circular_unit_imports(self) -> None:
        a = compile_to_dcb(lower_to_ir(parse_dcl("unit mod_a v0.3.0 { use mod_b as b; }")))
        b = compile_to_dcb(lower_to_ir(parse_dcl("unit mod_b v0.3.0 { use mod_a as a; }")))
        with self.assertRaises(DclLinkError):
            resolve_link_order([a, b])

    def test_rust_stage1_lexer_source_present(self) -> None:
        lexer_rs = REPO_ROOT / "DCL" / "dcvm-rs" / "src" / "lexer.rs"
        self.assertTrue(lexer_rs.is_file())
        self.assertIn("pub fn tokenize(", lexer_rs.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
