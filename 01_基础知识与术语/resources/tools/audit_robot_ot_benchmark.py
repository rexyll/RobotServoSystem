#!/usr/bin/env python3
"""Offline governance audit for synthetic robot OT PoC benchmark profiles and evidence."""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
from pathlib import Path

SCHEMAS = {
    "workloads": ["profile_id", "scenario", "asset_count", "target_average_eps", "target_peak_eps", "payload_bytes", "duration_seconds", "warmup_seconds", "repetitions", "seed", "data_origin", "evidence_class", "status"],
    "runs": ["run_id", "profile_id", "run_timestamp_utc", "code_revision", "python_version", "host_description", "cpu_count", "memory_limit_mb", "configuration_reference", "generated_events", "received_eps", "accepted_eps", "run_scope", "data_origin", "evidence_class", "status"],
    "metrics": ["metric_id", "metric_name", "definition", "unit", "measurement_point", "aggregation", "percentile_method", "good_event_definition", "loss_definition", "source_reference", "owner", "status"],
    "resources": ["observation_id", "run_id", "resource_name", "measurement_method", "value", "unit", "sample_window_seconds", "host_scope", "evidence_reference", "data_origin", "evidence_class", "status"],
    "capacity": ["model_id", "average_eps", "peak_eps", "payload_bytes", "retention_days", "storage_factor_measured", "replicas", "disk_utilization_target", "offline_hours", "cache_headroom", "protocol_overhead_measured", "service_eps_measured", "result_reference", "data_origin", "evidence_class", "status"],
    "gates": ["gate_id", "metric_id", "comparison", "threshold_value", "threshold_unit", "threshold_authority", "scope", "failure_action", "safety_review_reference", "owner", "status"],
    "evidence": ["evidence_id", "run_id", "artifact_path", "integrity_sha256", "environment_reference", "configuration_reference", "measurement_method", "limitations", "reviewer", "data_origin", "evidence_class", "decision", "status"],
    "regressions": ["comparison_id", "baseline_run_id", "candidate_run_id", "same_workload", "same_environment", "changed_variables", "metric_id", "baseline_value", "candidate_value", "difference_percent", "decision", "reviewer", "status", "baseline_report_sha256", "candidate_report_sha256", "workload_fingerprint", "environment_fingerprint", "comparison_method", "threshold_authority"],
    "stability": ["analysis_id", "session_group_id", "report_path", "report_sha256", "workload_fingerprint", "environment_fingerprint", "metric_id", "scope", "sample_count", "minimum_samples", "mean", "median", "sample_standard_deviation", "coefficient_of_variation_percent", "median_absolute_deviation", "robust_coefficient_of_variation_percent", "p95", "p99", "potential_outlier_count", "trend_percent_per_observation", "analysis_status", "configured_cv_limit_percent", "threshold_authority", "reviewer", "decision", "status"],
}
ACTIVE = {"active", "approved", "executed", "passed", "accepted"}
PLACEHOLDERS = {"", "TBD", "planned", "not_run", "not_assessed", "unknown", "N/A", "n/a"}


def _read(path, kind):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = reader.fieldnames or []
        rows = list(reader)
    errors = ["MISSING_COLUMN:" + name for name in SCHEMAS[kind] if name not in headers]
    return rows, errors


def _v(row, name):
    return (row.get(name) or "").strip()


