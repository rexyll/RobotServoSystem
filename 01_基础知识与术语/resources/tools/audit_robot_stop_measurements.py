#!/usr/bin/env python3
"""Audit traceability and statistics planning for robot stop measurements.

The tool is an offline evidence-quality checker. It does not certify a stop
function, derive a safe distance, calculate PL/SIL/PFH, or replace a risk
assessment, calibrated measurement system, or independent safety review.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Iterable, Mapping

REQUIRED_COLUMNS = {
    "campaign_id", "scenario_id", "trial_id", "configuration_id",
    "robot_model", "robot_serial", "controller_firmware", "drive_firmware",
    "motion_program_hash", "stop_function", "stop_variant", "axis_id",
    "axis_required", "expected_required_axis_count", "t0_event_definition",
    "t0_clock_id", "t0_timestamp_ns", "t_mechanical_standstill_timestamp_ns",
    "measurement_device_id", "calibration_status", "uncertainty_time_ms",
    "uncertainty_distance_mm", "data_basis", "validity", "evidence_file",
    "raw_data_sha256",
}
VALID_BASIS = {"measured", "validated-measurement", "certified"}
VALIDITY = {"valid", "invalid", "not-reviewed"}
BLANKS = {"", "tbd", "unknown", "pending", "n/a", "none"}


def is_blank(value: object) -> bool:
    return str(value or "").strip().lower() in BLANKS or str(value or "").strip().lower().startswith("tbd")


def _number(value: object, field: str, *, integer: bool = False) -> float | int:
    raw = str(value or "").strip()
    if not raw or raw.lower() in BLANKS:
        raise ValueError(f"{field} is blank/TBD")
    try:
        parsed = int(raw) if integer else float(raw)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be {'an integer' if integer else 'numeric'}") from None
    if not math.isfinite(float(parsed)):
        raise ValueError(f"{field} must be finite")
    return parsed


def minimum_independent_trials_for_tolerance(coverage: float, confidence: float) -> int:
    """Smallest n so max(X1..Xn) is >= population coverage p with confidence gamma.

    Assumes independent, identically distributed, representative observations
    from one fixed condition. This is statistical planning math, not a
    standards-prescribed robot stop-test minimum.
    """
    if not 0.0 < coverage < 1.0:
        raise ValueError("coverage must be strictly between 0 and 1")
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be strictly between 0 and 1")
    return math.ceil(math.log(1.0 - confidence) / math.log(coverage))


def confidence_of_sample_maximum(sample_count: int, coverage: float) -> float:
    """Distribution-free confidence that sample maximum covers population p."""
    if sample_count < 1:
        raise ValueError("sample_count must be >= 1")
    if not 0.0 < coverage < 1.0:
        raise ValueError("coverage must be strictly between 0 and 1")
    return 1.0 - coverage ** sample_count


def audit_measurement_rows(
    rows: Iterable[Mapping[str, str]],
    *,
    coverage_target: float = 0.95,
    confidence_target: float = 0.95,
) -> dict[str, object]:
    materialized = list(rows)
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    parsed_rows: list[dict[str, object]] = []

    def add(target: list[dict[str, str]], code: str, row: Mapping[str, str], message: str) -> None:
        target.append({
            "code": code,
            "trial_id": str(row.get("trial_id", "")),
            "axis_id": str(row.get("axis_id", "")),
            "message": message,
        })

    if not materialized:
        return {
            "ok": False, "row_count": 0, "trial_results": [], "scenario_summary": [],
            "errors": [{"code": "EMPTY_MEASUREMENT_FILE", "trial_id": "", "axis_id": "", "message": "No measurement records found"}],
            "warnings": [],
        }
    missing = REQUIRED_COLUMNS - set(materialized[0].keys())
    if missing:
        return {
            "ok": False, "row_count": len(materialized), "trial_results": [], "scenario_summary": [],
            "errors": [{"code": "MISSING_COLUMNS", "trial_id": "", "axis_id": "", "message": f"Missing columns: {sorted(missing)}"}],
            "warnings": [],
        }
    if not 0.0 < coverage_target < 1.0 or not 0.0 < confidence_target < 1.0:
        return {
            "ok": False, "row_count": len(materialized), "trial_results": [], "scenario_summary": [],
            "errors": [{"code": "INVALID_STATISTICAL_TARGET", "trial_id": "", "axis_id": "", "message": "coverage_target and confidence_target must both be between 0 and 1"}],
            "warnings": [],
        }

    seen: set[tuple[str, str, str, str]] = set()
    for row in materialized:
        identity_fields = (
            "campaign_id", "scenario_id", "trial_id", "configuration_id",
            "robot_model", "robot_serial", "controller_firmware", "drive_firmware",
            "motion_program_hash", "stop_function", "stop_variant", "axis_id",
            "t0_event_definition", "t0_clock_id",
        )
        absent = [field for field in identity_fields if is_blank(row.get(field))]
        if absent:
            add(warnings, "MISSING_CONFIGURATION_OR_EVENT_TRACE", row, f"Missing configuration/event identity: {absent}")
        key = (
            str(row.get("campaign_id", "")), str(row.get("scenario_id", "")),
            str(row.get("trial_id", "")), str(row.get("axis_id", "")),
        )
        if key in seen:
            add(errors, "DUPLICATE_TRIAL_AXIS", row, "campaign/scenario/trial/axis key is duplicated")
            continue
        seen.add(key)

        validity = str(row.get("validity", "")).strip().lower()
        if validity not in VALIDITY:
            add(errors, "INVALID_VALIDITY_STATE", row, "validity must be valid, invalid or not-reviewed")
            continue
        if validity == "invalid":
            add(warnings, "INVALID_TRIAL_RETAINED", row, "trial is marked invalid; retain raw data and the assignable-cause explanation, but exclude it from statistics")
            continue
        if validity == "not-reviewed":
            add(warnings, "TRIAL_NOT_REVIEWED", row, "trial is not reviewed and cannot enter accepted statistical results")
            continue

        basis = str(row.get("data_basis", "")).strip().lower()
        if basis not in VALID_BASIS:
            add(warnings, "NON_MEASURED_DATA_BASIS", row, f"data_basis={basis or 'empty'} is not a verified hardware measurement basis")
            continue
        if str(row.get("axis_required", "")).strip().lower() not in {"yes", "no"}:
            add(errors, "INVALID_AXIS_REQUIRED", row, "axis_required must be yes or no")
            continue
        try:
            expected_axes = _number(row.get("expected_required_axis_count"), "expected_required_axis_count", integer=True)
            if expected_axes < 1:
                raise ValueError("expected_required_axis_count must be >= 1")
            t0 = _number(row.get("t0_timestamp_ns"), "t0_timestamp_ns", integer=True)
            tstop = _number(row.get("t_mechanical_standstill_timestamp_ns"), "t_mechanical_standstill_timestamp_ns", integer=True)
            if tstop < t0:
                raise ValueError("mechanical standstill timestamp precedes t0")
            stop_ms = (int(tstop) - int(t0)) / 1_000_000.0
            uncertainty_t = _number(row.get("uncertainty_time_ms"), "uncertainty_time_ms")
            uncertainty_d = _number(row.get("uncertainty_distance_mm"), "uncertainty_distance_mm")
            if uncertainty_t < 0 or uncertainty_d < 0:
                raise ValueError("measurement uncertainties must be >= 0")
        except ValueError as exc:
            add(errors, "INVALID_TIME_OR_UNCERTAINTY", row, str(exc))
            continue

        if is_blank(row.get("measurement_device_id")):
            add(warnings, "MISSING_MEASUREMENT_DEVICE", row, "measurement_device_id is required")
        if str(row.get("calibration_status", "")).strip().lower() != "valid":
            add(warnings, "CALIBRATION_NOT_VALID", row, "measurement device calibration status is not valid")
        for field in ("evidence_file", "raw_data_sha256"):
            if is_blank(row.get(field)):
                add(warnings, "MISSING_RAW_EVIDENCE", row, f"{field} is empty/TBD")
        if is_blank(row.get("t_sto_active_timestamp_ns")):
            add(warnings, "STO_TIMESTAMP_NOT_RECORDED", row, "STO activation is a separate endpoint and has not been recorded")
        else:
            try:
                t_sto = _number(row.get("t_sto_active_timestamp_ns"), "t_sto_active_timestamp_ns", integer=True)
                if t_sto < t0:
                    add(errors, "STO_PRECEDES_T0", row, "STO activation timestamp precedes t0")
                    continue
            except ValueError as exc:
                add(errors, "INVALID_STO_TIMESTAMP", row, str(exc))
                continue

        if str(row.get("axis_required", "")).strip().lower() == "yes":
            group = (
                str(row.get("campaign_id", "")), str(row.get("scenario_id", "")),
                str(row.get("trial_id", "")), str(row.get("stop_function", "")),
            )
            parsed_rows.append({
                "group": group,
                "axis_id": str(row.get("axis_id", "")),
                "expected_axes": int(expected_axes),
                "stop_time_ms": stop_ms,
                "uncertainty_time_ms": float(uncertainty_t),
                "uncertainty_distance_mm": float(uncertainty_d),
                "tcp_distance_mm": row.get("stop_distance_tcp_path_mm", ""),
                "hazard_direction_distance_mm": row.get("stop_distance_hazard_direction_mm", ""),
                "envelope_distance_mm": row.get("stop_envelope_mm", ""),
            })

    grouped: dict[tuple[str, str, str, str], list[dict[str, object]]] = defaultdict(list)
    for item in parsed_rows:
        grouped[item["group"]].append(item)

    trial_results: list[dict[str, object]] = []
    scenario_trials: dict[tuple[str, str, str], list[dict[str, object]]] = defaultdict(list)
    for group, items in sorted(grouped.items()):
        axes = {str(item["axis_id"]) for item in items}
        expected = {int(item["expected_axes"]) for item in items}
        if len(expected) != 1:
            errors.append({"code": "INCONSISTENT_EXPECTED_AXIS_COUNT", "trial_id": group[2], "axis_id": "", "message": "rows for a trial disagree on expected_required_axis_count"})
        expected_count = next(iter(expected)) if len(expected) == 1 else None
        if expected_count is not None and len(axes) != expected_count:
            errors.append({"code": "REQUIRED_AXIS_COVERAGE_MISMATCH", "trial_id": group[2], "axis_id": "", "message": f"recorded required axes={len(axes)}, expected={expected_count}"})
        worst_time = max(float(item["stop_time_ms"]) for item in items)
        max_time_uncertainty = max(float(item["uncertainty_time_ms"]) for item in items)
        result = {
            "campaign_id": group[0], "scenario_id": group[1], "trial_id": group[2],
            "stop_function": group[3], "required_axis_count_recorded": len(axes),
            "expected_required_axis_count": expected_count,
            "latest_required_axis_stop_time_ms": worst_time,
            "time_uncertainty_max_ms": max_time_uncertainty,
            "empirical_max_plus_uncertainty_screen_ms": worst_time + max_time_uncertainty,
            "note": "max plus stated uncertainty is a conservative screening value only; it is not a population tolerance bound or safety certification",
        }
        trial_results.append(result)
        scenario_trials[(group[0], group[1], group[3])].append(result)

    scenario_summary: list[dict[str, object]] = []
    required_n = minimum_independent_trials_for_tolerance(coverage_target, confidence_target)
    for (campaign, scenario, stop_function), trials in sorted(scenario_trials.items()):
        times = [float(t["latest_required_axis_stop_time_ms"]) for t in trials]
        n = len(times)
        confidence = confidence_of_sample_maximum(n, coverage_target)
        summary = {
            "campaign_id": campaign, "scenario_id": scenario, "stop_function": stop_function,
            "independent_trial_count": n,
            "latest_required_axis_stop_time_max_ms": max(times),
            "mean_ms": sum(times) / n,
            "minimum_ms": min(times),
            "sample_maximum_confidence_for_target_coverage": confidence,
            "target_population_coverage": coverage_target,
            "target_confidence": confidence_target,
            "illustrative_minimum_independent_trials": required_n,
            "sample_count_meets_distribution_free_planning_target": n >= required_n,
            "caution": "only applies to independent representative observations from this fixed scenario; not a normative minimum or cross-scenario validation",
        }
        if n < required_n:
            warnings.append({
                "code": "SAMPLE_COUNT_BELOW_PLANNING_TARGET", "trial_id": "", "axis_id": "",
                "message": f"{campaign}/{scenario}/{stop_function}: {n} independent trials; {required_n} would be required under the selected distribution-free coverage/confidence assumptions",
            })
        scenario_summary.append(summary)

    return {
        "ok": not errors,
        "row_count": len(materialized),
        "accepted_axis_rows": len(parsed_rows),
        "trial_results": trial_results,
        "scenario_summary": scenario_summary,
        "errors": errors,
        "warnings": warnings,
        "statistical_method": {
            "name": "one-sided distribution-free upper tolerance bound using sample maximum",
            "formula": "confidence = 1 - coverage**n; n = ceil(log(1-confidence)/log(coverage))",
            "assumptions": ["independent observations", "identically distributed observations", "one fixed and representative scenario", "no unmodeled configuration drift"],
            "not_a_standards_requirement": True,
        },
    }


def audit_csv(path: Path, coverage: float, confidence: float) -> dict[str, object]:
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    return audit_measurement_rows(rows, coverage_target=coverage, confidence_target=confidence)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path)
    parser.add_argument("--coverage", type=float, default=0.95)
    parser.add_argument("--confidence", type=float, default=0.95)
    parser.add_argument("--strict-warnings", action="store_true")
    args = parser.parse_args()
    report = audit_csv(args.csv_file, args.coverage, args.confidence)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report.get("ok", False):
        return 2
    if args.strict_warnings and report.get("warnings"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
