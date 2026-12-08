#!/usr/bin/env python3
"""Synthetic-only local microbenchmark for the robot OT PoC pipeline.

It measures the in-process Python simulator. It does not benchmark OTLP, MQTT,
OPC UA, a broker, a database, a network, or any physical robot equipment.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import math
import os
import platform
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

from generate_robot_ot_synthetic_telemetry import build_records
from simulate_robot_ot_poc_pipeline import run_pipeline, validate_event
from robot_ot_resource_observation import collect_resource_snapshot


def stable_fingerprint(value):
    """Return a stable SHA-256 for JSON-compatible benchmark metadata."""
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def build_workload_fingerprint(benchmark_version, profile, scenario, seed,
                               generation, event_count, average_serialized_event_bytes,
                               conditions):
    """Fingerprint the deterministic workload and all controls affecting it."""
    return stable_fingerprint({
        "benchmark_version": benchmark_version,
        "profile": profile,
        "scenario": scenario,
        "seed": seed,
        "generation": generation,
        "generated_event_count": event_count,
        "average_serialized_event_bytes": average_serialized_event_bytes,
        "conditions": conditions,
    })


def build_environment_fingerprint(environment):
    """Fingerprint the environment fields collected by this benchmark."""
    return stable_fingerprint(environment)


PROFILES = {
    "ci_smoke": {"count": 100, "repetitions": 2, "warmup": 0, "queue_capacity": 200},
    "smoke": {"count": 1000, "repetitions": 3, "warmup": 1, "queue_capacity": 1500},
    "baseline": {"count": 10000, "repetitions": 5, "warmup": 1, "queue_capacity": 12000},
    "typical": {"count": 50000, "repetitions": 5, "warmup": 1, "queue_capacity": 60000},
    "burst": {"count": 20000, "repetitions": 3, "warmup": 1, "queue_capacity": 25000},
    "saturation": {"count": 20000, "repetitions": 3, "warmup": 1, "queue_capacity": 2000},
    "long_soak": {"count": 100000, "repetitions": 3, "warmup": 1, "queue_capacity": 120000},
}


def percentile(values, fraction):
    if not values:
        return None
    if not 0 <= fraction <= 1:
        raise ValueError("fraction must be between 0 and 1")
    ordered = sorted(values)
    index = max(0, math.ceil(fraction * len(ordered)) - 1)
    return ordered[index]


def _finite_number(name, value, minimum=None, strictly_positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(name + " must be a finite number")
    if strictly_positive and value <= 0:
        raise ValueError(name + " must be > 0")
    if minimum is not None and value < minimum:
        raise ValueError(name + " must be >= " + str(minimum))


def calculate_capacity(avg_eps, peak_eps, payload_bytes, retention_days,
                       storage_factor, replicas, disk_utilization,
                       offline_hours, cache_headroom, protocol_overhead,
                       service_eps=None):
    """Return transparent decimal-GB sizing estimates; inputs must be measured/approved."""
    _finite_number("avg_eps", avg_eps, minimum=0)
    _finite_number("peak_eps", peak_eps, minimum=0)
    _finite_number("payload_bytes", payload_bytes, strictly_positive=True)
    _finite_number("retention_days", retention_days, minimum=0)
    _finite_number("storage_factor", storage_factor, strictly_positive=True)
    _finite_number("replicas", replicas, minimum=1)
    _finite_number("disk_utilization", disk_utilization, strictly_positive=True)
    _finite_number("offline_hours", offline_hours, minimum=0)
    _finite_number("cache_headroom", cache_headroom, minimum=1)
    _finite_number("protocol_overhead", protocol_overhead, minimum=1)
    if disk_utilization > 1:
        raise ValueError("disk_utilization must be <= 1")
    raw_daily_gb = avg_eps * payload_bytes * 86400 / 1_000_000_000
    retained_storage_gb = raw_daily_gb * retention_days * storage_factor * replicas / disk_utilization
    outage_buffer_gb = avg_eps * payload_bytes * offline_hours * 3600 * cache_headroom / 1_000_000_000
    peak_bandwidth_mbps = peak_eps * payload_bytes * 8 * protocol_overhead / 1_000_000
    backlog_events = avg_eps * offline_hours * 3600
    recovery_feasible = None
    queue_drain_seconds = None
    if service_eps is not None:
        _finite_number("service_eps", service_eps, minimum=0)
        spare_eps = service_eps - avg_eps
        recovery_feasible = spare_eps > 0
        if recovery_feasible:
            queue_drain_seconds = backlog_events / spare_eps
    return {
        "units": {"storage": "decimal_GB", "bandwidth": "Mbit_per_second", "queue": "events", "time": "seconds"},
        "raw_daily_gb": raw_daily_gb,
        "retained_storage_gb": retained_storage_gb,
        "outage_buffer_gb": outage_buffer_gb,
        "peak_bandwidth_mbps": peak_bandwidth_mbps,
        "offline_backlog_events": backlog_events,
        "queue_drain_seconds_after_recovery": queue_drain_seconds,
        "recovery_feasible_at_measured_service_rate": recovery_feasible,
        "assumption": "amplification, replicas, utilization, overhead and service-rate inputs require target-environment evidence",
    }


def _proc_snapshot():
    """Best-effort Linux scheduler/load observations; unavailable fields stay null."""
    snapshot = {
        "load_average_1m": None,
        "load_average_5m": None,
        "load_average_15m": None,
        "runnable_threads": None,
        "voluntary_context_switches": None,
        "involuntary_context_switches": None,
    }
    try:
        loads = os.getloadavg()
        snapshot["load_average_1m"] = loads[0]
        snapshot["load_average_5m"] = loads[1]
        snapshot["load_average_15m"] = loads[2]
    except (AttributeError, OSError):
        pass
    try:
        with open("/proc/loadavg", encoding="ascii") as handle:
            fields = handle.read().split()
        snapshot["runnable_threads"] = int(fields[3].split("/", 1)[0])
    except (OSError, IndexError, ValueError):
        pass
    try:
        with open("/proc/self/status", encoding="ascii") as handle:
            for line in handle:
                if line.startswith("voluntary_ctxt_switches:"):
                    snapshot["voluntary_context_switches"] = int(line.split(":", 1)[1].strip())
                elif line.startswith("nonvoluntary_ctxt_switches:"):
                    snapshot["involuntary_context_switches"] = int(line.split(":", 1)[1].strip())
    except (OSError, ValueError):
        pass
    return snapshot


def _measure_once(records, queue_capacity, outage_start, outage_count):
    noise_before = _proc_snapshot()
    resources_before = collect_resource_snapshot()
    tracemalloc.start()
    cpu_start = time.process_time_ns()
    wall_start = time.perf_counter_ns()
    _, summary = run_pipeline(records, queue_capacity, outage_start, outage_count)
    wall_ns = time.perf_counter_ns() - wall_start
    cpu_ns = time.process_time_ns() - cpu_start
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    noise_after = _proc_snapshot()
    resources_after = collect_resource_snapshot()
    context_switch_delta = {}
    for field in ("voluntary_context_switches", "involuntary_context_switches"):
        before = noise_before.get(field)
        after = noise_after.get(field)
        context_switch_delta[field] = after - before if isinstance(before, int) and isinstance(after, int) else None
    return {
        "wall_ns": wall_ns,
        "cpu_ns": cpu_ns,
        "tracemalloc_peak_bytes": peak_bytes,
        "summary": summary,
        "system_noise": {
            "before": noise_before,
            "after": noise_after,
            "context_switch_delta": context_switch_delta,
        },
        "resource_observations": {
            "before": resources_before,
            "after": resources_after,
            "sampling_scope": "snapshots outside timed region; best-effort host/process/cgroup observations",
        },
    }


def run_benchmark(profile="smoke", count=None, repetitions=None, warmup=None,
                  scenario="normal", seed=164, queue_capacity=None,
                  outage_start=-1, outage_count=0):
    if profile not in PROFILES:
        raise ValueError("unsupported profile: " + profile)
    defaults = PROFILES[profile]
    count = defaults["count"] if count is None else count
    repetitions = defaults["repetitions"] if repetitions is None else repetitions
    warmup = defaults["warmup"] if warmup is None else warmup
    queue_capacity = defaults["queue_capacity"] if queue_capacity is None else queue_capacity
    if count < 0 or repetitions < 1 or warmup < 0 or queue_capacity < 0:
        raise ValueError("count/queue_capacity/warmup must be >= 0 and repetitions >= 1")
    if outage_start < -1 or outage_count < 0:
        raise ValueError("invalid outage window")
    started_at_utc = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="microseconds")
    records, generation = build_records(count, scenario, seed)
    encoded_sizes = [len(json.dumps(row, separators=(",", ":"), ensure_ascii=False).encode("utf-8")) for row in records]
    validation_latencies = []
    for event in records:
        start = time.perf_counter_ns()
        validate_event(event)
        validation_latencies.append(time.perf_counter_ns() - start)
    warmup_results = [_measure_once(records, queue_capacity, outage_start, outage_count) for _ in range(warmup)]
    runs = [_measure_once(records, queue_capacity, outage_start, outage_count) for _ in range(repetitions)]
    wall_seconds = [item["wall_ns"] / 1_000_000_000 for item in runs]
    cpu_seconds = [item["cpu_ns"] / 1_000_000_000 for item in runs]
    received_eps = [len(records) / value if value > 0 else 0.0 for value in wall_seconds]
    accepted_eps = [item["summary"]["accepted"] / seconds if seconds > 0 else 0.0 for item, seconds in zip(runs, wall_seconds)]
    first = runs[0]["summary"]
    run_measurements = []
    for run_index, (item, wall_time, cpu_time) in enumerate(zip(runs, wall_seconds, cpu_seconds), 1):
        summary = item["summary"]
        run_measurements.append({
            "run_index": run_index,
            "wall_seconds": wall_time,
            "cpu_seconds": cpu_time,
            "tracemalloc_peak_bytes": item["tracemalloc_peak_bytes"],
            "received_events_per_second": len(records) / wall_time if wall_time > 0 else 0.0,
            "accepted_events_per_second": summary["accepted"] / wall_time if wall_time > 0 else 0.0,
            "accepted_events": summary["accepted"],
            "partial_events": summary["partial"],
            "rejected_events": summary["rejected"],
            "duplicates": summary["duplicates"],
            "dropped_queue_full": summary["dropped_queue_full"],
            "sequence_gaps": summary["sequence_gaps"],
            "pipeline_result": summary["result"],
            "system_noise": item["system_noise"],
            "resource_observations": item["resource_observations"],
        })
    try:
        cpu_affinity_count = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        cpu_affinity_count = None
    environment = {
        "python_version": sys.version.split()[0],
        "python_implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "kernel_release": platform.release(),
        "machine": platform.machine(),
        "processor": platform.processor() or None,
        "logical_cpu_count": os.cpu_count(),
        "cpu_affinity_count": cpu_affinity_count,
    }
    execution = {
        "code_revision": os.environ.get("GITHUB_SHA") or os.environ.get("GIT_COMMIT") or "unknown",
        "ci_run_id": os.environ.get("GITHUB_RUN_ID") or "unknown",
        "started_at_utc": started_at_utc,
    }
    conditions = {
        "repetitions": repetitions, "warmup_iterations": warmup,
        "queue_capacity_events": queue_capacity, "outage_start_index": outage_start,
        "outage_count": outage_count, "timer": "time.perf_counter_ns",
        "measurement_order": "sequential",
        "memory_measurement": "tracemalloc Python allocations only; not process RSS or native allocations",
        "latency_scope": "single-event validate_event call; not end-to-end pipeline latency",
    }
    average_event_bytes = statistics.mean(encoded_sizes) if encoded_sizes else 0
    workload_fingerprint = build_workload_fingerprint(
        "1.2", profile, scenario, seed, generation, len(records), average_event_bytes, conditions)
    environment_fingerprint = build_environment_fingerprint(environment)
    return {
        "benchmark_version": "1.2", "classification": "SYNTHETIC", "evidence_class": "synthetic",
        "measurement_scope": "local_process_microbenchmark", "production_performance_claim": False,
        "network_calls": 0, "control_write_count": 0, "profile": profile, "scenario": scenario, "seed": seed,
        "generation": generation, "generated_event_count": len(records),
        "average_serialized_event_bytes": average_event_bytes,
        "environment": environment,
        "execution": execution,
        "conditions": conditions,
        "workload_fingerprint": workload_fingerprint,
        "environment_fingerprint": environment_fingerprint,
        "pipeline": {
            "wall_seconds_mean": statistics.mean(wall_seconds) if wall_seconds else 0.0,
            "wall_seconds_p50": percentile(wall_seconds, 0.50),
            "wall_seconds_p95": percentile(wall_seconds, 0.95),
            "wall_seconds_max": max(wall_seconds) if wall_seconds else 0.0,
            "received_events_per_second_mean": statistics.mean(received_eps) if received_eps else 0.0,
            "accepted_events_per_second_mean": statistics.mean(accepted_eps) if accepted_eps else 0.0,
            "cpu_seconds_mean": statistics.mean(cpu_seconds) if cpu_seconds else 0.0,
            "python_tracemalloc_peak_bytes_max": max(item["tracemalloc_peak_bytes"] for item in runs),
            "accepted": first["accepted"], "partial": first["partial"], "rejected": first["rejected"],
            "duplicates": first["duplicates"], "dropped_queue_full": first["dropped_queue_full"],
            "sequence_gaps": first["sequence_gaps"], "fanout_deliveries": first["fanout_deliveries"],
            "result": first["result"]},
        "single_event_validation_latency_ns": {"p50": percentile(validation_latencies, 0.50),
            "p95": percentile(validation_latencies, 0.95), "p99": percentile(validation_latencies, 0.99),
            "sample_count": len(validation_latencies)},
        "warmup_summary": [item["summary"] for item in warmup_results],
        "run_summaries": [item["summary"] for item in runs],
        "run_measurements": run_measurements,
        "system_noise_observations": {
            "source": "best-effort /proc and os.getloadavg snapshots outside timed region",
            "limitations": "Linux fields may be unavailable; load average is host-wide and not CPU utilization",
        },
        "resource_observation_schema": "1.0",
        "resource_observations": {
            "source": "best-effort read-only /proc, PSI and cgroup v2 snapshots outside timed region",
            "limitations": "fields may be unavailable or reflect shared host/cgroup scope; null means not observed, not zero",
        },
        "limitations": ["synthetic local Python process only", "no OT protocol client, network, broker, database or physical device",
            "not a production capacity or real-time performance result", "tracemalloc excludes native allocations and is not RSS",
            "validation latency is not end-to-end delivery latency",
            "repeat results are environment-dependent; compare only controlled equivalent runs",
            "RSS, process I/O, PSI and cgroup counters are best-effort observations and may be unavailable or shared"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=sorted(PROFILES), default="smoke")
    parser.add_argument("--count", type=int)
    parser.add_argument("--repetitions", type=int)
    parser.add_argument("--warmup", type=int)
    parser.add_argument("--scenario", choices=("normal", "duplicate", "out_of_order", "clock_skew", "drop", "corrupt_schema"), default="normal")
    parser.add_argument("--seed", type=int, default=164)
    parser.add_argument("--queue-capacity", type=int)
    parser.add_argument("--outage-start", type=int, default=-1)
    parser.add_argument("--outage-count", type=int, default=0)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run_benchmark(args.profile, args.count, args.repetitions, args.warmup, args.scenario,
                           args.seed, args.queue_capacity, args.outage_start, args.outage_count)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "generated_event_count": report["generated_event_count"],
        "received_events_per_second_mean": report["pipeline"]["received_events_per_second_mean"],
        "classification": report["classification"], "result": report["pipeline"]["result"]},
        ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
