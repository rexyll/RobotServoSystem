#!/usr/bin/env python3
"""Local thermal-parameter sensitivity, practical identifiability and test-space coverage."""
from __future__ import annotations

import argparse
import copy
import json
import math
from pathlib import Path
from statistics import mean


try:
    from servo_motor_lptn import calculate_lptn_case
    from servo_motor_thermal_model import calculate_thermal_case
except ImportError:
    from .servo_motor_lptn import calculate_lptn_case
    from .servo_motor_thermal_model import calculate_thermal_case


EVIDENCE_TYPES = {"synthetic_calculation", "manufacturer_documentation", "measured", "estimated", "identified"}


def _number(value, name, *, minimum=None, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f"{name} must be a finite JSON number")
    value = float(value)
    if positive and value <= 0:
        raise ValueError(f"{name} must be > 0")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    return value


def _jacobi_eigenvalues(matrix):
    a = [row[:] for row in matrix]
    n = len(a)
    if n == 0:
        return []
    if n == 1:
        return [a[0][0]]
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
        c = 1.0 / math.sqrt(1.0 + t * t)
        s = t * c
        app, aqq = a[p][p], a[q][q]
        a[p][p] = app - t * apq
        a[q][q] = aqq + t * apq
        a[p][q] = a[q][p] = 0.0
        for k in range(n):
            if k != p and k != q:
                akp, akq = a[k][p], a[k][q]
                a[k][p] = a[p][k] = c * akp - s * akq
                a[k][q] = a[q][k] = s * akp + c * akq
    return [a[i][i] for i in range(n)]


def _target_supported(model_type, target):
    kind, field = target.get("kind"), target.get("field")
    if model_type == "single_node_winding":
        if kind == "case_parameter":
            return field in {
                "ambient_temperature_c", "initial_winding_temperature_c", "reference_temperature_c",
                "copper_temperature_coefficient_per_c", "thermal_resistance_winding_to_ambient_k_per_w",
                "thermal_capacitance_winding_equivalent_j_per_k"
            }
        if kind == "loss_segment":
            return field in {"copper_loss_ref_w", "other_loss_w"}
    if model_type == "multi_node_lptn":
        if kind == "case_parameter":
            return field == "ambient_temperature_c"
        if kind == "node_parameter":
            return field in {"heat_capacity_j_per_k", "initial_temperature_c"}
        if kind == "edge_parameter":
            return field == "thermal_resistance_k_per_w"
        if kind == "loss_component_power":
            return field == "power_w"
    return False


def _find_one(items, predicate, label):
    found = [item for item in items if predicate(item)]
    if len(found) != 1:
        raise ValueError(f"parameter target {label} must resolve to exactly one model input")
    return found[0]


def _apply_target(model_case, model_type, target, value):
    if not _target_supported(model_type, target):
        raise ValueError(f"unsupported parameter target for {model_type}: {target}")
    kind, field = target["kind"], target["field"]
    if kind == "case_parameter":
        model_case[field] = value
    elif kind == "node_parameter":
        node = _find_one(model_case.get("nodes", []), lambda x: x.get("id") == target.get("node_id"), target.get("node_id"))
        node[field] = value
    elif kind == "edge_parameter":
        edge = _find_one(model_case.get("edges", []), lambda x: x.get("id") == target.get("edge_id"), target.get("edge_id"))
        edge[field] = value
    elif kind == "loss_component_power":
        segment = _find_one(model_case.get("loss_segments", []), lambda x: x.get("segment") == target.get("segment"), target.get("segment"))
        component = _find_one(segment.get("loss_components", []), lambda x: x.get("component") == target.get("component"), target.get("component"))
        component[field] = value
    else:
        segment = _find_one(model_case.get("loss_segments", []), lambda x: x.get("segment") == target.get("segment"), target.get("segment"))
        segment[field] = value


def _extract_observables(model_type, result):
    values = {}
    if model_type == "single_node_winding":
        for item in result["temperature_trace_final_cycle"]:
            values[f"{item['segment']}/winding"] = item["winding_temperature_end_c"]
    else:
        for item in result["temperature_trace_final_cycle"]:
            for node_id, temperature in item["temperature_end_c"].items():
                values[f"{item['segment']}/{node_id}"] = temperature
    return values


