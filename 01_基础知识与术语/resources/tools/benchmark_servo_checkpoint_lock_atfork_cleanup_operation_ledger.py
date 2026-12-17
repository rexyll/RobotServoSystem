"""Generate a deterministic operation-ledger recovery matrix (not a benchmark)."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from test_servo_checkpoint_lock_atfork_cleanup_operation_ledger import (
    IdempotentCleanupService,
    OneShotFault,
    OperationExpired,
    OperationInProgress,
)


def run_matrix():
    rows = []

    service = IdempotentCleanupService(
        [[10, 11, 12], [20, 21]], {11, 20}, item_budget=3, replay_capacity=2
    )
    first = service.run(1)
    replay = service.run(1)
    rows.append({
        "scenario": "same_id_replay",
        "fault_point": "none",
        "first_outcome": "completed",
        "retry_outcome": "same_result_replay" if replay is first else "mismatch",
        "inspected_count": len(first.inspected_tokens),
        "duplicate_token_count": len(first.inspected_tokens) - len(set(first.inspected_tokens)),
        "cursor": service.cursor,
        "cached_ids": ";".join(map(str, service.cached_operation_ids())),
    })

    for phase in ("after_queue_pop", "after_progress_publish", "after_flight_commit"):
        service = IdempotentCleanupService(
            [[10, 11, 12], [20, 21]], {11, 20}, item_budget=3,
            replay_capacity=2, fault_hook=OneShotFault(phase),
        )
        try:
            service.run(1)
            first_outcome = "unexpected_success"
        except RuntimeError:
            first_outcome = "injected_fault"
        result = service.run(1)
        rows.append({
            "scenario": "fault_recovery",
            "fault_point": phase,
            "first_outcome": first_outcome,
            "retry_outcome": "resumed_same_id",
            "inspected_count": len(result.inspected_tokens),
            "duplicate_token_count": len(result.inspected_tokens) - len(set(result.inspected_tokens)),
            "cursor": service.cursor,
            "cached_ids": ";".join(map(str, service.cached_operation_ids())),
        })

    service = IdempotentCleanupService(
        [[10, 11, 12], [20, 21]], {11, 20}, item_budget=3,
        replay_capacity=2, fault_hook=OneShotFault("before_result_publish"),
    )
    try:
        service.run(1)
    except RuntimeError:
        pass
    try:
        service.run(2)
        busy_outcome = "unexpected_success"
    except OperationInProgress:
        busy_outcome = "rejected_while_active"
    result = service.run(1)
    rows.append({
        "scenario": "active_id_exclusion",
        "fault_point": "before_result_publish",
        "first_outcome": "injected_fault",
        "retry_outcome": busy_outcome,
        "inspected_count": len(result.inspected_tokens),
        "duplicate_token_count": len(result.inspected_tokens) - len(set(result.inspected_tokens)),
        "cursor": service.cursor,
        "cached_ids": ";".join(map(str, service.cached_operation_ids())),
    })

    service = IdempotentCleanupService(
        [[10, 11, 12], [20, 21]], {11, 20}, item_budget=3,
        replay_capacity=2, fault_hook=OneShotFault("after_result_publish"),
    )
    try:
        service.run(1)
    except RuntimeError:
        pass
    result = service.run(1)
    rows.append({
        "scenario": "replay_after_publish_exception",
        "fault_point": "after_result_publish",
        "first_outcome": "published_then_exception",
        "retry_outcome": "cached_result_replay",
        "inspected_count": len(result.inspected_tokens),
        "duplicate_token_count": len(result.inspected_tokens) - len(set(result.inspected_tokens)),
        "cursor": service.cursor,
        "cached_ids": ";".join(map(str, service.cached_operation_ids())),
    })

    service = IdempotentCleanupService(
        [[10, 11, 12], [20, 21]], {11, 20}, item_budget=1, replay_capacity=2
    )
    service.run(1)
    service.run(2)
    service.run(3)
    try:
        service.run(1)
        expired_outcome = "unexpected_success"
    except OperationExpired:
        expired_outcome = "rejected_expired_id"
    rows.append({
        "scenario": "evicted_id_rejection",
        "fault_point": "cache_eviction",
        "first_outcome": "id_1_evicted_after_3_completions",
        "retry_outcome": expired_outcome,
        "inspected_count": 0,
        "duplicate_token_count": 0,
        "cursor": service.cursor,
        "cached_ids": ";".join(map(str, service.cached_operation_ids())),
    })
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default = Path(__file__).resolve().parents[1] / "datasets" / "python-atfork-cleanup-operation-ledger-56-429.csv"
    parser.add_argument("--output", type=Path, default=default)
    args = parser.parse_args()
    rows = run_matrix()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {len(rows)} deterministic scenarios to {args.output}")


if __name__ == "__main__":
    main()
