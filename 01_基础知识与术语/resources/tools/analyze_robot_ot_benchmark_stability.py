#!/usr/bin/env python3
"""Descriptive noise/stability analysis for synthetic robot OT benchmark reports."""
from __future__ import annotations

import argparse
import datetime
import json
import math
import statistics
from pathlib import Path

from benchmark_robot_ot_poc import stable_fingerprint

METRIC_FIELDS = {
    "wall_seconds": "wall_seconds",
    "received_eps": "received_events_per_second",
    "accepted_eps": "accepted_events_per_second",
    "cpu_seconds": "cpu_seconds",
    "tracemalloc_peak_bytes": "tracemalloc_peak_bytes",
}
QUALITY_FIELDS = (
    "accepted_events", "partial_events", "rejected_events",
    "duplicates", "dropped_queue_full", "sequence_gaps", "pipeline_result",
)


def _finite_nonnegative(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(label + " must be a finite non-negative number")
    return float(value)


def nearest_rank(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, math.ceil(fraction * len(ordered)) - 1)
    return ordered[index]


def _linear_slope(values):
    if len(values) < 2:
        return None
    x_mean = (len(values) - 1) / 2
    y_mean = statistics.mean(values)
    denominator = sum((x - x_mean) ** 2 for x in range(len(values)))
    if denominator == 0:
        return None
    return sum((x - x_mean) * (value - y_mean) for x, value in enumerate(values)) / denominator


def summarize_series(values, minimum_samples=10, outlier_z_threshold=3.5,
                     max_robust_cv_pct=None, max_abs_trend_pct_per_observation=None):
    """Return descriptive robust statistics; never drop an observation or decide PASS."""
    if minimum_samples < 2:
        raise ValueError("minimum_samples must be >= 2")
    if not math.isfinite(outlier_z_threshold) or outlier_z_threshold <= 0:
        raise ValueError("outlier_z_threshold must be finite and > 0")
    if max_robust_cv_pct is not None and (not math.isfinite(max_robust_cv_pct) or max_robust_cv_pct < 0):
        raise ValueError("max_robust_cv_pct must be finite and >= 0")
    if max_abs_trend_pct_per_observation is not None and (
        not math.isfinite(max_abs_trend_pct_per_observation) or max_abs_trend_pct_per_observation < 0
    ):
        raise ValueError("max_abs_trend_pct_per_observation must be finite and >= 0")

    clean = [_finite_nonnegative(value, "sample") for value in values]
    if not clean:
        raise ValueError("at least one sample is required")
    mean_value = statistics.mean(clean)
    median_value = statistics.median(clean)
    absolute_deviations = [abs(value - median_value) for value in clean]
    mad = statistics.median(absolute_deviations)
    sample_stdev = statistics.stdev(clean) if len(clean) >= 2 else None
    cv_pct = (sample_stdev / abs(mean_value) * 100.0) if sample_stdev is not None and mean_value != 0 else None
    robust_sigma = 1.4826 * mad
    robust_cv_pct = robust_sigma / abs(median_value) * 100.0 if median_value != 0 else None
    slope = _linear_slope(clean)
    trend_pct = slope / abs(median_value) * 100.0 if slope is not None and median_value != 0 else None

    if mad > 0:
        outliers = [
            index + 1 for index, value in enumerate(clean)
            if abs(0.6745 * (value - median_value) / mad) > outlier_z_threshold
        ]
        outlier_rule = "modified_z_score"
    else:
        outliers = [index + 1 for index, value in enumerate(clean) if value != median_value]
        outlier_rule = "mad_zero_nonmedian_deviation" if outliers else "no_mad_deviation"

    flags = []
    if len(clean) < minimum_samples:
        flags.append("SAMPLE_COUNT_BELOW_SCREENING_MINIMUM")
    if outliers:
        flags.append("POTENTIAL_OUTLIERS_REQUIRE_REVIEW")
    if max_robust_cv_pct is not None and robust_cv_pct is not None and robust_cv_pct > max_robust_cv_pct:
        flags.append("ROBUST_CV_EXCEEDS_CONFIGURED_SCREENING_LIMIT")
    if (
        max_abs_trend_pct_per_observation is not None
        and trend_pct is not None
        and abs(trend_pct) > max_abs_trend_pct_per_observation
    ):
        flags.append("TREND_EXCEEDS_CONFIGURED_SCREENING_LIMIT")

    return {
        "sample_count": len(clean),
        "minimum_samples_for_screening": minimum_samples,
        "mean": mean_value,
        "median": median_value,
        "sample_standard_deviation": sample_stdev,
        "coefficient_of_variation_percent": cv_pct,
        "median_absolute_deviation": mad,
        "normalized_mad": robust_sigma,
        "robust_coefficient_of_variation_percent": robust_cv_pct,
        "minimum": min(clean),
        "maximum": max(clean),
        "range": max(clean) - min(clean),
        "relative_range_percent_of_median": (
            (max(clean) - min(clean)) / abs(median_value) * 100.0 if median_value != 0 else None
        ),
        "p50_nearest_rank": nearest_rank(clean, 0.50),
        "p90_nearest_rank": nearest_rank(clean, 0.90),
        "p95_nearest_rank": nearest_rank(clean, 0.95),
        "p99_nearest_rank": nearest_rank(clean, 0.99),
        "linear_slope_per_observation": slope,
        "linear_trend_percent_of_median_per_observation": trend_pct,
        "potential_outlier_observation_indices_1_based": outliers,
        "outlier_rule": outlier_rule,
        "outlier_z_threshold": outlier_z_threshold,
        "flags": flags,
        "screening_status": "INSUFFICIENT_SAMPLE" if len(clean) < minimum_samples else "REVIEW_REQUIRED",
        "decision_policy": "descriptive_only_no_automatic_stability_or_performance_pass",
        "observations_removed": 0,
    }


def _validate_report(report, label):
    if not isinstance(report, dict):
        raise ValueError(label + " must be a JSON object")
    if report.get("benchmark_version") != "1.2":
        raise ValueError(label + " must use benchmark_version 1.2")
    if report.get("classification") != "SYNTHETIC" or report.get("evidence_class") != "synthetic":
        raise ValueError(label + " must be labelled SYNTHETIC/synthetic")
    if report.get("measurement_scope") != "local_process_microbenchmark":
        raise ValueError(label + " must be a local-process microbenchmark")
    if report.get("production_performance_claim") is not False:
        raise ValueError(label + " must not claim production performance")
    if report.get("network_calls") != 0 or report.get("control_write_count") != 0:
        raise ValueError(label + " must prove zero network calls and control writes")
    for field in ("workload_fingerprint", "environment_fingerprint"):
        value = report.get(field)
        if not isinstance(value, str) or len(value) != 64:
            raise ValueError(label + " has an invalid " + field)
    execution = report.get("execution")
    if not isinstance(execution, dict) or not execution.get("started_at_utc"):
        raise ValueError(label + " is missing execution.started_at_utc")
    try:
        started = datetime.datetime.fromisoformat(execution["started_at_utc"].replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise ValueError(label + " has an invalid started_at_utc") from exc
    if started.tzinfo is None:
        raise ValueError(label + " started_at_utc must include a timezone")
    measurements = report.get("run_measurements")
    repetitions = report.get("conditions", {}).get("repetitions")
    if not isinstance(repetitions, int) or isinstance(repetitions, bool) or repetitions < 1:
        raise ValueError(label + " has an invalid repetition count")
    if not isinstance(measurements, list) or len(measurements) != repetitions:
        raise ValueError(label + " run_measurements must match conditions.repetitions")
    expected_fields = set(METRIC_FIELDS.values()) | set(QUALITY_FIELDS)
    for index, row in enumerate(measurements, 1):
        if not isinstance(row, dict):
            raise ValueError(label + " measurement " + str(index) + " must be an object")
        missing = sorted(expected_fields - set(row))
        if missing:
            raise ValueError(label + " measurement " + str(index) + " missing " + ",".join(missing))
        for field in METRIC_FIELDS.values():
            _finite_nonnegative(row[field], label + " measurement " + str(index) + " " + field)
        for field in QUALITY_FIELDS[:-1]:
            value = row[field]
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(label + " measurement " + str(index) + " has invalid " + field)
    return started


def _read_report(path):
    try:
        report = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("cannot read report " + str(path) + ": " + str(exc)) from exc
    started = _validate_report(report, str(path))
    return {"path": str(path), "report": report, "started": started}


def _quality_review(rows):
    fields = {}
    for name in QUALITY_FIELDS:
        values = [row[name] for row in rows]
        fields[name] = {
            "distinct_values": sorted(set(values), key=str),
            "consistent_across_repetitions": len(set(values)) <= 1,
        }
    flags = []
    if any(row["pipeline_result"] != "passed" for row in rows):
        flags.append("ONE_OR_MORE_PIPELINE_RUNS_NOT_PASSED")
    if any(row["partial_events"] or row["rejected_events"] or row["dropped_queue_full"] or row["sequence_gaps"] for row in rows):
        flags.append("DATA_QUALITY_OR_QUEUE_LOSS_REQUIRES_REVIEW")
    return {"counters": fields, "flags": flags}


def analyze_reports(report_paths, minimum_samples=10, minimum_sessions=5,
                    outlier_z_threshold=3.5, max_robust_cv_pct=None,
                    max_abs_trend_pct_per_observation=None):
    if not report_paths:
        raise ValueError("at least one report is required")
    if minimum_sessions < 2:
        raise ValueError("minimum_sessions must be >= 2")

    sessions = [_read_report(path) for path in report_paths]
    sessions.sort(key=lambda item: item["started"])
    baseline = sessions[0]["report"]
    for item in sessions[1:]:
        report = item["report"]
        if report["benchmark_version"] != baseline["benchmark_version"]:
            raise ValueError("benchmark version mismatch across reports")
        if report["workload_fingerprint"] != baseline["workload_fingerprint"]:
            raise ValueError("workload fingerprint mismatch across reports")
        if report["environment_fingerprint"] != baseline["environment_fingerprint"]:
            raise ValueError("environment fingerprint mismatch across reports")
        if report.get("execution", {}).get("code_revision", "unknown") != baseline.get("execution", {}).get("code_revision", "unknown"):
            raise ValueError("code revision mismatch across reports; analyze each revision separately")

    session_times = [item["started"] for item in sessions]
    session_intervals_hours = [
        (later - earlier).total_seconds() / 3600.0
        for earlier, later in zip(session_times, session_times[1:])
    ]
    history_coverage = {
        "first_session_started_at_utc": session_times[0].isoformat(),
        "last_session_started_at_utc": session_times[-1].isoformat(),
        "span_hours": (session_times[-1] - session_times[0]).total_seconds() / 3600.0,
        "intervals_hours": session_intervals_hours,
        "median_interval_hours": statistics.median(session_intervals_hours) if session_intervals_hours else None,
        "code_revision": baseline.get("execution", {}).get("code_revision", "unknown"),
    }

    session_results = []
    for item in sessions:
        report = item["report"]
        rows = report["run_measurements"]
        metric_results = {}
        for metric_name, row_field in METRIC_FIELDS.items():
            metric_results[metric_name] = summarize_series(
                [row[row_field] for row in rows],
                minimum_samples, outlier_z_threshold,
                max_robust_cv_pct, max_abs_trend_pct_per_observation)
        session_results.append({
            "source_report": item["path"],
            "report_sha256": stable_fingerprint(report),
            "started_at_utc": report["execution"]["started_at_utc"],
            "code_revision": report.get("execution", {}).get("code_revision", "unknown"),
            "ci_run_id": report.get("execution", {}).get("ci_run_id", "unknown"),
            "repetition_count": len(rows),
            "metrics": metric_results,
            "quality_review": _quality_review(rows),
            "system_noise_observations": [row.get("system_noise", {}) for row in rows],
        })

    across_sessions = {}
    for metric_name in METRIC_FIELDS:
        across_sessions[metric_name] = summarize_series(
            [session["metrics"][metric_name]["median"] for session in session_results],
            minimum_sessions, outlier_z_threshold,
            max_robust_cv_pct, max_abs_trend_pct_per_observation)

    insufficient = (
        len(session_results) < minimum_sessions
        or any(session["repetition_count"] < minimum_samples for session in session_results)
    )
    return {
        "analysis_version": "1.0",
        "classification": "SYNTHETIC",
        "evidence_class": "synthetic",
        "measurement_scope": "local_process_microbenchmark_stability_analysis",
        "production_performance_claim": False,
        "workload_fingerprint": baseline["workload_fingerprint"],
        "environment_fingerprint": baseline["environment_fingerprint"],
        "benchmark_version": baseline["benchmark_version"],
        "session_count": len(session_results),
        "minimum_sessions_for_longitudinal_screening": minimum_sessions,
        "minimum_repetitions_per_session_for_screening": minimum_samples,
        "history_coverage": history_coverage,
        "analysis_status": "INSUFFICIENT_SAMPLE" if insufficient else "REVIEW_REQUIRED",
        "decision_policy": "descriptive_only_no_automatic_stability_or_performance_pass",
        "across_session_median_trends": across_sessions,
        "sessions": session_results,
        "limitations": [
            "all samples are synthetic local-process Python microbenchmark observations",
            "small samples and repeated CI runs do not establish a production SLO or statistically significant change",
            "session medians are kept separate from within-session repetitions to avoid silently treating nested samples as independent sessions",
            "host load average and context-switch observations are best-effort and do not identify every source of scheduler or hardware noise",
            "potential outliers are flagged for review and are never automatically deleted",
            "environment fingerprints cover only recorded fields and do not prove identical temperature, CPU frequency, hypervisor contention, memory pressure or hardware state",
            "no OT protocol, network, broker, database, physical robot, servo cycle or functional-safety property is measured",
        ],
        "configuration": {
            "outlier_z_threshold": outlier_z_threshold,
            "max_robust_cv_pct": max_robust_cv_pct,
            "max_abs_trend_pct_per_observation": max_abs_trend_pct_per_observation,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", nargs="+", type=Path, required=True)
    parser.add_argument("--minimum-samples", type=int, default=10)
    parser.add_argument("--minimum-sessions", type=int, default=5)
    parser.add_argument("--outlier-z-threshold", type=float, default=3.5)
    parser.add_argument("--max-robust-cv-pct", type=float)
    parser.add_argument("--max-abs-trend-pct-per-observation", type=float)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = analyze_reports(
        args.reports, args.minimum_samples, args.minimum_sessions,
        args.outlier_z_threshold, args.max_robust_cv_pct,
        args.max_abs_trend_pct_per_observation)
    rendered = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "analysis_status": result["analysis_status"],
        "session_count": result["session_count"],
        "metric_count": len(METRIC_FIELDS),
        "decision_policy": result["decision_policy"],
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