def _number(raw):
    try:
        result = float(raw)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def audit_table(path, kind):
    rows, errors = _read(path, kind)
    for line, row in enumerate(rows, 2):
        status = _v(row, "status").lower()
        if kind == "workloads" and status in ACTIVE:
            if _v(row, "data_origin") != "SYNTHETIC" or _v(row, "evidence_class") != "synthetic":
                errors.append(f"ROW_{line}_WORKLOAD_MISSING_SYNTHETIC_PROVENANCE")
            if _v(row, "scenario") not in {"normal", "duplicate", "out_of_order", "clock_skew", "drop", "corrupt_schema"}:
                errors.append(f"ROW_{line}_UNKNOWN_WORKLOAD_SCENARIO")
            for field in ("asset_count", "target_average_eps", "target_peak_eps", "payload_bytes", "duration_seconds", "repetitions"):
                value = _number(_v(row, field))
                if value is None or value < 0:
                    errors.append(f"ROW_{line}_INVALID_{field.upper()}")
            repetitions = _number(_v(row, "repetitions"))
            if repetitions is not None and repetitions < 1:
                errors.append(f"ROW_{line}_REPETITIONS_MUST_BE_POSITIVE")
        elif kind == "runs" and status in ACTIVE:
            if _v(row, "data_origin") != "SYNTHETIC" or _v(row, "evidence_class") != "synthetic":
                errors.append(f"ROW_{line}_RUN_MISSING_SYNTHETIC_PROVENANCE")
            if _v(row, "run_scope") != "local_process_microbenchmark":
                errors.append(f"ROW_{line}_RUN_SCOPE_NOT_DECLARED_AS_LOCAL_MICROBENCHMARK")
            for field in ("generated_events", "received_eps", "accepted_eps", "cpu_count"):
                value = _number(_v(row, field))
                if value is None or value < 0:
                    errors.append(f"ROW_{line}_INVALID_{field.upper()}")
            if any(_v(row, field) in PLACEHOLDERS for field in ("code_revision", "python_version", "host_description", "configuration_reference")):
                errors.append(f"ROW_{line}_RUN_ENVIRONMENT_NOT_REPRODUCIBLE")
        elif kind == "metrics" and status in ACTIVE:
            if any(_v(row, field) in PLACEHOLDERS for field in ("definition", "unit", "measurement_point", "aggregation", "source_reference", "owner")):
                errors.append(f"ROW_{line}_METRIC_DEFINITION_INCOMPLETE")
            if _v(row, "percentile_method") not in {"nearest_rank", "histogram", "not_applicable"}:
                errors.append(f"ROW_{line}_METRIC_PERCENTILE_METHOD_UNDECLARED")
        elif kind == "resources" and status in ACTIVE:
            if _number(_v(row, "value")) is None or _number(_v(row, "sample_window_seconds")) is None:
                errors.append(f"ROW_{line}_RESOURCE_MEASUREMENT_INVALID")
            if _v(row, "data_origin") != "SYNTHETIC" or _v(row, "evidence_class") != "synthetic":
                errors.append(f"ROW_{line}_RESOURCE_RECORD_MISSING_SYNTHETIC_PROVENANCE")
            if any(_v(row, field) in PLACEHOLDERS for field in ("measurement_method", "host_scope", "evidence_reference")):
                errors.append(f"ROW_{line}_RESOURCE_CONTEXT_INCOMPLETE")
        elif kind == "capacity" and status in ACTIVE:
            numeric = ("average_eps", "peak_eps", "payload_bytes", "retention_days", "storage_factor_measured", "replicas", "disk_utilization_target", "offline_hours", "cache_headroom", "protocol_overhead_measured", "service_eps_measured")
            for field in numeric:
                value = _number(_v(row, field))
                if value is None or value < 0:
                    errors.append(f"ROW_{line}_CAPACITY_INPUT_INVALID_{field.upper()}")
            utilization = _number(_v(row, "disk_utilization_target"))
            if utilization is not None and not (0 < utilization <= 1):
                errors.append(f"ROW_{line}_DISK_UTILIZATION_OUT_OF_RANGE")
            if _v(row, "data_origin") != "SYNTHETIC" or _v(row, "evidence_class") != "synthetic":
                errors.append(f"ROW_{line}_CAPACITY_MODEL_MISSING_SYNTHETIC_LABEL")
            if _v(row, "result_reference") in PLACEHOLDERS:
                errors.append(f"ROW_{line}_CAPACITY_RESULT_REFERENCE_MISSING")
        elif kind == "gates" and status in ACTIVE:
            if _v(row, "threshold_authority") in PLACEHOLDERS or _v(row, "failure_action") in PLACEHOLDERS:
                errors.append(f"ROW_{line}_PERFORMANCE_GATE_WITHOUT_AUTHORITY_OR_ACTION")
            if _v(row, "owner") in PLACEHOLDERS:
                errors.append(f"ROW_{line}_PERFORMANCE_GATE_WITHOUT_OWNER")
            if _v(row, "scope").lower() in {"production", "robot-control-loop", "safety-rated"} and _v(row, "safety_review_reference") in PLACEHOLDERS:
                errors.append(f"ROW_{line}_OT_OR_SAFETY_GATE_WITHOUT_REVIEW")
        elif kind == "evidence" and _v(row, "decision").lower() in {"accepted", "approved"}:
            if not re.fullmatch(r"[0-9a-fA-F]{64}", _v(row, "integrity_sha256")):
                errors.append(f"ROW_{line}_ACCEPTED_BENCHMARK_EVIDENCE_MISSING_SHA256")
            if _v(row, "data_origin") != "SYNTHETIC" or _v(row, "evidence_class") != "synthetic":
                errors.append(f"ROW_{line}_ACCEPTED_EVIDENCE_MISSING_SYNTHETIC_PROVENANCE")
            if any(_v(row, field) in PLACEHOLDERS for field in ("artifact_path", "environment_reference", "configuration_reference", "measurement_method", "limitations", "reviewer")):
                errors.append(f"ROW_{line}_ACCEPTED_EVIDENCE_CONTEXT_INCOMPLETE")
        elif kind == "regressions" and status in ACTIVE:
            decision = _v(row, "decision").lower()
            if _v(row, "same_workload").lower() != "yes" or _v(row, "same_environment").lower() != "yes":
                if decision in {"pass", "accepted", "regression_free"}:
                    errors.append(f"ROW_{line}_NONCOMPARABLE_RUNS_CANNOT_PASS_REGRESSION_GATE")
            if any(_v(row, field) in PLACEHOLDERS for field in ("baseline_run_id", "candidate_run_id", "metric_id", "changed_variables", "reviewer")):
                errors.append(f"ROW_{line}_REGRESSION_REVIEW_CONTEXT_INCOMPLETE")
            for field in ("baseline_report_sha256", "candidate_report_sha256", "workload_fingerprint", "environment_fingerprint"):
                if not re.fullmatch(r"[0-9a-fA-F]{64}", _v(row, field)):
                    errors.append(f"ROW_{line}_INVALID_{field.upper()}")
            if _v(row, "comparison_method") != "descriptive_relative_delta_no_significance_test":
                errors.append(f"ROW_{line}_UNSUPPORTED_COMPARISON_METHOD")
            if decision in {"pass", "accepted", "regression_free"} and _v(row, "threshold_authority") in PLACEHOLDERS:
                errors.append(f"ROW_{line}_PASS_DECISION_WITHOUT_APPROVED_THRESHOLD_AUTHORITY")
        elif kind == "stability" and status in ACTIVE:
            for field in ("report_sha256", "workload_fingerprint", "environment_fingerprint"):
                if not re.fullmatch(r"[0-9a-fA-F]{64}", _v(row, field)):
                    errors.append(f"ROW_{line}_INVALID_{field.upper()}")
            if _v(row, "scope") != "local_process_microbenchmark_stability_analysis":
                errors.append(f"ROW_{line}_INVALID_STABILITY_SCOPE")
            if _v(row, "analysis_status") not in {"INSUFFICIENT_SAMPLE", "REVIEW_REQUIRED"}:
                errors.append(f"ROW_{line}_INVALID_STABILITY_STATUS")
            for field in ("sample_count", "minimum_samples", "mean", "median", "potential_outlier_count"):
                value = _number(_v(row, field))
                if value is None or value < 0:
                    errors.append(f"ROW_{line}_INVALID_STABILITY_{field.upper()}")
            count = _number(_v(row, "sample_count"))
            minimum = _number(_v(row, "minimum_samples"))
            if count is not None and minimum is not None and count < minimum and _v(row, "analysis_status") != "INSUFFICIENT_SAMPLE":
                errors.append(f"ROW_{line}_LOW_SAMPLE_CANNOT_BE_REVIEWED_AS_SUFFICIENT")
            if any(_v(row, field) in PLACEHOLDERS for field in ("analysis_id", "session_group_id", "report_path", "metric_id", "reviewer")):
                errors.append(f"ROW_{line}_STABILITY_REVIEW_CONTEXT_INCOMPLETE")
            if _v(row, "decision").lower() in {"pass", "accepted", "stable"} and (
                _v(row, "threshold_authority") in PLACEHOLDERS or _v(row, "reviewer") in PLACEHOLDERS
            ):
                errors.append(f"ROW_{line}_STABILITY_PASS_WITHOUT_APPROVED_THRESHOLD_AND_REVIEWER")
    return {"kind": kind, "file": str(path), "rows": len(rows), "ok": not errors, "errors": errors}


