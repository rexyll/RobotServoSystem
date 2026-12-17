"""Compare full-registry cleanup with incremental sharded cleanup.

Synthetic microbenchmark only; not a production checkpoint-lock benchmark.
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

from test_servo_checkpoint_lock_atfork_cleanup_policy import EagerSweepRegistry, Owner, ShardedBatchRegistry


def run_one(strategy: str, owner_count: int, dead_ratio: float, shard_count: int):
    tracemalloc.start()
    registry = EagerSweepRegistry() if strategy == "eager_full_sweep" else ShardedBatchRegistry(
        shard_count=shard_count
    )
    owners = [Owner(str(index)) for index in range(owner_count)]
    started = time.perf_counter_ns()
    for owner in owners:
        registry.register(owner)
    registration_ns = time.perf_counter_ns() - started
    memory_after_register, _ = tracemalloc.get_traced_memory()

    dead_count = int(owner_count * dead_ratio)
    del owners[:dead_count]
    gc_started = time.perf_counter_ns()
    gc.collect()
    gc_ns = time.perf_counter_ns() - gc_started
    memory_after_gc, _ = tracemalloc.get_traced_memory()
    tombstones_before = registry.tombstone_count()
    shard_sizes_before = registry.shard_sizes() if strategy != "eager_full_sweep" else ()
    max_shard_size_before = max(shard_sizes_before) if shard_sizes_before else owner_count
    tracemalloc.reset_peak()

    cleanup_started = time.perf_counter_ns()
    if strategy == "eager_full_sweep":
        removed_first, scanned_first = registry.cleanup()
        calls = 1
        removed_cycle = removed_first
        scanned_cycle = scanned_first
        first_batch_ns = time.perf_counter_ns() - cleanup_started
        full_cycle_ns = first_batch_ns
    else:
        removed_first, scanned_first, _ = registry.cleanup_next_batch()
        first_batch_ns = time.perf_counter_ns() - cleanup_started
        removed_cycle, scanned_cycle = removed_first, scanned_first
        cycle_started = time.perf_counter_ns()
        for _ in range(shard_count - 1):
            removed, scanned, _ = registry.cleanup_next_batch()
            removed_cycle += removed
            scanned_cycle += scanned
        full_cycle_ns = first_batch_ns + (time.perf_counter_ns() - cycle_started)
        calls = shard_count

    memory_after_cleanup, peak_after_cleanup = tracemalloc.get_traced_memory()
    snapshot_started = time.perf_counter_ns()
    snapshot = registry.snapshot()
    snapshot_ns = time.perf_counter_ns() - snapshot_started
    live_count = len(snapshot)
    del snapshot
    residual = registry.tombstone_count()
    peak_delta = max(0, peak_after_cleanup - memory_after_gc)
    result = {
        "strategy": strategy,
        "owner_count": owner_count,
        "dead_ratio": dead_ratio,
        "dead_count": dead_count,
        "live_expected": owner_count - dead_count,
        "live_snapshot": live_count,
        "registration_ms": registration_ns / 1e6,
        "gc_ms": gc_ns / 1e6,
        "first_batch_ms": first_batch_ns / 1e6,
        "full_cycle_ms": full_cycle_ns / 1e6,
        "snapshot_ms": snapshot_ns / 1e6,
        "cleanup_calls": calls,
        "entries_scanned_first_batch": scanned_first,
        "entries_scanned_full_cycle": scanned_cycle,
        "removed_first_batch": removed_first,
        "removed_full_cycle": removed_cycle,
        "tombstones_before": tombstones_before,
        "tombstones_after_full_cycle": residual,
        "max_lock_hold_us": registry.max_lock_hold_ns / 1e3,
        "memory_after_register_bytes": memory_after_register,
        "memory_after_gc_bytes": memory_after_gc,
        "memory_after_cleanup_bytes": memory_after_cleanup,
        "cleanup_peak_delta_bytes": peak_delta,
        "shard_count": shard_count if strategy != "eager_full_sweep" else 1,
        "max_shard_size_before": max_shard_size_before,
    }
    tracemalloc.stop()
    if live_count != owner_count - dead_count:
        raise AssertionError(f"snapshot mismatch: {result}")
    if residual != 0:
        raise AssertionError(f"cleanup cycle left tombstones: {result}")
    if removed_cycle != dead_count:
        raise AssertionError(f"not all dead owners were removed: {result}")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sizes", default="1000,10000,50000")
    parser.add_argument("--ratios", default="0.01,0.1,0.5,0.9")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--shards", type=int, default=64)
    parser.add_argument("--output", type=Path, default=Path("cleanup-benchmark.csv"))
    args = parser.parse_args()
    sizes = [int(x) for x in args.sizes.split(",")]
    ratios = [float(x) for x in args.ratios.split(",")]
    if args.repeats < 1 or args.shards < 2:
        parser.error("repeats must be positive and shards must be >= 2")

    raw = []
    for size in sizes:
        for ratio in ratios:
            for strategy in ("eager_full_sweep", "sharded_incremental"):
                runs = [run_one(strategy, size, ratio, args.shards) for _ in range(args.repeats)]
                summary = dict(runs[0])
                for field in ("registration_ms", "gc_ms", "first_batch_ms", "full_cycle_ms",
                              "snapshot_ms", "cleanup_calls", "entries_scanned_first_batch",
                              "entries_scanned_full_cycle", "removed_first_batch", "removed_full_cycle",
                              "tombstones_before", "tombstones_after_full_cycle", "max_lock_hold_us",
                              "memory_after_register_bytes", "memory_after_gc_bytes",
                              "memory_after_cleanup_bytes", "cleanup_peak_delta_bytes", "max_shard_size_before"):
                    vals = [float(run[field]) for run in runs]
                    summary[field + "_median"] = statistics.median(vals)
                    summary[field + "_min"] = min(vals)
                    summary[field + "_max"] = max(vals)
                summary["repeats"] = args.repeats
                raw.append(summary)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(raw[0].keys()))
        writer.writeheader()
        writer.writerows(raw)

    print(f"python={sys.version.split()[0]} platform={sys.platform}")
    print(f"sizes={sizes} ratios={ratios} repeats={args.repeats} shards={args.shards}")
    print(f"output={args.output}")
    print("strategy,size,dead_ratio,first_batch_ms_median,full_cycle_ms_median,max_lock_hold_us_median,scanned_first_median,scanned_cycle_median,peak_cleanup_delta_bytes_median")
    for row in raw:
        print(",".join(str(row[k]) for k in (
            "strategy", "owner_count", "dead_ratio", "first_batch_ms_median",
            "full_cycle_ms_median", "max_lock_hold_us_median",
            "entries_scanned_first_batch_median", "entries_scanned_full_cycle_median",
            "cleanup_peak_delta_bytes_median")))


if __name__ == "__main__":
    main()