def _column_correlation(matrix, left_index, right_index):
    left = [row[left_index] for row in matrix]
    right = [row[right_index] for row in matrix]
    ml, mr = mean(left), mean(right)
    numerator = sum((a - ml) * (b - mr) for a, b in zip(left, right))
    denominator = math.sqrt(
        sum((a - ml) ** 2 for a in left) * sum((b - mr) ** 2 for b in right)
    )
    return numerator / denominator if denominator > 0 else None


def _coverage_report(experiments, design_space):
    factors = design_space.get("factors")
    if not isinstance(factors, list) or not factors or len(factors) > 6:
        raise ValueError("design_space.factors must contain 1 through 6 factors")
    factor_specs = []
    seen_factor_ids = set()
    total_grid_cells = 1
    for factor in factors:
        if not isinstance(factor, dict):
            raise ValueError("each design-space factor must be an object")
        factor_id = factor.get("id")
        if not isinstance(factor_id, str) or not factor_id:
            raise ValueError("design-space factor id must be non-empty")
        if factor_id in seen_factor_ids:
            raise ValueError("design-space factor ids must be unique")
        seen_factor_ids.add(factor_id)
        low = _number(factor.get("minimum"), f"{factor_id}.minimum")
        high = _number(factor.get("maximum"), f"{factor_id}.maximum")
        if high <= low:
            raise ValueError(f"{factor_id}.maximum must exceed minimum")
        bins = factor.get("bin_count", 3)
        if isinstance(bins, bool) or not isinstance(bins, int) or bins < 2 or bins > 10:
            raise ValueError(f"{factor_id}.bin_count must be an integer from 2 through 10")
        total_grid_cells *= bins
        factor_specs.append({"id": factor_id, "minimum": low, "maximum": high, "bin_count": bins, "unit": factor.get("unit")})
    if total_grid_cells > 4096:
        raise ValueError("joint design grid exceeds 4096 cells; reduce factor count or bin counts")

    factor_bins = {factor["id"]: set() for factor in factor_specs}
    joint_bins = set()
    observed_values = {factor["id"]: [] for factor in factor_specs}
    for experiment in experiments:
        conditions = experiment.get("operating_conditions")
        if not isinstance(conditions, dict):
            raise ValueError(f"experiment {experiment.get('run_id')} requires operating_conditions")
        coordinate = []
        for factor in factor_specs:
            factor_id = factor["id"]
            if factor_id not in conditions:
                raise ValueError(f"experiment {experiment.get('run_id')} missing design factor {factor_id}")
            value = _number(conditions[factor_id], f"{experiment.get('run_id')}.{factor_id}")
            if value < factor["minimum"] or value > factor["maximum"]:
                raise ValueError(f"experiment {experiment.get('run_id')} factor {factor_id} lies outside the declared design space")
            span = factor["maximum"] - factor["minimum"]
            index = min(factor["bin_count"] - 1, int((value - factor["minimum"]) / span * factor["bin_count"]))
            factor_bins[factor_id].add(index)
            observed_values[factor_id].append(value)
            coordinate.append(index)
        joint_bins.add(tuple(coordinate))

    marginal = {}
    for factor in factor_specs:
        factor_id = factor["id"]
        occupied = sorted(factor_bins[factor_id])
        all_bins = list(range(factor["bin_count"]))
        marginal[factor_id] = {
            "minimum_tested": min(observed_values[factor_id]),
            "maximum_tested": max(observed_values[factor_id]),
            "declared_minimum": factor["minimum"],
            "declared_maximum": factor["maximum"],
            "bin_count": factor["bin_count"],
            "occupied_bins": occupied,
            "unoccupied_bins": [index for index in all_bins if index not in factor_bins[factor_id]],
            "marginal_bin_coverage_fraction": len(occupied) / factor["bin_count"]
        }
    missing_joint = []
    for coordinate in _all_grid_coordinates([factor["bin_count"] for factor in factor_specs]):
        if coordinate not in joint_bins and len(missing_joint) < 100:
            missing_joint.append(list(coordinate))
    return {
        "factor_count": len(factor_specs),
        "declared_joint_grid_cell_count": total_grid_cells,
        "occupied_joint_cells": len(joint_bins),
        "joint_bin_coverage_fraction": len(joint_bins) / total_grid_cells,
        "unoccupied_joint_coordinates_sample": missing_joint,
        "marginal_coverage_by_factor": marginal,
        "interpretation": "Finite bin occupancy only; this is not continuous-space coverage or proof of adequate physical stress."
    }


