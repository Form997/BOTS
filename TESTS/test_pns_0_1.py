"""Tests for Stage 1 of Roadmap: PNS 0.1 (Peripheral Nervous System Protocol)."""

from __future__ import annotations

import unittest
from pathlib import Path

from CORE.dots_foundation import AuditLog, EvidenceRegistry, RiskClass
from DCL.dcl_lang import DclVirtualMachine, compile_to_dcb, lower_to_ir, parse_dcl
from MEMORY.dots_memory import MemoryStore
from NEURAL_SYSTEM.pns_core import (
    PnsGateway,
    PnsInputFrame,
    PnsNodeStatus,
    PnsOutputCommand,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
MANAGER_ID = "hd-dots:manager:haidat"


class TestPns01(unittest.TestCase):
    def test_pns_protocol_0_1_dcog_runs_on_dcvm3_and_revokes_camera(self) -> None:
        src = (REPO_ROOT / "NEURAL_SYSTEM" / "pns_protocol_0_1.dcog").read_text(encoding="utf-8")
        dcb = compile_to_dcb(lower_to_ir(parse_dcl(src)))
        audit = AuditLog()
        vm = DclVirtualMachine(
            evidence=EvidenceRegistry(),
            memory=MemoryStore(manager_ids={MANAGER_ID}, audit_log=audit),
            audit=audit,
        )
        rep = vm.execute_dcb(dcb)
        self.assertTrue(rep.halted_cleanly)
        self.assertIn("pns_bringup_dag", rep.banks.g_bank_plans)
        self.assertEqual(rep.banks.g_bank_nodes["pns_unverified_cam"]["trust_status"], "revoked")
        self.assertIn("pns_safety_posture", rep.banks.a_bank_reflections)
        self.assertTrue(audit.verify_integrity())

    def test_pns_gateway_enrollment_privacy_replay_auth_idempotency_and_revocation(self) -> None:
        audit = AuditLog()
        gw = PnsGateway(manager_ids={MANAGER_ID}, audit_log=audit)

        # 1. Enroll node -> starts PENDING with zero granted capabilities
        node = gw.enroll_node(
            node_id="hd-dots:node:edge-01",
            node_class="pns_multimodal_node",
            declared_capabilities={"sensor.text", "sensor.camera", "display.subtitle", "actuator.relay"},
        )
        self.assertEqual(node.trust_status, PnsNodeStatus.PENDING)
        self.assertEqual(node.granted_capabilities, set())

        # 2. Privacy-by-default: camera/mic denied unless explicitly allowed
        with self.assertRaises(PermissionError):
            gw.activate_node(
                "hd-dots:node:edge-01",
                manager_id=MANAGER_ID,
                grant_capabilities={"sensor.text", "sensor.camera"},
            )

        # 3. Activate with safe capabilities
        gw.activate_node(
            "hd-dots:node:edge-01",
            manager_id=MANAGER_ID,
            grant_capabilities={"sensor.text", "display.subtitle", "actuator.relay"},
        )

        # 4. Ingest valid frame -> OBSERVED; replay same nonce -> QUARANTINED
        obs = gw.ingest_input(
            PnsInputFrame(
                node_id="hd-dots:node:edge-01",
                modality="text",
                capability="sensor.text",
                payload={"text": "hello pns"},
                nonce="n-001",
            )
        )
        self.assertEqual(obs["epistemic_state"], "observed")

        with self.assertRaises(PermissionError):
            gw.ingest_input(
                PnsInputFrame(
                    node_id="hd-dots:node:edge-01",
                    modality="text",
                    capability="sensor.text",
                    payload={"text": "replayed"},
                    nonce="n-001",
                )
            )
        self.assertEqual(gw.get_node("hd-dots:node:edge-01").trust_status, PnsNodeStatus.QUARANTINED)

        # Re-activate after investigation
        gw.activate_node(
            "hd-dots:node:edge-01",
            manager_id=MANAGER_ID,
            grant_capabilities={"sensor.text", "display.subtitle", "actuator.relay"},
        )

        # 5. Command auth: R3 without approval denied; R1 allowed + idempotent suppression
        denied_r3 = gw.dispatch_command(
            PnsOutputCommand(
                node_id="hd-dots:node:edge-01",
                capability="actuator.relay",
                risk_class=RiskClass.R3,
                payload={"state": "on"},
                idempotency_key="idem-r3-1",
                approval_id=None,
            ),
            lambda c: "should_not_run",
        )
        self.assertFalse(denied_r3.allowed)
        self.assertEqual(denied_r3.reason, "R3_APPROVAL_REQUIRED")

        calls = []
        cmd_r1 = PnsOutputCommand(
            node_id="hd-dots:node:edge-01",
            capability="display.subtitle",
            risk_class=RiskClass.R1,
            payload={"text": "Xin chào"},
            idempotency_key="idem-r1-1",
        )
        r1_first = gw.dispatch_command(cmd_r1, lambda c: (calls.append(c.command_id), "shown")[1])
        r1_dup = gw.dispatch_command(cmd_r1, lambda c: (calls.append(c.command_id), "shown")[1])
        self.assertTrue(r1_first.executed)
        self.assertFalse(r1_dup.executed)
        self.assertTrue(r1_dup.replayed_idempotent)
        self.assertEqual(len(calls), 1)

        # 6. Instant revocation blocks all further commands and cannot be re-activated
        gw.revoke_node("hd-dots:node:edge-01", manager_id=MANAGER_ID, reason="Compromised edge token")
        after_rev = gw.dispatch_command(
            PnsOutputCommand(
                node_id="hd-dots:node:edge-01",
                capability="display.subtitle",
                risk_class=RiskClass.R1,
                payload={"text": "blocked"},
                idempotency_key="idem-r1-2",
            ),
            lambda c: "blocked",
        )
        self.assertFalse(after_rev.allowed)
        with self.assertRaises(PermissionError):
            gw.activate_node("hd-dots:node:edge-01", manager_id=MANAGER_ID, grant_capabilities={"sensor.text"})

        self.assertTrue(audit.verify_integrity())


if __name__ == "__main__":
    unittest.main()
