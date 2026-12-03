"""Tests for Memory Governance & Peripheral Node Coordination (G-FND-10, CNS-AC-10, 12, 15, 16)."""

from __future__ import annotations

import copy
import unittest
from datetime import datetime, timedelta, timezone

from CORE.dots_foundation import (
    AuditLog,
    Command,
    DataClassification,
    EpistemicState,
    RiskClass,
    generate_canonical_id,
)
from MEMORY.dots_memory import (
    MemoryClass,
    MemoryLifecycleState,
    MemoryRecord,
    MemoryStore,
)
from NEURAL_SYSTEM.cns_core import (
    NodeCoordinator,
    NodeRecord,
    NodeTrustStatus,
    SignedNodeCommand,
    sign_node_command,
)


def _iso_utc(delta_minutes: int = 0) -> str:
    return (
        (datetime.now(timezone.utc) + timedelta(minutes=delta_minutes))
        .isoformat()
        .replace("+00:00", "Z")
    )


class TestMemoryAndNodes(unittest.TestCase):
    def test_cns_ac_10_memory_scoping_important_protection_and_conflict_sync(self) -> None:
        audit = AuditLog()
        manager = "hd-dots:manager:haidat"
        store = MemoryStore(manager_ids={manager}, audit_log=audit)
        corr = generate_canonical_id("workflow")

        mem = MemoryRecord(
            memory_id=generate_canonical_id("memory"),
            memory_class=MemoryClass.SEMANTIC,
            content="Primary deployment region is ap-southeast-1",
            source_id="hd-dots:service:mc",
            owner_scope="scope:ops",
            allowed_scopes={"scope:auditor"},
            classification=DataClassification.INTERNAL,
            epistemic_state=EpistemicState.OBSERVED,
            important=True,
        )
        store.ingest(mem, correlation_id=corr)

        # Permission-scoped retrieval (CNS-AC-10).
        self.assertEqual(len(store.retrieve(requester_scope="scope:ops")), 1)
        self.assertEqual(len(store.retrieve(requester_scope="scope:auditor")), 1)
        self.assertEqual(len(store.retrieve(requester_scope="scope:untrusted")), 0)

        # Important long-term memory CANNOT be autonomously purged (ADR-002).
        with self.assertRaises(PermissionError):
            store.autonomous_consolidate_purge(
                mem.memory_id,
                actor_id="hd-dots:service:consolidator",
                correlation_id=corr,
            )

        # Sync conflict is preserved explicitly, never silently overwritten (Foundation §11.3).
        conflicting_remote = copy.deepcopy(mem)
        conflicting_remote.content = "Primary deployment region is us-east-1"
        ok, conflict = store.sync_incoming(conflicting_remote, correlation_id=corr)
        self.assertFalse(ok)
        self.assertIsNotNone(conflict)
        self.assertEqual(len(store.unresolved_conflicts()), 1)
        self.assertEqual(
            store.retrieve(requester_scope="scope:ops")[0].content,
            "Primary deployment region is ap-southeast-1",
        )

    def test_g_fnd_10_and_cns_ac_16_manager_control_versioning_and_backup_restore(self) -> None:
        audit = AuditLog()
        manager = "hd-dots:manager:haidat"
        non_manager = "hd-dots:service:worker"
        store = MemoryStore(manager_ids={manager}, audit_log=audit)
        corr = generate_canonical_id("workflow")

        mem = MemoryRecord(
            memory_id=generate_canonical_id("memory"),
            memory_class=MemoryClass.PROCEDURAL,
            content="Run dry-run before release",
            source_id="hd-dots:service:mc",
            owner_scope="scope:ops",
            allowed_scopes=set(),
            classification=DataClassification.INTERNAL,
            epistemic_state=EpistemicState.OBSERVED,
            important=True,
        )
        store.ingest(mem, correlation_id=corr)
        backup = store.create_backup(actor_id=manager, correlation_id=corr)

        # Non-manager cannot correct, revoke, or restore (CNS-AC-16).
        with self.assertRaises(PermissionError):
            store.correct(
                mem.memory_id,
                new_content="Skip dry-run",
                actor_id=non_manager,
                reason="Shortcut",
                correlation_id=corr,
            )
        with self.assertRaises(PermissionError):
            store.restore_backup(backup, actor_id=non_manager, correlation_id=corr)

        # Manager correction preserves prior version history; revocation leaves tombstone.
        store.correct(
            mem.memory_id,
            new_content="Run dry-run and security scan before release",
            actor_id=manager,
            reason="Hardened release checklist",
            correlation_id=corr,
        )
        self.assertEqual(len(mem.history), 2)
        store.revoke(
            mem.memory_id,
            actor_id=manager,
            reason="Superseded by new SOP",
            correlation_id=corr,
        )
        self.assertEqual(mem.lifecycle_state, MemoryLifecycleState.REVOKED)
        self.assertEqual(len(store.retrieve(requester_scope="scope:ops")), 0)

        # Manager restores prior backup cleanly (G-FND-10).
        store.restore_backup(backup, actor_id=manager, correlation_id=corr)
        restored = store.retrieve(requester_scope="scope:ops")
        self.assertEqual(len(restored), 1)
        self.assertEqual(restored[0].content, "Run dry-run before release")
        self.assertTrue(audit.verify_integrity())

    def test_cns_ac_12_and_15_node_security_and_offline_degraded_fail_closed(self) -> None:
        audit = AuditLog()
        manager = "hd-dots:manager:haidat"
        pnc = NodeCoordinator(manager_ids={manager}, audit_log=audit)
        corr = generate_canonical_id("workflow")
        node_id = generate_canonical_id("node")
        key = b"test-only-ephemeral-hmac-key"

        # Node declares 2 capabilities, but manager only grants 1 (declared != granted).
        node = NodeRecord(
            node_id=node_id,
            node_class="edge_sensor",
            firmware_version="0.1.0",
            owner_manager_id=manager,
            declared_capabilities={"sensor.read", "actuator.reboot"},
            granted_capabilities={"sensor.read"},
        )
        pnc.enroll_node(node, shared_key=key, approved_by=manager, correlation_id=corr)

        def make_cmd(cap: str = "sensor.read", exp_min: int = 10) -> Command:
            return Command(
                command_id=generate_canonical_id("command"),
                command_type=cap,
                requester_id="hd-dots:service:pto",
                target=node_id,
                scope=node_id,
                required_capability=cap,
                risk_class=RiskClass.R0,
                policy_version="policy-0.1.0",
                idempotency_key=generate_canonical_id("idem"),
                issued_at=_iso_utc(-1),
                expires_at=_iso_utc(exp_min),
                correlation_id=corr,
            )

        # Valid signed command succeeds.
        cmd_ok = make_cmd()
        signed_ok = sign_node_command(cmd_ok, node_id, key)
        self.assertTrue(pnc.verify_command_for_node(signed_ok).accepted)

        # Replayed command is rejected (CNS-AC-12).
        self.assertFalse(pnc.verify_command_for_node(signed_ok).accepted)

        # Unsigned command is rejected.
        unsigned = SignedNodeCommand(command=make_cmd(), target_node_id=node_id, signature="")
        self.assertFalse(pnc.verify_command_for_node(unsigned).accepted)

        # Tampered/bad signature is rejected.
        bad_sig = sign_node_command(make_cmd(), node_id, b"wrong-key")
        self.assertFalse(pnc.verify_command_for_node(bad_sig).accepted)

        # Expired command is rejected.
        expired = sign_node_command(make_cmd(exp_min=-5), node_id, key)
        self.assertFalse(pnc.verify_command_for_node(expired).accepted)

        # Declared-but-not-granted capability is rejected.
        out_of_scope = sign_node_command(make_cmd(cap="actuator.reboot"), node_id, key)
        self.assertFalse(pnc.verify_command_for_node(out_of_scope).accepted)

        # Offline / quarantined / revoked node fails closed (CNS-AC-15).
        for status in (
            NodeTrustStatus.OFFLINE,
            NodeTrustStatus.QUARANTINED,
            NodeTrustStatus.REVOKED,
        ):
            pnc.set_node_status(node_id, status, actor_id=manager, correlation_id=corr)
            res = pnc.verify_command_for_node(sign_node_command(make_cmd(), node_id, key))
            self.assertFalse(res.accepted)


if __name__ == "__main__":
    unittest.main()
