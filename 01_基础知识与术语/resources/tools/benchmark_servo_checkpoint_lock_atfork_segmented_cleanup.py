"""Benchmark fixed-item-budget segmented weakref cleanup.

Synthetic Python microbenchmark only; not production checkpoint-lock or real-time servo data.
"""
from __future__ import annotations

import argparse
import csv
import gc
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

from test_servo_checkpoint_lock_atfork_segmented_cleanup import Owner, SegmentedBudgetRegistry


def run_one(owner_count: int, dead_ratio: float, budget: int, shard_count: int) -> dict[str, object]:
    tracemalloc.start()
    registry = SegmentedBudgetRegistry(shard_count=shard_count, item_budget=budget)
    owners = [Owner(str(index)) for index in range(owner_count)]
    reg_started = time.perf_counter_ns()
    for owner in owners:
        registry.register(owner)
    register_ns = time.perf_counter_ns() - reg_started
    memory_after_register, _ = tracemalloc.get_traced_memory()

    dead_count = int(owner_count * dead_ratio)
    del owners[:dead_count]
    gc_started = time.perf_counter_ns()
    gc.collect()
    gc_ns = time.perf_counter_ns() - gc_started
    memory_after_gc, _ = tracemalloc.get_traced_memory()
    initial_shard_sizes = registry.shard_sizes()
    max_shard_entries = max(initial_shard_sizes, default=0)
    tracemalloc.reset_peak()

    cleanup_started = time.perf_counter_ns()
    removed_total = 0
    scanned_total = 0
    calls = 0
    max_batch_scanned = 0
    first_batch_ns = 0
    max_delay_bound_events = shard_count * ((max_shard_entries + budget - 1) // budget)
    while removed_total < dead_count:
        batch_started = time.perf_counter_ns()
        result = registry.cleanup_next_batch()
        elapsed = time.perf_counter_ns() - batch_started
        calls += 1
        if calls == 1:
            first_batch_ns = elapsed
        if result.inspected > budget:
            raise AssertionError(f"batch exceeded item budget: {result}")
        max_batch_scanned = max(max_batch_scanned, result.inspected)
        removed_total += result.removed
        scanned_total += result.inspected
        if calls > max_delay_bound_events + shard_count:
            raise AssertionError(
                f"cleanup exceeded event bound; calls={calls}, expected_bound={max_delay_bound_events}, "
                f"max_shard_entries={max_shard_entries}, budget={budget}"
            )
    full_cleanup_ns = time.perf_counter_ns() - cleanup_started
    memory_after_cleanup, peak_after_cleanup = tracemalloc.get_traced_memory()

    snapshot_started = time.perf_counter_ns()
    snapshot = registry.snapshot()
    snapshot_ns = time.perf_counter_ns() - snapshot_started
    live_count = len(snapshot)
    del snapshot
    residual_tombstones = registry.tombstone_count()
    registry_size = registry.registry_size()
    cleanup_peak_delta = max(0, peak_after_cleanup - memory_after_gc)

    if removed_total != dead_count:
        raise AssertionError(f"removed mismatch: {removed_total} != {dead_count}")
    if residual_tombstones != 0:
        raise AssertionError(f"residual tombstones: {residual_tombstones}")
    if registry_size != owner_count - dead_count or live_count != owner_count - dead_count:
        raise AssertionError(
            f"registry/snapshot mismatch: size={registry_size} snapshot={live_count} "
            f"expected={owner_count-dead_count}"
        )
    if max_batch_scanned > budget:
        raise AssertionError(f"max batch {max_batch_scanned} exceeds budget {budget}")

    row = {
        "owner_count": owner_count,
        "dead_ratio": dead_ratio,
        "dead_count": dead_count,
        "budget": budget,
        "shard_count": shard_count,
        "live_expected": owner_count - dead_count,
        "live_snapshot": live_count,
        "register_ms": register_ns / 1e6,
        "gc_ms": gc_ns / 1e6,
        "first_batch_ms": first_batch_ns / 1e6,
        "full_cleanup_ms": full_cleanup_ns / 1e6,
        "snapshot_ms": snapshot_ns / 1e6,
        "cleanup_calls": calls,
        "max_batch_scanned": max_batch_scanned,
        "scanned_total": scanned_total,
        "removed_total": removed_total,
        "max_shard_entries": max_shard_entries,
        "event_bound": max_delay_bound_events,
        "max_lock_hold_us": registry.max_lock_hold_ns / 1e3,
        "memory_after_register_bytes": memory_after_register,
        "memory_after_gc_bytes": memory_after_gc,
        "memory_after_cleanup_bytes": memory_after_cleanup,
        "cleanup_peak_delta_bytes": cleanup_peak_delta,
    }
    tracemalloc.stop()
    return row


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sizes", default="1000,10000,50000")
    parser.add_argument("--ratios", default="0.1,0.5,0.9")
    parser.add_argument("--budgets", default="16,64,256")
    parser.add_argument("--shards", type=int, default=64)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--output", type=Path, default=Path("segmented-cleanup.csv"))
    args = parser.parse_args()
    sizes = [int(value) for value in args.sizes.split(",")]
    ratios = [float(value) for value in args.ratios.split(",")]
    budgets = [int(value) for value in args.budgets.split(",")]
    if args.repeats < 1 or args.shards < 1 or any(value < 1 for value in budgets):
        parser.error("repeats, shards and item budgets must be positive")

    rows = []
    for size in sizes:
        for ratio in ratios:
            for budget in budgets:
                runs = [run_one(size, ratio, budget, args.shards) for _ in range(args.repeats)]
                summary = dict(runs[0])
                for field in (
                    "register_ms", "gc_ms", "first_batch_ms", "full_cleanup_ms", "snapshot_ms",
                    "cleanup_calls", "max_batch_scanned", "scanned_total", "removed_total",
                    "max_shard_entries", "event_bound", "max_lock_hold_us",
                    "memory_after_register_bytes", "memory_after_gc_bytes",
                    "memory_after_cleanup_bytes", "cleanup_peak_delta_bytes",
                ):
                    values = [float(run[field]) for run in runs]
                    summary[field + "_median"] = statistics.median(values)
                    summary[field + "_min"] = min(values)
                    summary[field + "_max"] = max(values)
                summary["repeats"] = args.repeats
                rows.append(summary)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print(f"python={sys.version.split()[0]} platform={sys.platform}")
    print(f"sizes={sizes} ratios={ratios} budgets={budgets} shards={args.shards} repeats={args.repeats}")
    print(f"output={args.output} rows={len(rows)}")
    print("size,dead_ratio,budget,cleanup_calls_median,full_cleanup_ms_median,max_batch_scanned_median,max_lock_hold_us_median,event_bound_median,cleanup_peak_delta_bytes_median")
    for row in rows:
        print(",".join(str(row[key]) for key in (
            "owner_count", "dead_ratio", "budget", "cleanup_calls_median", "full_cleanup_ms_median",
            "max_batch_scanned_median", "max_lock_hold_us_median", "event_bound_median",
            "cleanup_peak_delta_bytes_median",
        )))


if __name__ == "__main__":
    main()
