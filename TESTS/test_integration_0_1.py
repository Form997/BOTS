"""End-to-End Integration Tests for Roadmap Stage 6: INTEGRATION 0.1."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from CORE.dots_foundation import AuditLog, EvidenceRegistry, RiskClass
from CORE.integration_loop import DotsUnifiedSystem
from DCL.dcl_lang import DclVirtualMachine, compile_to_dcb, lower_to_ir, parse_dcl
from INTELLIGENCE.reasoning_core import ReasoningOutcome
from MEMORY.dots_memory import MemoryStore
from NEURAL_SYSTEM.pns_core import PnsInputFrame

REPO_ROOT = Path(__file__).resolve().parents[1]
MANAGER_ID = "hd-dots:manager:haidat"


class TestIntegration01(unittest.TestCase):
    def test_integration_0_1_loop_dcog_runs_on_dcvm3(self) -> None:
        src = (REPO_ROOT / "NEURAL_SYSTEM" / "integration_0_1_loop.dcog").read_text(encoding="utf-8")
        dcb = compile_to_dcb(lower_to_ir(parse_dcl(src)))
        audit = AuditLog()
        vm = DclVirtualMachine(
            evidence=EvidenceRegistry(),
            memory=MemoryStore(manager_ids={MANAGER_ID}, audit_log=audit),
            audit=audit,
        )
        rep = vm.execute_dcb(dcb)
        self.assertTrue(rep.halted_cleanly)
        self.assertIn("integration_8_step_dag", rep.banks.g_bank_plans)
        self.assertEqual(len(rep.banks.g_bank_plans["integration_8_step_dag"]["steps"]), 8)
        self.assertTrue(audit.verify_integrity())

    def test_unified_8_step_loop_concludes_approves_mfa_executes_and_verifies(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sys_rt = DotsUnifiedSystem(db_path=Path(tmp) / "unified.sqlite", manager_ids={MANAGER_ID})
            try:
                # Enroll & activate edge node + Manager TOTP MFA + PKI cert
                sys_rt.pns.enroll_node(
                    node_id="hd-dots:node:edge-01",
                    node_class="mekong_water_station",
                    declared_capabilities={"sensor.telemetry", "actuator.floodgate"},
                )
                sys_rt.pns.activate_node(
                    "hd-dots:node:edge-01",
                    manager_id=MANAGER_ID,
                    grant_capabilities={"sensor.telemetry", "actuator.floodgate"},
                )
                sys_rt.mfa.enroll_manager(MANAGER_ID)
                cert = sys_rt.pki.issue_certificate("hd-dots:node:edge-01", ttl_seconds=3600)
                self.assertTrue(sys_rt.pki.verify_certificate(cert))

                # Scenario A: Unverified evidence with require_verified=True -> ABSTAINED, no command staged
                abstained = sys_rt.run_sense_to_propose(
                    frame=PnsInputFrame(
                        node_id="hd-dots:node:edge-01",
                        modality="sensor",
                        capability="sensor.telemetry",
                        payload={"metric": "water_level", "value": 2.45, "unit": "m"},
                        nonce="nonce-001",
                    ),
                    question="Should we open the floodgate?",
                    proposed_action="floodgate.open",
                    proposed_capability="actuator.floodgate",
                    proposed_risk=RiskClass.R3,
                    proposed_payload={"aperture_pct": 50},
                    corroborating_evidence_id=None,
                    require_verified=True,
                )
                self.assertEqual(abstained.reasoning.outcome, ReasoningOutcome.ABSTAINED)
                self.assertIsNone(abstained.staged_command)

                # Scenario B: Verified evidence -> full 8-step cycle
                s2p = sys_rt.run_sense_to_propose(
                    frame=PnsInputFrame(
                        node_id="hd-dots:node:edge-01",
                        modality="sensor",
                        capability="sensor.telemetry",
                        payload={"metric": "water_level", "value": 2.55, "unit": "m"},
                        nonce="nonce-002",
                    ),
                    question="Should we open the floodgate?",
                    proposed_action="floodgate.open",
                    proposed_capability="actuator.floodgate",
                    proposed_risk=RiskClass.R3,
                    proposed_payload={"aperture_pct": 50},
                    corroborating_evidence_id=abstained.percept.claim_id,
                    require_verified=True,
                )
                self.assertEqual(s2p.reasoning.outcome, ReasoningOutcome.CONCLUDED)
                self.assertIsNotNone(s2p.staged_command)
                cmd_id = s2p.staged_command.command_id

                # Cannot execute before Manager MFA approval
                blocked = sys_rt.execute_and_verify(
                    cmd_id,
                    executor=lambda c: {"opened_pct": 50},
                    post_check=lambda out: out.get("opened_pct") == 50,
                )
                self.assertFalse(blocked.executed)
                self.assertEqual(blocked.reason, "NOT_APPROVED")

                # Step 6: Manager approves R3 with valid TOTP MFA
                otp = sys_rt.mfa.generate_code(MANAGER_ID, timestamp=1700000000.0)
                sys_rt.approve_staged_command(
                    cmd_id, manager_id=MANAGER_ID, mfa_code=otp, timestamp=1700000000.0
                )

                # Step 7 & 8: Execute via PNS & verify post-execution outcome + SHA-256 audit
                done = sys_rt.execute_and_verify(
                    cmd_id,
                    executor=lambda c: {"opened_pct": c.payload["aperture_pct"]},
                    post_check=lambda out: out.get("opened_pct") == 50,
                )
                self.assertTrue(done.executed)
                self.assertTrue(done.verification_passed)
                self.assertTrue(done.audit_integrity_ok)
                self.assertIsNotNone(done.verification_memory_id)
                self.assertIsNotNone(sys_rt.memory.get(done.verification_memory_id))
            finally:
                sys_rt.close()


if __name__ == "__main__":
    unittest.main()
