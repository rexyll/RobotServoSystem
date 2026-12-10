#!/usr/bin/env python3
"""Prediction and validation profile likelihood for servo-motor thermal models.

The calibration likelihood is evaluated only on calibration_runs. For each
candidate future measured temperature z, the validation profile likelihood
(VPL) minimizes calibration chi-square plus the known-variance Gaussian
measurement penalty. The prediction profile likelihood (PPL) is recovered
from the VPL optimum using the identity in Kreutz, Raue & Timmer (2012).
"""
from __future__ import annotations

import argparse
import copy
import itertools
import json
import math
from pathlib import Path

try:
    from servo_motor_thermal_joint_inference import (
        CHI2_1_95, _allowed_target, _apply_target, _coordinate_optimize,
        _extract_outputs, _number, _objective_for_runs, _thermal_solver,
    )
except ImportError:
    from .servo_motor_thermal_joint_inference import (
        CHI2_1_95, _allowed_target, _apply_target, _coordinate_optimize,
        _extract_outputs, _number, _objective_for_runs, _thermal_solver,
    )

_EVIDENCE_TYPES = {
    "synthetic_calculation", "measured", "estimated",
    "identified", "manufacturer_documentation",
}


def _validate_run_collection(runs, collection_name):
    if not isinstance(runs, list) or not runs:
        raise ValueError(f"{collection_name} must be a non-empty array")
    run_ids = set()
    for run in runs:
        run_id = run.get("run_id") if isinstance(run, dict) else None
        if not isinstance(run_id, str) or not run_id or run_id in run_ids:
            raise ValueError(f"{collection_name} run ids must be unique non-empty strings")
        run_ids.add(run_id)
        if not isinstance(run.get("model_case"), dict):
            raise ValueError(f"{collection_name} run {run_id} requires model_case")
        observations = run.get("observations")
        if not isinstance(observations, list) or not observations:
            raise ValueError(f"{collection_name} run {run_id} requires observations")
        for observation in observations:
            if not isinstance(observation, dict):
                raise ValueError("each calibration observation must be an object")
            if not isinstance(observation.get("output_key"), str) or not observation["output_key"]:
                raise ValueError("each calibration observation requires a non-empty output_key")
            _number(observation.get("measured_temperature_c"), "measured_temperature_c")
            _number(
                observation.get("measurement_standard_uncertainty_c"),
                "measurement_standard_uncertainty_c", positive=True,
            )
    return run_ids


def _validate_parameters(parameters, model_type, calibration_runs, scenarios):
    if not isinstance(parameters, list) or not 1 <= len(parameters) <= 4:
        raise ValueError("fitted_parameters must contain 1 through 4 candidate parameters")
    ids, targets = set(), set()
    for parameter in parameters:
        if not isinstance(parameter, dict):
            raise ValueError("each fitted parameter must be an object")
        parameter_id = parameter.get("id")
        if not isinstance(parameter_id, str) or not parameter_id or parameter_id in ids:
            raise ValueError("fitted parameter ids must be unique non-empty strings")
        ids.add(parameter_id)
        target = parameter.get("target")
        if not isinstance(target, dict) or not _allowed_target(model_type, target):
            raise ValueError(f"unsupported fitted parameter target: {target}")
        target_key = json.dumps(target, sort_keys=True)
        if target_key in targets:
            raise ValueError("fitted parameter targets must be unique")
        targets.add(target_key)
        initial = _number(parameter.get("initial_value"), f"{parameter_id}.initial_value")
        lower = _number(parameter.get("lower_bound"), f"{parameter_id}.lower_bound")
        upper = _number(parameter.get("upper_bound"), f"{parameter_id}.upper_bound")
        scale = _number(
            parameter.get("characteristic_scale"),
            f"{parameter_id}.characteristic_scale", positive=True,
        )
        if not lower < initial < upper:
            raise ValueError(
                f"{parameter_id} requires lower_bound < initial_value < upper_bound"
            )
        parameter.update({
            "initial_value": initial, "lower_bound": lower,
            "upper_bound": upper, "characteristic_scale": scale,
        })
        for run in calibration_runs:
            for value in (lower, initial, upper):
                _apply_target(copy.deepcopy(run["model_case"]), model_type, target, value)
        for scenario in scenarios:
            for value in (lower, initial, upper):
                _apply_target(copy.deepcopy(scenario["model_case"]), model_type, target, value)
    return ids


