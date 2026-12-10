#!/usr/bin/env python3
"""Adaptive bootstrap profile-LR intervals and pointwise coverage assessment.

All simulations are conditional on the declared thermal model, experimental
design, and known Gaussian measurement covariance in the nested bootstrap case.
"""
from __future__ import annotations

import argparse
import binascii
import copy
import hashlib
import json
import math
import random
from pathlib import Path

try:
    from servo_motor_thermal_profile_bootstrap import (
        calibrate_profile_likelihood_thresholds,
        _prepare_parameters,
        _predict_means,
        _simulate_runs,
        _validate_runs,
    )
except ImportError:
    from .servo_motor_thermal_profile_bootstrap import (
        calibrate_profile_likelihood_thresholds,
        _prepare_parameters,
        _predict_means,
        _simulate_runs,
        _validate_runs,
    )

_LEVELS = (0.90, 0.95, 0.99)


def _integer(value, name, minimum, maximum):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer")
    if value < minimum or value > maximum:
        raise ValueError(f"{name} must be from {minimum} through {maximum}")
    return value


def _positive_number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite positive number")
    value = float(value)
    if not math.isfinite(value) or value <= 0.0:
        raise ValueError(f"{name} must be a finite positive number")
    return value


def _binomial_cdf(n, probability):
    """Stable CDF for Binomial(n, probability), n <= 500 in this tool."""
    log_probabilities = []
    for successes in range(n + 1):
        log_probability = (
            math.lgamma(n + 1)
            - math.lgamma(successes + 1)
            - math.lgamma(n - successes + 1)
            + successes * math.log(probability)
            + (n - successes) * math.log1p(-probability)
        )
        log_probabilities.append(log_probability)
    maximum = max(log_probabilities)
    masses = [math.exp(item - maximum) for item in log_probabilities]
    total = sum(masses)
    cumulative = []
    running = 0.0
    for mass in masses:
        running += mass / total
        cumulative.append(min(1.0, running))
    cumulative[-1] = 1.0
    return cumulative


def quantile_monte_carlo_interval(values, quantile, confidence=0.95):
    """Distribution-free order-statistic interval for an iid population quantile."""
    if not isinstance(values, list) or not values:
        raise ValueError("values must be a non-empty list")
    if not 0.0 < quantile < 1.0 or not 0.0 < confidence < 1.0:
        raise ValueError("quantile and confidence must lie strictly between 0 and 1")
    ordered = sorted(float(value) for value in values)
    if any(not math.isfinite(value) for value in ordered):
        raise ValueError("quantile samples must be finite")
    count = len(ordered)
    cdf = _binomial_cdf(count, quantile)
    tail = (1.0 - confidence) / 2.0

    lower_k = max(
        (index for index, probability in enumerate(cdf) if probability <= tail),
        default=-1,
    )
    lower_rank = max(1, lower_k + 1)
    upper_k = next(
        (index for index, probability in enumerate(cdf)
         if probability >= 1.0 - tail),
        None,
    )
    upper_rank = count + 1 if upper_k is None else upper_k + 1
    upper_unbounded = upper_rank > count

    return {
        "method": "EXACT_BINOMIAL_ORDER_STATISTIC_INTERVAL",
        "target_population_quantile": quantile,
        "confidence_level_for_quantile_interval": confidence,
        "bootstrap_sample_count": count,
        "lower_order_statistic_rank_1_based": lower_rank,
        "lower_value": ordered[lower_rank - 1],
        "upper_order_statistic_rank_1_based": (
            None if upper_unbounded else upper_rank
        ),
        "upper_value": None if upper_unbounded else ordered[upper_rank - 1],
        "upper_bound_unbounded": upper_unbounded,
        "interpretation": (
            "A distribution-free Monte Carlo interval for the population "
            "quantile of the conditional bootstrap LR distribution; it is "
            "not a confidence interval for the physical motor parameter."
        ),
    }


def _wilson_interval(successes, trials, confidence_z=1.959963984540054):
    if trials <= 0:
        raise ValueError("trials must be positive")
    proportion = successes / trials
    z2 = confidence_z * confidence_z
    denominator = 1.0 + z2 / trials
    center = (proportion + z2 / (2.0 * trials)) / denominator
    half_width = (
        confidence_z
        * math.sqrt(
            proportion * (1.0 - proportion) / trials
            + z2 / (4.0 * trials * trials)
        )
        / denominator
    )
    return [
        max(0.0, center - half_width),
        min(1.0, center + half_width),
    ]


