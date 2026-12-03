"""DAG Planning and Bounded Task Orchestration (CNS Spec 0.1 §7.7, §12, CNS-AC-08, CNS-AC-09)."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from CORE.dots_foundation import (
    AuditLog,
    RiskClass,
    generate_canonical_id,
    validate_canonical_id,
    validate_rfc3339_timestamp,
)


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    PAUSED_APPROVAL = "PAUSED_APPROVAL"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


@dataclass(frozen=True)
class ResourceBudget:
    deadline_at: str
    max_retries: int = 2
    max_compute_units: float = 100.0
    max_cost: float = 0.0

    def __post_init__(self) -> None:
        validate_rfc3339_timestamp(self.deadline_at)
        if self.max_retries < 0:
            raise ValueError("max_retries must be >= 0.")
        if self.max_compute_units < 0 or self.max_cost < 0:
            raise ValueError("Budget ceilings must be non-negative.")


@dataclass(frozen=True)
class TaskNode:
    task_id: str
    owner_service: str
    required_capability: str
    risk_class: RiskClass
    completion_condition: str
    dependencies: Tuple[str, ...] = field(default_factory=tuple)
    requires_approval: bool = False
    approval_ref: Optional[str] = None
    estimated_compute_units: float = 1.0
    estimated_cost: float = 0.0

    def __post_init__(self) -> None:
        validate_canonical_id(self.task_id)
        if not self.completion_condition.strip():
            raise ValueError("Every task MUST declare a completion_condition.")


@dataclass
class ExecutionPlan:
    """Acyclic task graph (DAG) with explicit resource budget and approval binding."""

    plan_id: str
    goal_id: str
    version: str
    policy_version: str
    budget: ResourceBudget
    tasks: Dict[str, TaskNode] = field(default_factory=dict)

    def __post_init__(self) -> None:
        validate_canonical_id(self.plan_id)
        validate_canonical_id(self.goal_id)

    def add_task(self, task: TaskNode) -> None:
        if task.task_id in self.tasks:
            raise ValueError(f"Duplicate task_id in plan: {task.task_id}")
        self.tasks[task.task_id] = task

    def topological_order(self) -> List[TaskNode]:
        """Validate DAG acyclicity and missing dependencies; return topological execution order."""
        for task in self.tasks.values():
            for dep in task.dependencies:
                if dep not in self.tasks:
                    raise ValueError(
                        f"Task '{task.task_id}' depends on unknown task '{dep}'."
                    )

        in_degree: Dict[str, int] = {tid: len(t.dependencies) for tid, t in self.tasks.items()}
        dependents: Dict[str, List[str]] = {tid: [] for tid in self.tasks}
        for tid, task in self.tasks.items():
            for dep in task.dependencies:
                dependents[dep].append(tid)

        queue = deque(sorted(tid for tid, deg in in_degree.items() if deg == 0))
        ordered: List[TaskNode] = []
        while queue:
            current = queue.popleft()
            ordered.append(self.tasks[current])
            for child in sorted(dependents[current]):
                in_degree[child] -= 1
                if in_degree[child] == 0:
                    queue.append(child)

        if len(ordered) != len(self.tasks):
            raise ValueError("ExecutionPlan contains a cycle; cyclic plans are forbidden.")
        return ordered

    def descendants_of(self, task_id: str) -> Set[str]:
        """Return all transitive downstream tasks depending on task_id."""
        children: Dict[str, List[str]] = {tid: [] for tid in self.tasks}
        for tid, task in self.tasks.items():
            for dep in task.dependencies:
                children[dep].append(tid)
        visited: Set[str] = set()
        queue = deque([task_id])
        while queue:
            curr = queue.popleft()
            for child in children.get(curr, []):
                if child not in visited:
                    visited.add(child)
                    queue.append(child)
        return visited


@dataclass
class TaskExecutionRecord:
    task_id: str
    status: TaskStatus
    attempts: int = 0
    actual_compute_units: float = 0.0
    actual_cost: float = 0.0
    output: Any = None
    reason: Optional[str] = None


@dataclass
class PlanRunResult:
    plan_id: str
    completed: bool
    cancelled: bool
    total_compute_units: float
    total_cost: float
    task_records: Dict[str, TaskExecutionRecord]


class TransientTaskError(RuntimeError):
    """Signals a retryable transient failure."""


class PermanentTaskError(RuntimeError):
    """Signals a non-retryable permanent failure."""


class TaskOrchestrator:
    """Bounded DAG executor enforcing deadlines, retries, budgets, approval boundaries, and cancellation."""

    def __init__(self, *, audit_log: Optional[AuditLog] = None) -> None:
        self.audit_log = audit_log
        self._cancelled_plans: Set[str] = set()

    def cancel_plan(self, plan_id: str) -> None:
        self._cancelled_plans.add(plan_id)

    def execute_plan(
        self,
        plan: ExecutionPlan,
        runners: Dict[str, Callable[[TaskNode], Tuple[Any, float, float]]],
        *,
        correlation_id: str,
        now_fn: Optional[Callable[[], datetime]] = None,
    ) -> PlanRunResult:
        order = plan.topological_order()
        clock = now_fn or (lambda: datetime.now(timezone.utc))
        deadline = validate_rfc3339_timestamp(plan.budget.deadline_at)

        records: Dict[str, TaskExecutionRecord] = {
            t.task_id: TaskExecutionRecord(task_id=t.task_id, status=TaskStatus.PENDING)
            for t in order
        }
        total_compute = 0.0
        total_cost = 0.0
        cancelled_tasks: Set[str] = set()

        for task in order:
            rec = records[task.task_id]

            if plan.plan_id in self._cancelled_plans or task.task_id in cancelled_tasks:
                rec.status = TaskStatus.CANCELLED
                rec.reason = "Cancelled via plan or upstream cancellation propagation."
                cancelled_tasks.update(plan.descendants_of(task.task_id))
                continue

            # Check deadline before dispatch (CNS-AC-08).
            if clock() >= deadline:
                rec.status = TaskStatus.EXPIRED
                rec.reason = "Plan wall-clock deadline exceeded."
                for desc in plan.descendants_of(task.task_id):
                    cancelled_tasks.add(desc)
                continue

            # Check approval boundary before dispatch (CNS §7.7).
            if task.requires_approval and not task.approval_ref:
                rec.status = TaskStatus.PAUSED_APPROVAL
                rec.reason = "Task crosses an approval boundary without approval_ref."
                for desc in plan.descendants_of(task.task_id):
                    cancelled_tasks.add(desc)
                continue

            # Check remaining budget ceiling before dispatch (CNS-AC-08).
            if (
                total_compute + task.estimated_compute_units > plan.budget.max_compute_units
                or total_cost + task.estimated_cost > plan.budget.max_cost
            ):
                rec.status = TaskStatus.CANCELLED
                rec.reason = "Resource or cost budget ceiling would be exceeded."
                for desc in plan.descendants_of(task.task_id):
                    cancelled_tasks.add(desc)
                continue

            runner = runners.get(task.task_id)
            if runner is None:
                rec.status = TaskStatus.FAILED
                rec.reason = "No executor registered for task."
                for desc in plan.descendants_of(task.task_id):
                    cancelled_tasks.add(desc)
                continue

            max_attempts = 1 + plan.budget.max_retries
            for attempt in range(1, max_attempts + 1):
                if plan.plan_id in self._cancelled_plans:
                    rec.status = TaskStatus.CANCELLED
                    rec.reason = "Plan cancelled during execution."
                    cancelled_tasks.update(plan.descendants_of(task.task_id))
                    break
                rec.attempts = attempt
                rec.status = TaskStatus.RUNNING
                try:
                    output, used_compute, used_cost = runner(task)
                    total_compute += used_compute
                    total_cost += used_cost
                    rec.actual_compute_units += used_compute
                    rec.actual_cost += used_cost
                    if (
                        total_compute > plan.budget.max_compute_units
                        or total_cost > plan.budget.max_cost
                    ):
                        rec.status = TaskStatus.FAILED
                        rec.reason = "Actual resource consumption exceeded budget ceiling."
                        cancelled_tasks.update(plan.descendants_of(task.task_id))
                        break
                    rec.output = output
                    rec.status = TaskStatus.SUCCEEDED
                    break
                except TransientTaskError as exc:
                    if attempt == max_attempts:
                        rec.status = TaskStatus.FAILED
                        rec.reason = f"Retry limit ({plan.budget.max_retries}) exhausted: {exc}"
                        cancelled_tasks.update(plan.descendants_of(task.task_id))
                except PermanentTaskError as exc:
                    rec.status = TaskStatus.FAILED
                    rec.reason = f"Permanent failure: {exc}"
                    cancelled_tasks.update(plan.descendants_of(task.task_id))
                    break

        if self.audit_log is not None and self.audit_log.available:
            self.audit_log.append(
                event_type="cns.pto.plan.finished",
                actor_id="hd-dots:service:cns-pto",
                correlation_id=correlation_id,
                target_id=plan.plan_id,
                outcome="COMPLETED"
                if all(r.status == TaskStatus.SUCCEEDED for r in records.values())
                else "INCOMPLETE",
                policy_version=plan.policy_version,
                details={
                    "total_compute_units": total_compute,
                    "total_cost": total_cost,
                    "cancelled": plan.plan_id in self._cancelled_plans,
                },
            )

        return PlanRunResult(
            plan_id=plan.plan_id,
            completed=all(r.status == TaskStatus.SUCCEEDED for r in records.values()),
            cancelled=plan.plan_id in self._cancelled_plans
            or any(r.status == TaskStatus.CANCELLED for r in records.values()),
            total_compute_units=total_compute,
            total_cost=total_cost,
            task_records=records,
        )
