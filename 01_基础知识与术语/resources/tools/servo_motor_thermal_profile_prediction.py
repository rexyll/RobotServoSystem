#!/usr/bin/env python3
"""Profile-wise thermal prediction confidence sets and held-out coverage checks.

This is a deterministic frequentist, profile-likelihood workflow. It propagates
one-dimensional parameter profiles and one selected two-parameter joint profile
region through the 56.210/56.211 thermal solvers. Validation observations are
used only after fitting to evaluate empirical coverage.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
from pathlib import Path

try:
    from servo_motor_thermal_joint_inference import (
        CHI2_1_95,
        _apply_target,
        _coordinate_optimize,
        _extract_outputs,
        _number,
        _objective_for_runs,
        _thermal_solver,
    )
except ImportError:
    from .servo_motor_thermal_joint_inference import (
        CHI2_1_95,
        _apply_target,
        _coordinate_optimize,
        _extract_outputs,
        _number,
        _objective_for_runs,
        _thermal_solver,
    )

CHI2_2_95 = 5.991464547107979
_EVIDENCE_TYPES = {
    "synthetic_calculation", "measured", "estimated",
    "identified", "manufacturer_documentation"
}


def _parameter_grid(parameter, count, fitted_value):
    values = [
        parameter["lower_bound"] + i * (
            parameter["upper_bound"] - parameter["lower_bound"]
        ) / (count - 1)
        for i in range(count)
    ]
    values.append(fitted_value)
    return sorted(set(values))


def _parameter_vectors_for_profile(
    objective, parameters, fitted, parameter_index, grid_count, sweeps
):
    parameter = parameters[parameter_index]
    nuisance_indices = [i for i in range(len(parameters)) if i != parameter_index]
    nuisance_parameters = [parameters[i] for i in nuisance_indices]
    nuisance_start = [fitted[i] for i in nuisance_indices]
    records = []
    accepted_vectors = []

    for fixed_value in _parameter_grid(
        parameter, grid_count, fitted[parameter_index]
    ):
        def profiled_objective(nuisance_values):
            candidate = list(fitted)
            candidate[parameter_index] = fixed_value
            for index, value in zip(nuisance_indices, nuisance_values):
                candidate[index] = value
            return objective(candidate)

        if nuisance_indices:
            nuisance_fit, score, converged, used_sweeps = _coordinate_optimize(
                profiled_objective, nuisance_parameters, nuisance_start, sweeps
            )
        else:
            nuisance_fit = []
            score = objective([fixed_value])
            converged = True
            used_sweeps = 0

        vector = list(fitted)
        vector[parameter_index] = fixed_value
        for index, value in zip(nuisance_indices, nuisance_fit):
            vector[index] = value
        if not math.isfinite(score):
            score = 1e300
        delta = max(0.0, score - objective(fitted))
        record = {
            "fixed_parameter_value": fixed_value,
            "profile_chi_square": score,
            "delta_chi_square": delta,
            "full_parameter_vector": vector,
            "nuisance_optimizer_converged": converged,
            "nuisance_optimizer_sweeps": used_sweeps,
        }
        records.append(record)
        if delta <= CHI2_1_95:
            accepted_vectors.append(vector)

    if not accepted_vectors:
        accepted_vectors = [list(fitted)]
    return records, accepted_vectors


def _parameter_vectors_for_joint_region(
    objective, parameters, fitted, joint_indices, grid_count, sweeps
):
    first_index, second_index = joint_indices
    nuisance_indices = [
        i for i in range(len(parameters)) if i not in joint_indices
    ]
    nuisance_parameters = [parameters[i] for i in nuisance_indices]
    nuisance_start = [fitted[i] for i in nuisance_indices]
    first_grid = _parameter_grid(
        parameters[first_index], grid_count, fitted[first_index]
    )
    second_grid = _parameter_grid(
        parameters[second_index], grid_count, fitted[second_index]
    )
    records = []
    accepted_vectors = []

    for first_value in first_grid:
        for second_value in second_grid:
            def profiled_objective(nuisance_values):
                candidate = list(fitted)
                candidate[first_index] = first_value
                candidate[second_index] = second_value
                for index, value in zip(nuisance_indices, nuisance_values):
                    candidate[index] = value
                return objective(candidate)

            if nuisance_indices:
                nuisance_fit, score, converged, used_sweeps = _coordinate_optimize(
                    profiled_objective, nuisance_parameters, nuisance_start, sweeps
                )
            else:
                nuisance_fit = []
                score = objective([ 
                    first_value if i == first_index else second_value
                    for i in range(len(parameters))
                ])
                converged = True
                used_sweeps = 0

            vector = list(fitted)
            vector[first_index] = first_value
            vector[second_index] = second_value
            for index, value in zip(nuisance_indices, nuisance_fit):
                vector[index] = value
            if not math.isfinite(score):
                score = 1e300
            delta = max(0.0, score - objective(fitted))
            records.append({
                "first_parameter_value": first_value,
                "second_parameter_value": second_value,
                "profile_chi_square": score,
                "delta_chi_square": delta,
                "full_parameter_vector": vector,
                "nuisance_optimizer_converged": converged,
                "nuisance_optimizer_sweeps": used_sweeps,
            })
            if delta <= CHI2_2_95:
                accepted_vectors.append(vector)

    if not accepted_vectors:
        accepted_vectors = [list(fitted)]
    return records, accepted_vectors


def _deduplicate_vectors(vectors):
    unique = {}
    for vector in vectors:
        key = tuple(round(float(value), 12) for value in vector)
        unique[key] = [float(value) for value in vector]
    return list(unique.values())


def _evaluate_vectors(model_type, model_case, parameters, vectors, output_keys):
    solver = _thermal_solver(model_type)
    values = {key: [] for key in output_keys}
    for vector in vectors:
        case = copy.deepcopy(model_case)
        for parameter, value in zip(parameters, vector):
            _apply_target(case, model_type, parameter["target"], value)
        result = _extract_outputs(model_type, solver(case))
        missing = set(output_keys) - set(result)
        if missing:
            raise ValueError(f"prediction model does not produce output keys: {sorted(missing)}")
        for key in output_keys:
            values[key].append(_number(result[key], f"prediction.{key}"))
    return values


def _interval(values):
    if not values:
        raise ValueError("prediction interval cannot be calculated from an empty parameter set")
    return {
        "lower": min(values),
        "upper": max(values),
        "candidate_prediction_count": len(values),
    }


def _distance_to_interval(value, interval):
    if value < interval["lower"]:
        return interval["lower"] - value
    if value > interval["upper"]:
        return value - interval["upper"]
    return 0.0


def _summarize_validation(validation_rows):
    grouped = {}
    for row in validation_rows:
        for method in ("combined_profile_wise", "two_parameter_joint_region"):
            key = (row["output_key"], method)
            entry = grouped.setdefault(key, {"output_key": row["output_key"], "method": method,
                                              "observations": 0, "covered": 0})
            entry["observations"] += 1
            if row[f"covered_{method}"]:
                entry["covered"] += 1
    summaries = []
    for entry in grouped.values():
        entry["empirical_coverage_fraction"] = (
            entry["covered"] / entry["observations"]
            if entry["observations"] else None
        )
        entry["small_sample_warning"] = (
            "Empirical held-out coverage is descriptive; this count does not establish "
            "nominal 95% coverage or calibrate the confidence procedure."
        )
        summaries.append(entry)
    return summaries


def profile_wise_thermal_predictions(case: dict) -> dict:
    """Build profile-wise model-response intervals, a 2D LR region, and holdout checks."""
    if not isinstance(case, dict) or case.get("operation") != "profile_wise_prediction":
        raise ValueError("operation must be profile_wise_prediction")
    if case.get("evidence_type") not in _EVIDENCE_TYPES:
        raise ValueError("evidence_type must identify the parameter evidence class")
    model_type = case.get("model_type")
    _thermal_solver(model_type)

    calibration_runs = case.get("calibration_runs")
    if not isinstance(calibration_runs, list) or not calibration_runs:
        raise ValueError("calibration_runs must be a non-empty array")
    calibration_ids = set()
    for run in calibration_runs:
        run_id = run.get("run_id") if isinstance(run, dict) else None
        if not isinstance(run_id, str) or not run_id or run_id in calibration_ids:
            raise ValueError("calibration run ids must be unique non-empty strings")
        calibration_ids.add(run_id)
        if not isinstance(run.get("model_case"), dict):
            raise ValueError(f"calibration run {run_id} requires model_case")
        observations = run.get("observations")
        if not isinstance(observations, list) or not observations:
            raise ValueError(f"calibration run {run_id} requires observations")
        for observation in observations:
            if not isinstance(observation, dict):
                raise ValueError("each calibration observation must be an object")
            if not isinstance(observation.get("output_key"), str) or not observation["output_key"]:
                raise ValueError("each calibration observation requires output_key")
            _number(observation.get("measured_temperature_c"), "measured_temperature_c")
            _number(
                observation.get("measurement_standard_uncertainty_c"),
                "measurement_standard_uncertainty_c", positive=True
            )

    parameters = case.get("fitted_parameters")
    if not isinstance(parameters, list) or not 2 <= len(parameters) <= 4:
        raise ValueError("fitted_parameters must contain 2 through 4 candidate parameters")
    parameter_ids = []
    target_keys = set()
    for parameter in parameters:
        if not isinstance(parameter, dict):
            raise ValueError("each fitted parameter must be an object")
        parameter_id = parameter.get("id")
        if not isinstance(parameter_id, str) or not parameter_id or parameter_id in parameter_ids:
            raise ValueError("fitted parameter ids must be unique non-empty strings")
        parameter_ids.append(parameter_id)
        target = parameter.get("target")
        if not isinstance(target, dict):
            raise ValueError(f"{parameter_id} requires a target object")
        target_key = json.dumps(target, sort_keys=True)
        if target_key in target_keys:
            raise ValueError("fitted parameter targets must be unique")
        target_keys.add(target_key)
        initial = _number(parameter.get("initial_value"), f"{parameter_id}.initial_value")
        lower = _number(parameter.get("lower_bound"), f"{parameter_id}.lower_bound")
        upper = _number(parameter.get("upper_bound"), f"{parameter_id}.upper_bound")
        scale = _number(
            parameter.get("characteristic_scale"),
            f"{parameter_id}.characteristic_scale", positive=True
        )
        if not lower < initial < upper:
            raise ValueError(f"{parameter_id} requires lower_bound < initial_value < upper_bound")
        # Validate each target path in every calibration run before optimization.
        for run in calibration_runs:
            for value in (lower, initial, upper):
                _apply_target(
                    copy.deepcopy(run["model_case"]), model_type, target, value
                )
        parameter.update({
            "initial_value": initial, "lower_bound": lower,
            "upper_bound": upper, "characteristic_scale": scale
        })

    joint_ids = case.get("joint_parameter_ids")
    if (not isinstance(joint_ids, list) or len(joint_ids) != 2
            or joint_ids[0] == joint_ids[1]
            or any(item not in parameter_ids for item in joint_ids)):
        raise ValueError("joint_parameter_ids must name two distinct fitted_parameters")
    joint_indices = [parameter_ids.index(item) for item in joint_ids]

    scenarios = case.get("prediction_scenarios")
    if not isinstance(scenarios, list) or not scenarios:
        raise ValueError("prediction_scenarios must be a non-empty array")
    scenario_ids = set()
    initial_vector = [parameter["initial_value"] for parameter in parameters]
    for scenario in scenarios:
        if not isinstance(scenario, dict):
            raise ValueError("each prediction scenario must be an object")
        scenario_id = scenario.get("scenario_id")
        if not isinstance(scenario_id, str) or not scenario_id or scenario_id in scenario_ids:
            raise ValueError("prediction scenario ids must be unique non-empty strings")
        scenario_ids.add(scenario_id)
        if not isinstance(scenario.get("model_case"), dict):
            raise ValueError(f"prediction scenario {scenario_id} requires model_case")
        output_keys = scenario.get("output_keys")
        if (not isinstance(output_keys, list) or not output_keys
                or any(not isinstance(key, str) or not key for key in output_keys)
                or len(set(output_keys)) != len(output_keys)):
            raise ValueError(f"prediction scenario {scenario_id} requires unique output_keys")
        initial_case = copy.deepcopy(scenario["model_case"])
        for parameter, value in zip(parameters, initial_vector):
            _apply_target(initial_case, model_type, parameter["target"], value)
        initial_outputs = _extract_outputs(model_type, _thermal_solver(model_type)(initial_case))
        missing = set(output_keys) - set(initial_outputs)
        if missing:
            raise ValueError(f"prediction scenario {scenario_id} has unknown output_keys: {sorted(missing)}")

    validation_runs = case.get("held_out_validation_runs", [])
    if not isinstance(validation_runs, list):
        raise ValueError("held_out_validation_runs must be an array")
    validation_ids = set()
    for run in validation_runs:
        run_id = run.get("run_id") if isinstance(run, dict) else None
        if not isinstance(run_id, str) or not run_id or run_id in validation_ids:
            raise ValueError("held-out validation run ids must be unique non-empty strings")
        if run_id in calibration_ids:
            raise ValueError("held-out validation run ids must not overlap calibration run ids")
        validation_ids.add(run_id)
        if not isinstance(run.get("model_case"), dict):
            raise ValueError(f"held-out validation run {run_id} requires model_case")
        observations = run.get("observations")
        if not isinstance(observations, list) or not observations:
            raise ValueError(f"held-out validation run {run_id} requires observations")
        for observation in observations:
            if not isinstance(observation, dict):
                raise ValueError("each held-out validation observation must be an object")
            if not isinstance(observation.get("output_key"), str) or not observation["output_key"]:
                raise ValueError("each held-out validation observation requires output_key")
            _number(observation.get("measured_temperature_c"), "measured_temperature_c")
            _number(
                observation.get("measurement_standard_uncertainty_c"),
                "measurement_standard_uncertainty_c", positive=True
            )

    confidence_level = case.get("confidence_level", 0.95)
    if confidence_level != 0.95:
        raise ValueError("V1 supports the asymptotic 95% likelihood-ratio confidence level only")
    profile_grid_points = case.get("profile_grid_points", 9)
    if (isinstance(profile_grid_points, bool) or not isinstance(profile_grid_points, int)
            or not 5 <= profile_grid_points <= 31):
        raise ValueError("profile_grid_points must be an integer from 5 through 31")
    joint_grid_points = case.get("joint_grid_points", 7)
    if (isinstance(joint_grid_points, bool) or not isinstance(joint_grid_points, int)
            or not 5 <= joint_grid_points <= 15):
        raise ValueError("joint_grid_points must be an integer from 5 through 15")
    sweeps = case.get("max_optimizer_sweeps", 12)
    if isinstance(sweeps, bool) or not isinstance(sweeps, int) or not 1 <= sweeps <= 30:
        raise ValueError("max_optimizer_sweeps must be an integer from 1 through 30")

    objective = lambda vector: _objective_for_runs(
        model_type, calibration_runs, parameters, vector
    )
    fitted, best_score, fit_converged, fit_sweeps = _coordinate_optimize(
        objective, parameters, initial_vector, sweeps
    )
    if not math.isfinite(best_score):
        raise ValueError("calibration fit did not find a valid thermal model")

    parameter_profiles = {}
    profile_vectors_by_parameter = {}
    all_profile_vectors = [list(fitted)]
    for index, parameter in enumerate(parameters):
        records, accepted_vectors = _parameter_vectors_for_profile(
            objective, parameters, fitted, index, profile_grid_points, sweeps
        )
        parameter_profiles[parameter["id"]] = {
            "likelihood_ratio_degrees_of_freedom": 1,
            "delta_chi_square_threshold": CHI2_1_95,
            "profile_points": records,
            "accepted_profile_point_count": len(accepted_vectors),
            "confidence_set_boundary_note": (
                "A profile point is included only when delta_chi_square is at or below "
                "the one-parameter likelihood-ratio threshold."
            )
        }
        profile_vectors_by_parameter[parameter["id"]] = accepted_vectors
        all_profile_vectors.extend(accepted_vectors)

    joint_records, joint_vectors = _parameter_vectors_for_joint_region(
        objective, parameters, fitted, joint_indices, joint_grid_points, sweeps
    )
    parameter_joint_region = {
        "parameter_ids": joint_ids,
        "likelihood_ratio_degrees_of_freedom": 2,
        "delta_chi_square_threshold": CHI2_2_95,
        "grid_point_count": len(joint_records),
        "accepted_grid_point_count": len(joint_vectors),
        "accepted_points": [
            {
                "parameter_values": {
                    parameter["id"]: value
                    for parameter, value in zip(parameters, vector)
                },
                "delta_chi_square": record["delta_chi_square"]
            }
            for record, vector in zip(
                [r for r in joint_records if r["delta_chi_square"] <= CHI2_2_95],
                joint_vectors
            )
        ],
        "profile_surface": joint_records,
        "interpretation": (
            "Approximate two-parameter likelihood-ratio confidence region; the remaining "
            "candidate parameters are re-optimized at each grid point."
        )
    }
    all_profile_vectors = _deduplicate_vectors(all_profile_vectors)

    prediction_results = []
    for scenario in scenarios:
        output_keys = scenario["output_keys"]
        nominal_case = copy.deepcopy(scenario["model_case"])
        for parameter, value in zip(parameters, fitted):
            _apply_target(nominal_case, model_type, parameter["target"], value)
        nominal_outputs = _extract_outputs(
            model_type, _thermal_solver(model_type)(nominal_case)
        )

        by_parameter = {}
        for parameter_id, vectors in profile_vectors_by_parameter.items():
            values = _evaluate_vectors(
                model_type, scenario["model_case"], parameters, vectors, output_keys
            )
            by_parameter[parameter_id] = {
                key: _interval(values[key]) for key in output_keys
            }
        combined_values = _evaluate_vectors(
            model_type, scenario["model_case"], parameters,
            all_profile_vectors, output_keys
        )
        joint_values = _evaluate_vectors(
            model_type, scenario["model_case"], parameters, joint_vectors, output_keys
        )
        prediction_results.append({
            "scenario_id": scenario["scenario_id"],
            "model_type": model_type,
            "nominal_prediction": {key: nominal_outputs[key] for key in output_keys},
            "profile_wise_intervals_by_parameter": by_parameter,
            "combined_profile_wise_prediction_confidence_set": {
                key: _interval(combined_values[key]) for key in output_keys
            },
            "two_parameter_joint_region_prediction_confidence_set": {
                key: _interval(joint_values[key]) for key in output_keys
            },
            "interpretation": (
                "Pointwise confidence set for deterministic model response from accepted "
                "profile parameter vectors; it is not an observation prediction interval "
                "and does not include residual/model-discrepancy noise."
            )
        })

    validation_rows = []
    validation_summary = []
    for run in validation_runs:
        output_keys = list(dict.fromkeys(
            observation["output_key"] for observation in run["observations"]
        ))
        combined_values = _evaluate_vectors(
            model_type, run["model_case"], parameters, all_profile_vectors, output_keys
        )
        joint_values = _evaluate_vectors(
            model_type, run["model_case"], parameters, joint_vectors, output_keys
        )
        combined_intervals = {key: _interval(values) for key, values in combined_values.items()}
        joint_intervals = {key: _interval(values) for key, values in joint_values.items()}
        for observation in run["observations"]:
            key = observation["output_key"]
            if key not in combined_intervals:
                raise ValueError(
                    f"validation run {run['run_id']} observation output_key {key} "
                    "is not produced by the thermal model"
                )
            measured = float(observation["measured_temperature_c"])
            sigma = float(observation["measurement_standard_uncertainty_c"])
            combined = combined_intervals[key]
            joint = joint_intervals[key]
            combined_covered = combined["lower"] <= measured <= combined["upper"]
            joint_covered = joint["lower"] <= measured <= joint["upper"]
            guard = 1.96 * sigma
            validation_rows.append({
                "run_id": run["run_id"],
                "output_key": key,
                "measured_temperature_c": measured,
                "measurement_standard_uncertainty_c": sigma,
                "combined_profile_wise_interval": combined,
                "two_parameter_joint_region_interval": joint,
                "covered_combined_profile_wise": combined_covered,
                "covered_two_parameter_joint_region": joint_covered,
                "distance_to_combined_profile_wise_interval_c": _distance_to_interval(measured, combined),
                "distance_to_two_parameter_joint_region_interval_c": _distance_to_interval(measured, joint),
                "measurement_uncertainty_guard_band_c": guard,
                "covered_combined_profile_wise_with_measurement_guard_band": (
                    combined["lower"] - guard <= measured <= combined["upper"] + guard
                ),
                "covered_joint_region_with_measurement_guard_band": (
                    joint["lower"] - guard <= measured <= joint["upper"] + guard
                )
            })
    validation_summary = _summarize_validation(validation_rows)

    return {
        "case_id": case.get("case_id", "UNNAMED"),
        "operation": "profile_wise_prediction",
        "model_type": model_type,
        "evidence_type": case["evidence_type"],
        "fitting_data_scope": "calibration_runs_only",
        "held_out_validation_scope": "coverage_assessment_only_not_used_in_parameter_fitting",
        "best_fit": {
            "chi_square": best_score,
            "parameter_estimates": {
                parameter["id"]: value for parameter, value in zip(parameters, fitted)
            },
            "optimizer": "bounded_coordinate_search_with_golden_section_line_search",
            "optimizer_converged": fit_converged,
            "optimizer_sweeps": fit_sweeps
        },
        "parameter_profiles": parameter_profiles,
        "two_parameter_joint_confidence_region": parameter_joint_region,
        "prediction_scenarios": prediction_results,
        "held_out_validation": {
            "run_count": len(validation_runs),
            "observation_count": len(validation_rows),
            "observation_checks": validation_rows,
            "coverage_summary": validation_summary
        },
        "confidence_level": 0.95,
        "verdict": "PROFILE_WISE_MODEL_RESPONSE_CONFIDENCE_SETS_NOT_PRODUCT_THERMAL_QUALIFICATION",
        "limitations": [
            "Profile-wise intervals are pointwise model-response confidence sets; no simultaneous full-trajectory band is claimed.",
            "The combined one-dimensional profile-wise envelope approximates a full likelihood-based prediction confidence set but is not guaranteed to equal it.",
            "The selected two-parameter region is a finite grid approximation; it profiles remaining fitted parameters but may miss narrow or disconnected regions between grid points.",
            "The optimizer is a bounded coordinate search and does not guarantee a global optimum for multimodal or strongly coupled likelihood surfaces.",
            "The nominal 95% likelihood-ratio thresholds use asymptotic chi-square approximations with one and two degrees of freedom; boundary estimates, small samples, model misspecification and correlated errors can invalidate nominal coverage.",
            "Prediction sets cover deterministic model response under parameter uncertainty only; residual noise, measurement noise as a predictive random variable and model-form discrepancy are not convolved into a formal observation prediction interval.",
            "The validation measurement guard band is a descriptive plus/minus 1.96 times declared measurement standard uncertainty check; it is not a calibrated predictive interval.",
            "Held-out empirical coverage from small validation samples is descriptive and cannot establish the nominal 95% coverage property.",
            "No validation observation is used in the likelihood fit; calibration and held-out run IDs must be disjoint.",
            "Synthetic calculations do not establish physical-motor prediction accuracy, thermal duty rating, safety certification or HIL/real-world validation."
        ]
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        case = json.loads(args.input_json.read_text(encoding="utf-8"))
        result = profile_wise_thermal_predictions(case)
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