def _starts(parameters, base, max_starts, warm_start=None):
    midpoint = [
        0.5 * (p["lower_bound"] + p["upper_bound"]) for p in parameters
    ]
    alternating = [
        p["lower_bound"] if i % 2 == 0 else p["upper_bound"]
        for i, p in enumerate(parameters)
    ]
    reverse = [
        p["upper_bound"] if i % 2 == 0 else p["lower_bound"]
        for i, p in enumerate(parameters)
    ]
    candidates = []
    if warm_start is not None:
        candidates.append(list(warm_start))
    candidates.extend([list(base), midpoint, alternating, reverse])
    unique, seen = [], set()
    for candidate in candidates:
        key = tuple(round(float(value), 12) for value in candidate)
        if key not in seen:
            seen.add(key)
            unique.append(candidate)
        if len(unique) >= max_starts:
            break
    return unique


def _multi_start_optimize(function, parameters, starts, max_sweeps):
    records, best = [], None
    for start_index, start in enumerate(starts):
        try:
            values, score, converged, sweeps = _coordinate_optimize(
                function, parameters, start, max_sweeps
            )
        except ValueError as exc:
            records.append({
                "start_index": start_index, "start_values": start,
                "valid": False, "error": str(exc),
            })
            continue
        valid = math.isfinite(score)
        record = {
            "start_index": start_index, "start_values": start,
            "valid": valid, "chi_square": score if valid else None,
            "parameter_values": values if valid else None,
            "optimizer_converged": converged, "optimizer_sweeps": sweeps,
        }
        records.append(record)
        if valid and (best is None or score < best["chi_square"]):
            best = {
                "parameter_values": list(values), "chi_square": score,
                "optimizer_converged": converged,
                "optimizer_sweeps": sweeps,
                "best_start_index": start_index,
            }
    if best is None:
        raise ValueError("no optimizer start produced a valid thermal-model solution")
    best["start_records"] = records
    return best


def _predict(model_type, model_case, parameters, vector, output_key):
    case = copy.deepcopy(model_case)
    for parameter, value in zip(parameters, vector):
        _apply_target(case, model_type, parameter["target"], value)
    result = _thermal_solver(model_type)(case)
    outputs = _extract_outputs(model_type, result)
    if output_key not in outputs:
        raise ValueError(f"prediction model does not produce output_key: {output_key}")
    return _number(outputs[output_key], f"prediction.{output_key}")


def _components(points, x_key, accepted_key):
    """Return contiguous accepted grid components; no interpolation is implied."""
    components, current = [], []
    for point in sorted(points, key=lambda item: item[x_key]):
        if point[accepted_key]:
            current.append(point[x_key])
        elif current:
            components.append({
                "lower": min(current), "upper": max(current),
                "accepted_grid_point_count": len(current),
            })
            current = []
    if current:
        components.append({
            "lower": min(current), "upper": max(current),
            "accepted_grid_point_count": len(current),
        })
    return components


def _temperature_grid(lower, upper, count, nominal):
    values = [
        lower + index * (upper - lower) / (count - 1)
        for index in range(count)
    ]
    values.append(nominal)
    return sorted(set(values))