def _point_seed(base_seed, value):
    encoded = format(float(value), ".17g").encode("ascii")
    return int(base_seed) + (binascii.crc32(encoded) & 0xFFFFFFFF)


def _evaluate_bootstrap_point(
    bootstrap_case, value, bootstrap_replicate_cache=None,
    checkpoint_callback=None, cache_metrics=None,
):
    candidate = copy.deepcopy(bootstrap_case)
    candidate["null_values"] = [float(value)]
    candidate["random_seed"] = _point_seed(
        candidate.get("random_seed", 20261210), value
    )
    if bootstrap_replicate_cache is None:
        calibrated = calibrate_profile_likelihood_thresholds(candidate)
    else:
        identity = copy.deepcopy(candidate)
        identity.pop("bootstrap_replicates", None)
        cache_key = hashlib.sha256(json.dumps(
            identity, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")).hexdigest()
        cache_key_existed = cache_key in bootstrap_replicate_cache
        state = bootstrap_replicate_cache.setdefault(cache_key, {})
        previous_attempts = len(state.get("attempt_records", []))
        previous_observed = isinstance(state.get("observed"), dict)
        cache_payload_reusable = previous_observed or previous_attempts > 0
        try:
            from servo_motor_thermal_profile_bootstrap import (
                calibrate_profile_likelihood_thresholds_incremental,
            )
        except ImportError:
            from .servo_motor_thermal_profile_bootstrap import (
                calibrate_profile_likelihood_thresholds_incremental,
            )
        def _record_progress(updated_state):
            bootstrap_replicate_cache[cache_key] = updated_state
            if checkpoint_callback is not None:
                checkpoint_callback(bootstrap_replicate_cache)
        calibrated = calibrate_profile_likelihood_thresholds_incremental(
            candidate, state, _record_progress
        )
        requested = int(candidate["bootstrap_replicates"])
        if cache_metrics is not None:
            reused_count = min(previous_attempts, requested)
            requested_attempts = state["attempt_records"][:requested]
            reused_attempts = requested_attempts[:reused_count]
            newly_computed_attempts = requested_attempts[reused_count:]
            observed_work = state.get("observed", {})
            reused_observed_fits = (
                int(observed_work.get("optimizer_fit_invocations", 0))
                if previous_observed else 0
            )
            computed_observed_fits = (
                0 if previous_observed
                else int(observed_work.get("optimizer_fit_invocations", 0))
            )
            reused_observed_sweeps = (
                int(observed_work.get("optimizer_sweeps_completed", 0))
                if previous_observed else 0
            )
            computed_observed_sweeps = (
                0 if previous_observed
                else int(observed_work.get("optimizer_sweeps_completed", 0))
            )
            reused_fit_invocations = sum(
                int(item["optimizer_fit_invocations"]) for item in reused_attempts
            ) + reused_observed_fits
            computed_fit_invocations = sum(
                int(item["optimizer_fit_invocations"])
                for item in newly_computed_attempts
            ) + computed_observed_fits
            reused_sweeps = sum(
                int(item["optimizer_sweeps_completed"]) for item in reused_attempts
            ) + reused_observed_sweeps
            computed_sweeps = sum(
                int(item["optimizer_sweeps_completed"])
                for item in newly_computed_attempts
            ) + computed_observed_sweeps

            cache_metrics["profile_point_calibrations"] += 1
            cache_metrics["profile_points_cache_misses"] += int(not cache_payload_reusable)
            cache_metrics["profile_points_cache_full_hits"] += int(
                cache_payload_reusable and previous_attempts >= requested
            )
            cache_metrics["profile_points_cache_partial_hits"] += int(
                cache_payload_reusable and previous_attempts < requested
            )
            cache_metrics["profile_point_cache_entries_created"] += int(not cache_key_existed)
            cache_metrics["bootstrap_replicates_requested"] += requested
            cache_metrics["bootstrap_replicates_reused"] += reused_count
            cache_metrics["bootstrap_replicates_computed"] += len(newly_computed_attempts)
            cache_metrics["optimizer_fit_invocations_reused"] += reused_fit_invocations
            cache_metrics["optimizer_fit_invocations_computed"] += computed_fit_invocations
            cache_metrics["optimizer_sweeps_reused"] += reused_sweeps
            cache_metrics["optimizer_sweeps_computed"] += computed_sweeps
    item = calibrated["null_value_calibrations"][0]
    mc_interval = quantile_monte_carlo_interval(
        item["bootstrap_likelihood_ratio_statistics"],
        item["confidence_level"],
    )
    observed_lr = item["observed_likelihood_ratio_statistic"]
    mc_upper = (
        float("inf") if mc_interval["upper_bound_unbounded"]
        else mc_interval["upper_value"]
    )
    return {
        "parameter_value": float(value),
        "observed_profile_likelihood_ratio": observed_lr,
        "bootstrap_critical_value": item["bootstrap_critical_value"],
        "bootstrap_accepts_null": item["bootstrap_accepts_null"],
        "bootstrap_cutoff_monte_carlo_interval": mc_interval,
        "bootstrap_acceptance_monte_carlo_ambiguous": (
            mc_interval["lower_value"] <= observed_lr <= mc_upper
        ),
        "bootstrap_valid_replicates": item["bootstrap_valid_replicates"],
        "bootstrap_failed_replicates": item["bootstrap_failed_replicates"],
        "bootstrap_unrestricted_nonconverged_fit_count": (
            item["bootstrap_unrestricted_nonconverged_fit_count"]
        ),
        "bootstrap_constrained_nonconverged_fit_count": (
            item["bootstrap_constrained_nonconverged_fit_count"]
        ),
        "asymptotic_chi_square_critical_value": (
            item["asymptotic_chi_square_critical_value"]
        ),
        "asymptotic_accepts_null": item["asymptotic_accepts_null"],
        "null_value_at_parameter_search_boundary": (
            item["null_value_at_parameter_search_boundary"]
        ),
    }


def adaptive_bootstrap_profile_interval(
    case, bootstrap_replicate_cache=None, checkpoint_callback=None
):
    if not isinstance(case, dict) or case.get("operation") != "adaptive_parametric_bootstrap_profile_interval":
        raise ValueError(
            "operation must be adaptive_parametric_bootstrap_profile_interval"
        )
    bootstrap_case = case.get("bootstrap_case")
    if not isinstance(bootstrap_case, dict):
        raise ValueError("bootstrap_case must be an object")
    if bootstrap_case.get("operation") != "parametric_bootstrap_profile_threshold":
        raise ValueError("bootstrap_case.operation must be parametric_bootstrap_profile_threshold")

    initial_points = _integer(
        case.get("initial_grid_points", 9), "initial_grid_points", 3, 25
    )
    max_refinements = _integer(
        case.get("max_refinement_iterations", 12),
        "max_refinement_iterations", 1, 20,
    )
    max_total_points = _integer(
        case.get("max_total_profile_points", 41),
        "max_total_profile_points", initial_points, 100,
    )
    tolerance = _positive_number(
        case.get("parameter_tolerance", 0.001), "parameter_tolerance"
    )
    parameter_id = bootstrap_case.get("parameter_id")
    parameters = bootstrap_case.get("fitted_parameters")
    selected = [
        parameter for parameter in parameters or []
        if isinstance(parameter, dict) and parameter.get("id") == parameter_id
    ]
    if len(selected) != 1:
        raise ValueError("bootstrap_case.parameter_id must identify one fitted parameter")
    lower = float(selected[0]["lower_bound"])
    upper = float(selected[0]["upper_bound"])
    if not lower < upper:
        raise ValueError("selected parameter search bounds must be increasing")

    grid = [
        lower + (upper - lower) * index / (initial_points - 1)
        for index in range(initial_points)
    ]
    evaluations = {}
    cache_metrics = {
        "cache_enabled": bootstrap_replicate_cache is not None,
        "profile_point_calibrations": 0,
        "profile_point_cache_entries_created": 0,
        "profile_points_cache_misses": 0,
        "profile_points_cache_partial_hits": 0,
        "profile_points_cache_full_hits": 0,
        "bootstrap_replicates_requested": 0,
        "bootstrap_replicates_reused": 0,
        "bootstrap_replicates_computed": 0,
        "optimizer_fit_invocations_reused": 0,
        "optimizer_fit_invocations_computed": 0,
        "optimizer_sweeps_reused": 0,
        "optimizer_sweeps_computed": 0,
    }

    def evaluate(value):
        key = float(value)
        if key not in evaluations:
            if len(evaluations) >= max_total_points:
                raise RuntimeError("max_total_profile_points budget reached")
            evaluations[key] = _evaluate_bootstrap_point(
                bootstrap_case, key, bootstrap_replicate_cache,
                checkpoint_callback, cache_metrics,
            )
        return evaluations[key]

    for value in grid:
        evaluate(value)

    boundary_brackets = []
    budget_exhausted = False
    for interval_index in range(len(grid) - 1):
        left_value, right_value = grid[interval_index:interval_index + 2]
        left_item = evaluate(left_value)
        right_item = evaluate(right_value)
        if left_item["bootstrap_accepts_null"] == right_item["bootstrap_accepts_null"]:
            continue

        low, high = left_value, right_value
        low_item, high_item = left_item, right_item
        refinement_count = 0
        while refinement_count < max_refinements and high - low > tolerance:
            midpoint = 0.5 * (low + high)
            if midpoint in evaluations:
                break
            if len(evaluations) >= max_total_points:
                budget_exhausted = True
                break
            middle_item = evaluate(midpoint)
            refinement_count += 1
            if middle_item["bootstrap_accepts_null"] == low_item["bootstrap_accepts_null"]:
                low, low_item = midpoint, middle_item
            else:
                high, high_item = midpoint, middle_item

        entering = (
            not left_item["bootstrap_accepts_null"]
            and right_item["bootstrap_accepts_null"]
        )
        accepted_item = high_item if entering else low_item
        rejected_item = low_item if entering else high_item
        boundary_brackets.append({
            "transition": "rejected_to_accepted" if entering else "accepted_to_rejected",
            "lower_parameter_bracket": low,
            "upper_parameter_bracket": high,
            "endpoint_estimate_midpoint": 0.5 * (low + high),
            "bracket_width": high - low,
            "refinements_performed": refinement_count,
            "accepted_side_parameter_value": accepted_item["parameter_value"],
            "rejected_side_parameter_value": rejected_item["parameter_value"],
            "accepted_side_monte_carlo_ambiguous": (
                accepted_item["bootstrap_acceptance_monte_carlo_ambiguous"]
            ),
            "rejected_side_monte_carlo_ambiguous": (
                rejected_item["bootstrap_acceptance_monte_carlo_ambiguous"]
            ),
            "tolerance_reached": high - low <= tolerance,
        })

    initial_status = [
        evaluate(value)["bootstrap_accepts_null"] for value in grid
    ]
    components = []
    index = 0
    while index < len(grid):
        if not initial_status[index]:
            index += 1
            continue
        first = index
        while index + 1 < len(grid) and initial_status[index + 1]:
            index += 1
        last = index
        if first == 0:
            lower_endpoint = lower
            lower_limited = True
            lower_bracket = None
        else:
            bracket = next(
                item for item in boundary_brackets
                if item["transition"] == "rejected_to_accepted"
                and item["lower_parameter_bracket"] <= grid[first]
                and item["upper_parameter_bracket"] >= grid[first - 1]
            )
            lower_endpoint = bracket["endpoint_estimate_midpoint"]
            lower_limited = False
            lower_bracket = bracket
        if last == len(grid) - 1:
            upper_endpoint = upper
            upper_limited = True
            upper_bracket = None
        else:
            bracket = next(
                item for item in boundary_brackets
                if item["transition"] == "accepted_to_rejected"
                and item["lower_parameter_bracket"] <= grid[last + 1]
                and item["upper_parameter_bracket"] >= grid[last]
            )
            upper_endpoint = bracket["endpoint_estimate_midpoint"]
            upper_limited = False
            upper_bracket = bracket
        components.append({
            "component_index": len(components) + 1,
            "lower_endpoint_estimate": lower_endpoint,
            "upper_endpoint_estimate": upper_endpoint,
            "lower_endpoint_search_bound_limited": lower_limited,
            "upper_endpoint_search_bound_limited": upper_limited,
            "lower_endpoint_bracket": lower_bracket,
            "upper_endpoint_bracket": upper_bracket,
            "initial_grid_accepted_parameter_values": grid[first:last + 1],
        })
        index += 1

    return {
        "case_id": case.get("case_id", "UNNAMED-ADAPTIVE-BOOTSTRAP-INTERVAL"),
        "operation": "adaptive_parametric_bootstrap_profile_interval",
        "parameter_of_interest": {
            "parameter_id": parameter_id,
            "search_bounds": {"lower": lower, "upper": upper},
        },
        "confidence_level": bootstrap_case.get("confidence_level", 0.95),
        "set_definition": (
            "C = {psi: observed_profile_LR(psi) <= "
            "parametric_bootstrap_critical_value(psi)}"
        ),
        "bootstrap_cutoff_recalibrated_at_every_profile_point": True,
        "profile_evaluations": [
            evaluations[value] for value in sorted(evaluations)
        ],
        "bootstrap_replicate_cache_metrics": {
            **cache_metrics,
            "bootstrap_replicate_reuse_rate": (
                cache_metrics["bootstrap_replicates_reused"]
                / max(1, cache_metrics["bootstrap_replicates_requested"])
            ),
            "optimizer_fit_invocation_reuse_rate": (
                cache_metrics["optimizer_fit_invocations_reused"]
                / max(
                    1,
                    cache_metrics["optimizer_fit_invocations_reused"]
                    + cache_metrics["optimizer_fit_invocations_computed"],
                )
            ),
            "optimizer_sweep_reuse_rate": (
                cache_metrics["optimizer_sweeps_reused"]
                / max(
                    1,
                    cache_metrics["optimizer_sweeps_reused"]
                    + cache_metrics["optimizer_sweeps_computed"],
                )
            ),
        },
        "boundary_brackets": boundary_brackets,
        "confidence_set": {
            "connected_components_detected": len(components),
            "components": components,
            "empty_on_initial_grid": len(components) == 0,
            "not_proven_empty_when_no_component_detected": len(components) == 0,
        },
        "search_diagnostics": {
            "initial_grid_points": initial_points,
            "initial_grid_spacing": (upper - lower) / (initial_points - 1),
            "parameter_tolerance": tolerance,
            "max_refinement_iterations_per_transition": max_refinements,
            "max_total_profile_points": max_total_points,
            "profile_points_evaluated": len(evaluations),
            "point_budget_exhausted": budget_exhausted,
            "narrow_components_can_be_missed_between_initial_grid_points": True,
            "bisection_assumes_one_detected_transition_per_initial_grid_cell": True,
        },
        "limitations": [
            "The confidence set is conditional on the declared thermal model, design, null fit and known measurement covariance.",
            "The initial grid can miss a disconnected component narrower than the initial spacing; a denser grid is required before interpreting no detected component as an empty set.",
            "Bisection refines a detected acceptance transition and does not prove global monotonicity or uniqueness inside its initial grid cell.",
            "Every profile point is independently Monte Carlo calibrated; cutoff Monte Carlo intervals quantify finite bootstrap-sample uncertainty but do not remove it.",
            "The bounded coordinate optimizer is not a global optimizer; failed or nonconverged fits can invalidate the interval.",
            "Model-form error, omitted thermal paths, unknown covariance, sensor bias, non-Gaussian errors and process noise are outside this tool.",
            "Synthetic calculations and CI tests are not real-motor thermal qualification, HIL or physical validation.",
        ],
        "verdict": "ADAPTIVE_POINTWISE_PARAMETRIC_BOOTSTRAP_PROFILE_SET_CONDITIONAL_ON_DECLARED_MODEL",
    }


def pointwise_bootstrap_coverage_assessment(case):
    if not isinstance(case, dict) or case.get("operation") != "pointwise_parametric_bootstrap_coverage_assessment":
        raise ValueError(
            "operation must be pointwise_parametric_bootstrap_coverage_assessment"
        )
    bootstrap_case = case.get("bootstrap_case")
    if not isinstance(bootstrap_case, dict):
        raise ValueError("bootstrap_case must be an object")
    if bootstrap_case.get("operation") != "parametric_bootstrap_profile_threshold":
        raise ValueError("bootstrap_case.operation must be parametric_bootstrap_profile_threshold")

    outer_replicates = _integer(
        case.get("coverage_replicates", 100), "coverage_replicates", 2, 500
    )
    inner_replicates = _integer(
        case.get(
            "inner_bootstrap_replicates",
            bootstrap_case.get("bootstrap_replicates", 100),
        ),
        "inner_bootstrap_replicates", 20, 500,
    )
    seed = case.get("random_seed", 20261211)
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("random_seed must be an integer")
    levels = case.get("confidence_levels", list(_LEVELS))
    if not isinstance(levels, list) or not levels:
        raise ValueError("confidence_levels must be a non-empty array")
    normalized_levels = []
    for level in levels:
        if level not in _LEVELS:
            raise ValueError("confidence_levels may contain only 0.90, 0.95 and 0.99")
        if level in normalized_levels:
            raise ValueError("confidence_levels must be unique")
        normalized_levels.append(float(level))

    model_type = bootstrap_case.get("model_type")
    prepared_runs = _validate_runs(bootstrap_case.get("calibration_runs"))
    parameters = copy.deepcopy(bootstrap_case.get("fitted_parameters"))
    parameter_ids = _prepare_parameters(
        parameters, model_type, prepared_runs
    )
    parameter_id = bootstrap_case.get("parameter_id")
    if parameter_id not in parameter_ids:
        raise ValueError("bootstrap_case.parameter_id must identify a fitted parameter")
    truth = case.get("data_generation_parameter_values")
    if not isinstance(truth, dict) or set(truth) != parameter_ids:
        raise ValueError(
            "data_generation_parameter_values must provide exactly every fitted parameter id"
        )
    true_vector = []
    for parameter in parameters:
        value = truth[parameter["id"]]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("data-generation parameter values must be finite numbers")
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("data-generation parameter values must be finite numbers")
        if value < parameter["lower_bound"] or value > parameter["upper_bound"]:
            raise ValueError(
                f"data-generation value for {parameter['id']} is outside its search bounds"
            )
        true_vector.append(value)

    interest_index = [item["id"] for item in parameters].index(parameter_id)
    true_interest_value = true_vector[interest_index]
    means = _predict_means(model_type, prepared_runs, parameters, true_vector)
    base_case = copy.deepcopy(bootstrap_case)
    base_case["bootstrap_replicates"] = inner_replicates

    outcomes = {
        level: {"bootstrap": [], "asymptotic": [], "mc_ambiguous": 0}
        for level in normalized_levels
    }
    replicate_records = []
    for replicate_index in range(outer_replicates):
        outer_rng = random.Random(seed + (replicate_index + 1) * 1000003)
        simulated_runs = _simulate_runs(prepared_runs, means, outer_rng)
        simulated_calibration_runs = [
            copy.deepcopy(item["run"]) for item in simulated_runs
        ]
        record = {"outer_replicate": replicate_index + 1, "confidence_levels": []}
        for level_index, level in enumerate(normalized_levels):
            candidate = copy.deepcopy(base_case)
            candidate["calibration_runs"] = copy.deepcopy(simulated_calibration_runs)
            candidate["confidence_level"] = level
            candidate["null_values"] = [true_interest_value]
            candidate["random_seed"] = (
                seed + (replicate_index + 1) * 1000003
                + (level_index + 1) * 97409
            )
            calibrated = calibrate_profile_likelihood_thresholds(candidate)
            item = calibrated["null_value_calibrations"][0]
            interval = quantile_monte_carlo_interval(
                item["bootstrap_likelihood_ratio_statistics"], level
            )
            mc_upper = (
                float("inf") if interval["upper_bound_unbounded"]
                else interval["upper_value"]
            )
            ambiguous = (
                interval["lower_value"]
                <= item["observed_likelihood_ratio_statistic"]
                <= mc_upper
            )
            outcomes[level]["bootstrap"].append(
                bool(item["bootstrap_accepts_null"])
            )
            outcomes[level]["asymptotic"].append(
                bool(item["asymptotic_accepts_null"])
            )
            outcomes[level]["mc_ambiguous"] += int(ambiguous)
            record["confidence_levels"].append({
                "nominal_confidence_level": level,
                "bootstrap_true_parameter_accepted": bool(item["bootstrap_accepts_null"]),
                "asymptotic_true_parameter_accepted": bool(item["asymptotic_accepts_null"]),
                "observed_profile_likelihood_ratio": (
                    item["observed_likelihood_ratio_statistic"]
                ),
                "bootstrap_critical_value": item["bootstrap_critical_value"],
                "bootstrap_cutoff_monte_carlo_interval": interval,
            })
        replicate_records.append(record)

    coverage_results = []
    for level in normalized_levels:
        bootstrap_successes = sum(outcomes[level]["bootstrap"])
        asymptotic_successes = sum(outcomes[level]["asymptotic"])
        bootstrap_rate = bootstrap_successes / outer_replicates
        asymptotic_rate = asymptotic_successes / outer_replicates
        coverage_results.append({
            "nominal_confidence_level": level,
            "outer_replicates": outer_replicates,
            "bootstrap": {
                "accepted_true_null_count": bootstrap_successes,
                "empirical_pointwise_coverage": bootstrap_rate,
                "monte_carlo_standard_error": math.sqrt(
                    bootstrap_rate * (1.0 - bootstrap_rate) / outer_replicates
                ),
                "wilson_95_percent_monte_carlo_interval": _wilson_interval(
                    bootstrap_successes, outer_replicates
                ),
                "inner_quantile_mc_ambiguous_replicates": outcomes[level]["mc_ambiguous"],
            },
            "asymptotic_chi_square": {
                "accepted_true_null_count": asymptotic_successes,
                "empirical_pointwise_coverage": asymptotic_rate,
                "monte_carlo_standard_error": math.sqrt(
                    asymptotic_rate * (1.0 - asymptotic_rate) / outer_replicates
                ),
                "wilson_95_percent_monte_carlo_interval": _wilson_interval(
                    asymptotic_successes, outer_replicates
                ),
            },
        })

    return {
        "case_id": case.get("case_id", "UNNAMED-BOOTSTRAP-COVERAGE"),
        "operation": "pointwise_parametric_bootstrap_coverage_assessment",
        "simulation_design": {
            "data_generation": "independent_parametric_gaussian_datasets_under_supplied_true_parameter_values",
            "outer_replicates": outer_replicates,
            "inner_bootstrap_replicates_per_dataset_and_confidence_level": inner_replicates,
            "random_seed": seed,
            "true_parameter_values": {
                parameter["id"]: value
                for parameter, value in zip(parameters, true_vector)
            },
            "parameter_of_interest": parameter_id,
            "true_parameter_value_tested_for_inclusion": true_interest_value,
            "confidence_levels": normalized_levels,
            "known_measurement_covariance_reused_for_generation_and_fitting": True,
            "outer_datasets_are_independently_generated": True,
        },
        "coverage_definition": (
            "A replicate covers the true parameter-of-interest value when "
            "the profile likelihood-ratio test inversion accepts that fixed null."
        ),
        "coverage_results": coverage_results,
        "replicate_records": replicate_records,
        "limitations": [
            "This is pointwise coverage at the supplied true parameter vector; it does not evaluate interval length, endpoint error, or uniform coverage over the full parameter space.",
            "The Wilson interval quantifies outer-replicate binomial Monte Carlo uncertainty; inner bootstrap quantile uncertainty is reported separately and can materially affect decisions.",
            "A small outer replicate count produces wide coverage intervals. Use a predeclared precision target and substantially more independent outer datasets for a report-grade study.",
            "The experiment evaluates only the supplied model, parameter vector, measurement covariance and run design; it cannot establish coverage under model misspecification.",
            "The deterministic bounded optimizer is not a global optimizer. Failed/nonconverged fits and inner quantile Monte Carlo ambiguity must be reviewed.",
            "Synthetic simulation does not substitute for independent measured motor data, thermal bench testing, HIL or physical validation.",
        ],
        "verdict": "POINTWISE_PARAMETRIC_MONTE_CARLO_COVERAGE_CONDITIONAL_ON_DECLARED_THERMAL_MODEL",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        case = json.loads(args.input_json.read_text(encoding="utf-8"))
        if not isinstance(case, dict):
            raise ValueError("input JSON root must be an object")
        if case.get("operation") == "adaptive_parametric_bootstrap_profile_interval":
            result = adaptive_bootstrap_profile_interval(case)
        elif case.get("operation") == "pointwise_parametric_bootstrap_coverage_assessment":
            result = pointwise_bootstrap_coverage_assessment(case)
        else:
            raise ValueError("unsupported operation")
        rendered = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        if args.output:
            args.output.write_text(rendered, encoding="utf-8")
        else:
            print(rendered, end="")
    except (OSError, json.JSONDecodeError, ValueError, KeyError, RuntimeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
