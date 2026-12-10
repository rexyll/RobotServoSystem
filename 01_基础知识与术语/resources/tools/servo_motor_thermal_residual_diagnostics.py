#!/usr/bin/env python3
"""Descriptive residual diagnostics for held-out servo thermal validation runs."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from statistics import mean, stdev


EVIDENCE_TYPES = {"synthetic_calculation", "manufacturer_documentation", "measured", "estimated", "identified"}


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f"{name} must be a finite JSON number")
    return float(value)


def _correlation(left, right):
    if len(left) != len(right) or len(left) < 2:
        return None
    ml, mr = mean(left), mean(right)
    numerator = sum((a - ml) * (b - mr) for a, b in zip(left, right))
    denominator = math.sqrt(
        sum((a - ml) ** 2 for a in left) * sum((b - mr) ** 2 for b in right)
    )
    return numerator / denominator if denominator > 0 else None


def _trend_slope(x, y):
    if len(x) < 2:
        return None
    mx, my = mean(x), mean(y)
    denominator = sum((value - mx) ** 2 for value in x)
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / denominator if denominator > 0 else None


def _runs_test(values):
    signs = [1 if value > 0 else -1 for value in values if value != 0]
    n_positive = sum(sign > 0 for sign in signs)
    n_negative = len(signs) - n_positive
    runs = 1 + sum(signs[i] != signs[i - 1] for i in range(1, len(signs))) if signs else 0
    total = len(signs)
    if n_positive == 0 or n_negative == 0 or total < 2:
        return {
            "positive_count": n_positive, "negative_count": n_negative,
            "run_count": runs, "expected_run_count": None, "z_score": None,
            "two_sided_p_value_normal_approximation": None,
            "interpretation": "not_estimable_one_sign_or_no_nonzero_residuals"
        }
    expected = 1.0 + 2.0 * n_positive * n_negative / total
    variance = (
        2.0 * n_positive * n_negative * (2.0 * n_positive * n_negative - total)
        / (total * total * (total - 1))
    )
    if variance <= 0:
        z_score = None
        p_value = None
        interpretation = "not_estimable_degenerate_sign_sequence"
    elif min(n_positive, n_negative) < 10:
        z_score = (runs - expected) / math.sqrt(variance)
        p_value = None
        interpretation = "descriptive_only_small_sign_count_normal_approximation_suppressed"
    else:
        z_score = (runs - expected) / math.sqrt(variance)
        corrected = max(0.0, abs(z_score) - 0.5)
        p_value = math.erfc(corrected / math.sqrt(2.0))
        interpretation = "approximate_two_sided_runs_test_not_a_model_acceptance_test"
    return {
        "positive_count": n_positive, "negative_count": n_negative,
        "run_count": runs, "expected_run_count": expected,
        "z_score": z_score, "two_sided_p_value_normal_approximation": p_value,
        "interpretation": interpretation
    }


def _quantile_bins(records, factor_id, bin_count):
    ordered = sorted(records, key=lambda row: row["factor_values"][factor_id])
    groups = [[] for _ in range(min(bin_count, len(ordered)))]
    for index, row in enumerate(ordered):
        group_index = min(len(groups) - 1, index * len(groups) // len(ordered))
        groups[group_index].append(row)
    result = []
    for index, group in enumerate(groups):
        residuals = [row["residual_c"] for row in group]
        factor_values = [row["factor_values"][factor_id] for row in group]
        result.append({
            "equal_count_bin": index,
            "sample_count": len(group),
            "factor_min": min(factor_values),
            "factor_mean": mean(factor_values),
            "factor_max": max(factor_values),
            "mean_residual_c": mean(residuals),
            "residual_standard_deviation_c": stdev(residuals) if len(residuals) > 1 else 0.0,
            "rmse_c": math.sqrt(mean(value * value for value in residuals)),
            "mean_absolute_residual_c": mean(abs(value) for value in residuals)
        })
    return result


def _diagnose_group(records, run_id, profile_id, node_id, factor_ids, bin_count, max_lag):
    records = sorted(records, key=lambda row: row["time_s"])
    times = [row["time_s"] for row in records]
    residuals = [row["residual_c"] for row in records]
    absolute = [abs(value) for value in residuals]
    denominator = sum(value * value for value in residuals)
    dw = (
        sum((residuals[i] - residuals[i - 1]) ** 2 for i in range(1, len(residuals))) / denominator
        if denominator > 0 else None
    )
    lag_correlations = {}
    for lag in range(1, min(max_lag, len(residuals) - 1) + 1):
        lag_correlations[str(lag)] = _correlation(residuals[:-lag], residuals[lag:])
    factor_diagnostics = {}
    for factor_id in factor_ids:
        rows_with_factor = [row for row in records if factor_id in row["factor_values"]]
        if len(rows_with_factor) >= 2:
            factor_values = [row["factor_values"][factor_id] for row in rows_with_factor]
            factor_residuals = [row["residual_c"] for row in rows_with_factor]
            factor_diagnostics[factor_id] = {
                "sample_count": len(rows_with_factor),
                "factor_residual_correlation": _correlation(factor_values, factor_residuals),
                "absolute_residual_factor_correlation": _correlation(factor_values, [abs(x) for x in factor_residuals]),
                "equal_count_bins": _quantile_bins(rows_with_factor, factor_id, bin_count)
            }
    return {
        "run_id": run_id, "profile_id": profile_id, "node_id": node_id,
        "sample_count": len(residuals),
        "residual_definition": "predicted_minus_measured_c",
        "bias_c": mean(residuals),
        "mae_c": mean(absolute),
        "rmse_c": math.sqrt(mean(value * value for value in residuals)),
        "residual_sample_standard_deviation_c": stdev(residuals) if len(residuals) > 1 else 0.0,
        "maximum_absolute_residual_c": max(absolute),
        "residual_trend_slope_c_per_s": _trend_slope(times, residuals),
        "durbin_watson_descriptive_statistic": dw,
        "lag_autocorrelation": lag_correlations,
        "sign_runs_test": _runs_test(residuals),
        "factor_diagnostics": factor_diagnostics,
        "interpretation_note": "Descriptive diagnostics only; inspect residual-versus-time and residual-versus-factor plots before drawing conclusions."
    }


def diagnose_thermal_residuals(case: dict) -> dict:
    if not isinstance(case, dict):
        raise ValueError("input must be one JSON object")
    if case.get("evidence_type") not in EVIDENCE_TYPES:
        raise ValueError("evidence_type must identify the evidence class")
    case_id = case.get("case_id")
    if not isinstance(case_id, str) or not case_id.strip():
        raise ValueError("case_id must be a non-empty string")
    factor_ids = case.get("diagnostic_factor_ids", [])
    if not isinstance(factor_ids, list) or any(not isinstance(x, str) or not x for x in factor_ids):
        raise ValueError("diagnostic_factor_ids must be an array of non-empty strings")
    if len(set(factor_ids)) != len(factor_ids):
        raise ValueError("diagnostic_factor_ids must be unique")
    bin_count = case.get("equal_count_bin_count", 4)
    if isinstance(bin_count, bool) or not isinstance(bin_count, int) or not 2 <= bin_count <= 10:
        raise ValueError("equal_count_bin_count must be an integer from 2 through 10")
    max_lag = case.get("maximum_autocorrelation_lag", 5)
    if isinstance(max_lag, bool) or not isinstance(max_lag, int) or max_lag < 1 or max_lag > 20:
        raise ValueError("maximum_autocorrelation_lag must be an integer from 1 through 20")
    runs = case.get("validation_runs")
    if not isinstance(runs, list) or not runs:
        raise ValueError("validation_runs must be a non-empty array")

    seen_run_ids = set()
    result_groups = []
    node_ids = None
    total_records = 0
    for run_index, run in enumerate(runs):
        if not isinstance(run, dict):
            raise ValueError(f"validation_runs[{run_index}] must be an object")
        run_id, profile_id = run.get("run_id"), run.get("profile_id")
        if not isinstance(run_id, str) or not run_id or run_id in seen_run_ids:
            raise ValueError("validation run ids must be unique non-empty strings")
        if not isinstance(profile_id, str) or not profile_id:
            raise ValueError(f"validation run {run_id} requires profile_id")
        if run.get("run_status") != "complete":
            raise ValueError(f"validation run {run_id} must have run_status='complete'")
        seen_run_ids.add(run_id)
        records = run.get("records")
        if not isinstance(records, list) or len(records) < 3:
            raise ValueError(f"validation run {run_id} requires at least three residual records")
        grouped = {}
        last_time_by_node = {}
        for index, record in enumerate(records):
            prefix = f"{run_id}.records[{index}]"
            if not isinstance(record, dict):
                raise ValueError(f"{prefix} must be an object")
            time_s = _number(record.get("time_s"), f"{prefix}.time_s")
            measured = record.get("measured_temperature_c")
            predicted = record.get("predicted_temperature_c")
            if not isinstance(measured, dict) or not isinstance(predicted, dict) or not measured:
                raise ValueError(f"{prefix} measured/predicted temperatures must be non-empty objects")
            if set(measured) != set(predicted):
                raise ValueError(f"{prefix} measured and predicted node ids must match")
            if node_ids is None:
                node_ids = set(measured)
            if set(measured) != node_ids:
                raise ValueError("all residual records must use the same node set")
            factors = record.get("operating_conditions", {})
            if not isinstance(factors, dict):
                raise ValueError(f"{prefix}.operating_conditions must be an object")
            factor_values = {}
            for factor_id in factor_ids:
                if factor_id in factors:
                    factor_values[factor_id] = _number(factors[factor_id], f"{prefix}.operating_conditions.{factor_id}")
            for node_id in sorted(node_ids):
                if node_id in last_time_by_node and time_s <= last_time_by_node[node_id]:
                    raise ValueError(f"{run_id}/{node_id} time_s values must be strictly increasing")
                last_time_by_node[node_id] = time_s
                measured_value = _number(measured[node_id], f"{prefix}.measured.{node_id}")
                predicted_value = _number(predicted[node_id], f"{prefix}.predicted.{node_id}")
                grouped.setdefault(node_id, []).append({
                    "time_s": time_s, "residual_c": predicted_value - measured_value,
                    "factor_values": factor_values
                })
                total_records += 1
        for node_id, node_records in grouped.items():
            result_groups.append(_diagnose_group(
                node_records, run_id, profile_id, node_id, factor_ids, bin_count, max_lag
            ))

    return {
        "case_id": case_id,
        "evidence_type": case["evidence_type"],
        "method": "HELD_OUT_THERMAL_MODEL_RESIDUAL_DIAGNOSTICS",
        "run_count": len(seen_run_ids),
        "profile_count": len({run["profile_id"] for run in runs}),
        "total_node_observation_count": total_records,
        "diagnostics_by_run_and_node": result_groups,
        "verdict": "DESCRIPTIVE_DIAGNOSTICS_ONLY_NO_AUTOMATIC_MODEL_ACCEPTANCE",
        "limitations": [
            "Residuals are defined here as predicted minus measured, opposite to some statistical references; retain the sign convention when comparing tools.",
            "Each run/node time series is analyzed separately; no lag statistic is calculated across a run boundary.",
            "Autocorrelations, Durbin-Watson and sign-runs statistics are screening summaries, not a complete residual-whiteness or stationarity test.",
            "The runs-test p-value uses a normal approximation only when each sign count is at least ten; it is not a model acceptance test.",
            "Equal-count factor bins are exploratory summaries; they are not fixed physical operating intervals or hypothesis tests.",
            "No residual-normality test, heteroscedasticity test with formal significance, model correction, calibration, HIL or physical test is performed.",
            "Synthetic residuals demonstrate software behavior only and cannot establish a real thermal model's adequacy."
        ]
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        case = json.loads(args.input_json.read_text(encoding="utf-8"))
        result = diagnose_thermal_residuals(case)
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
