#!/usr/bin/env python3
"""Illustrative fixed-priority response-time analysis (single CPU).

Units are arbitrary but must be consistent (e.g. nanoseconds or microseconds).
This model assumes independent periodic/sporadic tasks, fully preemptive
fixed-priority scheduling, constrained deadlines, bounded blocking, bounded
release jitter, and no self-suspension. It is not a WCET measurement tool.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import ceil
from typing import Iterable


@dataclass(frozen=True)
class Task:
    name: str
    wcet: int
    period: int
    deadline: int
    priority: int  # larger value means higher priority
    blocking: int = 0
    release_jitter: int = 0


@dataclass(frozen=True)
class Analysis:
    name: str
    response_time: int | None
    nominal_response_time: int | None
    deadline: int
    schedulable: bool
    iterations: tuple[int, ...]
    reason: str


def _validate(tasks: Iterable[Task]) -> list[Task]:
    items = list(tasks)
    if not items:
        raise ValueError("task set must not be empty")
    if len({t.name for t in items}) != len(items):
        raise ValueError("task names must be unique")
    if len({t.priority for t in items}) != len(items):
        raise ValueError("priorities must be unique in this simple model")
    for t in items:
        if not t.name:
            raise ValueError("task name must not be empty")
        if t.wcet <= 0 or t.period <= 0 or t.deadline <= 0:
            raise ValueError(f"{t.name}: wcet, period and deadline must be > 0")
        if t.deadline > t.period:
            raise ValueError(f"{t.name}: this implementation requires D <= T")
        if t.blocking < 0 or t.release_jitter < 0:
            raise ValueError(f"{t.name}: blocking and jitter must be >= 0")
    return items


def analyze(tasks: Iterable[Task], max_iterations: int = 1000) -> list[Analysis]:
    """Return response-time analysis for every task.

    R_i is measured from the task's actual release to completion.
    The task's own release jitter is added for comparison with a deadline
    measured from its nominal activation: J_i + R_i <= D_i.

    Higher-priority interference includes each higher-priority task's
    release jitter: ceil((R_i + J_j) / T_j) * C_j.
    """
    items = _validate(tasks)
    if max_iterations <= 0:
        raise ValueError("max_iterations must be > 0")

    results: list[Analysis] = []
    for task in sorted(items, key=lambda x: x.priority, reverse=True):
        higher = [x for x in items if x.priority > task.priority]
        response = task.wcet + task.blocking
        trace = [response]
        reason = "fixed point converged"
        converged = False

        for _ in range(max_iterations):
            interference = sum(
                ceil((response + hp.release_jitter) / hp.period) * hp.wcet
                for hp in higher
            )
            next_response = task.wcet + task.blocking + interference
            trace.append(next_response)

            if next_response + task.release_jitter > task.deadline:
                response = next_response
                reason = "nominal-release response exceeds deadline"
                break
            if next_response == response:
                response = next_response
                converged = True
                break
            response = next_response
        else:
            reason = "iteration limit reached; no schedulability claim"

        nominal = response + task.release_jitter
        schedulable = converged and nominal <= task.deadline
        if not converged and reason == "fixed point converged":
            reason = "no fixed point established"

        results.append(
            Analysis(
                name=task.name,
                response_time=response if converged or reason.startswith("nominal") else None,
                nominal_response_time=nominal if converged or reason.startswith("nominal") else None,
                deadline=task.deadline,
                schedulable=schedulable,
                iterations=tuple(trace),
                reason=reason,
            )
        )
    return results


def example_tasks() -> list[Task]:
    """Illustrative values only; all times use microseconds."""
    return [
        Task("servo_control", wcet=120, period=1000, deadline=1000,
             priority=90, blocking=10),
        Task("ethercat_exchange", wcet=80, period=1000, deadline=1000,
             priority=80, blocking=8),
        Task("trajectory_update", wcet=250, period=4000, deadline=4000,
             priority=60, blocking=15),
        Task("diagnostics", wcet=400, period=10000, deadline=10000,
             priority=20, blocking=20),
    ]


if __name__ == "__main__":
    for result in analyze(example_tasks()):
        print(
            f"{result.name}: R={result.response_time}, "
            f"J+R={result.nominal_response_time}, D={result.deadline}, "
            f"schedulable={result.schedulable}, trace={result.iterations}"
        )
