"""Tests for Roadmap Stage 5: GOVERNANCE & SECURITY 0.2 (TOTP MFA, PKI/CRL, Artifact Signing, Approval Board)."""

from __future__ import annotations

import unittest
from pathlib import Path

from CORE.dots_foundation import AuditLog, EvidenceRegistry, RiskClass
from DCL.dcl_lang import DclVirtualMachine, compile_to_dcb, lower_to_ir, parse_dcl
from MEMORY.dots_memory import MemoryStore
from SECURITY.security_core import (
    ArtifactSigner,
    GovernedApprovalBoard,
    InternalPkiAuthority,
    TotpMfaProvider,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
MANAGER_ID = "hd-dots:manager:haidat"


class TestGovernanceSecurity02(unittest.TestCase):
    def test_governance_security_0_2_dcog_runs_on_dcvm3_and_revokes_cert(self) -> None:
        src = (REPO_ROOT / "SECURITY" / "governance_security_0_2.dcog").read_text(encoding="utf-8")
        dcb = compile_to_dcb(lower_to_ir(parse_dcl(src)))
        audit = AuditLog()
        vm = DclVirtualMachine(
            evidence=EvidenceRegistry(),
            memory=MemoryStore(manager_ids={MANAGER_ID}, audit_log=audit),
            audit=audit,
        )
        rep = vm.execute_dcb(dcb)
        self.assertTrue(rep.halted_cleanly)
        self.assertIn("security_0_2_dag", rep.banks.g_bank_plans)
        self.assertEqual(rep.banks.g_bank_nodes["compromised_edge_cert"]["trust_status"], "revoked")
        self.assertTrue(audit.verify_integrity())

    def test_totp_mfa_replay_protection_and_r3_approval_binding(self) -> None:
        audit = AuditLog()
        mfa = TotpMfaProvider()
        mfa.enroll_manager(MANAGER_ID)
        board = GovernedApprovalBoard(manager_ids={MANAGER_ID}, mfa=mfa, audit_log=audit)

        cmd = board.stage_command(
            action="release.promote",
            target="hd-dots:bundle:v3",
            risk_class=RiskClass.R3,
            payload={"tag": "v3.0.0"},
        )

        # Missing or wrong MFA code denied for R3
        with self.assertRaises(PermissionError):
            board.approve_command(cmd.command_id, manager_id=MANAGER_ID, mfa_code="000000", timestamp=1700000000.0)

        # Valid TOTP code approves R3
        code = mfa.generate_code(MANAGER_ID, timestamp=1700000000.0)
        board.approve_command(cmd.command_id, manager_id=MANAGER_ID, mfa_code=code, timestamp=1700000000.0)
        ok, reason = board.can_execute(cmd.command_id)
        self.assertTrue(ok)
        self.assertEqual(reason, "ALLOW")

        # Replaying the exact same OTP in the same window is rejected
        cmd2 = board.stage_command(
            action="release.promote",
            target="hd-dots:bundle:v3-dup",
            risk_class=RiskClass.R3,
            payload={"tag": "v3.0.1"},
        )
        with self.assertRaises(PermissionError):
            board.approve_command(cmd2.command_id, manager_id=MANAGER_ID, mfa_code=code, timestamp=1700000000.0)

        # Mutating command payload after approval invalidates binding (CNS-AC-06)
        cmd.payload["tag"] = "TAMPERED"
        ok_after, reason_after = board.can_execute(cmd.command_id)
        self.assertFalse(ok_after)
        self.assertEqual(reason_after, "APPROVAL_BINDING_MUTATED")
        self.assertTrue(audit.verify_integrity())

    def test_pki_certificate_issuance_crl_revocation_and_artifact_signing(self) -> None:
        audit = AuditLog()
        pki = InternalPkiAuthority(audit_log=audit)
        cert = pki.issue_certificate("hd-dots:node:edge-01", ttl_seconds=3600, now_epoch=1700000000.0)
        self.assertTrue(pki.verify_certificate(cert, now_epoch=1700000100.0))
        # Expired cert rejected
        self.assertFalse(pki.verify_certificate(cert, now_epoch=1700010000.0))
        # Revoked cert rejected immediately
        pki.revoke_certificate(cert.cert_id, manager_id=MANAGER_ID, reason="Key rotation drill")
        self.assertFalse(pki.verify_certificate(cert, now_epoch=1700000100.0))

        # Artifact signing detects 1-byte tampering
        signer = ArtifactSigner()
        blob = b"DCLM\x00\x01sealed-dots-mesh-payload"
        sig = signer.sign_bytes("dots.dcogm", blob)
        self.assertTrue(signer.verify_bytes(blob, sig))
        self.assertFalse(signer.verify_bytes(blob + b"X", sig))
        self.assertTrue(audit.verify_integrity())


if __name__ == "__main__":
    unittest.main()
