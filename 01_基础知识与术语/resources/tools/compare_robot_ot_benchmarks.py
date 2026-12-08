#!/usr/bin/env python3
"""Compare two synthetic robot OT PoC benchmark reports without inventing an SLO."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from benchmark_robot_ot_poc import (
    build_environment_fingerprint,
    build_workload_fingerprint,
    stable_fingerprint,
)

METRICS = (
    ("pipeline.wall_seconds_mean", ("pipeline", "wall_seconds_mean"), "lower"),
    ("pipeline.received_events_per_second_mean", ("pipeline", "received_events_per_second_mean"), "higher"),
    ("pipeline.accepted_events_per_second_mean", ("pipeline", "accepted_events_per_second_mean"), "higher"),
    ("pipeline.cpu_seconds_mean", ("pipeline", "cpu_seconds_mean"), "lower"),
    ("pipeline.python_tracemalloc_peak_bytes_max", ("pipeline", "python_tracemalloc_peak_bytes_max"), "lower"),
    ("validation_latency.p50_ns", ("single_event_validation_latency_ns", "p50"), "lower"),
    ("validation_latency.p95_ns", ("single_event_validation_latency_ns", "p95"), "lower"),
    ("validation_latency.p99_ns", ("single_event_validation_latency_ns", "p99"), "lower"),
)


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(label + " must be a finite non-negative number")
    return float(value)


def _nested(report, path):
    value = report
    for key in path:
        if not isinstance(value, dict) or key not in value:
            raise ValueError("missing metric field: " + ".".join(path))
        value = value[key]
    return _number(value, ".".join(path))


def validate_report(report, label="report"):
    if not isinstance(report, dict):
        raise ValueError(label + " must be a JSON object")
    if report.get("benchmark_version") != "1.2":
        raise ValueError(label + " must use benchmark_version 1.2")
    required = ("benchmark_version", "classification", "evidence_class", "measurement_scope",
                "production_performance_claim", "network_calls", "control_write_count",
                "profile", "scenario", "seed", "generation", "generated_event_count",
                "average_serialized_event_bytes", "environment", "execution", "conditions",
                "pipeline", "single_event_validation_latency_ns", "run_summaries",
                "workload_fingerprint", "environment_fingerprint")
    missing = [key for key in required if key not in report]
    if missing:
        raise ValueError(label + " missing fields: " + ",".join(missing))
    if report["classification"] != "SYNTHETIC" or report["evidence_class"] != "synthetic":
        raise ValueError(label + " is not labelled SYNTHETIC/synthetic")
    if report["measurement_scope"] != "local_process_microbenchmark":
        raise ValueError(label + " is not a local-process microbenchmark")
    if report["production_performance_claim"] is not False:
        raise ValueError(label + " must not claim production performance")
    if report["network_calls"] != 0 or report["control_write_count"] != 0:
        raise ValueError(label + " must prove zero network calls and control writes")
    if not isinstance(report["environment"], dict) or not report["environment"]:
        raise ValueError(label + " has no environment manifest")
    if not isinstance(report["conditions"], dict):
        raise ValueError(label + " conditions must be an object")
    if not isinstance(report["generation"], dict):
        raise ValueError(label + " generation metadata must be an object")
    count = report["generated_event_count"]
    if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
        raise ValueError(label + " generated_event_count must be a positive integer")
    repetitions = report["conditions"].get("repetitions")
    if isinstance(repetitions, bool) or not isinstance(repetitions, int) or repetitions < 2:
        raise ValueError(label + " requires at least two measured repetitions")
    runs = report["run_summaries"]
    if not isinstance(runs, list) or len(runs) != repetitions:
        raise ValueError(label + " run_summaries must match the repetition count")
    measurements = report.get("run_measurements")
    if not isinstance(measurements, list) or len(measurements) != repetitions:
        raise ValueError(label + " run_measurements must match the repetition count")
    execution = report.get("execution")
    if not isinstance(execution, dict) or not execution.get("started_at_utc"):
        raise ValueError(label + " is missing execution.started_at_utc")
    latency = report["single_event_validation_latency_ns"]
    if not isinstance(latency, dict) or latency.get("sample_count") != count:
        raise ValueError(label + " validation latency sample count must match generated events")
    for metric_id, path, _ in METRICS:
        _nested(report, path)
    expected_workload = build_workload_fingerprint(
        report["benchmark_version"], report["profile"], report["scenario"], report["seed"],
        report["generation"], count, report["average_serialized_event_bytes"], report["conditions"])
    expected_environment = build_environment_fingerprint(report["environment"])
    if report["workload_fingerprint"] != expected_workload:
        raise ValueError(label + " workload fingerprint does not match report contents")
    if report["environment_fingerprint"] != expected_environment:
        raise ValueError(label + " environment fingerprint does not match environment manifest")
    return True


def _metric_comparison(metric_id, baseline, candidate, direction):
    if baseline == 0:
        delta = 0.0 if candidate == 0 else None
        delta_status = "both_zero" if candidate == 0 else "baseline_zero_relative_delta_undefined"
    else:
        delta = (candidate - baseline) / abs(baseline) * 100.0
        delta_status = "computed"
    if candidate == baseline:
        interpretation = "unchanged"
    elif direction == "lower" and candidate < baseline:
        interpretation = "improved"
    elif direction == "higher" and candidate > baseline:
        interpretation = "improved"
    else:
        interpretation = "regressed"
    return {
        "metric_id": metric_id,
        "direction": "lower_is_better" if direction == "lower" else "higher_is_better",
        "baseline_value": baseline,
        "candidate_value": candidate,
        "relative_change_percent": delta,
        "relative_change_status": delta_status,
        "interpretation": interpretation,
    }


def compare_reports(baseline, candidate):
    validate_report(baseline, "baseline")
    validate_report(candidate, "candidate")
    blockers = []
    if baseline["benchmark_version"] != candidate["benchmark_version"]:
        blockers.append("BENCHMARK_VERSION_MISMATCH")
    if baseline["workload_fingerprint"] != candidate["workload_fingerprint"]:
        blockers.append("WORKLOAD_FINGERPRINT_MISMATCH")
    if baseline["environment_fingerprint"] != candidate["environment_fingerprint"]:
        blockers.append("ENVIRONMENT_FINGERPRINT_MISMATCH")

    metric_results = []
    for metric_id, path, direction in METRICS:
        metric_results.append(_metric_comparison(
            metric_id, _nested(baseline, path), _nested(candidate, path), direction))

    compatible = not blockers
    return {
        "comparison_version": "1.0",
        "classification": "SYNTHETIC",
        "evidence_class": "synthetic",
        "measurement_scope": "local_process_microbenchmark_comparison",
        "production_performance_claim": False,
        "compatibility": {"comparable": compatible, "blockers": blockers},
        "decision": "REVIEW_REQUIRED" if compatible else "INCOMPARABLE",
        "decision_policy": "descriptive_only_no_threshold_or_significance_test",
        "baseline": {
            "report_sha256": stable_fingerprint(baseline),
            "code_revision": baseline.get("execution", {}).get("code_revision", "unknown"),
            "ci_run_id": baseline.get("execution", {}).get("ci_run_id", "unknown"),
        },
        "candidate": {
            "report_sha256": stable_fingerprint(candidate),
            "code_revision": candidate.get("execution", {}).get("code_revision", "unknown"),
            "ci_run_id": candidate.get("execution", {}).get("ci_run_id", "unknown"),
        },
        "workload_fingerprint": baseline["workload_fingerprint"],
        "environment_fingerprint": baseline["environment_fingerprint"],
        "metric_comparisons": metric_results,
        "limitations": [
            "both inputs are synthetic local-process Python microbenchmarks",
            "relative deltas are descriptive and are not statistical significance tests",
            "no universal performance threshold or production SLO is inferred",
            "a changed code revision is expected and is reported, not treated as an environment mismatch",
            "no OT protocol, network, broker, database, physical robot, servo timing or functional-safety result is measured",
        ],
    }


def load_report(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("cannot read benchmark JSON " + str(path) + ": " + str(exc)) from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = compare_reports(load_report(args.baseline), load_report(args.candidate))
    rendered = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "decision": result["decision"],
        "comparable": result["compatibility"]["comparable"],
        "metric_count": len(result["metric_comparisons"]),
    }, ensure_ascii=False, sort_keys=True))
    return 0 if result["compatibility"]["comparable"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