def _profile_one_scenario(
    model_type, scenario, parameters, fitted, calibration_objective,
    baseline_chi_square, max_sweeps, max_starts, grid_points, padding_sd,
):
    scenario_id, output_key = scenario["scenario_id"], scenario["output_key"]
    measurement_sd = _number(
        scenario.get("future_measurement_standard_uncertainty_c"),
        f"{scenario_id}.future_measurement_standard_uncertainty_c", positive=True,
    )
    model_case = scenario["model_case"]
    nominal_prediction = _predict(
        model_type, model_case, parameters, fitted, output_key
    )

    # Bound-corner responses define a transparent finite search envelope.
    bound_predictions, invalid_bound_count = [], 0
    for corner in itertools.product(
        *[(p["lower_bound"], p["upper_bound"]) for p in parameters]
    ):
        try:
            bound_predictions.append(
                _predict(model_type, model_case, parameters, corner, output_key)
            )
        except ValueError:
            invalid_bound_count += 1
    bound_predictions.append(nominal_prediction)
    prediction_lower, prediction_upper = min(bound_predictions), max(bound_predictions)
    if not prediction_lower < prediction_upper:
        raise ValueError(
            f"{scenario_id} has no prediction variation over the declared parameter bounds"
        )

    grid_lower = prediction_lower - padding_sd * measurement_sd
    grid_upper = prediction_upper + padding_sd * measurement_sd
    z_grid = _temperature_grid(grid_lower, grid_upper, grid_points, nominal_prediction)
    vpl_points, warm_start = [], None

    for z_value in z_grid:
        def validation_objective(vector):
            calibration_score = calibration_objective(vector)
            if not math.isfinite(calibration_score):
                return float("inf")
            try:
                predicted = _predict(
                    model_type, model_case, parameters, vector, output_key
                )
            except ValueError:
                return float("inf")
            residual = (z_value - predicted) / measurement_sd
            return calibration_score + residual * residual

        optimum = _multi_start_optimize(
            validation_objective, parameters,
            _starts(parameters, fitted, max_starts, warm_start), max_sweeps,
        )
        vector = optimum["parameter_values"]
        model_prediction = _predict(
            model_type, model_case, parameters, vector, output_key
        )
        calibration_score = calibration_objective(vector)
        residual_penalty = ((z_value - model_prediction) / measurement_sd) ** 2
        validation_score = calibration_score + residual_penalty
        # Kreutz et al. (2012), Eq. (16): remove the known validation residual
        # penalty to recover the PPL at the implied model prediction.
        prediction_score = validation_score - residual_penalty
        identity_error = abs(prediction_score - calibration_score)
        vpl_delta = max(0.0, validation_score - baseline_chi_square)
        ppl_delta = max(0.0, prediction_score - baseline_chi_square)
        vpl_points.append({
            "candidate_validation_temperature_c": z_value,
            "validation_profile_chi_square": validation_score,
            "delta_chi_square_vs_calibration_mle": vpl_delta,
            "implied_model_prediction_c": model_prediction,
            "calibration_profile_chi_square": calibration_score,
            "prediction_profile_chi_square_derived_from_vpl": prediction_score,
            "validation_residual_penalty_chi_square": residual_penalty,
            "ppl_identity_absolute_error": identity_error,
            "accepted_by_vci_threshold": vpl_delta <= CHI2_1_95,
            "accepted_by_pci_threshold": ppl_delta <= CHI2_1_95,
            "optimizer_converged": optimum["optimizer_converged"],
            "optimizer_sweeps": optimum["optimizer_sweeps"],
            "optimizer_start_count": len(optimum["start_records"]),
            "best_start_index": optimum["best_start_index"],
            "parameter_values": {
                p["id"]: value for p, value in zip(parameters, vector)
            },
        })
        warm_start = vector

    # Multiple validation temperatures may imply the same model response.
    # Keep the smallest PPL objective for each rounded response.
    ppl_by_prediction = {}
    for point in vpl_points:
        key = round(point["implied_model_prediction_c"], 10)
        candidate = {
            "candidate_prediction_temperature_c": point["implied_model_prediction_c"],
            "prediction_profile_chi_square": point["prediction_profile_chi_square_derived_from_vpl"],
            "delta_chi_square_vs_calibration_mle": max(
                0.0,
                point["prediction_profile_chi_square_derived_from_vpl"] - baseline_chi_square,
            ),
            "originating_validation_temperature_c": point["candidate_validation_temperature_c"],
            "removed_validation_residual_penalty_chi_square": point["validation_residual_penalty_chi_square"],
            "parameter_values": point["parameter_values"],
        }
        old = ppl_by_prediction.get(key)
        if old is None or candidate["prediction_profile_chi_square"] < old["prediction_profile_chi_square"]:
            ppl_by_prediction[key] = candidate

    ppl_points = sorted(
        ppl_by_prediction.values(),
        key=lambda item: item["candidate_prediction_temperature_c"],
    )
    for point in ppl_points:
        point["accepted_by_pci_threshold"] = (
            point["delta_chi_square_vs_calibration_mle"] <= CHI2_1_95
        )

    vci_accepted = [p for p in vpl_points if p["accepted_by_vci_threshold"]]
    pci_accepted = [p for p in ppl_points if p["accepted_by_pci_threshold"]]
    if not vci_accepted:
        raise ValueError(
            f"{scenario_id} VPL produced no accepted validation-temperature grid points; "
            "expand the temperature search or inspect the optimizer"
        )
    if not pci_accepted:
        raise ValueError(
            f"{scenario_id} PPL produced no accepted prediction grid points; "
            "inspect the VPL-to-PPL mapping and optimizer"
        )

    vci_components = _components(
        vpl_points, "candidate_validation_temperature_c", "accepted_by_vci_threshold"
    )
    pci_components = _components(
        ppl_points, "candidate_prediction_temperature_c", "accepted_by_pci_threshold"
    )
    mapped_predictions = [p["implied_model_prediction_c"] for p in vpl_points]
    differences = [
        right - left for left, right in zip(mapped_predictions, mapped_predictions[1:])
    ]
    monotone = all(v >= -1e-9 for v in differences) or all(
        v <= 1e-9 for v in differences
    )
    max_identity_error = max(p["ppl_identity_absolute_error"] for p in vpl_points)
    accepted_pci = [p["candidate_prediction_temperature_c"] for p in pci_accepted]
    accepted_vci = [p["candidate_validation_temperature_c"] for p in vci_accepted]
    response_tolerance = max(
        1e-8, (prediction_upper - prediction_lower) / max(1, grid_points - 1) * 0.51
    )
    ppl_bound_limited = (
        min(accepted_pci) <= prediction_lower + response_tolerance
        or max(accepted_pci) >= prediction_upper - response_tolerance
    )
    vpl_search_limited = (
        min(accepted_vci) <= z_grid[0] + 1e-9
        or max(accepted_vci) >= z_grid[-1] - 1e-9
    )

    return {
        "scenario_id": scenario_id,
        "output_key": output_key,
        "nominal_model_prediction_c": nominal_prediction,
        "future_measurement_standard_uncertainty_c": measurement_sd,
        "prediction_parameter_bound_response_range_c": {
            "lower": prediction_lower, "upper": prediction_upper,
            "valid_parameter_bound_corner_count": len(bound_predictions) - 1,
            "invalid_parameter_bound_corner_count": invalid_bound_count,
        },
        "validation_temperature_search_range_c": {
            "lower": grid_lower, "upper": grid_upper,
            "grid_point_count": len(z_grid),
            "padding_standard_deviations": padding_sd,
        },
        "prediction_confidence_interval": {
            "method": "PREDICTION_PROFILE_LIKELIHOOD_DERIVED_FROM_VALIDATION_PROFILE",
            "confidence_level": 0.95,
            "likelihood_ratio_degrees_of_freedom": 1,
            "delta_chi_square_threshold": CHI2_1_95,
            "accepted_prediction_point_count": len(pci_accepted),
            "bounding_range_c": {"lower": min(accepted_pci), "upper": max(accepted_pci)},
            "grid_components": pci_components,
            "search_bound_limited": ppl_bound_limited,
            "profile_point_count": len(ppl_points),
            "temperature_mapping_monotone_over_validation_grid": monotone,
            "interpretation": (
                "Approximate grid representation of the confidence set for the deterministic "
                "model response. PPL values are recovered from VPL optima by removing the "
                "known validation-measurement residual penalty."
            ),
            "profile_points": ppl_points,
        },
        "validation_confidence_interval": {
            "method": "VALIDATION_PROFILE_LIKELIHOOD_WITH_KNOWN_GAUSSIAN_MEASUREMENT_SD",
            "confidence_level": 0.95,
            "likelihood_ratio_degrees_of_freedom": 1,
            "delta_chi_square_threshold": CHI2_1_95,
            "accepted_validation_point_count": len(vci_accepted),
            "bounding_range_c": {"lower": min(accepted_vci), "upper": max(accepted_vci)},
            "grid_components": vci_components,
            "search_range_boundary_limited": vpl_search_limited,
            "profile_point_count": len(vpl_points),
            "interpretation": (
                "Approximate grid-based validation confidence set for one noisy future "
                "temperature observation, conditional on the specified independent Gaussian "
                "measurement error and calibrated thermal-model likelihood."
            ),
            "profile_points": vpl_points,
        },
        "ppl_vpl_identity_max_absolute_chi_square_error": max_identity_error,
        "optimizer": {
            "method": "BOUNDED_COORDINATE_SEARCH_WITH_GOLDEN_SECTION_AND_DETERMINISTIC_MULTI_STARTS",
            "max_starts_per_profile_point": max_starts,
            "max_sweeps": max_sweeps,
            "all_profile_points_converged": all(p["optimizer_converged"] for p in vpl_points),
            "nonconverged_profile_point_count": sum(
                not p["optimizer_converged"] for p in vpl_points
            ),
        },
        "limitations": [
            "The VPL adds one independent Gaussian future-measurement residual with caller-supplied known standard uncertainty; it does not estimate that uncertainty or residual distribution.",
            "The PPL is sampled from VPL optima using the published VPL-to-PPL identity; the finite validation-temperature grid may not cover all model-prediction values or narrow/disconnected profile modes.",
            "The deterministic multi-start bounded coordinate optimizer reduces start sensitivity but does not guarantee a global optimum for multimodal or strongly coupled likelihood surfaces.",
            "The one-degree-of-freedom 95% chi-square threshold is asymptotic; small samples, boundary estimates, non-Gaussian/correlated residuals and model misspecification can invalidate nominal coverage.",
            "Neither interval includes model-form discrepancy, omitted thermal paths, uncertain future load/loss inputs or process variability unless explicitly represented in the calibration model.",
            "The validation interval is not a product thermal rating, continuous-duty approval, safety certification, HIL result or real-motor validation.",
        ],
    }