def _all_grid_coordinates(bin_counts):
    if not bin_counts:
        return [tuple()]
    tail = _all_grid_coordinates(bin_counts[1:])
    return [(index,) + rest for index in range(bin_counts[0]) for rest in tail]


def analyze_thermal_experiment_design(case: dict) -> dict:
    if not isinstance(case, dict):
        raise ValueError("input must be one JSON object")
    if case.get("evidence_type") not in EVIDENCE_TYPES:
        raise ValueError("evidence_type must identify the evidence class")
    model_type = case.get("model_type")
    if model_type not in {"single_node_winding", "multi_node_lptn"}:
        raise ValueError("model_type must be single_node_winding or multi_node_lptn")
    experiments = case.get("experiments")
    if not isinstance(experiments, list) or not experiments:
        raise ValueError("experiments must be a non-empty array")
    candidates = case.get("candidate_parameters")
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("candidate_parameters must be a non-empty array")
    seen_run_ids = set()
    seen_parameter_ids = set()
    for parameter in candidates:
        if not isinstance(parameter, dict):
            raise ValueError("each candidate parameter must be an object")
        parameter_id = parameter.get("id")
        if not isinstance(parameter_id, str) or not parameter_id or parameter_id in seen_parameter_ids:
            raise ValueError("candidate parameter ids must be unique non-empty strings")
        seen_parameter_ids.add(parameter_id)
        target = parameter.get("target")
        if not isinstance(target, dict) or not _target_supported(model_type, target):
            raise ValueError(f"unsupported candidate parameter target: {target}")
        scale = _number(parameter.get("characteristic_scale"), f"{parameter_id}.characteristic_scale", positive=True)
        fraction = _number(parameter.get("relative_perturbation", 0.01), f"{parameter_id}.relative_perturbation", positive=True)
        if fraction > 0.1:
            raise ValueError(f"{parameter_id}.relative_perturbation must be <= 0.1")
        parameter["characteristic_scale"] = scale
        parameter["relative_perturbation"] = fraction

    prepared = []
    reference_keys = None
    all_converged = {}
    for index, experiment in enumerate(experiments):
        if not isinstance(experiment, dict):
            raise ValueError(f"experiments[{index}] must be an object")
        run_id, profile_id = experiment.get("run_id"), experiment.get("profile_id")
        if not isinstance(run_id, str) or not run_id or run_id in seen_run_ids:
            raise ValueError("experiment run ids must be unique non-empty strings")
        if not isinstance(profile_id, str) or not profile_id:
            raise ValueError(f"experiment {run_id} requires profile_id")
        if experiment.get("run_status", "planned") not in {"planned", "complete"}:
            raise ValueError(f"experiment {run_id} run_status must be planned or complete")
        seen_run_ids.add(run_id)
        model_case = experiment.get("model_case")
        if not isinstance(model_case, dict):
            raise ValueError(f"experiment {run_id} requires model_case")
        measurement_u = experiment.get("measurement_standard_uncertainty_c")
        if not isinstance(measurement_u, dict):
            raise ValueError(f"experiment {run_id} requires measurement_standard_uncertainty_c by node")
        solver = calculate_thermal_case if model_type == "single_node_winding" else calculate_lptn_case
        nominal_result = solver(copy.deepcopy(model_case))
        nominal_outputs = _extract_observables(model_type, nominal_result)
        if not nominal_outputs:
            raise ValueError(f"experiment {run_id} produced no segment-end thermal observables")
        if reference_keys is None:
            reference_keys = set(nominal_outputs)
        if set(nominal_outputs) != reference_keys:
            raise ValueError("all experiments must produce the same segment/node observable set")
        observation_uncertainty = {}
        for observable in nominal_outputs:
            node_id = observable.split("/", 1)[1]
            if node_id not in measurement_u:
                raise ValueError(f"experiment {run_id} missing measurement uncertainty for node {node_id}")
            observation_uncertainty[observable] = _number(
                measurement_u[node_id], f"{run_id}.measurement_uncertainty.{node_id}", positive=True
            )
        prepared.append({
            "run_id": run_id, "profile_id": profile_id, "operating_conditions": experiment.get("operating_conditions"),
            "model_case": model_case, "nominal_result": nominal_result,
            "nominal_outputs": nominal_outputs, "observation_uncertainty": observation_uncertainty
        })
        all_converged[run_id] = bool(nominal_result.get("periodic_steady_state_reached"))

    rows = []
    matrix = []
    method_by_parameter = {parameter["id"]: set() for parameter in candidates}
    for experiment in prepared:
        for observable in sorted(reference_keys):
            segment_id, node_id = observable.split("/", 1)
            row = {
                "run_id": experiment["run_id"], "profile_id": experiment["profile_id"],
                "segment": segment_id, "node_id": node_id,
                "measurement_standard_uncertainty_c": experiment["observation_uncertainty"][observable]
            }
            rows.append(row)
            matrix.append([])

    row_index = {
        (row["run_id"], row["segment"] + "/" + row["node_id"]): index
        for index, row in enumerate(rows)
    }
    for parameter_index, parameter in enumerate(candidates):
        scale = parameter["characteristic_scale"]
        delta = scale * parameter["relative_perturbation"]
        for experiment in prepared:
            base_case = copy.deepcopy(experiment["model_case"])
            base_values = experiment["nominal_outputs"]
            plus_case = copy.deepcopy(base_case)
            _apply_target(plus_case, model_type, parameter["target"], _get_target_value(base_case, model_type, parameter["target"]) + delta)
            plus_result = solver_for(model_type)(plus_case)
            plus_values = _extract_observables(model_type, plus_result)
            minus_case = copy.deepcopy(base_case)
            method = "central_difference"
            try:
                minus_value = _get_target_value(base_case, model_type, parameter["target"]) - delta
                _apply_target(minus_case, model_type, parameter["target"], minus_value)
                minus_result = solver_for(model_type)(minus_case)
                minus_values = _extract_observables(model_type, minus_result)
            except ValueError:
                method = "forward_difference_boundary_fallback"
                minus_values = None
            method_by_parameter[parameter["id"]].add(method)
            for observable in sorted(reference_keys):
                if observable not in plus_values or (minus_values is not None and observable not in minus_values):
                    raise ValueError("perturbed thermal model changed its observable set")
                derivative = (
                    (plus_values[observable] - minus_values[observable]) / (2.0 * delta)
                    if minus_values is not None else
                    (plus_values[observable] - base_values[observable]) / delta
                )
                row = row_index[(experiment["run_id"], observable)]
                standardized = derivative * scale / experiment["observation_uncertainty"][observable]
                matrix[row].append(standardized)

    gram = [
        [sum(row[i] * row[j] for row in matrix) for j in range(len(candidates))]
        for i in range(len(candidates))
    ]
    eigenvalues = _jacobi_eigenvalues(gram)
    max_eigen = max(eigenvalues, default=0.0)
    relative_tolerance = _number(case.get("rank_relative_tolerance", 1e-8), "rank_relative_tolerance", positive=True)
    threshold = max_eigen * relative_tolerance * relative_tolerance
    positive = [max(0.0, value) for value in eigenvalues if value > threshold]
    rank = len(positive)
    singular_values = sorted((math.sqrt(max(0.0, value)) for value in eigenvalues), reverse=True)
    parameter_count = len(candidates)
    condition = (
        singular_values[0] / singular_values[parameter_count - 1]
        if rank == parameter_count and parameter_count and singular_values[parameter_count - 1] > 0
        else None
    )
    correlations = []
    for i in range(parameter_count):
        for j in range(i + 1, parameter_count):
            correlations.append({
                "parameter_a": candidates[i]["id"], "parameter_b": candidates[j]["id"],
                "sensitivity_column_correlation": _column_correlation(matrix, i, j)
            })
    log_determinant = (
        sum(math.log(value) for value in positive)
        if rank == parameter_count and positive else None
    )
    coverage = _coverage_report(experiments, case.get("design_space", {}))
    return {
        "case_id": case.get("case_id", "UNNAMED"),
        "model_type": model_type,
        "evidence_type": case["evidence_type"],
        "method": "FINITE_DIFFERENCE_LOCAL_SENSITIVITY_WITH_MEASUREMENT_UNCERTAINTY_SCALING",
        "experiment_count": len(prepared),
        "unique_profile_count": len({item["profile_id"] for item in prepared}),
        "all_nominal_runs_periodic_steady_state": all(all_converged.values()),
        "non_periodic_steady_state_run_ids": [run_id for run_id, converged in all_converged.items() if not converged],
        "parameter_count": parameter_count,
        "sensitivity_observation_count": len(rows),
        "sensitivity_matrix": {
            "row_definition": "one segment-end temperature observable per run, segment and thermal node",
            "column_definition": "candidate model parameter",
            "row_metadata": rows,
            "parameter_order": [parameter["id"] for parameter in candidates],
            "standardized_values": matrix,
            "singular_values": singular_values,
            "gram_eigenvalues": eigenvalues,
            "rank_relative_tolerance": relative_tolerance,
            "numerical_rank": rank,
            "full_column_rank": rank == parameter_count,
            "condition_number": condition,
            "log_determinant_information_matrix": log_determinant,
            "parameter_sensitivity_correlations": correlations,
            "finite_difference_methods": {key: sorted(value) for key, value in method_by_parameter.items()}
        },
        "operating_space_coverage": coverage,
        "interpretation": {
            "local_practical_identifiability_screen": (
                "full_column_rank_at_this_nominal_design_only" if rank == parameter_count
                else "rank_deficient_or_insufficient_information_at_this_nominal_design"
            ),
            "decision": "NO_AUTOMATIC_PARAMETER_ACCEPTANCE_OR_OPTIMAL_DESIGN_CLAIM"
        },
        "verdict": "DESIGN_AND_LOCAL_SENSITIVITY_DIAGNOSTICS_ONLY_NOT_STRUCTURAL_IDENTIFIABILITY_OR_PHYSICAL_VALIDATION",
        "limitations": [
            "Finite-difference sensitivity is local to the supplied nominal parameters, model form, initial conditions, candidate inputs and selected segment-end observables.",
            "Full column rank is a necessary local numerical condition for this sensitivity screen, not proof of structural identifiability, parameter uniqueness or physical model correctness.",
            "Condition number depends on parameter scaling, measurement standard uncertainty, outputs and the declared numerical rank tolerance; no universal pass threshold is implied.",
            "The sensitivity matrix and information matrix omit cross-run measurement correlations unless explicitly represented outside this tool; measurement uncertainty is treated as independent row scaling.",
            "Only the declared marginal factor-bin occupancy is measured; joint bin coverage is finite grid coverage, not continuous operating-space coverage or proof of sufficient excitation.",
            "The model solver may itself be approximate and caller-supplied parameter values need independent evidence; no profile likelihood, posterior interval, parameter covariance inversion or optimal design search is performed.",
            "Synthetic calculations verify program logic only; they do not establish real motor parameter identifiability, thermal-model validation, HIL or product qualification."
        ]
    }


