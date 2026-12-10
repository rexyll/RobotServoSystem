#!/usr/bin/env python3
"""Joint thermal-parameter uncertainty propagation and profile-likelihood inference.

The Monte Carlo path supports independent marginals or a Gaussian copula.
The profile-likelihood path fits only calibration runs and re-optimizes nuisance
parameters while each parameter of interest is fixed on a bounded grid.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import random
from pathlib import Path
from statistics import NormalDist, mean, stdev

try:
    from servo_motor_lptn import calculate_lptn_case
    from servo_motor_thermal_model import calculate_thermal_case
    from servo_motor_thermal_uncertainty import (
        _allowed_target, _apply_target, _draw, _extract_outputs,
        _number, _quantile, _validate_target_distribution,
    )
except ImportError:
    from .servo_motor_lptn import calculate_lptn_case
    from .servo_motor_thermal_model import calculate_thermal_case
    from .servo_motor_thermal_uncertainty import (
        _allowed_target, _apply_target, _draw, _extract_outputs,
        _number, _quantile, _validate_target_distribution,
    )

CHI2_1_95 = 3.841458820694124
_GOLDEN = (math.sqrt(5.0) - 1.0) / 2.0


def _pearson(x_values, y_values):
    if len(x_values) != len(y_values) or len(x_values) < 2:
        return None
    x_mean, y_mean = mean(x_values), mean(y_values)
    x_var = sum((x - x_mean) ** 2 for x in x_values)
    y_var = sum((y - y_mean) ** 2 for y in y_values)
    if x_var <= 0.0 or y_var <= 0.0:
        return None
    covariance = sum((x - x_mean) * (y - y_mean)
                     for x, y in zip(x_values, y_values))
    return covariance / math.sqrt(x_var * y_var)


def _correlation_cholesky(matrix, size):
    if not isinstance(matrix, list) or len(matrix) != size:
        raise ValueError("latent_normal_correlation_matrix must be square and match uncertainty_inputs")
    rows = []
    for i, row in enumerate(matrix):
        if not isinstance(row, list) or len(row) != size:
            raise ValueError("latent_normal_correlation_matrix must be square and match uncertainty_inputs")
        rows.append([_number(value, f"correlation[{i}]") for value in row])
    tol = 1e-10
    for i in range(size):
        if abs(rows[i][i] - 1.0) > tol:
            raise ValueError("latent normal correlation matrix diagonal entries must equal 1")
        for j in range(size):
            if abs(rows[i][j]) > 1.0 + tol:
                raise ValueError("latent normal correlations must be within [-1, 1]")
            if abs(rows[i][j] - rows[j][i]) > tol:
                raise ValueError("latent normal correlation matrix must be symmetric")

    # Semidefinite Cholesky: singular PSD matrices (e.g. perfect correlation)
    # are accepted; a negative pivot or inconsistent zero pivot is rejected.
    lower = [[0.0] * size for _ in range(size)]
    for i in range(size):
        for j in range(i + 1):
            residual = rows[i][j] - sum(lower[i][k] * lower[j][k]
                                        for k in range(j))
            if i == j:
                if residual < -tol:
                    raise ValueError("latent normal correlation matrix must be positive semidefinite")
                lower[i][j] = math.sqrt(max(0.0, residual))
            elif lower[j][j] > tol:
                lower[i][j] = residual / lower[j][j]
            elif abs(residual) > tol:
                raise ValueError("latent normal correlation matrix must be positive semidefinite")
    return lower


def _marginal_quantile(distribution, probability):
    p = min(1.0 - 1e-12, max(1e-12, probability))
    kind = distribution["type"]
    if kind == "normal":
        return float(distribution["mean"]) + float(distribution["standard_deviation"]) * NormalDist().inv_cdf(p)
    if kind == "lognormal":
        return float(distribution["median"]) * math.exp(
            float(distribution["log_standard_deviation"]) * NormalDist().inv_cdf(p)
        )
    lower = float(distribution["lower"])
    upper = float(distribution["upper"])
    if kind == "rectangular":
        return lower + p * (upper - lower)
    if kind == "triangular":
        mode = float(distribution["mode"])
        width = upper - lower
        if width == 0.0:
            return lower
        split = (mode - lower) / width
        if p < split:
            return lower + math.sqrt(p * width * (mode - lower))
        return upper - math.sqrt((1.0 - p) * width * (upper - mode))
    raise ValueError("unsupported marginal distribution")


def _thermal_solver(model_type):
    if model_type == "single_node_winding":
        return calculate_thermal_case
    if model_type == "multi_node_lptn":
        return calculate_lptn_case
    raise ValueError("model_type must be single_node_winding or multi_node_lptn")


def propagate_joint_thermal_uncertainty(case: dict) -> dict:
    """Propagate marginal distributions through the existing thermal models."""
    if not isinstance(case, dict) or case.get("operation") != "joint_uncertainty":
        raise ValueError("operation must be joint_uncertainty")
    if case.get("evidence_type") not in {
        "synthetic_calculation", "measured", "estimated",
        "identified", "manufacturer_documentation"
    }:
        raise ValueError("evidence_type must identify the uncertainty evidence class")
    model_type = case.get("model_type")
    solver = _thermal_solver(model_type)
    nominal_case = case.get("nominal_case")
    if not isinstance(nominal_case, dict):
        raise ValueError("nominal_case must be a thermal-model input object")
    inputs = case.get("uncertainty_inputs")
    if not isinstance(inputs, list) or not inputs:
        raise ValueError("uncertainty_inputs must be a non-empty array")
    input_ids = []
    for item in inputs:
        if not isinstance(item, dict):
            raise ValueError("each uncertainty input must be an object")
        input_id = item.get("id")
        if not isinstance(input_id, str) or not input_id or input_id in input_ids:
            raise ValueError("uncertainty input ids must be unique non-empty strings")
        input_ids.append(input_id)
        _validate_target_distribution(model_type, item)

    dependence = case.get("dependence_model")
    if dependence not in {"independent_marginals", "gaussian_copula"}:
        raise ValueError("dependence_model must be independent_marginals or gaussian_copula")
    factor = None
    if dependence == "gaussian_copula":
        factor = _correlation_cholesky(
            case.get("latent_normal_correlation_matrix"), len(inputs)
        )
    elif "latent_normal_correlation_matrix" in case:
        raise ValueError("latent_normal_correlation_matrix is only valid for gaussian_copula")

    draws = case.get("draw_count", 500)
    if isinstance(draws, bool) or not isinstance(draws, int) or not 50 <= draws <= 10000:
        raise ValueError("draw_count must be an integer from 50 through 10000")
    seed = case.get("random_seed", 20261210)
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("random_seed must be an integer")
    rng = random.Random(seed)
    nominal_outputs = _extract_outputs(model_type, solver(copy.deepcopy(nominal_case)))
    output_samples = {key: [] for key in nominal_outputs}
    input_samples = {key: [] for key in input_ids}
    converged = 0

    for draw_index in range(draws):
        if dependence == "independent_marginals":
            sampled_values = [
                _draw(item["distribution"], rng) for item in inputs
            ]
        else:
            independent = [rng.gauss(0.0, 1.0) for _ in inputs]
            correlated = [
                sum(factor[i][j] * independent[j] for j in range(i + 1))
                for i in range(len(inputs))
            ]
            sampled_values = [
                _marginal_quantile(
                    item["distribution"],
                    0.5 * (1.0 + math.erf(correlated[i] / math.sqrt(2.0))),
                )
                for i, item in enumerate(inputs)
            ]

        sample_case = copy.deepcopy(nominal_case)
        for item, value in zip(inputs, sampled_values):
            _apply_target(sample_case, model_type, item["target"], value)
            input_samples[item["id"]].append(float(value))
        try:
            result = solver(sample_case)
        except ValueError as exc:
            raise ValueError(
                f"Monte Carlo draw {draw_index} produced an invalid model input: {exc}"
            ) from exc
        if result.get("periodic_steady_state_reached"):
            converged += 1
        outputs = _extract_outputs(model_type, result)
        if set(outputs) != set(output_samples):
            raise ValueError("thermal model output keys changed across Monte Carlo draws")
        for key, value in outputs.items():
            output_samples[key].append(_number(value, f"draw[{draw_index}].{key}"))

    primary = [
        key for key in nominal_outputs
        if key.startswith("cycle_end_temperature_c/") or key.startswith("peak_temperature_c/")
    ]
    output_summaries = {}
    for key, values in output_samples.items():
        output_summaries[key] = {
            "nominal_value": nominal_outputs[key],
            "mean": mean(values),
            "standard_deviation": stdev(values) if len(values) > 1 else 0.0,
            "minimum": min(values),
            "quantile_2_5_percent": _quantile(values, 0.025),
            "median": _quantile(values, 0.5),
            "quantile_97_5_percent": _quantile(values, 0.975),
            "maximum": max(values),
        }
    ids = list(input_samples)
    sample_corr = []
    for left in ids:
        sample_corr.append([
            1.0 if left == right and len(set(input_samples[left])) > 1
            else _pearson(input_samples[left], input_samples[right])
            for right in ids
        ])
    sensitivity = {
        input_id: {
            output_key: _pearson(input_values, output_samples[output_key])
            for output_key in primary
        }
        for input_id, input_values in input_samples.items()
    }
    result = {
        "case_id": case.get("case_id", "UNNAMED"),
        "operation": "joint_uncertainty",
        "model_type": model_type,
        "evidence_type": case["evidence_type"],
        "propagation_method": "MONTE_CARLO_THROUGH_EXISTING_SERVO_THERMAL_MODEL",
        "dependence_model": dependence,
        "correlation_matrix_semantics": (
            "Gaussian-copula latent standard-normal correlations; these are not generally "
            "equal to Pearson correlations of the specified marginal variables."
            if dependence == "gaussian_copula"
            else "Independent marginal draws; no cross-input dependence is represented."
        ),
        "latent_normal_correlation_matrix": (
            case["latent_normal_correlation_matrix"] if factor is not None else None
        ),
        "sample_input_pearson_correlation_matrix": sample_corr,
        "input_order": ids,
        "random_seed": seed,
        "requested_draw_count": draws,
        "accepted_draw_count": draws,
        "periodic_steady_state_fraction": converged / draws,
        "input_uncertainty_count": len(inputs),
        "output_summaries": output_summaries,
        "input_output_pearson_sensitivity": sensitivity,
        "verdict": "JOINT_INPUT_UNCERTAINTY_PROPAGATION_ONLY_NOT_EXPERIMENTAL_VALIDATION_OR_PRODUCT_RATING",
        "limitations": [
            "The Gaussian copula encodes latent-normal dependence, not an asserted physical causal relationship.",
            "Marginal distributions, matrix entries and bounds are caller-supplied evidence; no correlations are inferred from absent measurements.",
            "The model-form error, unmodeled heat paths and parameters not listed as uncertain are not propagated.",
            "Output quantiles are Monte Carlo empirical summaries, not parameter confidence intervals or guaranteed coverage intervals.",
            "Pearson summaries are descriptive and do not constitute global variance-based sensitivity analysis.",
            "The solver and synthetic examples do not establish real-motor temperature accuracy or a continuous-duty rating."
        ]
    }
    return result


def _objective_for_runs(model_type, runs, parameters, vector):
    solver = _thermal_solver(model_type)
    total = 0.0
    for run in runs:
        model_case = copy.deepcopy(run["model_case"])
        for parameter, value in zip(parameters, vector):
            _apply_target(model_case, model_type, parameter["target"], value)
        try:
            model_result = solver(model_case)
            outputs = _extract_outputs(model_type, model_result)
        except ValueError:
            return float("inf")
        for observation in run["observations"]:
            key = observation["output_key"]
            if key not in outputs:
                raise ValueError(
                    f"calibration run {run['run_id']} does not produce output_key {key}"
                )
            measured = _number(
                observation["measured_temperature_c"], "measured_temperature_c"
            )
            sigma = _number(
                observation["measurement_standard_uncertainty_c"],
                "measurement_standard_uncertainty_c", positive=True
            )
            residual = (outputs[key] - measured) / sigma
            total += residual * residual
    return total


def _golden_minimize(function, lower, upper, iterations=18):
    if upper <= lower:
        return lower, function(lower)
    a, b = lower, upper
    c = b - _GOLDEN * (b - a)
    d = a + _GOLDEN * (b - a)
    fc, fd = function(c), function(d)
    for _ in range(iterations):
        if fc <= fd:
            b, d, fd = d, c, fc
            c = b - _GOLDEN * (b - a)
            fc = function(c)
        else:
            a, c, fc = c, d, fd
            d = a + _GOLDEN * (b - a)
            fd = function(d)
    candidates = [(lower, function(lower)), (upper, function(upper)),
                  (c, fc), (d, fd)]
    return min(candidates, key=lambda item: item[1])


def _coordinate_optimize(function, parameters, start, max_sweeps):
    values = list(start)
    current = function(values)
    if not math.isfinite(current):
        raise ValueError("initial/profile parameter values do not produce a valid thermal model")
    converged = False
    sweeps = 0
    for sweep in range(max_sweeps):
        previous = list(values)
        previous_objective = current
        for index, parameter in enumerate(parameters):
            def one_dimensional(candidate):
                trial = list(values)
                trial[index] = candidate
                return function(trial)
            optimum, score = _golden_minimize(
                one_dimensional, parameter["lower_bound"], parameter["upper_bound"]
            )
            values[index] = optimum
            current = score
        sweeps = sweep + 1
        relative_change = abs(previous_objective - current) / max(1.0, abs(previous_objective))
        max_step = max(
            (abs(a - b) / max(parameter["characteristic_scale"], 1e-12)
             for a, b, parameter in zip(previous, values, parameters)),
            default=0.0
        )
        if relative_change <= 1e-9 and max_step <= 1e-5:
            converged = True
            break
    return values, current, converged, sweeps


def _profile_interval(points, best_index, threshold, best_value):
    left = best_index
    right = best_index
    while left > 0 and points[left - 1]["delta_chi_square"] <= threshold:
        left -= 1
    while right + 1 < len(points) and points[right + 1]["delta_chi_square"] <= threshold:
        right += 1

    if left == 0 and points[0]["delta_chi_square"] <= threshold:
        lower, lower_closed = points[0]["value"], False
    else:
        outside, inside = points[left - 1], points[left]
        y0, y1 = outside["delta_chi_square"], inside["delta_chi_square"]
        fraction = (threshold - y0) / (y1 - y0) if y1 != y0 else 0.0
        lower = outside["value"] + fraction * (inside["value"] - outside["value"])
        lower_closed = True

    if right == len(points) - 1 and points[-1]["delta_chi_square"] <= threshold:
        upper, upper_closed = points[-1]["value"], False
    else:
        inside, outside = points[right], points[right + 1]
        y0, y1 = inside["delta_chi_square"], outside["delta_chi_square"]
        fraction = (threshold - y0) / (y1 - y0) if y1 != y0 else 0.0
        upper = inside["value"] + fraction * (outside["value"] - inside["value"])
        upper_closed = True
    disconnected = any(
        point["delta_chi_square"] <= threshold
        for point in points[:left] + points[right + 1:]
    )
    status = (
        "disconnected_grid_confidence_set" if disconnected else
        "closed_within_search_bounds" if lower_closed and upper_closed else
        "not_closed_within_search_bounds"
    )
    return {
        "confidence_level": 0.95,
        "lower": lower,
        "upper": upper,
        "lower_crossing_found": lower_closed,
        "upper_crossing_found": upper_closed,
        "connected_component_around_profile_minimum_only": True,
        "disconnected_grid_confidence_set_detected": disconnected,
        "status": status,
        "interpretation": (
            "A boundary-limited interval is censored by the user-supplied search bounds; "
            "it must not be reported as an infinite mathematical confidence limit."
        )
    }


def profile_thermal_parameters(case: dict) -> dict:
    """Profile one thermal parameter at a time while refitting nuisance parameters."""
    if not isinstance(case, dict) or case.get("operation") != "profile_likelihood":
        raise ValueError("operation must be profile_likelihood")
    if case.get("evidence_type") not in {
        "synthetic_calculation", "measured", "estimated",
        "identified", "manufacturer_documentation"
    }:
        raise ValueError("evidence_type must identify the calibration evidence class")
    model_type = case.get("model_type")
    _thermal_solver(model_type)
    runs = case.get("calibration_runs")
    if not isinstance(runs, list) or not runs:
        raise ValueError("calibration_runs must be a non-empty array")
    run_ids = set()
    for run in runs:
        run_id = run.get("run_id") if isinstance(run, dict) else None
        if not isinstance(run_id, str) or not run_id or run_id in run_ids:
            raise ValueError("calibration run ids must be unique non-empty strings")
        run_ids.add(run_id)
        if not isinstance(run.get("model_case"), dict):
            raise ValueError(f"calibration run {run_id} requires model_case")
        observations = run.get("observations")
        if not isinstance(observations, list) or not observations:
            raise ValueError(f"calibration run {run_id} requires observations")
        for observation in observations:
            if not isinstance(observation, dict):
                raise ValueError("each calibration observation must be an object")
            if not isinstance(observation.get("output_key"), str) or not observation["output_key"]:
                raise ValueError("each observation requires a non-empty output_key")
            _number(observation.get("measured_temperature_c"), "measured_temperature_c")
            _number(
                observation.get("measurement_standard_uncertainty_c"),
                "measurement_standard_uncertainty_c", positive=True
            )

    parameters = case.get("fitted_parameters")
    if not isinstance(parameters, list) or not 1 <= len(parameters) <= 4:
        raise ValueError("fitted_parameters must contain 1 through 4 candidate parameters")
    seen_ids = set()
    for parameter in parameters:
        if not isinstance(parameter, dict):
            raise ValueError("each fitted parameter must be an object")
        parameter_id = parameter.get("id")
        if not isinstance(parameter_id, str) or not parameter_id or parameter_id in seen_ids:
            raise ValueError("fitted parameter ids must be unique non-empty strings")
        seen_ids.add(parameter_id)
        target = parameter.get("target")
        if not isinstance(target, dict) or not _allowed_target(model_type, target):
            raise ValueError(f"unsupported fitted parameter target: {target}")
        initial = _number(parameter.get("initial_value"), f"{parameter_id}.initial_value")
        lower = _number(parameter.get("lower_bound"), f"{parameter_id}.lower_bound")
        upper = _number(parameter.get("upper_bound"), f"{parameter_id}.upper_bound")
        scale = _number(parameter.get("characteristic_scale"), f"{parameter_id}.characteristic_scale", positive=True)
        if not lower < initial < upper:
            raise ValueError(f"{parameter_id} requires lower_bound < initial_value < upper_bound")
        parameter.update({
            "initial_value": initial, "lower_bound": lower,
            "upper_bound": upper, "characteristic_scale": scale
        })
        # Validate target paths and model domains against every calibration run.
        for run in runs:
            _apply_target(copy.deepcopy(run["model_case"]), model_type, target, initial)
            _apply_target(copy.deepcopy(run["model_case"]), model_type, target, lower)
            _apply_target(copy.deepcopy(run["model_case"]), model_type, target, upper)

    for run in runs:
        _objective_for_runs(model_type, [run], parameters,
                            [p["initial_value"] for p in parameters])

    confidence_level = case.get("confidence_level", 0.95)
    if confidence_level != 0.95:
        raise ValueError("V1 supports the asymptotic one-parameter 95% likelihood-ratio threshold only")
    grid_count = case.get("profile_grid_points", 9)
    if isinstance(grid_count, bool) or not isinstance(grid_count, int) or not 5 <= grid_count <= 31:
        raise ValueError("profile_grid_points must be an integer from 5 through 31")
    sweeps = case.get("max_optimizer_sweeps", 8)
    if isinstance(sweeps, bool) or not isinstance(sweeps, int) or not 1 <= sweeps <= 30:
        raise ValueError("max_optimizer_sweeps must be an integer from 1 through 30")

    objective = lambda vector: _objective_for_runs(model_type, runs, parameters, vector)
    initial_vector = [parameter["initial_value"] for parameter in parameters]
    fitted, best_chi_square, fit_converged, fit_sweeps = _coordinate_optimize(
        objective, parameters, initial_vector, sweeps
    )
    if not math.isfinite(best_chi_square):
        raise ValueError("parameter fitting did not find a valid calibration model")

    profiles = {}
    for parameter_index, parameter in enumerate(parameters):
        grid = [
            parameter["lower_bound"] + i * (
                parameter["upper_bound"] - parameter["lower_bound"]
            ) / (grid_count - 1)
            for i in range(grid_count)
        ]
        grid.append(fitted[parameter_index])
        values = sorted(set(grid))
        records = []
        for fixed_value in values:
            nuisance_indices = [
                i for i in range(len(parameters)) if i != parameter_index
            ]
            nuisance_parameters = [parameters[i] for i in nuisance_indices]
            nuisance_start = [fitted[i] for i in nuisance_indices]

            def profiled_objective(nuisance_values):
                candidate = list(fitted)
                candidate[parameter_index] = fixed_value
                for index, value in zip(nuisance_indices, nuisance_values):
                    candidate[index] = value
                return objective(candidate)

            if nuisance_indices:
                nuisance_fit, score, nuisance_converged, nuisance_sweeps = _coordinate_optimize(
                    profiled_objective, nuisance_parameters, nuisance_start, sweeps
                )
            else:
                nuisance_fit, score, nuisance_converged, nuisance_sweeps = [], objective(
                    [fixed_value]
                ), True, 0
            if not math.isfinite(score):
                score = 1e300
            nuisance_estimates = {
                parameters[index]["id"]: value
                for index, value in zip(nuisance_indices, nuisance_fit)
            }
            records.append({
                "value": fixed_value,
                "profile_chi_square": score,
                "delta_chi_square": max(0.0, score - best_chi_square),
                "nuisance_parameter_estimates": nuisance_estimates,
                "nuisance_optimizer_converged": nuisance_converged,
                "nuisance_optimizer_sweeps": nuisance_sweeps
            })
        best_index = min(range(len(records)), key=lambda i: records[i]["delta_chi_square"])
        profiles[parameter["id"]] = {
            "target": parameter["target"],
            "profile_points": records,
            "confidence_interval": _profile_interval(
                records, best_index, CHI2_1_95, fitted[parameter_index]
            ),
            "profile_minimum_grid_value": records[best_index]["value"],
            "profile_minimum_delta_chi_square": records[best_index]["delta_chi_square"]
        }

    return {
        "case_id": case.get("case_id", "UNNAMED"),
        "operation": "profile_likelihood",
        "model_type": model_type,
        "evidence_type": case["evidence_type"],
        "fitting_data_scope": "calibration_runs_only",
        "likelihood_model": "independent_gaussian_observation_errors_with_known_standard_uncertainties",
        "objective": "weighted_chi_square",
        "profile_likelihood_ratio_threshold_delta_chi_square": CHI2_1_95,
        "confidence_level": 0.95,
        "best_fit": {
            "chi_square": best_chi_square,
            "parameter_estimates": {
                parameter["id"]: value for parameter, value in zip(parameters, fitted)
            },
            "optimizer": "bounded_coordinate_search_with_golden_section_line_search",
            "optimizer_converged": fit_converged,
            "optimizer_sweeps": fit_sweeps
        },
        "parameter_profiles": profiles,
        "verdict": "CALIBRATION_PARAMETER_PROFILE_ONLY_NOT_INDEPENDENT_MODEL_VALIDATION",
        "limitations": [
            "Only calibration_runs are accepted and used; this tool has no validation-data input and must not fit held-out validation runs.",
            "Nuisance parameters are re-optimized for each fixed profile parameter value; fixed-nuisance profiles are not implemented.",
            "The bounded coordinate/golden-section optimizer is local and does not guarantee a global optimum for multimodal or strongly coupled objectives.",
            "The profile grid is finite; crossing locations are linearly interpolated and disconnected confidence regions may be missed between grid points.",
            "The 95% likelihood-ratio threshold uses an asymptotic chi-square approximation with one degree of freedom; sparse data, boundary estimates, model misspecification and correlated observation errors can invalidate nominal coverage.",
            "Measurement standard uncertainties are treated as known and observation errors as mutually independent; covariance-aware residual likelihoods are not implemented.",
            "A profile confidence interval concerns fitted model parameters under the specified likelihood, not model-form uncertainty, physical truth or product rating.",
            "Real parameter inference requires traceable measurements, justified loss inputs, sensor uncertainty, run independence and independent held-out validation."
        ]
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        case = json.loads(args.input_json.read_text(encoding="utf-8"))
        operation = case.get("operation")
        if operation == "joint_uncertainty":
            result = propagate_joint_thermal_uncertainty(case)
        elif operation == "profile_likelihood":
            result = profile_thermal_parameters(case)
        else:
            raise ValueError("operation must be joint_uncertainty or profile_likelihood")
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
