"""Tests for World Model and DAG Planner (CNS-AC-04, CNS-AC-08, CNS-AC-09, G-FND-10)."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from CORE.dots_foundation import (
    AuditLog,
    EpistemicState,
    RiskClass,
    generate_canonical_id,
)
from NEURAL_SYSTEM.cns_core import (
    Entity,
    ExecutionPlan,
    PermanentTaskError,
    ResourceBudget,
    TaskNode,
    TaskOrchestrator,
    TaskStatus,
    TransientTaskError,
    WorldModel,
)


def _iso_utc(delta_minutes: int = 0) -> str:
    return (
        (datetime.now(timezone.utc) + timedelta(minutes=delta_minutes))
        .isoformat()
        .replace("+00:00", "Z")
    )


class TestWorldModelAndPlanner(unittest.TestCase):
    def test_world_model_preserves_conflicts_and_supports_snapshot_restore(self) -> None:
        wm = WorldModel()
        ent_id = generate_canonical_id("entity")
        wm.upsert_entity(
            Entity(
                entity_id=ent_id,
                entity_type="server",
                attributes={"hostname": "edge-01"},
                identity_confidence=0.9,
                source_id="hd-dots:node:inventory",
            )
        )
        s1, c1 = wm.record_state(
            entity_id=ent_id,
            property_name="status",
            value="healthy",
            valid_from=_iso_utc(-5),
            source_id="hd-dots:node:probe-a",
        )
        self.assertIsNone(c1)
        snap = wm.snapshot()

        s2, c2 = wm.record_state(
            entity_id=ent_id,
            property_name="status",
            value="degraded",
            valid_from=_iso_utc(-1),
            source_id="hd-dots:node:probe-b",
        )
        self.assertIsNotNone(c2)
        self.assertEqual(len(wm.active_states(ent_id, "status")), 2)
        self.assertEqual(len(wm.unresolved_conflicts()), 1)
        self.assertNotEqual(s1.state_id, s2.state_id)

        # Direct VERIFIED recording is forbidden.
        with self.assertRaises(PermissionError):
            wm.record_state(
                entity_id=ent_id,
                property_name="status",
                value="healthy",
                valid_from=_iso_utc(0),
                source_id="hd-dots:node:probe-a",
                epistemic_state=EpistemicState.VERIFIED,
            )

        # Restore prior snapshot rolls back conflicting state cleanly.
        wm.restore(snap)
        self.assertEqual(len(wm.active_states(ent_id, "status")), 1)
        self.assertEqual(len(wm.unresolved_conflicts()), 0)

    def test_dag_rejects_cycles(self) -> None:
        t1 = generate_canonical_id("task")
        t2 = generate_canonical_id("task")
        plan = ExecutionPlan(
            plan_id=generate_canonical_id("plan"),
            goal_id=generate_canonical_id("proposal"),
            version="1.0.0",
            policy_version="policy-0.1.0",
            budget=ResourceBudget(deadline_at=_iso_utc(10)),
        )
        plan.add_task(
            TaskNode(
                task_id=t1,
                owner_service="hd-dots:service:pto",
                required_capability="a",
                risk_class=RiskClass.R0,
                completion_condition="done",
                dependencies=(t2,),
            )
        )
        plan.add_task(
            TaskNode(
                task_id=t2,
                owner_service="hd-dots:service:pto",
                required_capability="b",
                risk_class=RiskClass.R0,
                completion_condition="done",
                dependencies=(t1,),
            )
        )
        with self.assertRaises(ValueError):
            plan.topological_order()

    def test_cns_ac_08_bounded_orchestration_retries_budget_and_approval_pause(self) -> None:
        audit = AuditLog()
        orch = TaskOrchestrator(audit_log=audit)
        t1 = generate_canonical_id("task")
        t2 = generate_canonical_id("task")
        t3 = generate_canonical_id("task")

        # 1. Retry limit enforced & budget ceiling enforced.
        plan = ExecutionPlan(
            plan_id=generate_canonical_id("plan"),
            goal_id=generate_canonical_id("proposal"),
            version="1.0.0",
            policy_version="policy-0.1.0",
            budget=ResourceBudget(
                deadline_at=_iso_utc(10),
                max_retries=1,
                max_compute_units=10.0,
                max_cost=5.0,
            ),
        )
        plan.add_task(
            TaskNode(
                task_id=t1,
                owner_service="hd-dots:service:pto",
                required_capability="analyze",
                risk_class=RiskClass.R1,
                completion_condition="analysis produced",
                estimated_compute_units=4.0,
            )
        )
        plan.add_task(
            TaskNode(
                task_id=t2,
                owner_service="hd-dots:service:pto",
                required_capability="heavy_job",
                risk_class=RiskClass.R1,
                completion_condition="job done",
                dependencies=(t1,),
                estimated_compute_units=8.0,  # 4 + 8 > 10 => exceeds budget
            )
        )
        plan.add_task(
            TaskNode(
                task_id=t3,
                owner_service="hd-dots:service:pto",
                required_capability="deploy",
                risk_class=RiskClass.R3,
                completion_condition="deployed",
                requires_approval=True,
                approval_ref=None,  # Missing approval => PAUSED_APPROVAL
                estimated_compute_units=1.0,
            )
        )

        attempts = {"t1": 0}

        def run_t1(_task: TaskNode):
            attempts["t1"] += 1
            if attempts["t1"] == 1:
                raise TransientTaskError("temporary glitch")
            return ("ok", 4.0, 1.0)

        res = orch.execute_plan(
            plan,
            runners={t1: run_t1, t2: lambda _t: ("should_not_run", 8.0, 0.0), t3: lambda _t: ("no", 1.0, 0.0)},
            correlation_id=generate_canonical_id("workflow"),
        )
        self.assertFalse(res.completed)
        self.assertEqual(res.task_records[t1].status, TaskStatus.SUCCEEDED)
        self.assertEqual(res.task_records[t1].attempts, 2)
        self.assertEqual(res.task_records[t2].status, TaskStatus.CANCELLED)
        self.assertEqual(res.task_records[t3].status, TaskStatus.PAUSED_APPROVAL)

        # 2. Deadline exceeded expires tasks safely.
        expired_plan = ExecutionPlan(
            plan_id=generate_canonical_id("plan"),
            goal_id=generate_canonical_id("proposal"),
            version="1.0.0",
            policy_version="policy-0.1.0",
            budget=ResourceBudget(deadline_at=_iso_utc(-1)),
        )
        tx = generate_canonical_id("task")
        expired_plan.add_task(
            TaskNode(
                task_id=tx,
                owner_service="hd-dots:service:pto",
                required_capability="read",
                risk_class=RiskClass.R0,
                completion_condition="read done",
            )
        )
        res_exp = orch.execute_plan(
            expired_plan,
            runners={tx: lambda _t: ("late", 1.0, 0.0)},
            correlation_id=generate_canonical_id("workflow"),
        )
        self.assertEqual(res_exp.task_records[tx].status, TaskStatus.EXPIRED)

    def test_cns_ac_09_cancellation_propagates_to_downstream_children(self) -> None:
        orch = TaskOrchestrator()
        t1 = generate_canonical_id("task")
        t2 = generate_canonical_id("task")
        t3 = generate_canonical_id("task")
        plan = ExecutionPlan(
            plan_id=generate_canonical_id("plan"),
            goal_id=generate_canonical_id("proposal"),
            version="1.0.0",
            policy_version="policy-0.1.0",
            budget=ResourceBudget(deadline_at=_iso_utc(10)),
        )
        plan.add_task(
            TaskNode(
                task_id=t1,
                owner_service="hd-dots:service:pto",
                required_capability="step1",
                risk_class=RiskClass.R1,
                completion_condition="step1 done",
            )
        )
        plan.add_task(
            TaskNode(
                task_id=t2,
                owner_service="hd-dots:service:pto",
                required_capability="step2",
                risk_class=RiskClass.R1,
                completion_condition="step2 done",
                dependencies=(t1,),
            )
        )
        plan.add_task(
            TaskNode(
                task_id=t3,
                owner_service="hd-dots:service:pto",
                required_capability="step3",
                risk_class=RiskClass.R1,
                completion_condition="step3 done",
                dependencies=(t2,),
            )
        )

        executed = []

        def fail_t1(_task: TaskNode):
            executed.append(t1)
            raise PermanentTaskError("unrecoverable input error")

        res = orch.execute_plan(
            plan,
            runners={
                t1: fail_t1,
                t2: lambda _t: (executed.append(t2), 1.0, 0.0),
                t3: lambda _t: (executed.append(t3), 1.0, 0.0),
            },
            correlation_id=generate_canonical_id("workflow"),
        )
        self.assertEqual(executed, [t1])
        self.assertEqual(res.task_records[t1].status, TaskStatus.FAILED)
        self.assertEqual(res.task_records[t2].status, TaskStatus.CANCELLED)
        self.assertEqual(res.task_records[t3].status, TaskStatus.CANCELLED)


if __name__ == "__main__":
    unittest.main()
