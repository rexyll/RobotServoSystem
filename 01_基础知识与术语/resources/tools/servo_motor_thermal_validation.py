#!/usr/bin/env python3
"""Run/profile-isolated validation metrics for servo motor thermal predictions."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from statistics import mean, stdev


EVIDENCE_TYPES = {"synthetic_calculation", "manufacturer_documentation", "measured", "estimated", "identified"}


def _number(value, name, minimum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f"{name} must be a finite JSON number")
    value = float(value)
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    return value


def _quantile(values, probability):
    ordered = sorted(values)
    if not ordered:
        return None
    position = (len(ordered) - 1) * probability
    lower = int(math.floor(position))
    upper = int(math.ceil(position))
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def _correlation_lag1(values):
    if len(values) < 3:
        return None
    left, right = values[:-1], values[1:]
    ml, mr = mean(left), mean(right)
    numerator = sum((a - ml) * (b - mr) for a, b in zip(left, right))
    denominator = math.sqrt(
        sum((a - ml) ** 2 for a in left) * sum((b - mr) ** 2 for b in right)
    )
    return numerator / denominator if denominator > 0 else None


def _error_metrics(errors):
    absolute = [abs(value) for value in errors]
    bias = mean(errors)
    return {
        "sample_count": len(errors),
        "bias_predicted_minus_measured_c": bias,
        "mae_c": mean(absolute),
        "rmse_c": math.sqrt(mean(value * value for value in errors)),
        "maximum_absolute_error_c": max(absolute),
        "p95_absolute_error_c": _quantile(absolute, 0.95),
        "residual_sample_standard_deviation_c": stdev(errors) if len(errors) > 1 else 0.0,
    }


def evaluate_validation_case(case: dict) -> dict:
    if not isinstance(case, dict):
        raise ValueError("input must be one JSON object")
    if case.get("evidence_type") not in EVIDENCE_TYPES:
        raise ValueError("evidence_type must identify the evidence class")
    case_id = case.get("case_id")
    model_id = case.get("model_id")
    if not isinstance(case_id, str) or not case_id.strip():
        raise ValueError("case_id must be a non-empty string")
    if not isinstance(model_id, str) or not model_id.strip():
        raise ValueError("model_id must be a non-empty string")

    calibration_runs = case.get("calibration_run_ids")
    calibration_profiles = case.get("calibration_profile_ids")
    runs = case.get("validation_runs")
    if not isinstance(calibration_runs, list) or not isinstance(calibration_profiles, list):
        raise ValueError("calibration_run_ids and calibration_profile_ids must be arrays")
    if not all(isinstance(x, str) and x.strip() for x in calibration_runs + calibration_profiles):
        raise ValueError("calibration run/profile ids must be non-empty strings")
    if len(set(calibration_runs)) != len(calibration_runs) or len(set(calibration_profiles)) != len(calibration_profiles):
        raise ValueError("calibration run/profile ids must be unique")
    if not isinstance(runs, list) or not runs:
        raise ValueError("validation_runs must be a non-empty array")

    max_skew = _number(case.get("maximum_allowed_time_alignment_uncertainty_s"), "maximum_allowed_time_alignment_uncertainty_s", 0.0)
    node_ids = None
    seen_run_ids = set(calibration_runs)
    calibration_profile_set = set(calibration_profiles)
    run_summaries = []
    errors_by_node = {}
    prediction_std_by_node = {}
    measurement_std_by_node = {}
    combined_std_by_node = {}
    normalized_residuals_by_node = {}
    prediction_interval_hits = {}
    prediction_interval_counts = {}
    cycle_drift_errors = {}
    peak_errors = {}
    peak_time_errors = {}
    lag1_by_node = {}

    for run_index, run in enumerate(runs):
        if not isinstance(run, dict):
            raise ValueError(f"validation_runs[{run_index}] must be an object")
        run_id, profile_id = run.get("run_id"), run.get("profile_id")
        if not isinstance(run_id, str) or not run_id.strip() or run_id in seen_run_ids:
            raise ValueError("run_id values must be unique and must not overlap calibration runs")
        if not isinstance(profile_id, str) or not profile_id.strip():
            raise ValueError(f"validation_runs[{run_index}].profile_id must be non-empty")
        if profile_id in calibration_profile_set:
            raise ValueError(f"validation profile {profile_id} overlaps a calibration profile")
        if run.get("run_status") != "complete":
            raise ValueError(f"validation run {run_id} must have run_status='complete'")
        seen_run_ids.add(run_id)
        records = run.get("records")
        if not isinstance(records, list) or len(records) < 2:
            raise ValueError(f"validation run {run_id} requires at least two records")

        times = []
        run_node_data = {}
        cycle_records = {}
        for record_index, record in enumerate(records):
            prefix = f"{run_id}.records[{record_index}]"
            if not isinstance(record, dict):
                raise ValueError(f"{prefix} must be an object")
            time_s = _number(record.get("time_s"), f"{prefix}.time_s")
            if times and time_s <= times[-1]:
                raise ValueError(f"{run_id} time_s values must be strictly increasing")
            times.append(time_s)
            alignment = _number(record.get("time_alignment_uncertainty_s", 0.0), f"{prefix}.time_alignment_uncertainty_s", 0.0)
            if alignment > max_skew:
                raise ValueError(f"{prefix} time alignment uncertainty exceeds the declared limit")

            measured = record.get("measured_temperature_c")
            predicted = record.get("predicted_temperature_c")
            if not isinstance(measured, dict) or not isinstance(predicted, dict) or not measured:
                raise ValueError(f"{prefix} measured/predicted temperatures must be non-empty objects")
            if set(measured) != set(predicted):
                raise ValueError(f"{prefix} measured and predicted node ids must match")
            if node_ids is None:
                node_ids = set(measured)
            if set(measured) != node_ids:
                raise ValueError("all validation records must use the same thermal node set")

            meas_u = record.get("measurement_standard_uncertainty_c", {})
            pred_samples = record.get("prediction_samples_c", {})
            if not isinstance(meas_u, dict) or not isinstance(pred_samples, dict):
                raise ValueError(f"{prefix} uncertainty fields must be objects")
            cycle_id = record.get("cycle_id")
            if cycle_id is not None:
                if not isinstance(cycle_id, str) or not cycle_id:
                    raise ValueError(f"{prefix}.cycle_id must be a non-empty string")
                cycle_records.setdefault(cycle_id, {node: [] for node in node_ids})

            for node in sorted(node_ids):
                measured_value = _number(measured[node], f"{prefix}.measured.{node}")
                predicted_value = _number(predicted[node], f"{prefix}.predicted.{node}")
                residual = predicted_value - measured_value
                uncertainty_m = _number(meas_u.get(node, 0.0), f"{prefix}.measurement_uncertainty.{node}", 0.0)
                samples = pred_samples.get(node)
                uncertainty_p = 0.0
                if samples is not None:
                    if not isinstance(samples, list) or len(samples) < 20:
                        raise ValueError(f"{prefix}.prediction_samples_c.{node} requires at least 20 Monte Carlo samples")
                    samples = [_number(x, f"{prefix}.prediction_samples.{node}") for x in samples]
                    uncertainty_p = stdev(samples) if len(samples) > 1 else 0.0
                    lo, hi = _quantile(samples, 0.025), _quantile(samples, 0.975)
                    prediction_interval_hits.setdefault(node, 0)
                    prediction_interval_counts.setdefault(node, 0)
                    prediction_interval_hits[node] += int(lo <= measured_value <= hi)
                    prediction_interval_counts[node] += 1
                    prediction_std_by_node.setdefault(node, []).append(uncertainty_p)

                combined_u = math.sqrt(uncertainty_m ** 2 + uncertainty_p ** 2)
                combined_std_by_node.setdefault(node, []).append(combined_u)
                errors_by_node.setdefault(node, []).append(residual)
                measurement_std_by_node.setdefault(node, []).append(uncertainty_m)
                if combined_u > 0:
                    normalized_residuals_by_node.setdefault(node, []).append(residual / combined_u)
                run_node_data.setdefault(node, {"measured": [], "predicted": [], "errors": [], "times": []})
                run_node_data[node]["measured"].append(measured_value)
                run_node_data[node]["predicted"].append(predicted_value)
                run_node_data[node]["errors"].append(residual)
                run_node_data[node]["times"].append(time_s)
                if cycle_id is not None:
                    cycle_records[cycle_id][node].append((time_s, measured_value, predicted_value))

        per_node = {}
        for node, data in run_node_data.items():
            measured_values, predicted_values, errors = data["measured"], data["predicted"], data["errors"]
            measured_peak_index = max(range(len(measured_values)), key=measured_values.__getitem__)
            predicted_peak_index = max(range(len(predicted_values)), key=predicted_values.__getitem__)
            peak_error = predicted_values[predicted_peak_index] - measured_values[measured_peak_index]
            peak_time_error = data["times"][predicted_peak_index] - data["times"][measured_peak_index]
            peak_errors.setdefault(node, []).append(peak_error)
            peak_time_errors.setdefault(node, []).append(peak_time_error)
            drift_error = (predicted_values[-1] - predicted_values[0]) - (measured_values[-1] - measured_values[0])
            per_node[node] = {
                **_error_metrics(errors),
                "measured_peak_temperature_c": max(measured_values),
                "predicted_peak_temperature_c": max(predicted_values),
                "peak_temperature_error_c": peak_error,
                "peak_time_error_s": peak_time_error,
                "start_to_end_temperature_drift_error_c": drift_error,
                "residual_lag1_correlation": _correlation_lag1(errors),
            }
            cycle_errors = []
            for cycle_id, by_node in cycle_records.items():
                values = by_node[node]
                if len(values) >= 2:
                    cycle_errors.append((values[-1][2] - values[0][2]) - (values[-1][1] - values[0][1]))
            if cycle_errors:
                cycle_drift_errors.setdefault(node, []).extend(cycle_errors)
                per_node[node]["cycle_drift_error_count"] = len(cycle_errors)
                per_node[node]["mean_absolute_cycle_drift_error_c"] = mean(abs(x) for x in cycle_errors)
            else:
                per_node[node]["cycle_drift_error_count"] = 0
                per_node[node]["mean_absolute_cycle_drift_error_c"] = None

        run_summaries.append({
            "run_id": run_id,
            "profile_id": profile_id,
            "configuration_signature": run.get("configuration_signature"),
            "record_count": len(records),
            "duration_s": times[-1] - times[0],
            "metrics_by_node": per_node,
        })

    metrics_by_node = {}
    for node, errors in errors_by_node.items():
        metrics = _error_metrics(errors)
        normalized = normalized_residuals_by_node.get(node, [])
        meas_u = measurement_std_by_node.get(node, [])
        pred_u = prediction_std_by_node.get(node, [])
        peak = peak_errors.get(node, [])
        peak_time = peak_time_errors.get(node, [])
        drift = cycle_drift_errors.get(node, [])
        metrics_by_node[node] = {
            **metrics,
            "mean_measurement_standard_uncertainty_c": mean(meas_u) if meas_u else 0.0,
            "mean_prediction_standard_uncertainty_c_from_samples": mean(pred_u) if pred_u else None,
            "mean_combined_standard_uncertainty_c": (
                mean(combined_std_by_node.get(node, []))
                if combined_std_by_node.get(node) else 0.0
            ),
            "normalized_residual_rms": math.sqrt(mean(x * x for x in normalized)) if normalized else None,
            "prediction_interval_point_coverage_fraction": (
                prediction_interval_hits[node] / prediction_interval_counts[node]
                if prediction_interval_counts.get(node, 0) else None
            ),
            "prediction_interval_point_count": prediction_interval_counts.get(node, 0),
            "mean_peak_temperature_error_c": mean(peak) if peak else None,
            "maximum_absolute_peak_temperature_error_c": max(abs(x) for x in peak) if peak else None,
            "mean_absolute_peak_time_error_s": mean(abs(x) for x in peak_time) if peak_time else None,
            "mean_absolute_cycle_drift_error_c": mean(abs(x) for x in drift) if drift else None,
            "cycle_drift_sample_count": len(drift),
        }

    return {
        "case_id": case_id,
        "model_id": model_id,
        "evidence_type": case["evidence_type"],
        "validation_method": "HELD_OUT_COMPLETE_RUNS_AND_LOAD_PROFILES",
        "calibration_run_count": len(calibration_runs),
        "calibration_profile_count": len(calibration_profiles),
        "validation_run_count": len(run_summaries),
        "validation_profile_count": len({run["profile_id"] for run in run_summaries}),
        "validated_node_ids": sorted(node_ids or []),
        "metrics_by_node": metrics_by_node,
        "validation_runs": run_summaries,
        "verdict": "METRICS_ONLY_NO_AUTOMATIC_PASS_FAIL_OR_GENERAL_VALIDATION_CLAIM",
        "limitations": [
            "The tool checks declared split identifiers; it cannot prove that the physical runs or profiles are genuinely independent.",
            "Validation metrics apply only to the documented model, motor, mounting, cooling, load profiles, measured nodes and tested range.",
            "RMSE, MAE, bias, peak error and drift error are descriptive metrics; acceptance limits must be predeclared for the intended use.",
            "Prediction samples are interpreted as a Monte Carlo predictive distribution; their validity depends on the declared input distributions and model form.",
            "The interval point-coverage fraction is a diagnostic against the 2.5/97.5 percentiles, not an independently established confidence guarantee.",
            "Measurement uncertainty is combined with sampled prediction spread only where both are supplied; correlations between them are not inferred.",
            "Lag-1 residual correlation is descriptive and is not a formal residual-whiteness test.",
            "No real motor test, calibration, HIL, physical qualification or safety certification is implied by synthetic inputs or CI."
        ]
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        case = json.loads(args.input_json.read_text(encoding="utf-8"))
        result = evaluate_validation_case(case)
        rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.write_text(rendered, encoding="utf-8")
        else:
            print(rendered, end="")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
