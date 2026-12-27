"""DCLB/DCLM v3 admission regression corpus, shared across both runtimes.

Set DCL_RUST_BIN to the native binary to require native acceptance/rejection.
Fixtures contain only synthetic DCL units; SHA-256 is not authentication.
"""
from __future__ import annotations

import hashlib
import json
import os
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

from CORE.dots_foundation import AuditLog, EvidenceRegistry
from DCL.dcl_build import build_workspace, load_manifest_artifacts
from DCL.dcl_lang import (
    DclBytecodeError, DclBundleError, DclGovernanceError, DclMesh,
    DclVirtualMachine, DclVmTrap, DclOpcode, compile_to_dcb,
    decode_dcb, lower_to_ir, parse_dcl, pack_mesh_bundle, unpack_mesh_bundle,
)
from MEMORY.dots_memory import MemoryStore

ROOT = Path(__file__).resolve().parents[1]
SOURCE = """unit admission_demo v3.0.0 {
    signal s : telemetry from "hd-dots:node:test" @internal;
    claim c := "Dữ liệu mẫu 🌾" state hypothesized from [s] conf 0.9;
    memory m class episodic scope "scope:test" important true := "Mẫu";
    affect a := (V=0.2, R=0.5) on c;
    verify c via "test" using [s];
    propose p outcome "Test" when "done" risk R1 evidence [c];
}"""


def sealed(payload):
    return payload + hashlib.sha256(payload).digest()


def make_dcb(constants, ops, version=(3, 0), extra=b"", const_raw=None):
    raw = json.dumps(constants, ensure_ascii=True, separators=(",", ":")).encode() if const_raw is None else const_raw
    code = b"".join(struct.pack(">BH", int(op), idx) for op, idx in ops)
    return sealed(b"DCLB" + bytes(version) + struct.pack(">I", len(raw)) + raw
                  + struct.pack(">I", len(code)) + code + extra)


def make_bundle(blobs, version=(0, 1)):
    return sealed(b"DCLM" + bytes(version) + struct.pack(">H", len(blobs)) +
                  b"".join(struct.pack(">I", len(b)) + b for b in blobs))


def compile_source(src):
    return compile_to_dcb(lower_to_ir(parse_dcl(src)))


def runtime():
    evidence, audit = EvidenceRegistry(), AuditLog()
    memory = MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit)
    return evidence, audit, memory, DclVirtualMachine(evidence=evidence, memory=memory, audit=audit)


