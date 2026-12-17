"""Benchmark address-to-shard distribution and mapping cost.

Synthetic microbenchmark only; not a production servo-cycle benchmark.
"""
from __future__ import annotations

import argparse
import csv
import math
import statistics
import sys
import time
from pathlib import Path


MASK64 = (1 << 64) - 1
STRATEGIES = ("raw_id_mod", "shift4_mod", "xor_mix", "splitmix64")


class Owner:
    __slots__ = ("value", "__weakref__")

    def __init__(self, value: int):
        self.value = value


def route(owner_id: int, shard_count: int, strategy: str) -> int:
    if strategy == "raw_id_mod":
        value = owner_id
    elif strategy == "shift4_mod":
        value = owner_id >> 4
    elif strategy == "xor_mix":
        value = (owner_id >> 4) ^ (owner_id >> 11) ^ (owner_id >> 19)
    elif strategy == "splitmix64":
        value = (owner_id + 0x9E3779B97F4A7C15) & MASK64
        value = ((value ^ (value >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        value = ((value ^ (value >> 27)) * 0x94D049BB133111EB) & MASK64
        value ^= value >> 31
    else:
        raise ValueError(strategy)
    return value % shard_count


def gini(values: list[int]) -> float:
    ordered = sorted(values)
    total = sum(ordered)
    count = len(ordered)
    if total == 0 or count == 0:
        return 0.0
    weighted = sum((index + 1) * value for index, value in enumerate(ordered))
    return 2 * weighted / (count * total) - (count + 1) / count


def distribution(owner_ids: list[int], shard_count: int, strategy: str, repeats: int) -> dict[str, object]:
    assignment_times = []
    final_counts = None
    for _ in range(repeats):
        started = time.perf_counter_ns()
        slots = [route(owner_id, shard_count, strategy) for owner_id in owner_ids]
        elapsed = time.perf_counter_ns() - started
        assignment_times.append(elapsed / 1e6)
        counts = [0] * shard_count
        for slot in slots:
            counts[slot] += 1
        final_counts = counts
    assert final_counts is not None
    mean = len(owner_ids) / shard_count
    ordered = sorted(final_counts)
    p95 = ordered[math.ceil(0.95 * shard_count) - 1]
    return {
        "strategy": strategy,
        "owner_count": len(owner_ids),
        "shard_count": shard_count,
        "mean_bucket": mean,
        "nonempty_shards": sum(count > 0 for count in final_counts),
        "empty_shards": sum(count == 0 for count in final_counts),
        "min_bucket": min(final_counts),
        "median_bucket": statistics.median(final_counts),
        "p95_bucket": p95,
        "max_bucket": max(final_counts),
        "max_to_mean": max(final_counts) / mean if mean else 0.0,
        "gini": gini(final_counts),
        "mapping_ms_median": statistics.median(assignment_times),
        "mapping_ms_min": min(assignment_times),
        "mapping_ms_max": max(assignment_times),
        "max_sweep_delay_events": shard_count,
        "max_single_batch_scan_bound": max(final_counts),
        "repeats": repeats,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sizes", default="1000,10000,50000")
    parser.add_argument("--shards", default="16,64,256")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--output", type=Path, default=Path("shard-distribution.csv"))
    args = parser.parse_args()
    sizes = [int(value) for value in args.sizes.split(",")]
    shard_counts = [int(value) for value in args.shards.split(",")]
    if args.repeats < 1 or any(value < 2 for value in shard_counts):
        parser.error("repeats must be positive and shard counts must be >= 2")

    rows = []
    for size in sizes:
        owners = [Owner(index) for index in range(size)]
        owner_ids = [id(owner) for owner in owners]
        for shard_count in shard_counts:
            for strategy in STRATEGIES:
                rows.append(distribution(owner_ids, shard_count, strategy, args.repeats))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print(f"python={sys.version.split()[0]} platform={sys.platform}")
    print(f"sizes={sizes} shard_counts={shard_counts} repeats={args.repeats}")
    print(f"output={args.output} rows={len(rows)}")
    print("strategy,size,shards,nonempty,max_bucket,max_to_mean,gini,mapping_ms_median,max_sweep_delay_events")
    for row in rows:
        print(",".join(str(row[key]) for key in (
            "strategy", "owner_count", "shard_count", "nonempty_shards", "max_bucket",
            "max_to_mean", "gini", "mapping_ms_median", "max_sweep_delay_events"
        )))


if __name__ == "__main__":
    main()
