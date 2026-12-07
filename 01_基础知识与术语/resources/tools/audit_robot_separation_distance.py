#!/usr/bin/env python3
"""Audit Annex L-style distance budgets and their uncertainty evidence.

This is a record-quality and arithmetic audit only. It does not calculate CAD
swept volumes, validate a safeguard, compute PL/SIL/PFH, or certify compliance.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Iterable, Mapping

DISTANCE_COLUMNS = {
    "scenario_id", "model_id", "model_mode", "stop_function",
    "approach_direction_id", "t0_definition", "tr_ms", "ts_ms",
    "sh_human_approach_mm", "sr_robot_reaction_mm", "ss_robot_stopping_mm",
    "intrusion_c_mm", "operator_position_uncertainty_zd_mm",
    "robot_position_uncertainty_zr_mm", "legacy_robot_stop_distance_additional_mm",
    "measured_available_separation_mm", "required_distance_expanded_uncertainty_mm",
    "available_distance_expanded_uncertainty_mm", "required_distance_coverage_factor", "available_distance_coverage_factor",
    "uncertainty_method", "stop_variability_upper_bound_basis", "data_basis",
    "safety_standard_reference", "sh_evidence_id", "sr_evidence_id",
    "ss_evidence_id", "c_evidence_id", "zd_evidence_id", "zr_evidence_id",
    "evidence_id", "configuration_id",
    "geometry_manifest_id", "review_status",
}
DISTANCE_TERMS = (
    "sh_human_approach_mm", "sr_robot_reaction_mm", "ss_robot_stopping_mm",
    "intrusion_c_mm", "operator_position_uncertainty_zd_mm",
    "robot_position_uncertainty_zr_mm",
)
VALID_BASIS = {"measured", "calculated-from-validated-inputs", "certified", "engineering-estimate", "synthetic", "tbd", ""}
INVALID = {"", "tbd", "unknown", "pending", "n/a", "none"}
UNCERTAINTY_COLUMNS = {
    "measurand_id", "source_id", "input_quantity", "standard_uncertainty_value",
    "input_unit", "sensitivity_coefficient", "distribution", "degrees_freedom",
    "correlation_status", "correlation_group", "uncertainty_model",
    "coverage_factor", "reported_expanded_uncertainty_mm", "calculation_evidence",
    "calibration_or_model_reference", "configuration_id",
}


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


def _is_unset(value: object) -> bool:
    value = _text(value).lower()
    return value in INVALID or value.startswith("tbd")


def _number(value: object, name: str, *, positive: bool = False) -> float:
    raw = _text(value)
    try:
        out = float(raw)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be numeric and non-TBD") from None
    if not math.isfinite(out) or (out <= 0 if positive else out < 0):
        raise ValueError(f"{name} must be finite and {'> 0' if positive else '>= 0'}")
    return out


def audit_distance_rows(rows: Iterable[Mapping[str, str]]) -> dict[str, object]:
    records = list(rows)
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    results: list[dict[str, object]] = []
    if not records:
        return {"ok": False, "row_count": 0, "results": [], "errors": [{"code": "EMPTY_DISTANCE_BUDGET", "scenario_id": "", "message": "No budget rows found"}], "warnings": []}
    missing = DISTANCE_COLUMNS - set(records[0].keys())
    if missing:
        return {"ok": False, "row_count": len(records), "results": [], "errors": [{"code": "MISSING_COLUMNS", "scenario_id": "", "message": f"Missing columns: {sorted(missing)}"}], "warnings": []}

    seen: set[tuple[str, str, str]] = set()
    for row in records:
        scenario = _text(row.get("scenario_id"))
        model = _text(row.get("model_id"))
        direction = _text(row.get("approach_direction_id"))
        key = (scenario, model, direction)
        if key in seen:
            errors.append({"code": "DUPLICATE_SCENARIO_MODEL_DIRECTION", "scenario_id": scenario, "message": "scenario/model/approach-direction key is duplicated"})
            continue
        seen.add(key)

        required_identity = (
            "scenario_id", "model_id", "stop_function", "approach_direction_id",
            "t0_definition", "safety_standard_reference", "evidence_id",
            "configuration_id", "geometry_manifest_id", "review_status",
            "stop_variability_upper_bound_basis", "uncertainty_method",
        )
        absent = [field for field in required_identity if _is_unset(row.get(field))]
        if absent:
            warnings.append({"code": "INCOMPLETE_TRACEABILITY", "scenario_id": scenario, "message": f"Missing/TBD references: {absent}"})
        if _text(row.get("model_mode")) not in {"annex_l_scalar_1d", "spatial_3d_external_analysis"}:
            errors.append({"code": "INVALID_MODEL_MODE", "scenario_id": scenario, "message": "model_mode must be annex_l_scalar_1d or spatial_3d_external_analysis"})
            continue
        basis = _text(row.get("data_basis")).lower()
        if basis not in VALID_BASIS:
            errors.append({"code": "INVALID_DATA_BASIS", "scenario_id": scenario, "message": f"Unsupported data_basis={basis}"})
            continue
        if basis in {"synthetic", "engineering-estimate", "tbd", ""}:
            warnings.append({"code": "NON_VALIDATED_DISTANCE_BASIS", "scenario_id": scenario, "message": f"data_basis={basis or 'empty'} is not a validated application result"})
        if _text(row.get("review_status")).lower() not in {"approved", "validated", "released"}:
            warnings.append({"code": "DISTANCE_MODEL_NOT_APPROVED", "scenario_id": scenario, "message": "distance model has not been approved/validated/released"})

        try:
            tr = _number(row.get("tr_ms"), "tr_ms")
            ts = _number(row.get("ts_ms"), "ts_ms")
            terms = {name: _number(row.get(name), name) for name in DISTANCE_TERMS}
            legacy = _number(row.get("legacy_robot_stop_distance_additional_mm"), "legacy_robot_stop_distance_additional_mm")
            available = _number(row.get("measured_available_separation_mm"), "measured_available_separation_mm")
            u_required = _number(row.get("required_distance_expanded_uncertainty_mm"), "required_distance_expanded_uncertainty_mm")
            u_available = _number(row.get("available_distance_expanded_uncertainty_mm"), "available_distance_expanded_uncertainty_mm")
            required_coverage = _number(row.get("required_distance_coverage_factor"), "required_distance_coverage_factor", positive=True)
            available_coverage = _number(row.get("available_distance_coverage_factor"), "available_distance_coverage_factor", positive=True)
        except ValueError as exc:
            errors.append({"code": "INVALID_OR_TBD_DISTANCE_VALUE", "scenario_id": scenario, "message": str(exc)})
            continue

        if legacy > 0:
            errors.append({"code": "POSSIBLE_DUPLICATE_STOP_DISTANCE", "scenario_id": scenario, "message": "legacy_robot_stop_distance_additional_mm must be zero; all robot motion must be allocated once to Sr or Ss"})
        required = sum(terms.values())
        required_upper = required + u_required
        available_lower = available - u_available
        margin = available_lower - required_upper
        if _is_unset(row.get("uncertainty_method")):
            warnings.append({"code": "UNCERTAINTY_METHOD_UNRESOLVED", "scenario_id": scenario, "message": "uncertainty method/evidence is unresolved"})
        if margin < 0:
            warnings.append({"code": "SEPARATION_BUDGET_MARGIN_NEGATIVE", "scenario_id": scenario, "message": "conservative available-distance lower bound is below required-distance upper bound; requires risk-control decision"})
        results.append({
            "scenario_id": scenario,
            "model_id": model,
            "approach_direction_id": direction,
            "reaction_time_ms": tr,
            "stopping_time_ms": ts,
            "required_distance_components_mm": terms,
            "required_distance_mm": required,
            "required_distance_upper_mm": required_upper,
            "available_separation_mm": available,
            "available_separation_lower_mm": available_lower,
            "required_distance_coverage_factor": required_coverage,
            "available_distance_coverage_factor": available_coverage,
            "decision_margin_mm": margin,
            "screening_within_budget": margin >= 0,
            "not_a_safety_release": True,
        })
    return {"ok": not errors, "row_count": len(records), "results": results, "errors": errors, "warnings": warnings}


def audit_uncertainty_rows(rows: Iterable[Mapping[str, str]]) -> dict[str, object]:
    records = list(rows)
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    if not records:
        return {"ok": False, "row_count": 0, "measurands": [], "errors": [{"code": "EMPTY_UNCERTAINTY_BUDGET", "measurand_id": "", "message": "No uncertainty rows found"}], "warnings": []}
    missing = UNCERTAINTY_COLUMNS - set(records[0].keys())
    if missing:
        return {"ok": False, "row_count": len(records), "measurands": [], "errors": [{"code": "MISSING_COLUMNS", "measurand_id": "", "message": f"Missing columns: {sorted(missing)}"}], "warnings": []}
    groups: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in records:
        measurand = _text(row.get("measurand_id"))
        source = _text(row.get("source_id"))
        if _is_unset(measurand) or _is_unset(source):
            warnings.append({"code": "UNCERTAINTY_TRACEABILITY_INCOMPLETE", "measurand_id": measurand, "message": "measurand_id/source_id is missing or TBD"})
            continue
        try:
            u = _number(row.get("standard_uncertainty_value"), "standard_uncertainty_value")
            sensitivity = float(_text(row.get("sensitivity_coefficient")))
            if not math.isfinite(sensitivity):
                raise ValueError("sensitivity_coefficient must be finite")
        except ValueError as exc:
            errors.append({"code": "INVALID_UNCERTAINTY_INPUT", "measurand_id": measurand, "message": str(exc)})
            continue
        groups[measurand].append({
            "source_id": source,
            "contribution_mm": abs(sensitivity) * u,
            "correlation_status": _text(row.get("correlation_status")).lower(),
            "uncertainty_model": _text(row.get("uncertainty_model")).lower(),
            "coverage_factor": row.get("coverage_factor"),
            "reported_expanded_uncertainty_mm": row.get("reported_expanded_uncertainty_mm"),
            "calculation_evidence": row.get("calculation_evidence"),
            "correlation_group": row.get("correlation_group"),
        })

    measurands: list[dict[str, object]] = []
    for name, items in sorted(groups.items()):
        models = {str(x["uncertainty_model"]) for x in items}
        correlations = {str(x["correlation_status"]) for x in items}
        if len(models) != 1:
            errors.append({"code": "MIXED_UNCERTAINTY_MODELS", "measurand_id": name, "message": "Rows for a measurand must use one uncertainty_model"})
            continue
        model = next(iter(models))
        if model == "linear_independent":
            if correlations != {"independent_verified"}:
                errors.append({"code": "CORRELATION_MODEL_REQUIRED", "measurand_id": name, "message": "RSS is allowed only when every input is explicitly independent_verified; correlated/unknown inputs need a covariance or Monte Carlo model"})
                continue
            try:
                factors = {_number(x["coverage_factor"], "coverage_factor", positive=True) for x in items}
                if len(factors) != 1:
                    raise ValueError("coverage_factor must be one consistent, positive value per measurand")
                k = next(iter(factors))
            except ValueError as exc:
                errors.append({"code": "INVALID_COVERAGE_FACTOR", "measurand_id": name, "message": str(exc)})
                continue
            uc = math.sqrt(sum(float(x["contribution_mm"]) ** 2 for x in items))
            expanded = k * uc
            measurands.append({"measurand_id": name, "model": model, "combined_standard_uncertainty_mm": uc, "coverage_factor": k, "expanded_uncertainty_mm": expanded, "source_count": len(items), "correlation_assumption": "all independent explicitly verified"})
        elif model in {"monte_carlo_external", "correlated_covariance_external"}:
            reported = {_text(x["reported_expanded_uncertainty_mm"]) for x in items}
            evidence = {_text(x["calculation_evidence"]) for x in items}
            if len(reported) != 1 or _is_unset(next(iter(reported))) or len(evidence) != 1 or _is_unset(next(iter(evidence))):
                errors.append({"code": "EXTERNAL_UNCERTAINTY_EVIDENCE_REQUIRED", "measurand_id": name, "message": "external Monte Carlo/covariance model requires a common reported expanded uncertainty and calculation_evidence"})
                continue
            try:
                value = _number(next(iter(reported)), "reported_expanded_uncertainty_mm")
            except ValueError as exc:
                errors.append({"code": "INVALID_EXTERNAL_UNCERTAINTY", "measurand_id": name, "message": str(exc)})
                continue
            measurands.append({"measurand_id": name, "model": model, "reported_expanded_uncertainty_mm": value, "source_count": len(items), "external_review_required": True})
        else:
            errors.append({"code": "UNKNOWN_UNCERTAINTY_MODEL", "measurand_id": name, "message": f"unsupported uncertainty_model={model}"})
    return {"ok": not errors, "row_count": len(records), "measurands": measurands, "errors": errors, "warnings": warnings}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("distance", "uncertainty"))
    parser.add_argument("csv_file", type=Path)
    args = parser.parse_args()
    rows = read_csv(args.csv_file)
    report = audit_distance_rows(rows) if args.mode == "distance" else audit_uncertainty_rows(rows)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
