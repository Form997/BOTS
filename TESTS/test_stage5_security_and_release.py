"""Stage 5 tests: Security secret scanner, release_gate_policy.dcog, and RC manifest gate."""

from __future__ import annotations

import tempfile
import unittest
import json
from pathlib import Path

from CORE.dots_foundation import AuditLog, EpistemicState, EvidenceRegistry
from DCL.dcl_lang import DclVirtualMachine, compile_to_dcb, lower_to_ir, parse_dcl
from MEMORY.dots_memory import MemoryStore
from SECURITY.release_gate import (
    generate_release_candidate,
    scan_repository_secrets,
    scan_text_for_secrets,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestStage5SecurityAndRelease(unittest.TestCase):
    def test_secret_scanner_detects_synthetic_leaks_and_passes_clean_repo(self) -> None:
        synthetic_leak = "key = '-----BEGIN RSA " + "PRIVATE KEY-----'\n"
        findings = scan_text_for_secrets(synthetic_leak, source_label="synthetic.txt")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["rule"], "PRIVATE_KEY_HEADER")

        repo_findings = scan_repository_secrets(REPO_ROOT)
        self.assertEqual(repo_findings, [], f"Unexpected secret findings: {repo_findings}")

    def test_release_gate_policy_dcl_compiles_and_runs_on_dcvm(self) -> None:
        src = (REPO_ROOT / "SECURITY" / "release_gate_policy.dcog").read_text(encoding="utf-8")
        dcb = compile_to_dcb(lower_to_ir(parse_dcl(src)))
        audit = AuditLog()
        vm = DclVirtualMachine(
            evidence=EvidenceRegistry(),
            memory=MemoryStore(manager_ids={"hd-dots:manager:haidat"}, audit_log=audit),
            audit=audit,
        )
        report = vm.execute_dcb(dcb)
        self.assertTrue(report.halted_cleanly)
        self.assertEqual(
            report.banks.e_bank_claims["rc_verified"].epistemic_state,
            EpistemicState.VERIFIED,
        )
        self.assertTrue(report.banks.g_bank_guards["on_rc_ready"]["triggered"])
        self.assertTrue(audit.verify_integrity())

    def test_generate_release_candidate_requires_pending_manager_approval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rc = generate_release_candidate(REPO_ROOT, rc_version="0.1.0-rc1", out_dir=Path(tmp))
            self.assertTrue(rc["automated_gate_passed"])
            self.assertEqual(rc["secret_scan"]["status"], "CLEAN")
            self.assertEqual(rc["module_count"], len(json.loads((Path(__file__).resolve().parents[1] / "dots.dcog.json").read_text(encoding="utf-8"))["modules"]))
            # Automated gate MUST NEVER self-approve a release.
            self.assertEqual(rc["manager_approval"], "PENDING")
            self.assertTrue((Path(tmp) / "release_candidate_0.1.0-rc1.json").is_file())


if __name__ == "__main__":
    unittest.main()
