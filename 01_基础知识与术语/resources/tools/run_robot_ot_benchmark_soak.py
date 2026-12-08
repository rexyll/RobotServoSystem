#!/usr/bin/env python3
"""Run a bounded synthetic local-process OT PoC benchmark soak."""
from __future__ import annotations

import argparse
import datetime
import json
import math
import os
import time
from pathlib import Path

from benchmark_robot_ot_poc import PROFILES, run_benchmark


def _utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="microseconds")


def _positive_finite(name, value, allow_zero=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(name + " must be a finite number")
    if value < 0 or (value == 0 and not allow_zero):
        raise ValueError(name + (" must be >= 0" if allow_zero else " must be > 0"))


def run_soak(profile="smoke", duration_seconds=60.0, interval_seconds=0.0,
             max_cycles=None, count=None, scenario="normal", seed=167,
             queue_capacity=None):
    if profile not in PROFILES:
        raise ValueError("unsupported profile: " + profile)
    _positive_finite("duration_seconds", duration_seconds)
    _positive_finite("interval_seconds", interval_seconds, allow_zero=True)
    if max_cycles is not None and (isinstance(max_cycles, bool) or not isinstance(max_cycles, int) or max_cycles < 1):
        raise ValueError("max_cycles must be an integer >= 1")
    if count is not None and (isinstance(count, bool) or not isinstance(count, int) or count < 0):
        raise ValueError("count must be an integer >= 0")

    started_at_utc = _utc_now()
    start_mono = time.perf_counter()
    cycles = []
    reports = []
    termination_reason = "duration_elapsed"

    while True:
        elapsed = time.perf_counter() - start_mono
        if cycles and elapsed >= duration_seconds:
            termination_reason = "duration_elapsed"
            break
        if max_cycles is not None and len(cycles) >= max_cycles:
            termination_reason = "max_cycles"
            break

        cycle_started_mono = time.perf_counter()
        report = run_benchmark(
            profile=profile, count=count, repetitions=1, warmup=0,
            scenario=scenario, seed=seed, queue_capacity=queue_capacity)
        cycle_ended_mono = time.perf_counter()
        reports.append(report)
        measurement = report["run_measurements"][0]
        summary = report["run_summaries"][0]
        cycles.append({
            "cycle_index": len(cycles) + 1,
            "cycle_started_at_utc": report["execution"]["started_at_utc"],
            "elapsed_seconds": cycle_ended_mono - start_mono,
            "cycle_duration_seconds": cycle_ended_mono - cycle_started_mono,
            "wall_seconds": measurement["wall_seconds"],
            "cpu_seconds": measurement["cpu_seconds"],
            "tracemalloc_peak_bytes": measurement["tracemalloc_peak_bytes"],
            "received_events_per_second": measurement["received_events_per_second"],
            "accepted_events_per_second": measurement["accepted_events_per_second"],
            "accepted_events": measurement["accepted_events"],
            "partial_events": measurement["partial_events"],
            "rejected_events": measurement["rejected_events"],
            "duplicates": measurement["duplicates"],
            "dropped_queue_full": measurement["dropped_queue_full"],
            "sequence_gaps": measurement["sequence_gaps"],
            "pipeline_result": measurement["pipeline_result"],
            "resource_observations": measurement.get("resource_observations"),
            "system_noise": measurement.get("system_noise"),
            "summary": summary,
        })

        if max_cycles is not None and len(cycles) >= max_cycles:
            termination_reason = "max_cycles"
            break
        remaining = duration_seconds - (time.perf_counter() - start_mono)
        if remaining <= 0:
            termination_reason = "duration_elapsed"
            break
        if interval_seconds > 0:
            time.sleep(min(interval_seconds, remaining))

    ended_at_utc = _utc_now()
    actual_duration = time.perf_counter() - start_mono
    first = reports[0]
    fingerprint_drift_cycles = []
    for index, report in enumerate(reports, 1):
        if (report["workload_fingerprint"] != first["workload_fingerprint"] or
                report["environment_fingerprint"] != first["environment_fingerprint"]):
            fingerprint_drift_cycles.append(index)

    return {
        "soak_schema_version": "1.0",
        "classification": "SYNTHETIC",
        "evidence_class": "synthetic",
        "data_origin": "synthetic",
        "measurement_scope": "local_process_microbenchmark_soak",
        "production_performance_claim": False,
        "network_calls": 0,
        "control_write_count": 0,
        "benchmark_version": first["benchmark_version"],
        "profile": profile,
        "scenario": scenario,
        "seed": seed,
        "generated_event_count_per_cycle": first["generated_event_count"],
        "environment": first["environment"],
        "environment_fingerprint": first["environment_fingerprint"],
        "workload_fingerprint": first["workload_fingerprint"],
        "execution": {
            "code_revision": os.environ.get("GITHUB_SHA") or os.environ.get("GIT_COMMIT") or "unknown",
            "ci_run_id": os.environ.get("GITHUB_RUN_ID") or "unknown",
            "started_at_utc": started_at_utc,
            "ended_at_utc": ended_at_utc,
            "actual_duration_seconds": actual_duration,
            "cycle_count": len(cycles),
            "termination_reason": termination_reason,
        },
        "conditions": {
            "target_duration_seconds": duration_seconds,
            "interval_seconds": interval_seconds,
            "max_cycles": max_cycles,
            "events_per_cycle": first["generated_event_count"],
            "repetitions_per_cycle": 1,
            "warmup_per_cycle": 0,
            "same_seed_each_cycle": True,
            "fingerprint_drift_cycles": fingerprint_drift_cycles,
        },
        "cycles": cycles,
        "resource_observation_notes": [
            "process RSS and I/O counters are sampled outside each timed batch and are best effort",
            "system PSI is host-wide; cgroup counters may include sibling processes in a shared cgroup",
            "missing or inaccessible fields remain null and do not mean zero",
            "tracemalloc covers Python allocations only and is not process RSS",
        ],
        "limitations": [
            "synthetic local Python process only; no OT protocol, network, broker, database or physical equipment",
            "cycle boundary stopping can make actual duration exceed the target by up to one batch",
            "not a production capacity, real-time or servo-control performance result",
            "no persistent queue, WAL, process restart, HA, device I/O or functional safety test",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=sorted(PROFILES), default="smoke")
    parser.add_argument("--duration-seconds", type=float, required=True)
    parser.add_argument("--interval-seconds", type=float, default=0.0)
    parser.add_argument("--max-cycles", type=int)
    parser.add_argument("--count", type=int)
    parser.add_argument("--scenario", choices=("normal", "duplicate", "out_of_order", "clock_skew", "drop", "corrupt_schema"), default="normal")
    parser.add_argument("--seed", type=int, default=167)
    parser.add_argument("--queue-capacity", type=int)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run_soak(
        profile=args.profile, duration_seconds=args.duration_seconds,
        interval_seconds=args.interval_seconds, max_cycles=args.max_cycles,
        count=args.count, scenario=args.scenario, seed=args.seed,
        queue_capacity=args.queue_capacity)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "cycle_count": report["execution"]["cycle_count"],
        "actual_duration_seconds": report["execution"]["actual_duration_seconds"],
        "termination_reason": report["execution"]["termination_reason"],
        "fingerprint_drift_cycles": report["conditions"]["fingerprint_drift_cycles"],
        "classification": report["classification"],
        "pipeline_results": sorted({cycle["pipeline_result"] for cycle in report["cycles"]}),
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
