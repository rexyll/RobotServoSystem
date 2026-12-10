#!/usr/bin/env python3
"""GUM-style uncertainty propagation for a scalar measurand with correlations."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


EVALUATION_TYPES = {"A", "B"}
DISTRIBUTIONS = {"normal", "rectangular", "triangular", "student_t", "other"}


def _number(value, name, *, minimum=None, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f"{name} must be a finite JSON number")
    value = float(value)
    if positive and value <= 0:
        raise ValueError(f"{name} must be > 0")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    return value


def _symmetric_eigenvalues(matrix):
    a = [row[:] for row in matrix]
    n = len(a)
    if n <= 1:
        return [a[0][0]] if n else []
    for _ in range(max(1, 100 * n * n)):
        p, q, largest = 0, 1, 0.0
        for i in range(n):
            for j in range(i + 1, n):
                if abs(a[i][j]) > largest:
                    p, q, largest = i, j, abs(a[i][j])
        if largest < 1e-13:
            break
        apq = a[p][q]
        tau = (a[q][q] - a[p][p]) / (2.0 * apq)
        t = (1.0 if tau >= 0 else -1.0) / (abs(tau) + math.sqrt(1.0 + tau * tau))
        cosine = 1.0 / math.sqrt(1.0 + t * t)
        sine = t * cosine
        app, aqq = a[p][p], a[q][q]
        a[p][p] = app - t * apq
        a[q][q] = aqq + t * apq
        a[p][q] = a[q][p] = 0.0
        for k in range(n):
            if k != p and k != q:
                akp, akq = a[k][p], a[k][q]
                a[k][p] = a[p][k] = cosine * akp - sine * akq
                a[k][q] = a[q][k] = sine * akp + cosine * akq
    return [a[i][i] for i in range(n)]


def calculate_uncertainty(case: dict) -> dict:
    if not isinstance(case, dict):
        raise ValueError("input must be one JSON object")
    if case.get("evidence_type") not in {
        "synthetic_calculation", "manufacturer_documentation", "measured",
        "estimated", "identified"
    }:
        raise ValueError("evidence_type must identify the evidence class")
    measurand = case.get("measurand")
    unit = case.get("unit")
    if not isinstance(measurand, str) or not measurand.strip():
        raise ValueError("measurand must be a non-empty string")
    if not isinstance(unit, str) or not unit.strip():
        raise ValueError("unit must be a non-empty string")

    components = case.get("components")
    if not isinstance(components, list) or not components:
        raise ValueError("components must be a non-empty array")
    ids = []
    normalized = []
    for index, component in enumerate(components):
        if not isinstance(component, dict):
            raise ValueError(f"components[{index}] must be an object")
        component_id = component.get("id")
        if not isinstance(component_id, str) or not component_id.strip() or component_id in ids:
            raise ValueError("component ids must be unique non-empty strings")
        evaluation = component.get("evaluation_type")
        if evaluation not in EVALUATION_TYPES:
            raise ValueError(f"component {component_id} evaluation_type must be A or B")
        distribution = component.get("distribution")
        if distribution not in DISTRIBUTIONS:
            raise ValueError(f"component {component_id} distribution is invalid")
        input_unit = component.get("input_unit")
        if not isinstance(input_unit, str) or not input_unit.strip():
            raise ValueError(f"component {component_id} input_unit must be non-empty")
        sensitivity = _number(component.get("sensitivity_coefficient"), f"{component_id}.sensitivity_coefficient")
        standard_uncertainty = _number(component.get("standard_uncertainty"), f"{component_id}.standard_uncertainty", minimum=0.0)
        dof = component.get("degrees_of_freedom")
        if dof is not None:
            dof = _number(dof, f"{component_id}.degrees_of_freedom", positive=True)
        ids.append(component_id)
        normalized.append({
            "id": component_id, "evaluation_type": evaluation, "distribution": distribution,
            "input_unit": input_unit, "sensitivity_coefficient": sensitivity,
            "standard_uncertainty": standard_uncertainty, "degrees_of_freedom": dof,
            "standard_uncertainty_contribution": sensitivity * standard_uncertainty,
            "source_ref": component.get("source_ref"),
            "notes": component.get("notes")
        })

    positions = {component_id: index for index, component_id in enumerate(ids)}
    correlation_matrix = [[1.0 if i == j else 0.0 for j in range(len(ids))] for i in range(len(ids))]
    seen_pairs = set()
    correlations = case.get("correlations", [])
    if not isinstance(correlations, list):
        raise ValueError("correlations must be an array")
    for pair in correlations:
        if not isinstance(pair, dict):
            raise ValueError("each correlation entry must be an object")
        first, second = pair.get("component_a"), pair.get("component_b")
        if first not in positions or second not in positions or first == second:
            raise ValueError("correlation entries must reference two different known component ids")
        canonical = tuple(sorted((first, second)))
        if canonical in seen_pairs:
            raise ValueError(f"duplicate correlation pair: {canonical}")
        rho = _number(pair.get("correlation_coefficient"), "correlation_coefficient")
        if rho < -1.0 or rho > 1.0:
            raise ValueError("correlation_coefficient must be between -1 and 1")
        seen_pairs.add(canonical)
        i, j = positions[first], positions[second]
        correlation_matrix[i][j] = rho
        correlation_matrix[j][i] = rho

    eigenvalues = _symmetric_eigenvalues(correlation_matrix)
    if eigenvalues and min(eigenvalues) < -1e-10:
        raise ValueError("correlation matrix must be positive semidefinite")

    variance = 0.0
    for i, left in enumerate(normalized):
        ci_ui = left["standard_uncertainty_contribution"]
        variance += ci_ui * ci_ui
        for j in range(i + 1, len(normalized)):
            right = normalized[j]
            cj_uj = right["standard_uncertainty_contribution"]
            variance += 2.0 * correlation_matrix[i][j] * ci_ui * cj_uj
    if variance < -1e-12:
        raise ValueError("combined uncertainty variance is negative; check correlation inputs")
    combined = math.sqrt(max(0.0, variance))

    coverage_factor = case.get("coverage_factor")
    expanded = None
    if coverage_factor is not None:
        coverage_factor = _number(coverage_factor, "coverage_factor", positive=True)
        expanded = coverage_factor * combined

    measurement_result = case.get("measurement_result")
    relative = None
    if measurement_result is not None:
        measurement_result = _number(measurement_result, "measurement_result")
        if measurement_result != 0:
            relative = combined / abs(measurement_result)

    return {
        "case_id": case.get("case_id", "UNNAMED"),
        "measurand": measurand,
        "unit": unit,
        "evidence_type": case["evidence_type"],
        "combination_method": "FIRST_ORDER_GUM_LAW_OF_PROPAGATION_WITH_COVARIANCE",
        "uncertainty_component_count": len(normalized),
        "uncertainty_components": normalized,
        "correlation_matrix_component_order": ids,
        "correlation_matrix": correlation_matrix,
        "correlation_matrix_minimum_eigenvalue": min(eigenvalues) if eigenvalues else None,
        "combined_standard_uncertainty": combined,
        "relative_combined_standard_uncertainty": relative,
        "coverage_factor": coverage_factor,
        "expanded_uncertainty": expanded,
        "expanded_uncertainty_unit": unit if expanded is not None else None,
        "coverage_interpretation": (
            "Coverage probability is not inferred. A stated k only gives U=k*uc; "
            "the probability interpretation requires justified distribution and degrees-of-freedom assumptions."
            if expanded is not None else
            "No expanded uncertainty requested; report combined standard uncertainty only."
        ),
        "verdict": "UNCERTAINTY_BUDGET_ONLY_NOT_SENSOR_CALIBRATION_OR_TEST_ACCEPTANCE"
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        case = json.loads(args.input_json.read_text(encoding="utf-8"))
        result = calculate_uncertainty(case)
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