def _get_target_value(model_case, model_type, target):
    kind, field = target["kind"], target["field"]
    if kind == "case_parameter":
        return _number(model_case.get(field), f"model_case.{field}")
    if kind == "node_parameter":
        node = _find_one(model_case.get("nodes", []), lambda x: x.get("id") == target.get("node_id"), target.get("node_id"))
        return _number(node.get(field), f"{target.get('node_id')}.{field}")
    if kind == "edge_parameter":
        edge = _find_one(model_case.get("edges", []), lambda x: x.get("id") == target.get("edge_id"), target.get("edge_id"))
        return _number(edge.get(field), f"{target.get('edge_id')}.{field}")
    if kind == "loss_component_power":
        segment = _find_one(model_case.get("loss_segments", []), lambda x: x.get("segment") == target.get("segment"), target.get("segment"))
        component = _find_one(segment.get("loss_components", []), lambda x: x.get("component") == target.get("component"), target.get("component"))
        return _number(component.get(field), f"{target.get('component')}.{field}")
    segment = _find_one(model_case.get("loss_segments", []), lambda x: x.get("segment") == target.get("segment"), target.get("segment"))
    return _number(segment.get(field), f"{target.get('segment')}.{field}")


def solver_for(model_type):
    return calculate_thermal_case if model_type == "single_node_winding" else calculate_lptn_case


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        case = json.loads(args.input_json.read_text(encoding="utf-8"))
        result = analyze_thermal_experiment_design(case)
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