def audit_report(path):
    try:
        report = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"kind": "report", "file": str(path), "rows": 0, "ok": False, "errors": ["INVALID_REPORT:" + str(exc)]}
    errors = []
    if report.get("classification") != "SYNTHETIC" or report.get("evidence_class") != "synthetic":
        errors.append("REPORT_SYNTHETIC_PROVENANCE_REQUIRED")
    if report.get("measurement_scope") != "local_process_microbenchmark":
        errors.append("REPORT_SCOPE_MUST_BE_LOCAL_MICROBENCHMARK")
    if report.get("production_performance_claim") is not False:
        errors.append("REPORT_MUST_NOT_CLAIM_PRODUCTION_PERFORMANCE")
    if report.get("network_calls") != 0 or report.get("control_write_count") != 0:
        errors.append("REPORT_MUST_PROVE_NO_NETWORK_OR_CONTROL_WRITES")
    pipeline = report.get("pipeline", {})
    for field in ("received_events_per_second_mean", "accepted_events_per_second_mean", "python_tracemalloc_peak_bytes_max"):
        if _number(pipeline.get(field)) is None or _number(pipeline.get(field)) < 0:
            errors.append("REPORT_INVALID_METRIC_" + field.upper())
    latency = report.get("single_event_validation_latency_ns", {})
    if _number(latency.get("p95")) is None or _number(latency.get("sample_count")) is None:
        errors.append("REPORT_VALIDATION_LATENCY_INCOMPLETE")
    limitations = report.get("limitations")
    if not isinstance(limitations, list) or not limitations:
        errors.append("REPORT_LIMITATIONS_MISSING")
    elif not any("not a production capacity" in item for item in limitations):
        errors.append("REPORT_PRODUCTION_LIMITATION_NOT_EXPLICIT")
    if report.get("generated_event_count", -1) < 0:
        errors.append("REPORT_GENERATED_EVENT_COUNT_INVALID")
    return {"kind": "report", "file": str(path), "rows": 1, "ok": not errors, "errors": errors}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for kind in SCHEMAS:
        parser.add_argument("--" + kind, type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    results = [audit_table(getattr(args, kind), kind) for kind in SCHEMAS]
    results.append(audit_report(args.report))
    final = {"ok": all(item["ok"] for item in results), "audits": results,
             "scope": "offline synthetic local-process benchmark only", "production_performance_claim": False}
    rendered = json.dumps(final, ensure_ascii=False, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if final["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
