"""Generate a deterministic exception-recovery matrix (not a timing benchmark)."""
from __future__ import annotations

import argparse
import csv
import gc
from pathlib import Path

from test_servo_checkpoint_lock_atfork_cleanup_recovery import (
    ExceptionSafeSegmentedRegistry, InjectedFault, OneShotFault, Owner,
)

CASES = (
    ("before_cycle_swap", "dead"),
    ("after_cycle_swap", "dead"),
    ("after_inflight_publish", "dead"),
    ("after_pending_pop", "dead"),
    ("after_entry_lookup", "dead"),
    ("after_weakref_lookup", "dead"),
    ("before_live_enqueue", "live"),
    ("after_live_enqueue", "live"),
    ("after_dead_entry_delete", "dead"),
    ("after_flight_commit", "dead"),
    ("before_cursor_advance", "dead"),
    ("before_cursor_advance", "live"),
)


def run_case(phase: str, owner_state: str) -> dict[str, object]:
    fault = OneShotFault(phase)
    registry = ExceptionSafeSegmentedRegistry(
        shard_count=1, item_budget=4, fault_hook=fault
    )
    owner = Owner(f"{phase}-{owner_state}")
    token = registry.register(owner)
    if owner_state == "dead":
        del owner
        gc.collect()

    raised = False
    try:
        registry.cleanup_next_batch()
    except InjectedFault:
        raised = True
    if not raised or not fault.fired:
        raise RuntimeError(f"fault injection did not fire at phase={phase}")

    registry.assert_invariants()
    before_counts = registry.token_counts()
    before_entries = registry.entry_tokens()
    retry = registry.cleanup_next_batch()
    registry.assert_invariants()
    after_counts = registry.token_counts()
    after_entries = registry.entry_tokens()
    expected_live = owner_state == "live"
    return {
        "injection_phase": phase,
        "owner_state": owner_state,
        "exception_raised": raised,
        "registry_before_retry": len(before_entries),
        "queued_tokens_before_retry": len(before_counts),
        "duplicate_tokens_before_retry": sum(v > 1 for v in before_counts.values()),
        "retry_inspected": retry.inspected,
        "retry_removed": retry.removed,
        "registry_after_retry": len(after_entries),
        "queued_tokens_after_retry": len(after_counts),
        "duplicate_tokens_after_retry": sum(v > 1 for v in after_counts.values()),
        "expected_live_registration_preserved": bool(expected_live and token in after_entries),
        "expected_dead_registration_removed": bool(not expected_live and token not in after_entries),
        "token_lost": bool(expected_live and token not in after_entries),
        "token_duplicated": any(v > 1 for v in after_counts.values()),
        "cursor_after_retry": registry.cursor,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = [run_case(*case) for case in CASES]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {len(rows)} deterministic fault-recovery cases to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())