class TestAdmission(unittest.TestCase):
    def check_native(self, blob, *, accepts, bundle=False):
        binary = os.getenv("DCL_RUST_BIN")
        if not binary:
            return
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ("case.dcogm" if bundle else "case.dcb")
            path.write_bytes(blob)
            result = subprocess.run([binary, "boot" if bundle else "verify", str(path)],
                                    capture_output=True, text=True, timeout=8)
            self.assertEqual(result.returncode == 0, accepts, result.stderr or result.stdout)

    def test_valid_roundtrip_both_runtimes(self):
        blob = compile_source(SOURCE)
        _, _, _, vm = runtime()
        self.assertTrue(vm.execute_dcb(blob).halted_cleanly)
        self.check_native(blob, accepts=True)
        self.check_native(pack_mesh_bundle([blob]), accepts=True, bundle=True)

    def test_reject_malformed_framing_and_pool(self):
        d = decode_dcb(compile_source(SOURCE))
        cs, ops = d.constants, d.instructions
        raw = json.dumps(cs, ensure_ascii=False, separators=(",", ":")).encode()
        variants = {
            "unknown version": make_dcb(cs, ops, version=(99, 0)),
            "legacy version": make_dcb(cs, ops, version=(0, 2)),
            "trailing bytes": make_dcb(cs, ops, extra=b"x"),
            "early halt": make_dcb(cs, [(DclOpcode.OP_HALT, 0), *ops[1:]]),
            "bad final halt": make_dcb(cs, [*ops[:-1], (DclOpcode.OP_HALT, 1)]),
            "wrong index": make_dcb(cs, [(ops[0][0], 2), *ops[1:]]),
            "missing halt": make_dcb(cs, ops[:-1]),
            "invalid json": make_dcb(cs, ops, const_raw=b"[broken"),
            "duplicate key": make_dcb(cs, ops, const_raw=raw.replace(b'"unit_name":', b'"unit_name":"duplicate","unit_name":', 1)),
            "bool confidence": make_dcb([*cs[:2], {**cs[2], "confidence": True}, *cs[3:]], ops),
            "unknown operand": make_dcb([cs[0], {**cs[1], "unknown": "x"}, *cs[2:]], ops),
            "malformed metadata": make_dcb([{**cs[0], "ir_digest": "bad"}, *cs[1:]], ops),
            "nonfinite number": make_dcb(cs, ops, const_raw=raw.replace(b'"confidence":0.9', b'"confidence":1e999', 1)),
        }
        for name, blob in variants.items():
            with self.subTest(name=name):
                with self.assertRaises(DclBytecodeError):
                    decode_dcb(blob)
                self.check_native(blob, accepts=False)

    def test_recheck_governance_before_memory_or_audit_mutation(self):
        d = decode_dcb(compile_source(SOURCE))
        # Same sealed framing; late invalid operands must not partly execute.
        changes = [
            (2, {"epistemic_state": "verified"}),
            (2, {"epistemic_state": "observed"}),
            (5, {"procedure": ""}),
            (4, {"components": {"V": 2.0}}),
            (5, {"evidence_names": ["a"]}),
            (6, {"evidence_names": []}),
        ]
        for idx, update in changes:
            with self.subTest(update=update):
                vals = list(d.constants)
                vals[idx] = {**vals[idx], **update}
                blob = make_dcb(vals, d.instructions)
                ev, audit, memory, vm = runtime()
                with self.assertRaises(DclVmTrap):
                    vm.execute_dcb(blob)
                self.assertEqual(memory.retrieve(requester_scope="scope:test"), [])
                self.assertEqual(audit.records(), [])
                self.check_native(blob, accepts=False)
                # Invalid unit cannot be hidden behind a valid earlier mesh unit.
                with self.assertRaises(DclGovernanceError):
                    DclMesh(evidence=ev, memory=memory, audit=audit).execute_mesh([
                        compile_source('unit aaa v3.0.0 { memory a class episodic scope "scope:test" important true := "x"; }'),
                        blob,
                    ])
                self.assertEqual(memory.retrieve(requester_scope="scope:test"), [])

    def test_mesh_version_duplicate_missing_and_dependency_order(self):
        first = compile_source("unit alpha v3.0.0 {}")
        second = compile_source("unit beta v3.0.0 { use alpha as a; }")
        canonical = pack_mesh_bundle([second, first])
        self.assertEqual(unpack_mesh_bundle(canonical).unit_names, ("alpha", "beta"))
        self.check_native(canonical, accepts=True, bundle=True)
        invalid = [
            make_bundle([first], (9, 0)),
            make_bundle([]),
            make_bundle([first, first]),
            make_bundle([second]),
            make_bundle([second, first]),
        ]
        for blob in invalid:
            with self.assertRaises(ValueError):
                unpack_mesh_bundle(blob)
            self.check_native(blob, accepts=False, bundle=True)

    def test_live_manifest_ignores_stale_unlisted_dcb_and_rejects_changed_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            dcb_dir = Path(tmp) / "dcb"
            report = build_workspace(out_dir=dcb_dir, verify_on_vm=False)
            (dcb_dir / "not_registered.dcb").write_bytes(compile_source("unit not_registered v3.0.0 {}"))
            blobs = load_manifest_artifacts(dcb_dir, report)
            self.assertEqual(len(blobs), report["module_count"])
            self.assertNotIn("not_registered", unpack_mesh_bundle(pack_mesh_bundle(blobs)).unit_names)
            victim = dcb_dir / (report["artifacts"][0]["unit_name"] + ".dcb")
            victim.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                load_manifest_artifacts(dcb_dir, report)

    def test_native_compiler_emits_every_registered_module_readable_by_stage0(self):
        binary = os.getenv("DCL_RUST_BIN")
        if not binary:
            self.skipTest("Set DCL_RUST_BIN for native compiler cross-check.")
        manifest = json.loads((ROOT / "dots.dcog.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            for i, rel in enumerate(manifest["modules"]):
                with self.subTest(module=rel):
                    target = Path(tmp) / f"{i}.dcb"
                    subprocess.run([binary, "compile", str(ROOT / rel), "-o", str(target)],
                                   check=True, capture_output=True, text=True, timeout=10)
                    blob = target.read_bytes()
                    _, _, _, vm = runtime()
                    self.assertTrue(vm.execute_dcb(blob).halted_cleanly)
                    reference = decode_dcb(compile_source((ROOT / rel).read_text(encoding="utf-8")))
                    native = decode_dcb(blob)
                    self.assertEqual(native.instructions, reference.instructions)
                    self.assertEqual(native.constants[1:], reference.constants[1:])
