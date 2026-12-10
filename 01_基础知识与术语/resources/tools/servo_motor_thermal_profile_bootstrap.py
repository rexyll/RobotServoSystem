#!/usr/bin/env python3
"""Parametric-bootstrap calibration of profile-likelihood thresholds.

For each candidate null value, simulate from the constrained null fit using
the same experimental design and known Gaussian measurement covariance.
Refit unrestricted and constrained models for every bootstrap replicate.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import random
from pathlib import Path

try:
    from servo_motor_thermal_joint_inference import (
        CHI2_1_95, _allowed_target, _apply_target, _coordinate_optimize,
        _extract_outputs, _number, _thermal_solver,
    )
except ImportError:
    from .servo_motor_thermal_joint_inference import (
        CHI2_1_95, _allowed_target, _apply_target, _coordinate_optimize,
        _extract_outputs, _number, _thermal_solver,
    )

_EVIDENCE_TYPES = {
    "synthetic_calculation", "measured", "estimated",
    "identified", "manufacturer_documentation",
}
_ASYMPTOTIC_THRESHOLDS = {
    0.90: 2.7055434541,
    0.95: CHI2_1_95,
    0.99: 6.6348966010,
}


def _cholesky(matrix, name):
    size = len(matrix)
    if not isinstance(matrix, list) or size == 0:
        raise ValueError(f"{name} must be a non-empty square matrix")
    work = [[0.0 for _ in range(size)] for _ in range(size)]
    for row in range(size):
        if not isinstance(matrix[row], list) or len(matrix[row]) != size:
            raise ValueError(f"{name} must be a square matrix")
        for column in range(size):
            value = matrix[row][column]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise ValueError(f"{name} entries must be finite numbers")
            value = float(value)
            reverse = matrix[column][row]
            if isinstance(reverse, bool) or not isinstance(reverse, (int, float)) or not math.isfinite(float(reverse)):
                raise ValueError(f"{name} entries must be finite numbers")
            if abs(value - float(reverse)) > 1e-10 * max(1.0, abs(value), abs(float(reverse))):
                raise ValueError(f"{name} must be symmetric")
            work[row][column] = value

    factor = [[0.0 for _ in range(size)] for _ in range(size)]
    for row in range(size):
        for column in range(row + 1):
            residual = work[row][column] - sum(
                factor[row][k] * factor[column][k] for k in range(column)
            )
            if row == column:
                if residual <= 0.0:
                    raise ValueError(f"{name} must be positive definite")
                factor[row][column] = math.sqrt(residual)
            else:
                factor[row][column] = residual / factor[column][column]
    return factor


def _matrix_from_run(run, run_index):
    observations = run["observations"]
    count = len(observations)
    supplied = run.get("measurement_covariance_c2")
    if supplied is None:
        matrix = [
            [
                observations[row]["measurement_standard_uncertainty_c"] ** 2
                if row == column else 0.0
                for column in range(count)
            ]
            for row in range(count)
        ]
        source = "independent_observation_standard_uncertainties"
    else:
        if not isinstance(supplied, list) or len(supplied) != count:
            raise ValueError(
                f"run {run['run_id']} measurement_covariance_c2 must match observation count"
            )
        matrix = supplied
        source = "caller_supplied_known_covariance_matrix"
    factor = _cholesky(matrix, f"run {run['run_id']} measurement_covariance_c2")
    for index, observation in enumerate(observations):
        expected = observation["measurement_standard_uncertainty_c"] ** 2
        actual = float(matrix[index][index])
        if abs(actual - expected) > max(1e-12, expected * 1e-6):
            raise ValueError(
                f"run {run['run_id']} covariance diagonal must equal "
                "measurement_standard_uncertainty_c squared"
            )
    return {
        "run": copy.deepcopy(run),
        "covariance": [[float(value) for value in row] for row in matrix],
        "cholesky": factor,
        "source": source,
        "index": run_index,
    }


def _validate_runs(runs):
    if not isinstance(runs, list) or not runs:
        raise ValueError("calibration_runs must be a non-empty array")
    seen = set()
    prepared = []
    for run_index, run in enumerate(runs):
        run_id = run.get("run_id") if isinstance(run, dict) else None
        if not isinstance(run_id, str) or not run_id or run_id in seen:
            raise ValueError("calibration run ids must be unique non-empty strings")
        seen.add(run_id)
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
                "measurement_standard_uncertainty_c", positive=True,
            )
        prepared.append(_matrix_from_run(run, run_index))
    return prepared


def _prepare_parameters(parameters, model_type, runs):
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
        for prepared_run in runs:
            for value in (lower, initial, upper):
                _apply_target(
                    copy.deepcopy(prepared_run["run"]["model_case"]),
                    model_type, target, value,
                )
    return ids


def _solve_residual_chi_square(residuals, cholesky):
    whitened = []
    for row in range(len(residuals)):
        value = residuals[row] - sum(
            cholesky[row][column] * whitened[column]
            for column in range(row)
        )
        whitened.append(value / cholesky[row][row])
    return sum(value * value for value in whitened)


def _objective(model_type, prepared_runs, parameters, vector):
    solver = _thermal_solver(model_type)
    total = 0.0
    for prepared in prepared_runs:
        run = prepared["run"]
        model_case = copy.deepcopy(run["model_case"])
        for parameter, value in zip(parameters, vector):
            _apply_target(model_case, model_type, parameter["target"], value)
        try:
            outputs = _extract_outputs(model_type, solver(model_case))
        except (ValueError, KeyError, TypeError):
            return float("inf")
        residuals = []
        for observation in run["observations"]:
            key = observation["output_key"]
            if key not in outputs:
                raise ValueError(
                    f"calibration run {run['run_id']} does not produce output_key {key}"
                )
            residuals.append(outputs[key] - observation["measured_temperature_c"])
        total += _solve_residual_chi_square(residuals, prepared["cholesky"])
    return total


def _deterministic_starts(parameters, preferred, maximum):
    candidates = [
        list(preferred),
        [0.5 * (p["lower_bound"] + p["upper_bound"]) for p in parameters],
        [p["lower_bound"] if i % 2 == 0 else p["upper_bound"]
         for i, p in enumerate(parameters)],
        [p["upper_bound"] if i % 2 == 0 else p["lower_bound"]
         for i, p in enumerate(parameters)],
    ]
    unique, seen = [], set()
    for values in candidates:
        key = tuple(round(float(v), 12) for v in values)
        if key not in seen:
            seen.add(key)
            unique.append(values)
        if len(unique) >= maximum:
            break
    return unique


def _fit_unrestricted(objective, parameters, preferred, maximum_starts, max_sweeps):
    candidates = []
    for start_index, start in enumerate(
        _deterministic_starts(parameters, preferred, maximum_starts)
    ):
        # Retain the exact start as a feasible candidate. This is important
        # for nested LR fits: the constrained optimum is also feasible in the
        # unrestricted model, so unrestricted fitting must never be worse
        # merely because a coordinate sweep moved away from a good start.
        start_score = objective(start)
        if math.isfinite(start_score):
            candidates.append({
                "values": list(start), "score": start_score,
                "converged": False, "sweeps": 0,
                "start_index": start_index,
                "retained_start_candidate": True,
            })
        try:
            values, score, converged, sweeps = _coordinate_optimize(
                objective, parameters, start, max_sweeps
            )
        except ValueError:
            continue
        if math.isfinite(score):
            candidates.append({
                "values": list(values), "score": score,
                "converged": converged, "sweeps": sweeps,
                "start_index": start_index,
                "retained_start_candidate": False,
            })
    if not candidates:
        raise ValueError("unrestricted fit failed for every deterministic start")
    return min(candidates, key=lambda item: item["score"])


def _fit_constrained(objective, parameters, interest_index, fixed_value, start, max_sweeps):
    nuisance_indices = [i for i in range(len(parameters)) if i != interest_index]
    full_start = list(start)
    full_start[interest_index] = fixed_value
    if not nuisance_indices:
        score = objective(full_start)
        if not math.isfinite(score):
            raise ValueError("fixed-parameter fit did not produce a valid thermal model")
        return {"values": full_start, "score": score, "converged": True, "sweeps": 0}
    nuisance_parameters = [parameters[i] for i in nuisance_indices]
    nuisance_start = [full_start[i] for i in nuisance_indices]

    def nuisance_objective(nuisance_values):
        full = list(full_start)
        for index, value in zip(nuisance_indices, nuisance_values):
            full[index] = value
        return objective(full)

    nuisance_values, score, converged, sweeps = _coordinate_optimize(
        nuisance_objective, nuisance_parameters, nuisance_start, max_sweeps
    )
    full_values = list(full_start)
    for index, value in zip(nuisance_indices, nuisance_values):
        full_values[index] = value
    return {
        "values": full_values, "score": score,
        "converged": converged, "sweeps": sweeps,
    }


def _predict_means(model_type, prepared_runs, parameters, vector):
    solver = _thermal_solver(model_type)
    means = []
    for prepared in prepared_runs:
        run = prepared["run"]
        model_case = copy.deepcopy(run["model_case"])
        for parameter, value in zip(parameters, vector):
            _apply_target(model_case, model_type, parameter["target"], value)
        outputs = _extract_outputs(model_type, solver(model_case))
        means.append([
            _number(outputs[observation["output_key"]], "bootstrap.model_mean")
            for observation in run["observations"]
        ])
    return means


def _simulate_runs(prepared_runs, means, rng):
    simulated = []
    for prepared, run_means in zip(prepared_runs, means):
        run = copy.deepcopy(prepared["run"])
        standard_normals = [rng.gauss(0.0, 1.0) for _ in run["observations"]]
        factor = prepared["cholesky"]
        noise = [
            sum(factor[row][column] * standard_normals[column]
                for column in range(row + 1))
            for row in range(len(run_means))
        ]
        for observation, mean_value, noise_value in zip(
            run["observations"], run_means, noise
        ):
            observation["measured_temperature_c"] = mean_value + noise_value
        simulated.append({
            "run": run, "covariance": prepared["covariance"],
            "cholesky": factor, "source": prepared["source"],
            "index": prepared["index"],
        })
    return simulated


def _summary(values):
    ordered = sorted(values)

    def quantile(probability):
        position = (len(ordered) - 1) * probability
        lower, upper = int(math.floor(position)), int(math.ceil(position))
        if lower == upper:
            return ordered[lower]
        return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)

    return {
        "count": len(ordered), "minimum": ordered[0],
        "median": quantile(0.5), "p90": quantile(0.9),
        "p95_interpolated_descriptive": quantile(0.95),
        "maximum": ordered[-1],
    }


def _boundary_flags(parameters, values):
    flags = {}
    for parameter, value in zip(parameters, values):
        tolerance = max(1e-10, parameter["characteristic_scale"] * 1e-7)
        at_lower = abs(value - parameter["lower_bound"]) <= tolerance
        at_upper = abs(value - parameter["upper_bound"]) <= tolerance
        flags[parameter["id"]] = {
            "at_lower_search_bound": at_lower,
            "at_upper_search_bound": at_upper,
            "at_any_search_bound": at_lower or at_upper,
        }
    return flags


def _correlation_matrix(covariance):
    diagonal = [math.sqrt(covariance[i][i]) for i in range(len(covariance))]
    return [
        [covariance[row][column] / (diagonal[row] * diagonal[column])
         for column in range(len(covariance))]
        for row in range(len(covariance))
    ]


def calibrate_profile_likelihood_thresholds(case: dict) -> dict:
    """Calibrate profile LR cutoffs at selected null values by parametric bootstrap."""
    if not isinstance(case, dict) or case.get("operation") != "parametric_bootstrap_profile_threshold":
        raise ValueError("operation must be parametric_bootstrap_profile_threshold")
    if case.get("evidence_type") not in _EVIDENCE_TYPES:
        raise ValueError("evidence_type must identify the evidence class")
    model_type = case.get("model_type")
    _thermal_solver(model_type)
    prepared_runs = _validate_runs(case.get("calibration_runs"))
    parameters = case.get("fitted_parameters")
    parameter_ids = _prepare_parameters(parameters, model_type, prepared_runs)

    parameter_id = case.get("parameter_id")
    if parameter_id not in parameter_ids:
        raise ValueError("parameter_id must name one fitted_parameters entry")
    interest_index = [p["id"] for p in parameters].index(parameter_id)
    interest_parameter = parameters[interest_index]
    null_values = case.get("null_values")
    if not isinstance(null_values, list) or not 1 <= len(null_values) <= 7:
        raise ValueError("null_values must contain 1 through 7 candidate parameter values")
    normalized_null_values = []
    for value in null_values:
        value = _number(value, "null_values[]")
        if value < interest_parameter["lower_bound"] or value > interest_parameter["upper_bound"]:
            raise ValueError("each null value must lie within the selected parameter search bounds")
        if any(abs(value - previous) <= 1e-12 for previous in normalized_null_values):
            raise ValueError("null_values must be unique")
        normalized_null_values.append(value)

    confidence_level = case.get("confidence_level", 0.95)
    if confidence_level not in _ASYMPTOTIC_THRESHOLDS:
        raise ValueError("confidence_level must be one of 0.90, 0.95 or 0.99")
    asymptotic_threshold = _ASYMPTOTIC_THRESHOLDS[confidence_level]
    replicates = case.get("bootstrap_replicates", 100)
    if isinstance(replicates, bool) or not isinstance(replicates, int) or not 20 <= replicates <= 500:
        raise ValueError("bootstrap_replicates must be an integer from 20 through 500")
    seed = case.get("random_seed", 20261210)
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("random_seed must be an integer")
    max_sweeps = case.get("max_optimizer_sweeps", 8)
    if isinstance(max_sweeps, bool) or not isinstance(max_sweeps, int) or not 1 <= max_sweeps <= 30:
        raise ValueError("max_optimizer_sweeps must be an integer from 1 through 30")
    max_starts = case.get("max_optimizer_starts", 3)
    if isinstance(max_starts, bool) or not isinstance(max_starts, int) or not 2 <= max_starts <= 4:
        raise ValueError("max_optimizer_starts must be an integer from 2 through 4")

    initial_vector = [p["initial_value"] for p in parameters]
    observed_objective = lambda vector: _objective(
        model_type, prepared_runs, parameters, vector
    )
    unrestricted_fit = _fit_unrestricted(
        observed_objective, parameters, initial_vector, max_starts, max_sweeps
    )
    _predict_means(model_type, prepared_runs, parameters, unrestricted_fit["values"])

    results = []
    for null_index, null_value in enumerate(normalized_null_values):
        constrained_observed = _fit_constrained(
            observed_objective, parameters, interest_index, null_value,
            unrestricted_fit["values"], max_sweeps,
        )
        observed_lr = max(
            0.0, constrained_observed["score"] - unrestricted_fit["score"]
        )
        null_means = _predict_means(
            model_type, prepared_runs, parameters, constrained_observed["values"]
        )
        rng = random.Random(seed + null_index * 1000003)
        lr_statistics = []
        failed_replicates = 0
        nonnested_numerical_count = 0
        unrestricted_nonconverged = 0
        constrained_nonconverged = 0

        for _ in range(replicates):
            simulated_runs = _simulate_runs(prepared_runs, null_means, rng)
            simulated_objective = lambda vector, data=simulated_runs: _objective(
                model_type, data, parameters, vector
            )
            try:
                constrained_fit = _fit_constrained(
                    simulated_objective, parameters, interest_index, null_value,
                    constrained_observed["values"], max_sweeps,
                )
                # The constrained optimum is a feasible point of the full
                # model. Seed the unrestricted fit from it so the nesting
                # inequality is respected even with a local optimizer.
                full_fit = _fit_unrestricted(
                    simulated_objective, parameters,
                    constrained_fit["values"], max_starts, max_sweeps,
                )
            except (ValueError, KeyError, TypeError, OverflowError):
                failed_replicates += 1
                continue

            if not full_fit["converged"]:
                unrestricted_nonconverged += 1
            if not constrained_fit["converged"]:
                constrained_nonconverged += 1
            difference = constrained_fit["score"] - full_fit["score"]
            if difference < -1e-7:
                nonnested_numerical_count += 1
                failed_replicates += 1
                continue
            lr_statistics.append(max(0.0, difference))

        minimum_valid = max(10, math.ceil(replicates * 0.9))
        if len(lr_statistics) < minimum_valid:
            raise ValueError(
                f"null value {null_value} has only {len(lr_statistics)} valid bootstrap fits; "
                f"at least {minimum_valid} are required"
            )
        ordered = sorted(lr_statistics)
        rank = min(len(ordered), math.ceil((len(ordered) + 1) * confidence_level))
        bootstrap_cutoff = ordered[rank - 1]
        null_boundary = _boundary_flags(
            [interest_parameter], [null_value]
        )[parameter_id]
        results.append({
            "null_value": null_value,
            "observed_profile_chi_square": constrained_observed["score"],
            "observed_likelihood_ratio_statistic": observed_lr,
            "bootstrap_critical_value": bootstrap_cutoff,
            "confidence_level": confidence_level,
            "bootstrap_order_statistic_rank_1_based": rank,
            "bootstrap_valid_replicates": len(lr_statistics),
            "bootstrap_failed_replicates": failed_replicates,
            "bootstrap_likelihood_ratio_summary": _summary(lr_statistics),
            "bootstrap_likelihood_ratio_statistics": lr_statistics,
            "bootstrap_accepts_null": observed_lr <= bootstrap_cutoff,
            "asymptotic_chi_square_critical_value": asymptotic_threshold,
            "asymptotic_accepts_null": observed_lr <= asymptotic_threshold,
            "bootstrap_cutoff_minus_asymptotic": bootstrap_cutoff - asymptotic_threshold,
            "null_value_at_parameter_search_boundary": null_boundary["at_any_search_bound"],
            "null_boundary_flags": null_boundary,
            "constrained_null_parameter_estimates": {
                p["id"]: value for p, value in zip(parameters, constrained_observed["values"])
            },
            "constrained_null_nuisance_optimizer_converged": constrained_observed["converged"],
            "constrained_null_nuisance_optimizer_sweeps": constrained_observed["sweeps"],
            "bootstrap_unrestricted_nonconverged_fit_count": unrestricted_nonconverged,
            "bootstrap_constrained_nonconverged_fit_count": constrained_nonconverged,
            "bootstrap_nonnested_numerical_count": nonnested_numerical_count,
        })

    covariance_summary = []
    for prepared in prepared_runs:
        correlation = _correlation_matrix(prepared["covariance"])
        maximum = max(
            (abs(correlation[row][column])
             for row in range(len(correlation))
             for column in range(len(correlation)) if row != column),
            default=0.0,
        )
        covariance_summary.append({
            "run_id": prepared["run"]["run_id"],
            "observation_count": len(correlation),
            "error_model": (
                "known_covariance_gaussian" if prepared["source"].startswith("caller")
                else "independent_gaussian"
            ),
            "correlation_matrix": correlation,
            "maximum_absolute_off_diagonal_correlation": maximum,
        })

    return {
        "case_id": case.get("case_id", "UNNAMED"),
        "operation": "parametric_bootstrap_profile_threshold",
        "model_type": model_type,
        "evidence_type": case["evidence_type"],
        "fitting_data_scope": "calibration_runs_only",
        "parameter_of_interest": {
            "parameter_id": parameter_id,
            "target": interest_parameter["target"],
            "search_bounds": {
                "lower": interest_parameter["lower_bound"],
                "upper": interest_parameter["upper_bound"],
            },
        },
        "best_fit": {
            "calibration_chi_square": unrestricted_fit["score"],
            "parameter_estimates": {
                p["id"]: value for p, value in zip(parameters, unrestricted_fit["values"])
            },
            "optimizer_converged": unrestricted_fit["converged"],
            "optimizer_sweeps": unrestricted_fit["sweeps"],
            "parameter_search_bound_flags": _boundary_flags(
                parameters, unrestricted_fit["values"]
            ),
        },
        "bootstrap_design": {
            "method": "PARAMETRIC_BOOTSTRAP_UNDER_EACH_FIXED_NULL_VALUE",
            "replicates_requested_per_null_value": replicates,
            "random_seed": seed,
            "confidence_level": confidence_level,
            "critical_value_order_statistic": (
                "sorted_LR[ceil((B_valid+1)*confidence_level)] with rank capped at B_valid"
            ),
            "minimum_valid_replicates": max(10, math.ceil(replicates * 0.9)),
            "optimizer": "bounded_coordinate_search_with_golden_section_and_deterministic_multistart",
            "max_optimizer_starts": max_starts,
            "max_optimizer_sweeps": max_sweeps,
            "null_fit_generates_simulated_data": True,
            "unrestricted_and_constrained_models_refitted_for_each_replicate": True,
        },
        "measurement_error_model": {
            "distribution": "multivariate_gaussian",
            "covariance_is_known_and_fixed": True,
            "correlated_residuals_supported_when_full_covariance_is_supplied": True,
            "covariance_is_not_estimated_from_bootstrap_data": True,
            "run_covariance_summaries": covariance_summary,
        },
        "asymptotic_reference": {
            "distribution": "chi_square", "degrees_of_freedom": 1,
            "critical_value": asymptotic_threshold,
            "confidence_level": confidence_level,
        },
        "null_value_calibrations": results,
        "verdict": "PARAMETRIC_BOOTSTRAP_PROFILE_LR_CUTOFFS_CONDITIONAL_ON_DECLARED_MODEL_AND_KNOWN_ERROR_COVARIANCE",
        "limitations": [
            "Bootstrap cutoffs are conditional on the fitted constrained null model and specified experimental design; they do not protect against model-form discrepancy or omitted thermal paths.",
            "The empirical upper quantile is discrete and imprecise for small replicate counts; use substantially more replicates for reporting-grade tail quantiles and assess Monte Carlo uncertainty.",
            "The deterministic bounded coordinate optimizer is not a global optimizer; nonconverged fits and failed replicates are reported and can invalidate the calibration if frequent.",
            "The covariance matrix must be supplied from an external measurement model or justified estimate; this tool checks positive definiteness but does not identify AR(1), sensor drift, shared bias or covariance parameters.",
            "Only Gaussian known-covariance measurement errors are supported. Non-Gaussian errors, heteroscedastic model parameters, random effects and process noise require a different likelihood/simulator.",
            "The method calibrates one-parameter profile likelihood-ratio statistics at supplied null values; it does not directly produce continuous confidence interval endpoints or simultaneous prediction bands.",
            "Boundary-aware bootstrap samples are generated at the fixed null value, but bootstrap calibration does not guarantee nominal coverage under model misspecification or poor optimizer performance.",
            "Synthetic examples and CI tests do not establish thermal accuracy, product duty rating, safety approval, HIL or real-motor validation.",
        ],
    }



def _random_state_to_json(state):
    """Convert random.Random state to a JSON-safe representation."""
    return [state[0], list(state[1]), state[2]]


def _random_state_from_json(state):
    if (
        not isinstance(state, list) or len(state) != 3
        or not isinstance(state[0], int)
        or not isinstance(state[1], list)
        or any(isinstance(value, bool) or not isinstance(value, int)
               for value in state[1])
        or (state[2] is not None and not isinstance(state[2], (int, float)))
    ):
        raise ValueError("bootstrap checkpoint contains an invalid random generator state")
    return (state[0], tuple(state[1]), state[2])


def calibrate_profile_likelihood_thresholds_incremental(
    case: dict, replicate_state: dict | None = None, progress_callback=None
) -> dict:
    """Calibrate one null value while reusing previously completed bootstrap fits.

    The checkpoint stores one outcome per attempted replicate and the exact
    random.Random state after the last committed attempt. It is intentionally
    limited to one null value because the adaptive profile caller evaluates
    one parameter value at a time.
    """
    import hashlib

    if not isinstance(case, dict) or case.get("operation") != "parametric_bootstrap_profile_threshold":
        raise ValueError("operation must be parametric_bootstrap_profile_threshold")
    if case.get("evidence_type") not in _EVIDENCE_TYPES:
        raise ValueError("evidence_type must identify the evidence class")
    model_type = case.get("model_type")
    _thermal_solver(model_type)
    prepared_runs = _validate_runs(case.get("calibration_runs"))
    parameters = case.get("fitted_parameters")
    parameter_ids = _prepare_parameters(parameters, model_type, prepared_runs)
    parameter_id = case.get("parameter_id")
    if parameter_id not in parameter_ids:
        raise ValueError("parameter_id must name one fitted_parameters entry")
    interest_index = [item["id"] for item in parameters].index(parameter_id)
    interest_parameter = parameters[interest_index]
    null_values = case.get("null_values")
    if not isinstance(null_values, list) or len(null_values) != 1:
        raise ValueError("incremental bootstrap calibration requires exactly one null value")
    null_value = _number(null_values[0], "null_values[]")
    if null_value < interest_parameter["lower_bound"] or null_value > interest_parameter["upper_bound"]:
        raise ValueError("null value must lie within the selected parameter search bounds")

    confidence_level = case.get("confidence_level", 0.95)
    if confidence_level not in _ASYMPTOTIC_THRESHOLDS:
        raise ValueError("confidence_level must be one of 0.90, 0.95 or 0.99")
    asymptotic_threshold = _ASYMPTOTIC_THRESHOLDS[confidence_level]
    replicates = case.get("bootstrap_replicates", 100)
    if isinstance(replicates, bool) or not isinstance(replicates, int) or not 20 <= replicates <= 500:
        raise ValueError("bootstrap_replicates must be an integer from 20 through 500")
    seed = case.get("random_seed", 20261210)
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("random_seed must be an integer")
    max_sweeps = case.get("max_optimizer_sweeps", 8)
    if isinstance(max_sweeps, bool) or not isinstance(max_sweeps, int) or not 1 <= max_sweeps <= 30:
        raise ValueError("max_optimizer_sweeps must be an integer from 1 through 30")
    max_starts = case.get("max_optimizer_starts", 3)
    if isinstance(max_starts, bool) or not isinstance(max_starts, int) or not 2 <= max_starts <= 4:
        raise ValueError("max_optimizer_starts must be an integer from 2 through 4")

    identity_case = copy.deepcopy(case)
    identity_case.pop("bootstrap_replicates", None)
    identity_json = json.dumps(
        identity_case, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    case_fingerprint = hashlib.sha256(identity_json.encode("utf-8")).hexdigest()

    if replicate_state is None:
        replicate_state = {}
    if not isinstance(replicate_state, dict):
        raise ValueError("replicate_state must be an object")
    if not replicate_state:
        replicate_state.update({
            "state_version": 2,
            "case_fingerprint": case_fingerprint,
            "seed": seed,
            "null_value": null_value,
            "attempt_records": [],
            "rng_state": None,
            "observed": None,
        })
    elif (
        replicate_state.get("state_version") != 2
        or replicate_state.get("case_fingerprint") != case_fingerprint
        or replicate_state.get("seed") != seed
        or replicate_state.get("null_value") != null_value
    ):
        raise ValueError("bootstrap replicate checkpoint does not match the current null-value input")
    attempts = replicate_state.get("attempt_records")
    if not isinstance(attempts, list):
        raise ValueError("bootstrap replicate checkpoint has invalid attempt_records")
    # A longer cached prefix is safe: only the requested prefix is reported.
    if len(attempts) > 500:
        raise ValueError("bootstrap replicate checkpoint exceeds the supported replicate limit")
    if attempts and (
        replicate_state.get("rng_state") is None
        or replicate_state.get("observed") is None
    ):
        raise ValueError(
            "bootstrap replicate checkpoint is missing observed-fit or random-generator state"
        )
    required_attempt_fields = {
        "lr", "failed", "nonnested_numerical",
        "unrestricted_nonconverged", "constrained_nonconverged",
        "optimizer_fit_invocations", "optimizer_sweeps_completed",
    }
    for index, attempt in enumerate(attempts):
        if (
            not isinstance(attempt, dict)
            or not required_attempt_fields.issubset(attempt)
            or not isinstance(attempt["failed"], bool)
        ):
            raise ValueError(
                f"bootstrap replicate checkpoint attempt {index} is malformed"
            )
        for counter_name in (
            "nonnested_numerical",
            "unrestricted_nonconverged",
            "constrained_nonconverged",
            "optimizer_fit_invocations",
            "optimizer_sweeps_completed",
        ):
            counter = attempt[counter_name]
            if isinstance(counter, bool) or not isinstance(counter, int) or counter < 0:
                raise ValueError(
                    f"bootstrap replicate checkpoint attempt {index} has invalid {counter_name}"
                )
        lr = attempt["lr"]
        if attempt["failed"]:
            if lr is not None:
                raise ValueError(
                    f"failed bootstrap replicate checkpoint attempt {index} must not contain an LR value"
                )
        elif (
            isinstance(lr, bool)
            or not isinstance(lr, (int, float))
            or not math.isfinite(float(lr))
            or float(lr) < 0.0
        ):
            raise ValueError(
                f"bootstrap replicate checkpoint attempt {index} has an invalid LR value"
            )

    initial_vector = [item["initial_value"] for item in parameters]
    observed_objective = lambda vector: _objective(
        model_type, prepared_runs, parameters, vector
    )

    observed = replicate_state.get("observed")
    if observed is None:
        unrestricted_fit = _fit_unrestricted(
            observed_objective, parameters, initial_vector, max_starts, max_sweeps
        )
        _predict_means(model_type, prepared_runs, parameters, unrestricted_fit["values"])
        constrained_observed = _fit_constrained(
            observed_objective, parameters, interest_index, null_value,
            unrestricted_fit["values"], max_sweeps,
        )
        observed_lr = max(
            0.0, constrained_observed["score"] - unrestricted_fit["score"]
        )
        null_means = _predict_means(
            model_type, prepared_runs, parameters, constrained_observed["values"]
        )
        observed = {
            "optimizer_fit_invocations": 2,
            "optimizer_sweeps_completed": int(unrestricted_fit.get("sweeps", 0))
            + int(constrained_observed.get("sweeps", 0)),
            "unrestricted_fit": unrestricted_fit,
            "constrained_observed_fit": constrained_observed,
            "observed_lr": observed_lr,
            "null_means": null_means,
        }
        replicate_state["observed"] = observed
    else:
        required_observed = {
            "unrestricted_fit", "constrained_observed_fit", "observed_lr", "null_means",
            "optimizer_fit_invocations", "optimizer_sweeps_completed",
        }
        if not isinstance(observed, dict) or not required_observed.issubset(observed):
            raise ValueError("bootstrap replicate checkpoint has invalid observed-fit state")
        for counter_name in ("optimizer_fit_invocations", "optimizer_sweeps_completed"):
            counter = observed[counter_name]
            if isinstance(counter, bool) or not isinstance(counter, int) or counter < 0:
                raise ValueError(
                    f"bootstrap replicate checkpoint has invalid observed {counter_name}"
                )
        unrestricted_fit = observed["unrestricted_fit"]
        constrained_observed = observed["constrained_observed_fit"]
        observed_lr = observed["observed_lr"]
        null_means = observed["null_means"]

    rng = random.Random(seed)
    if replicate_state.get("rng_state") is not None:
        rng.setstate(_random_state_from_json(replicate_state["rng_state"]))
    else:
        replicate_state["rng_state"] = _random_state_to_json(rng.getstate())

    attempts = replicate_state["attempt_records"]
    for _attempt_index in range(len(attempts), replicates):
        simulated_runs = _simulate_runs(prepared_runs, null_means, rng)
        simulated_objective = lambda vector, data=simulated_runs: _objective(
            model_type, data, parameters, vector
        )
        attempt = {
            "lr": None,
            "failed": False,
            "nonnested_numerical": 0,
            "unrestricted_nonconverged": 0,
            "constrained_nonconverged": 0,
            "optimizer_fit_invocations": 0,
            "optimizer_sweeps_completed": 0,
        }
        try:
            attempt["optimizer_fit_invocations"] += 1
            constrained_fit = _fit_constrained(
                simulated_objective, parameters, interest_index, null_value,
                constrained_observed["values"], max_sweeps,
            )
            attempt["optimizer_sweeps_completed"] += int(constrained_fit.get("sweeps", 0))
            # The constrained optimum is feasible for the full model; using it
            # as the unrestricted start preserves the nested-model inequality.
            attempt["optimizer_fit_invocations"] += 1
            full_fit = _fit_unrestricted(
                simulated_objective, parameters,
                constrained_fit["values"], max_starts, max_sweeps,
            )
            attempt["optimizer_sweeps_completed"] += int(full_fit.get("sweeps", 0))
        except (ValueError, KeyError, TypeError, OverflowError):
            attempt["failed"] = True
        else:
            attempt["unrestricted_nonconverged"] = int(not full_fit["converged"])
            attempt["constrained_nonconverged"] = int(not constrained_fit["converged"])
            difference = constrained_fit["score"] - full_fit["score"]
            if difference < -1e-7:
                attempt["nonnested_numerical"] = 1
                attempt["failed"] = True
            else:
                attempt["lr"] = max(0.0, difference)

        attempts.append(attempt)
        replicate_state["rng_state"] = _random_state_to_json(rng.getstate())
        if progress_callback is not None:
            progress_callback(replicate_state)

    selected_attempts = attempts[:replicates]
    lr_statistics = [
        float(item["lr"]) for item in selected_attempts
        if not item["failed"] and item["lr"] is not None
    ]
    failed_replicates = sum(int(item["failed"]) for item in selected_attempts)
    nonnested_numerical_count = sum(
        int(item["nonnested_numerical"]) for item in selected_attempts
    )
    unrestricted_nonconverged = sum(
        int(item["unrestricted_nonconverged"]) for item in selected_attempts
    )
    constrained_nonconverged = sum(
        int(item["constrained_nonconverged"]) for item in selected_attempts
    )
    minimum_valid = max(10, math.ceil(replicates * 0.9))
    if len(lr_statistics) < minimum_valid:
        raise ValueError(
            f"null value {null_value} has only {len(lr_statistics)} valid bootstrap fits; "
            f"at least {minimum_valid} are required"
        )

    ordered = sorted(lr_statistics)
    rank = min(len(ordered), math.ceil((len(ordered) + 1) * confidence_level))
    bootstrap_cutoff = ordered[rank - 1]
    null_boundary = _boundary_flags([interest_parameter], [null_value])
    return {
        "case_id": case.get("case_id", "UNNAMED"),
        "operation": "parametric_bootstrap_profile_threshold",
        "model_type": model_type,
        "evidence_type": case["evidence_type"],
        "fitting_data_scope": "calibration_runs_only",
        "parameter_of_interest": {
            "parameter_id": parameter_id,
            "target": interest_parameter["target"],
            "search_bounds": {
                "lower": interest_parameter["lower_bound"],
                "upper": interest_parameter["upper_bound"],
            },
        },
        "best_fit": {
            "calibration_chi_square": unrestricted_fit["score"],
            "parameter_estimates": {
                item["id"]: value for item, value in zip(parameters, unrestricted_fit["values"])
            },
            "optimizer_converged": unrestricted_fit["converged"],
            "optimizer_sweeps": unrestricted_fit["sweeps"],
            "parameter_search_bound_flags": _boundary_flags(
                parameters, unrestricted_fit["values"]
            ),
        },
        "bootstrap_design": {
            "method": "PARAMETRIC_BOOTSTRAP_UNDER_EACH_FIXED_NULL_VALUE",
            "replicates_requested_per_null_value": replicates,
            "random_seed": seed,
            "confidence_level": confidence_level,
            "critical_value_order_statistic": (
                "sorted_LR[ceil((B_valid+1)*confidence_level)] with rank capped at B_valid"
            ),
            "minimum_valid_replicates": minimum_valid,
            "optimizer": "bounded_coordinate_search_with_golden_section_and_deterministic_multistart",
            "max_optimizer_starts": max_starts,
            "max_optimizer_sweeps": max_sweeps,
            "null_fit_generates_simulated_data": True,
            "unrestricted_and_constrained_models_refitted_for_each_replicate": True,
            "incremental_replicate_cache": True,
            "cached_attempts_available": len(attempts),
            "observed_optimizer_fit_invocations": observed["optimizer_fit_invocations"],
            "observed_optimizer_sweeps_completed": observed["optimizer_sweeps_completed"],
            "bootstrap_optimizer_fit_invocations": sum(
                int(item["optimizer_fit_invocations"]) for item in selected_attempts
            ),
            "bootstrap_optimizer_sweeps_completed": sum(
                int(item["optimizer_sweeps_completed"]) for item in selected_attempts
            ),
        },
        "measurement_error_model": {
            "distribution": "multivariate_gaussian",
            "covariance_is_known_and_fixed": True,
            "correlated_residuals_supported_when_full_covariance_is_supplied": True,
            "covariance_is_not_estimated_from_bootstrap_data": True,
            "run_covariance_summaries": [
                {
                    "run_id": prepared["run"]["run_id"],
                    "observation_count": len(_correlation_matrix(prepared["covariance"])),
                    "error_model": (
                        "known_covariance_gaussian" if prepared["source"].startswith("caller")
                        else "independent_gaussian"
                    ),
                    "correlation_matrix": _correlation_matrix(prepared["covariance"]),
                    "maximum_absolute_off_diagonal_correlation": max(
                        (
                            abs(_correlation_matrix(prepared["covariance"])[row][column])
                            for row in range(len(_correlation_matrix(prepared["covariance"])))
                            for column in range(len(_correlation_matrix(prepared["covariance"])))
                            if row != column
                        ),
                        default=0.0,
                    ),
                }
                for prepared in prepared_runs
            ],
        },
        "asymptotic_reference": {
            "distribution": "chi_square",
            "degrees_of_freedom": 1,
            "critical_value": asymptotic_threshold,
            "confidence_level": confidence_level,
        },
        "null_value_calibrations": [{
            "null_value": null_value,
            "observed_profile_chi_square": constrained_observed["score"],
            "observed_likelihood_ratio_statistic": observed_lr,
            "bootstrap_critical_value": bootstrap_cutoff,
            "confidence_level": confidence_level,
            "bootstrap_order_statistic_rank_1_based": rank,
            "bootstrap_valid_replicates": len(lr_statistics),
            "bootstrap_failed_replicates": failed_replicates,
            "bootstrap_likelihood_ratio_summary": _summary(lr_statistics),
            "bootstrap_likelihood_ratio_statistics": lr_statistics,
            "bootstrap_accepts_null": observed_lr <= bootstrap_cutoff,
            "asymptotic_chi_square_critical_value": asymptotic_threshold,
            "asymptotic_accepts_null": observed_lr <= asymptotic_threshold,
            "bootstrap_cutoff_minus_asymptotic": bootstrap_cutoff - asymptotic_threshold,
            "null_value_at_parameter_search_boundary": null_boundary[parameter_id]["at_any_search_bound"],
            "null_boundary_flags": null_boundary[parameter_id],
            "constrained_null_parameter_estimates": {
                item["id"]: value
                for item, value in zip(parameters, constrained_observed["values"])
            },
            "constrained_null_nuisance_optimizer_converged": constrained_observed["converged"],
            "constrained_null_nuisance_optimizer_sweeps": constrained_observed["sweeps"],
            "bootstrap_unrestricted_nonconverged_fit_count": unrestricted_nonconverged,
            "bootstrap_constrained_nonconverged_fit_count": constrained_nonconverged,
            "bootstrap_nonnested_numerical_count": nonnested_numerical_count,
        }],
        "verdict": "PARAMETRIC_BOOTSTRAP_PROFILE_LR_CUTOFFS_CONDITIONAL_ON_DECLARED_MODEL_AND_KNOWN_ERROR_COVARIANCE",
        "limitations": [
            "Bootstrap cutoffs are conditional on the fitted constrained null model and specified experimental design; they do not protect against model-form discrepancy or omitted thermal paths.",
            "The empirical upper quantile is discrete and imprecise for small replicate counts; use substantially more replicates for reporting-grade tail quantiles and assess Monte Carlo uncertainty.",
            "The deterministic bounded coordinate optimizer is not a global optimizer; nonconverged fits and failed replicates are reported and can invalidate the calibration if frequent.",
            "The covariance matrix must be supplied from an external measurement model or justified estimate; this tool checks positive definiteness but does not identify AR(1), sensor drift, shared bias or covariance parameters.",
            "Only Gaussian known-covariance measurement errors are supported. Non-Gaussian errors, heteroscedastic model parameters, random effects and process noise require a different likelihood/simulator.",
            "The method calibrates one-parameter profile likelihood-ratio statistics at supplied null values; it does not directly produce continuous confidence interval endpoints or simultaneous prediction bands.",
            "Boundary-aware bootstrap samples are generated at the fixed null value, but bootstrap calibration does not guarantee nominal coverage under model misspecification or poor optimizer performance.",
            "Synthetic examples and CI tests do not establish thermal accuracy, product duty rating, safety approval, HIL or real-motor validation.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        case = json.loads(args.input_json.read_text(encoding="utf-8"))
        result = calibrate_profile_likelihood_thresholds(case)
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