def prediction_and_validation_profile_likelihood(case: dict) -> dict:
    """Build PPL model-response and VPL noisy-validation confidence sets."""
    if not isinstance(case, dict) or case.get("operation") != "prediction_validation_profile_likelihood":
        raise ValueError("operation must be prediction_validation_profile_likelihood")
    if case.get("evidence_type") not in _EVIDENCE_TYPES:
        raise ValueError("evidence_type must identify the model parameter evidence class")
    model_type = case.get("model_type")
    _thermal_solver(model_type)

    calibration_runs = case.get("calibration_runs")
    _validate_run_collection(calibration_runs, "calibration_runs")
    scenarios = case.get("prediction_scenarios")
    if not isinstance(scenarios, list) or not scenarios:
        raise ValueError("prediction_scenarios must be a non-empty array")
    scenario_ids = set()
    for scenario in scenarios:
        if not isinstance(scenario, dict):
            raise ValueError("each prediction scenario must be an object")
        scenario_id = scenario.get("scenario_id")
        if not isinstance(scenario_id, str) or not scenario_id or scenario_id in scenario_ids:
            raise ValueError("prediction scenario ids must be unique non-empty strings")
        scenario_ids.add(scenario_id)
        if not isinstance(scenario.get("model_case"), dict):
            raise ValueError(f"prediction scenario {scenario_id} requires model_case")
        if not isinstance(scenario.get("output_key"), str) or not scenario["output_key"]:
            raise ValueError(f"prediction scenario {scenario_id} requires output_key")
        _number(
            scenario.get("future_measurement_standard_uncertainty_c"),
            f"{scenario_id}.future_measurement_standard_uncertainty_c", positive=True,
        )

    parameters = case.get("fitted_parameters")
    _validate_parameters(parameters, model_type, calibration_runs, scenarios)
    confidence_level = case.get("confidence_level", 0.95)
    if confidence_level != 0.95:
        raise ValueError("V1 supports the asymptotic 95% likelihood-ratio confidence level only")
    grid_points = case.get("profile_grid_points", 41)
    if isinstance(grid_points, bool) or not isinstance(grid_points, int) or not 21 <= grid_points <= 201:
        raise ValueError("profile_grid_points must be an integer from 21 through 201")
    padding_sd = _number(
        case.get("search_range_padding_standard_deviations", 5.0),
        "search_range_padding_standard_deviations", positive=True,
    )
    if not 2.0 <= padding_sd <= 10.0:
        raise ValueError("search_range_padding_standard_deviations must be between 2 and 10")
    max_sweeps = case.get("max_optimizer_sweeps", 12)
    if isinstance(max_sweeps, bool) or not isinstance(max_sweeps, int) or not 1 <= max_sweeps <= 30:
        raise ValueError("max_optimizer_sweeps must be an integer from 1 through 30")
    max_starts = case.get("max_optimizer_starts", 4)
    if isinstance(max_starts, bool) or not isinstance(max_starts, int) or not 2 <= max_starts <= 5:
        raise ValueError("max_optimizer_starts must be an integer from 2 through 5")

    objective = lambda vector: _objective_for_runs(
        model_type, calibration_runs, parameters, vector
    )
    initial_vector = [p["initial_value"] for p in parameters]
    fit = _multi_start_optimize(
        objective, parameters, _starts(parameters, initial_vector, max_starts), max_sweeps
    )
    fitted, baseline = fit["parameter_values"], fit["chi_square"]
    if not math.isfinite(baseline):
        raise ValueError("calibration fit did not find a valid thermal model")

    scenario_results = [
        _profile_one_scenario(
            model_type, scenario, parameters, fitted, objective, baseline,
            max_sweeps, max_starts, grid_points, padding_sd,
        )
        for scenario in scenarios
    ]
    return {
        "case_id": case.get("case_id", "UNNAMED"),
        "operation": "prediction_validation_profile_likelihood",
        "model_type": model_type,
        "evidence_type": case["evidence_type"],
        "fitting_data_scope": "calibration_runs_only",
        "held_out_validation_observations_used_for_fitting": False,
        "likelihood_model": "independent_gaussian_calibration_errors_with_known_standard_uncertainties",
        "objective": "weighted_chi_square",
        "confidence_level": 0.95,
        "likelihood_ratio_degrees_of_freedom": 1,
        "delta_chi_square_threshold": CHI2_1_95,
        "best_fit": {
            "calibration_chi_square": baseline,
            "parameter_estimates": {
                p["id"]: value for p, value in zip(parameters, fitted)
            },
            "optimizer": {
                "method": "bounded_coordinate_search_with_golden_section_and_deterministic_multi_starts",
                "best_start_index": fit["best_start_index"],
                "optimizer_converged": fit["optimizer_converged"],
                "optimizer_sweeps": fit["optimizer_sweeps"],
                "start_records": fit["start_records"],
            },
        },
        "prediction_scenarios": scenario_results,
        "verdict": "PPL_MODEL_RESPONSE_AND_VPL_NOISY_VALIDATION_CONFIDENCE_SETS_NOT_THERMAL_QUALIFICATION",
        "limitations": [
            "Only calibration_runs enter parameter estimation and likelihood profiling; this operation has no held-out observation input.",
            "The calibration likelihood assumes independent Gaussian residuals with known per-observation standard uncertainties.",
            "PPL is a finite-grid VPL-derived profile, not a direct nonlinear equality-constrained optimizer; it can miss narrow or disconnected response modes.",
            "The caller-supplied future measurement standard uncertainty is treated as known and independent; correlated sensor bias, drift, process noise and model discrepancy are not included.",
            "Asymptotic chi-square thresholds may not provide nominal coverage for small samples, parameter-boundary optima, correlated/non-Gaussian errors or model misspecification.",
            "Synthetic calculations validate software behavior only; they do not establish physical-motor prediction accuracy, thermal duty rating, product qualification or safety approval.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        case = json.loads(args.input_json.read_text(encoding="utf-8"))
        result = prediction_and_validation_profile_likelihood(case)
        rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.write_text(rendered, encoding="utf-8")
        else:
            print(rendered, end="")
    except (OSError, json.JSONDecodeError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
