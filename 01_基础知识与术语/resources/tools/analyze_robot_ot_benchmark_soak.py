#!/usr/bin/env python3
"""Analyze resource growth and throughput drift in a synthetic OT PoC soak report."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def _finite(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def _nested(value, *keys):
    current = value
    for key in keys:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _counter_delta(before, after, *keys):
    left = _nested(before, *keys)
    right = _nested(after, *keys)
    if _finite(left) and _finite(right) and right >= left:
        return right - left
    return None


def _slope(xs, ys):
    pairs = [(x, y) for x, y in zip(xs, ys) if _finite(x) and _finite(y)]
    if len(pairs) < 2:
        return None
    x_mean = sum(x for x, _ in pairs) / len(pairs)
    y_mean = sum(y for _, y in pairs) / len(pairs)
    denominator = sum((x - x_mean) ** 2 for x, _ in pairs)
    if denominator == 0:
        return None
    return sum((x - x_mean) * (y - y_mean) for x, y in pairs) / denominator


def _series_summary(points, key):
    values = [point.get(key) for point in points if _finite(point.get(key))]
    if not values:
        return {"sample_count": 0, "first": None, "last": None, "minimum": None,
                "maximum": None, "median": None, "growth": None, "growth_percent": None,
                "slope_per_hour": None, "trend_percent_per_hour": None}
    first, last = values[0], values[-1]
    xs = [point["elapsed_seconds"] for point in points if _finite(point.get(key))]
    slope = _slope(xs, values)
    median = sorted(values)[len(values) // 2] if len(values) % 2 else (
        sorted(values)[len(values) // 2 - 1] + sorted(values)[len(values) // 2]) / 2
    growth = last - first
    return {
        "sample_count": len(values),
        "first": first,
        "last": last,
        "minimum": min(values),
        "maximum": max(values),
        "median": median,
        "growth": growth,
        "growth_percent": growth / first * 100 if first != 0 else None,
        "slope_per_hour": slope * 3600 if slope is not None else None,
        "trend_percent_per_hour": slope * 3600 / median * 100 if slope is not None and median != 0 else None,
    }


def _resource_points(cycles):
    points = []
    for cycle in cycles:
        resources = cycle.get("resource_observations")
        before = resources.get("before") if isinstance(resources, dict) else None
        after = resources.get("after") if isinstance(resources, dict) else None
        p = {
            "cycle_index": cycle.get("cycle_index"),
            "elapsed_seconds": cycle.get("elapsed_seconds"),
            "received_events_per_second": cycle.get("received_events_per_second"),
            "accepted_events_per_second": cycle.get("accepted_events_per_second"),
            "process_vm_rss_kb": _nested(after, "process", "status", "vm_rss_kb"),
            "process_vm_hwm_kb": _nested(after, "process", "status", "vm_hwm_kb"),
            "cgroup_memory_current_bytes": _nested(after, "cgroup_v2", "memory_current_bytes"),
            "cgroup_memory_peak_bytes": _nested(after, "cgroup_v2", "memory_peak_bytes"),
            "process_read_bytes_delta": _counter_delta(before, after, "process", "io", "read_bytes"),
            "process_write_bytes_delta": _counter_delta(before, after, "process", "io", "write_bytes"),
            "cgroup_cpu_throttled_usec_delta": _counter_delta(before, after, "cgroup_v2", "cpu_stat", "throttled_usec"),
            "cgroup_cpu_throttled_usec_local_delta": _counter_delta(before, after, "cgroup_v2", "cpu_stat_local", "throttled_usec"),
            "cgroup_memory_oom_delta": _counter_delta(before, after, "cgroup_v2", "memory_events", "oom"),
            "cgroup_memory_oom_kill_delta": _counter_delta(before, after, "cgroup_v2", "memory_events", "oom_kill"),
            "system_psi_cpu_some_avg10": _nested(after, "system_psi", "cpu", "some", "avg10"),
            "system_psi_memory_some_avg10": _nested(after, "system_psi", "memory", "some", "avg10"),
            "system_psi_memory_full_avg10": _nested(after, "system_psi", "memory", "full", "avg10"),
            "system_psi_io_some_avg10": _nested(after, "system_psi", "io", "some", "avg10"),
        }
        points.append(p)
    return points


def analyze_report(report, minimum_cycles=10, max_rss_growth_pct=None,
                   max_abs_throughput_drop_pct=None):
    if not isinstance(report, dict):
        raise ValueError("soak report must be an object")
    if (report.get("classification") != "SYNTHETIC" or
            report.get("evidence_class") != "synthetic" or
            report.get("data_origin") != "synthetic"):
        raise ValueError("synthetic provenance is required")
    if report.get("measurement_scope") != "local_process_microbenchmark_soak":
        raise ValueError("unexpected measurement scope")
    if report.get("production_performance_claim") is not False:
        raise ValueError("production performance claim must be false")
    if report.get("network_calls") != 0 or report.get("control_write_count") != 0:
        raise ValueError("soak report must declare zero network calls and control writes")
    cycles = report.get("cycles")
    if not isinstance(cycles, list) or not cycles:
        raise ValueError("soak report must include at least one cycle")
    if isinstance(minimum_cycles, bool) or not isinstance(minimum_cycles, int) or minimum_cycles < 2:
        raise ValueError("minimum_cycles must be an integer >= 2")

    points = _resource_points(cycles)
    metric_keys = (
        "received_events_per_second", "accepted_events_per_second",
        "process_vm_rss_kb", "process_vm_hwm_kb", "cgroup_memory_current_bytes",
        "cgroup_memory_peak_bytes", "system_psi_cpu_some_avg10",
        "system_psi_memory_some_avg10", "system_psi_memory_full_avg10",
        "system_psi_io_some_avg10",
    )
    metrics = {key: _series_summary(points, key) for key in metric_keys}
    metric_totals = {}
    for key in ("process_read_bytes_delta", "process_write_bytes_delta",
                "cgroup_cpu_throttled_usec_delta", "cgroup_cpu_throttled_usec_local_delta",
                "cgroup_memory_oom_delta",
                "cgroup_memory_oom_kill_delta"):
        values = [point.get(key) for point in points if _finite(point.get(key))]
        metric_totals[key] = {
            "observed_cycle_count": len(values),
            "total": sum(values) if values else None,
        }

    quality = {}
    for field in ("accepted_events", "partial_events", "rejected_events", "duplicates",
                  "dropped_queue_full", "sequence_gaps"):
        values = [cycle.get(field) for cycle in cycles if _finite(cycle.get(field))]
        quality[field] = sum(values) if values else None
    non_ok_cycles = [cycle.get("cycle_index") for cycle in cycles
                     if cycle.get("pipeline_result") not in ("ok", "success", "passed")]
    fingerprint_drift = report.get("conditions", {}).get("fingerprint_drift_cycles", [])

    flags = []
    if non_ok_cycles:
        flags.append({"code": "PIPELINE_NON_OK_CYCLE", "cycle_indices": non_ok_cycles})
    if quality.get("rejected_events") not in (None, 0):
        flags.append({"code": "REJECTED_EVENTS_OBSERVED", "count": quality["rejected_events"]})
    if quality.get("dropped_queue_full") not in (None, 0):
        flags.append({"code": "QUEUE_DROPS_OBSERVED", "count": quality["dropped_queue_full"]})
    if quality.get("sequence_gaps") not in (None, 0):
        flags.append({"code": "SEQUENCE_GAPS_OBSERVED", "count": quality["sequence_gaps"]})
    if fingerprint_drift:
        flags.append({"code": "FINGERPRINT_DRIFT", "cycle_indices": fingerprint_drift})
    rss_growth = metrics["process_vm_rss_kb"]["growth_percent"]
    if max_rss_growth_pct is not None and rss_growth is not None and rss_growth > max_rss_growth_pct:
        flags.append({"code": "RSS_GROWTH_SCREEN_EXCEEDED", "observed_pct": rss_growth,
                      "configured_limit_pct": max_rss_growth_pct})
    throughput_change = metrics["accepted_events_per_second"]["growth_percent"]
    if (max_abs_throughput_drop_pct is not None and throughput_change is not None
            and throughput_change < -max_abs_throughput_drop_pct):
        flags.append({"code": "ACCEPTED_THROUGHPUT_DROP_SCREEN_EXCEEDED",
                      "observed_change_pct": throughput_change,
                      "configured_limit_pct": max_abs_throughput_drop_pct})

    sample_count = len(cycles)
    status = "INSUFFICIENT_SAMPLE" if sample_count < minimum_cycles else "REVIEW_REQUIRED"
    return {
        "analysis_schema_version": "1.0",
        "analysis_status": status,
        "decision": "REVIEW_REQUIRED",
        "sample_count": sample_count,
        "minimum_cycles": minimum_cycles,
        "started_at_utc": report.get("execution", {}).get("started_at_utc"),
        "ended_at_utc": report.get("execution", {}).get("ended_at_utc"),
        "actual_duration_seconds": report.get("execution", {}).get("actual_duration_seconds"),
        "workload_fingerprint": report.get("workload_fingerprint"),
        "environment_fingerprint": report.get("environment_fingerprint"),
        "code_revision": report.get("execution", {}).get("code_revision"),
        "fingerprint_drift_cycles": fingerprint_drift,
        "metrics": metrics,
        "counter_totals": metric_totals,
        "data_quality_totals": quality,
        "review_flags": flags,
        "resource_points": points,
        "thresholds": {
            "max_rss_growth_pct": max_rss_growth_pct,
            "max_abs_throughput_drop_pct": max_abs_throughput_drop_pct,
            "authority": "operator-supplied screening values only; no default pass/fail threshold",
        },
        "scope": "synthetic local-process benchmark soak only",
        "limitations": [
            "INSUFFICIENT_SAMPLE is a sample-count screen, not a confidence statement",
            "REVIEW_REQUIRED is not a pass, stable, or production acceptance decision",
            "host PSI and cgroup counters may include other workloads; cgroup data may be unavailable",
            "RSS trend alone cannot prove a memory leak; allocator caches and workload behavior require investigation",
            "no OT protocol, network, broker, database, physical servo, control-loop or functional-safety test",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--minimum-cycles", type=int, default=10)
    parser.add_argument("--max-rss-growth-pct", type=float)
    parser.add_argument("--max-abs-throughput-drop-pct", type=float)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    for name, value in (("max_rss_growth_pct", args.max_rss_growth_pct),
                        ("max_abs_throughput_drop_pct", args.max_abs_throughput_drop_pct)):
        if value is not None and (not _finite(value) or value < 0):
            parser.error(name + " must be a finite non-negative number")
    report = json.loads(args.report.read_text(encoding="utf-8"))
    analysis = analyze_report(report, args.minimum_cycles, args.max_rss_growth_pct,
                              args.max_abs_throughput_drop_pct)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(analysis, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(args.output), "analysis_status": analysis["analysis_status"],
        "decision": analysis["decision"], "sample_count": analysis["sample_count"],
        "review_flag_count": len(analysis["review_flags"]),
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
