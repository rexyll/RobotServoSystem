#!/usr/bin/env python3
"""Assess bootstrap replicate-count sensitivity and adaptively stop by endpoint precision."""
from __future__ import annotations

import argparse
import errno
import copy
import json
import hashlib
import math
import os
import platform
import random
import secrets
import socket
import stat
import sys
import tempfile
import time
from contextlib import contextmanager, nullcontext

_OS_OPEN_SUPPORTS_DIR_FD = os.open in getattr(os, "supports_dir_fd", set())
from pathlib import Path

try:
    import fcntl
except ImportError:  # pragma: no cover - checkpoint persistence requires POSIX flock
    fcntl = None

try:
    from servo_motor_thermal_profile_bootstrap_validation import (
        adaptive_bootstrap_profile_interval,
    )
except ImportError:
    from .servo_motor_thermal_profile_bootstrap_validation import (
        adaptive_bootstrap_profile_interval,
    )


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


def _integer_list(values, name, minimum, maximum, min_length, max_length):
    if not isinstance(values, list) or not min_length <= len(values) <= max_length:
        raise ValueError(
            f"{name} must contain {min_length} through {max_length} integers"
        )
    result = [
        _integer(item, f"{name}[]", minimum, maximum) for item in values
    ]
    if len(set(result)) != len(result):
        raise ValueError(f"{name} must contain unique values")
    return result


def _profile_lookup(result):
    return {
        float(item["parameter_value"]): item
        for item in result.get("profile_evaluations", [])
    }


def _endpoint_diagnostics(result, component, endpoint_name):
    if endpoint_name == "lower":
        boundary_limited = component["lower_endpoint_search_bound_limited"]
        estimate = component["lower_endpoint_estimate"]
        bracket = component.get("lower_endpoint_bracket")
    else:
        boundary_limited = component["upper_endpoint_search_bound_limited"]
        estimate = component["upper_endpoint_estimate"]
        bracket = component.get("upper_endpoint_bracket")

    if boundary_limited:
        return {
            "endpoint": endpoint_name,
            "estimate": estimate,
            "search_bound_limited": True,
            "bracket_width": None,
            "bracket_tolerance_reached": False,
            "monte_carlo_ambiguous": False,
            "critical_value_mc_interval_widths": [],
            "maximum_critical_value_mc_interval_width": None,
            "critical_value_mc_interval_unbounded": True,
            "bootstrap_failed_replicates_at_bracket_sides": None,
            "optimizer_nonconverged_fits_at_bracket_sides": None,
            "endpoint_quality_reasons": ["SEARCH_BOUNDARY_LIMITED"],
        }

    if not isinstance(bracket, dict):
        return {
            "endpoint": endpoint_name,
            "estimate": estimate,
            "search_bound_limited": False,
            "bracket_width": None,
            "bracket_tolerance_reached": False,
            "monte_carlo_ambiguous": True,
            "critical_value_mc_interval_widths": [],
            "maximum_critical_value_mc_interval_width": None,
            "critical_value_mc_interval_unbounded": True,
            "bootstrap_failed_replicates_at_bracket_sides": None,
            "optimizer_nonconverged_fits_at_bracket_sides": None,
            "endpoint_quality_reasons": ["MISSING_ENDPOINT_BRACKET"],
        }

    lookup = _profile_lookup(result)
    side_values = [
        bracket.get("accepted_side_parameter_value"),
        bracket.get("rejected_side_parameter_value"),
    ]
    side_points = []
    widths = []
    unbounded = False
    failed_count = 0
    nonconverged_count = 0
    reasons = []
    for value in side_values:
        if value is None or float(value) not in lookup:
            reasons.append("MISSING_ENDPOINT_SIDE_PROFILE_EVALUATION")
            continue
        point = lookup[float(value)]
        interval = point.get("bootstrap_cutoff_monte_carlo_interval", {})
        upper_unbounded = bool(interval.get("upper_bound_unbounded"))
        lower_value = interval.get("lower_value")
        upper_value = interval.get("upper_value")
        width = None
        if upper_unbounded or lower_value is None or upper_value is None:
            unbounded = True
            reasons.append("UNBOUNDED_CRITICAL_VALUE_MONTE_CARLO_INTERVAL")
        else:
            width = float(upper_value) - float(lower_value)
            if not math.isfinite(width) or width < 0.0:
                reasons.append("INVALID_CRITICAL_VALUE_MONTE_CARLO_INTERVAL_WIDTH")
                width = None
            else:
                widths.append(width)
        failed_count += int(point.get("bootstrap_failed_replicates", 0))
        nonconverged_count += int(
            point.get("bootstrap_unrestricted_nonconverged_fit_count", 0)
        )
        nonconverged_count += int(
            point.get("bootstrap_constrained_nonconverged_fit_count", 0)
        )
        side_points.append({
            "parameter_value": float(value),
            "critical_value_mc_interval_width": width,
            "critical_value_mc_interval_unbounded": upper_unbounded,
            "bootstrap_failed_replicates": point.get("bootstrap_failed_replicates", 0),
            "unrestricted_nonconverged_fits": point.get(
                "bootstrap_unrestricted_nonconverged_fit_count", 0
            ),
            "constrained_nonconverged_fits": point.get(
                "bootstrap_constrained_nonconverged_fit_count", 0
            ),
            "acceptance_mc_ambiguous": bool(
                point.get("bootstrap_acceptance_monte_carlo_ambiguous")
            ),
        })
        if point.get("bootstrap_acceptance_monte_carlo_ambiguous"):
            reasons.append("ENDPOINT_SIDE_MONTE_CARLO_AMBIGUITY")

    if failed_count:
        reasons.append("FAILED_BOOTSTRAP_FITS_AT_ENDPOINT_SIDES")
    if nonconverged_count:
        reasons.append("NONCONVERGED_OPTIMIZER_FITS_AT_ENDPOINT_SIDES")
    if not bracket.get("tolerance_reached", False):
        reasons.append("PARAMETER_BRACKET_TOLERANCE_NOT_REACHED")

    return {
        "endpoint": endpoint_name,
        "estimate": estimate,
        "search_bound_limited": False,
        "bracket_width": bracket.get("bracket_width"),
        "bracket_tolerance_reached": bool(bracket.get("tolerance_reached")),
        "monte_carlo_ambiguous": bool(
            bracket.get("accepted_side_monte_carlo_ambiguous")
            or bracket.get("rejected_side_monte_carlo_ambiguous")
        ),
        "critical_value_mc_interval_widths": widths,
        "maximum_critical_value_mc_interval_width": max(widths) if widths else None,
        "critical_value_mc_interval_unbounded": unbounded or len(widths) != 2,
        "bootstrap_failed_replicates_at_bracket_sides": failed_count,
        "optimizer_nonconverged_fits_at_bracket_sides": nonconverged_count,
        "endpoint_sides": side_points,
        "endpoint_quality_reasons": sorted(set(reasons)),
    }


def _run_quality(result, max_critical_width, endpoint_tolerance):
    components = result["confidence_set"]["components"]
    reasons = []
    if not components:
        reasons.append("NO_DETECTED_CONFIDENCE_SET_COMPONENT")
    diagnostics = []
    for component in components:
        endpoint_pair = {}
        for name in ("lower", "upper"):
            item = _endpoint_diagnostics(result, component, name)
            endpoint_pair[name] = item
            reasons.extend(item["endpoint_quality_reasons"])
            width = item["maximum_critical_value_mc_interval_width"]
            bracket_width = item["bracket_width"]
            if item["search_bound_limited"]:
                continue
            if bracket_width is None or bracket_width > endpoint_tolerance:
                reasons.append("ENDPOINT_PARAMETER_BRACKET_WIDTH_EXCEEDS_TOLERANCE")
            if width is None or width > max_critical_width:
                reasons.append("CRITICAL_VALUE_MC_WIDTH_TARGET_NOT_MET")
        if (
            endpoint_pair["lower"]["search_bound_limited"]
            or endpoint_pair["upper"]["search_bound_limited"]
        ):
            reasons.append("CONFIDENCE_SET_ENDPOINT_SEARCH_BOUND_LIMITED")
        diagnostics.append({
            "component_index": component["component_index"],
            "lower": endpoint_pair["lower"],
            "upper": endpoint_pair["upper"],
        })
    if result["search_diagnostics"]["point_budget_exhausted"]:
        reasons.append("PROFILE_POINT_BUDGET_EXHAUSTED")
    return {
        "quality_passed": not reasons,
        "quality_reasons": sorted(set(reasons)),
        "components": diagnostics,
    }


def _compare_results(reference, candidate, endpoint_tolerance, max_critical_width,
                     comparison_id, factor):
    ref_components = reference["confidence_set"]["components"]
    cand_components = candidate["confidence_set"]["components"]
    topology_matches = len(ref_components) == len(cand_components)
    differences = []
    shifts = []
    boundary_changes = 0
    reasons = []
    ref_quality = _run_quality(reference, max_critical_width, endpoint_tolerance)
    cand_quality = _run_quality(candidate, max_critical_width, endpoint_tolerance)
    reasons.extend(ref_quality["quality_reasons"])
    reasons.extend(cand_quality["quality_reasons"])

    if not topology_matches:
        reasons.append("CONFIDENCE_SET_COMPONENT_COUNT_CHANGED")
    else:
        for index, (left, right) in enumerate(
            zip(ref_components, cand_components), start=1
        ):
            delta = {"component_index": index}
            for endpoint_name in ("lower", "upper"):
                limited_key = f"{endpoint_name}_endpoint_search_bound_limited"
                estimate_key = f"{endpoint_name}_endpoint_estimate"
                left_limited = bool(left[limited_key])
                right_limited = bool(right[limited_key])
                changed = left_limited != right_limited
                boundary_changes += int(changed)
                delta[f"{endpoint_name}_search_bound_status_changed"] = changed
                if changed:
                    reasons.append("CONFIDENCE_SET_SEARCH_BOUND_STATUS_CHANGED")
                if not left_limited and not right_limited:
                    shift = abs(
                        float(left[estimate_key]) - float(right[estimate_key])
                    )
                    delta[f"{endpoint_name}_absolute_shift"] = shift
                    shifts.append(shift)
                else:
                    delta[f"{endpoint_name}_absolute_shift"] = None
            differences.append(delta)

    maximum_shift = max(shifts) if shifts else None
    if maximum_shift is not None and maximum_shift > endpoint_tolerance:
        reasons.append("ENDPOINT_SHIFT_EXCEEDS_TOLERANCE")

    hard_sensitivity = "ENDPOINT_SHIFT_EXCEEDS_TOLERANCE" in reasons
    if hard_sensitivity:
        status = "SENSITIVE_BEYOND_ENDPOINT_TOLERANCE"
    elif reasons:
        status = "INCONCLUSIVE_PRECISION_OR_TOPOLOGY"
    else:
        status = "STABLE_WITHIN_DECLARED_PRECISION"

    return {
        "comparison_id": comparison_id,
        "factor": factor,
        "reference_run_id": reference["run_id"],
        "candidate_run_id": candidate["run_id"],
        "reference_bootstrap_replicates": reference["bootstrap_replicates"],
        "candidate_bootstrap_replicates": candidate["bootstrap_replicates"],
        "reference_random_seed": reference["random_seed"],
        "candidate_random_seed": candidate["random_seed"],
        "reference_component_count": len(ref_components),
        "candidate_component_count": len(cand_components),
        "component_topology_matches": topology_matches,
        "component_endpoint_shifts": differences,
        "finite_endpoint_absolute_shifts": shifts,
        "maximum_finite_endpoint_absolute_shift": maximum_shift,
        "endpoint_stability_tolerance": endpoint_tolerance,
        "search_boundary_status_change_count": boundary_changes,
        "reference_endpoint_quality_passed": ref_quality["quality_passed"],
        "candidate_endpoint_quality_passed": cand_quality["quality_passed"],
        "precision_or_topology_reasons": sorted(set(reasons)),
        "status": status,
    }


def _run_id(replicates, seed):
    return f"B-{replicates}-seed-{seed}"


def assess_bootstrap_profile_precision(
    case, bootstrap_replicate_cache=None, checkpoint_callback=None
):
    if not isinstance(case, dict) or case.get("operation") != "bootstrap_profile_precision_assessment":
        raise ValueError(
            "operation must be bootstrap_profile_precision_assessment"
        )
    adaptive_template = case.get("adaptive_interval_case")
    if not isinstance(adaptive_template, dict):
        raise ValueError("adaptive_interval_case must be an object")
    if adaptive_template.get("operation") != "adaptive_parametric_bootstrap_profile_interval":
        raise ValueError(
            "adaptive_interval_case.operation must be adaptive_parametric_bootstrap_profile_interval"
        )
    bootstrap_template = adaptive_template.get("bootstrap_case")
    if not isinstance(bootstrap_template, dict):
        raise ValueError("adaptive_interval_case.bootstrap_case must be an object")
    if bootstrap_template.get("operation") != "parametric_bootstrap_profile_threshold":
        raise ValueError(
            "adaptive_interval_case.bootstrap_case.operation must be parametric_bootstrap_profile_threshold"
        )

    replicate_counts = _integer_list(
        case.get("bootstrap_replicate_schedule"),
        "bootstrap_replicate_schedule", 20, 500, 2, 8,
    )
    if replicate_counts != sorted(replicate_counts):
        raise ValueError(
            "bootstrap_replicate_schedule must be strictly increasing"
        )
    seeds = _integer_list(
        case.get("random_seeds"), "random_seeds", -2147483648,
        2147483647, 2, 5,
    )
    max_runs = _integer(
        case.get("maximum_configuration_runs", 24),
        "maximum_configuration_runs", 2, 40,
    )
    configuration_count = len(replicate_counts) * len(seeds)
    if configuration_count > max_runs:
        raise ValueError(
            "bootstrap_replicate_schedule x random_seeds exceeds maximum_configuration_runs"
        )

    minimum_replicates = _integer(
        case.get("minimum_bootstrap_replicates", replicate_counts[0]),
        "minimum_bootstrap_replicates", 20, 500,
    )
    if minimum_replicates > replicate_counts[-1]:
        raise ValueError(
            "minimum_bootstrap_replicates must not exceed the maximum scheduled replicate count"
        )
    stable_increments = _integer(
        case.get("required_consecutive_stable_increments", 2),
        "required_consecutive_stable_increments", 1, 4,
    )
    endpoint_tolerance = _positive_number(
        case.get("endpoint_stability_tolerance", 0.01),
        "endpoint_stability_tolerance",
    )
    max_critical_width = _positive_number(
        case.get("maximum_critical_value_mc_interval_width", 0.1),
        "maximum_critical_value_mc_interval_width",
    )
    parameter_tolerance = _positive_number(
        adaptive_template.get("parameter_tolerance", 0.001),
        "adaptive_interval_case.parameter_tolerance",
    )
    if parameter_tolerance > endpoint_tolerance:
        raise ValueError(
            "adaptive parameter_tolerance must not exceed endpoint_stability_tolerance"
        )

    if bootstrap_replicate_cache is None:
        bootstrap_replicate_cache = {}
    if not isinstance(bootstrap_replicate_cache, dict):
        raise ValueError("bootstrap_replicate_cache must be an object")

    run_results = {}
    run_records = []
    stage_records = []
    previous_stage = None
    consecutive_stable = 0
    stopped_early = False

    for replicate_count in replicate_counts:
        current_stage = {}
        for seed in seeds:
            run_id = _run_id(replicate_count, seed)
            candidate = copy.deepcopy(adaptive_template)
            candidate["case_id"] = (
                f"{case.get('case_id', 'BOOTSTRAP-PRECISION')}-{run_id}"
            )
            candidate["bootstrap_case"]["bootstrap_replicates"] = replicate_count
            candidate["bootstrap_case"]["random_seed"] = seed

            started = time.perf_counter()
            result = adaptive_bootstrap_profile_interval(
                candidate, bootstrap_replicate_cache, checkpoint_callback
            )
            elapsed = time.perf_counter() - started
            result["run_id"] = run_id
            result["bootstrap_replicates"] = replicate_count
            result["random_seed"] = seed
            run_results[(replicate_count, seed)] = result
            current_stage[seed] = result
            quality = _run_quality(result, max_critical_width, endpoint_tolerance)

            record = {
                "run_id": run_id,
                "bootstrap_replicates_requested": replicate_count,
                "random_seed": seed,
                "confidence_level": result.get("confidence_level"),
                "confidence_set_component_count": len(
                    result["confidence_set"]["components"]
                ),
                "confidence_set_components": result["confidence_set"]["components"],
                "profile_points_evaluated": (
                    result["search_diagnostics"]["profile_points_evaluated"]
                ),
                "profile_point_budget_exhausted": (
                    result["search_diagnostics"]["point_budget_exhausted"]
                ),
                "endpoint_precision_quality_passed": quality["quality_passed"],
                "endpoint_precision_quality_reasons": quality["quality_reasons"],
                "endpoint_precision_diagnostics": quality["components"],
                "elapsed_seconds": elapsed,
                "bootstrap_replicate_cache_metrics": result.get(
                    "bootstrap_replicate_cache_metrics"
                ),
            }
            run_records.append(record)

        increment_comparisons = []
        seed_comparisons = []
        stage_reasons = []
        if previous_stage is not None:
            previous_count = stage_records[-1]["bootstrap_replicates"]
            for seed in seeds:
                increment_comparisons.append(_compare_results(
                    run_results[(previous_count, seed)],
                    current_stage[seed],
                    endpoint_tolerance,
                    max_critical_width,
                    f"B-{previous_count}-to-{replicate_count}-seed-{seed}",
                    "bootstrap_replicate_count",
                ))
            for left_index in range(len(seeds)):
                for right_index in range(left_index + 1, len(seeds)):
                    left_seed = seeds[left_index]
                    right_seed = seeds[right_index]
                    seed_comparisons.append(_compare_results(
                        current_stage[left_seed],
                        current_stage[right_seed],
                        endpoint_tolerance,
                        max_critical_width,
                        f"B-{replicate_count}-seed-{left_seed}-to-{right_seed}",
                        "random_seed_at_fixed_replicate_count",
                    ))

            all_comparisons = increment_comparisons + seed_comparisons
            stage_stable = (
                replicate_count >= minimum_replicates
                and bool(all_comparisons)
                and all(
                    item["status"] == "STABLE_WITHIN_DECLARED_PRECISION"
                    for item in all_comparisons
                )
                and all(
                    _run_quality(item, max_critical_width, endpoint_tolerance)["quality_passed"]
                    for item in current_stage.values()
                )
            )
            if stage_stable:
                consecutive_stable += 1
            else:
                consecutive_stable = 0
                for comparison in all_comparisons:
                    stage_reasons.extend(comparison["precision_or_topology_reasons"])
                if replicate_count < minimum_replicates:
                    stage_reasons.append("MINIMUM_BOOTSTRAP_REPLICATES_NOT_REACHED")
            should_stop = (
                stage_stable
                and consecutive_stable >= stable_increments
            )
        else:
            stage_stable = False
            should_stop = False
            stage_reasons.append("NO_PREVIOUS_REPLICATE_COUNT_FOR_COMPARISON")

        stage_records.append({
            "bootstrap_replicates": replicate_count,
            "run_ids": [_run_id(replicate_count, seed) for seed in seeds],
            "within_seed_increment_comparisons": increment_comparisons,
            "between_seed_comparisons": seed_comparisons,
            "stage_precision_stable": stage_stable,
            "consecutive_stable_increment_count": consecutive_stable,
            "required_consecutive_stable_increments": stable_increments,
            "stage_reasons": sorted(set(stage_reasons)),
            "adaptive_stop_condition_met_at_this_stage": should_stop,
        })
        previous_stage = current_stage
        if should_stop:
            stopped_early = replicate_count < replicate_counts[-1]
            break

    cache_metric_keys = (
        "profile_point_calibrations",
        "profile_point_cache_entries_created",
        "profile_points_cache_misses",
        "profile_points_cache_partial_hits",
        "profile_points_cache_full_hits",
        "bootstrap_replicates_requested",
        "bootstrap_replicates_reused",
        "bootstrap_replicates_computed",
        "optimizer_fit_invocations_reused",
        "optimizer_fit_invocations_computed",
        "optimizer_sweeps_reused",
        "optimizer_sweeps_computed",
    )
    cache_metric_totals = {
        key: sum(
            (record.get("bootstrap_replicate_cache_metrics") or {}).get(key, 0)
            for record in run_records
        )
        for key in cache_metric_keys
    }
    profile_points_total = (
        cache_metric_totals["profile_points_cache_misses"]
        + cache_metric_totals["profile_points_cache_partial_hits"]
        + cache_metric_totals["profile_points_cache_full_hits"]
    )
    optimizer_fit_invocations_total = (
        cache_metric_totals["optimizer_fit_invocations_reused"]
        + cache_metric_totals["optimizer_fit_invocations_computed"]
    )
    optimizer_sweeps_total = (
        cache_metric_totals["optimizer_sweeps_reused"]
        + cache_metric_totals["optimizer_sweeps_computed"]
    )
    cache_metric_totals.update({
        "profile_point_cache_hit_rate": (
            (
                cache_metric_totals["profile_points_cache_partial_hits"]
                + cache_metric_totals["profile_points_cache_full_hits"]
            ) / max(1, profile_points_total)
        ),
        "bootstrap_replicate_reuse_rate": (
            cache_metric_totals["bootstrap_replicates_reused"]
            / max(1, cache_metric_totals["bootstrap_replicates_requested"])
        ),
        "optimizer_fit_invocation_reuse_rate": (
            cache_metric_totals["optimizer_fit_invocations_reused"]
            / max(1, optimizer_fit_invocations_total)
        ),
        "optimizer_sweep_reuse_rate": (
            cache_metric_totals["optimizer_sweeps_reused"]
            / max(1, optimizer_sweeps_total)
        ),
        "estimated_optimizer_fit_invocations_avoided": (
            cache_metric_totals["optimizer_fit_invocations_reused"]
        ),
        "estimated_optimizer_sweeps_avoided": (
            cache_metric_totals["optimizer_sweeps_reused"]
        ),
    })

    evaluated_counts = [item["bootstrap_replicates"] for item in stage_records]
    last_stage = stage_records[-1]
    if last_stage["adaptive_stop_condition_met_at_this_stage"]:
        overall_status = "ADAPTIVE_STOP_CRITERIA_MET"
        stop_reason = "MINIMUM_B_AND_CONSECUTIVE_ENDPOINT_PRECISION_CRITERIA_SATISFIED"
    elif any(
        comparison["status"] == "SENSITIVE_BEYOND_ENDPOINT_TOLERANCE"
        for stage in stage_records for comparison in (
            stage["within_seed_increment_comparisons"]
            + stage["between_seed_comparisons"]
        )
    ):
        overall_status = "BOOTSTRAP_COUNT_SENSITIVE_AT_MAX_EVALUATED_B"
        stop_reason = "SCHEDULE_EXHAUSTED_WITH_ENDPOINT_SHIFT_ABOVE_TOLERANCE"
    else:
        overall_status = "MAX_BOOTSTRAP_REPLICATES_REACHED_WITHOUT_PRECISION_TARGET"
        stop_reason = "SCHEDULE_EXHAUSTED_BEFORE_ALL_STOP_CONDITIONS_WERE_MET"

    return {
        "case_id": case.get("case_id", "UNNAMED-BOOTSTRAP-PRECISION"),
        "operation": "bootstrap_profile_precision_assessment",
        "precision_targets": {
            "minimum_bootstrap_replicates": minimum_replicates,
            "maximum_endpoint_absolute_shift_in_parameter_units": endpoint_tolerance,
            "maximum_endpoint_parameter_bracket_width": endpoint_tolerance,
            "maximum_critical_value_mc_interval_width_in_lr_units": max_critical_width,
            "required_consecutive_stable_increments": stable_increments,
            "endpoint_monte_carlo_ambiguity_allowed": False,
            "search_boundary_limited_endpoints_allowed": False,
            "search_point_budget_exhaustion_allowed": False,
            "failed_or_nonconverged_endpoint_fits_allowed": False,
        },
        "experiment_design": {
            "bootstrap_replicate_schedule_requested": replicate_counts,
            "bootstrap_replicate_schedule_evaluated": evaluated_counts,
            "random_seeds": seeds,
            "configuration_runs_completed": len(run_records),
            "configuration_runs_planned": configuration_count,
            "maximum_configuration_runs": max_runs,
            "same_random_seed_reuses_nested_pseudorandom_prefix_across_B": True,
            "bootstrap_replicate_fit_cache_enabled": True,
            "bootstrap_replicate_fit_cache_identity": (
                "canonical null-value calibration input excluding B, with derived seed and code-version checks"
            ),
            "fixed_across_runs": [
                "thermal model type and case data",
                "calibration observations and known covariance matrices",
                "confidence level",
                "initial profile grid and endpoint bisection configuration",
                "optimizer starts and optimizer sweep budget",
            ],
            "varied_factors": [
                "bootstrap replicate count",
                "random seed",
            ],
            "independent_replication_note": (
                "At a fixed replicate count, different seeds are repeated Monte Carlo "
                "runs of the same conditional bootstrap experiment. Across increasing "
                "replicate counts, the same seed generates a nested prefix when the "
                "bootstrap implementation and random draw order are unchanged."
            ),
        },
        "configuration_results": run_records,
        "bootstrap_replicate_cache_summary": {
            "cache_entries": len(bootstrap_replicate_cache),
            "attempt_records_retained": sum(
                len(state.get("attempt_records", []))
                for state in bootstrap_replicate_cache.values()
                if isinstance(state, dict)
            ),
            "observed_fit_payloads_retained": sum(
                isinstance(state.get("observed"), dict)
                for state in bootstrap_replicate_cache.values()
                if isinstance(state, dict)
            ),
            "work_and_reuse_metrics": cache_metric_totals,
        },
        "replicate_count_stages": stage_records,
        "adaptive_stopping": {
            "stopped_before_maximum_scheduled_B": stopped_early,
            "last_evaluated_bootstrap_replicates": evaluated_counts[-1],
            "adaptive_stop_criteria_met": bool(
                last_stage["adaptive_stop_condition_met_at_this_stage"]
            ),
            "last_stage_consecutive_stable_increments": (
                last_stage["consecutive_stable_increment_count"]
            ),
            "required_consecutive_stable_increments": stable_increments,
            "stop_reason": stop_reason,
            "overall_status": overall_status,
        },
        "overall_status": overall_status,
        "interpretation": (
            "The stopping rule is a predeclared numerical precision heuristic for "
            "the tested bootstrap design. It is not a proof that the infinite-B "
            "endpoint has been reached and is not a statement about statistical "
            "coverage or model validity."
        ),
        "limitations": [
            "Profile search and endpoint evaluation are replayed from the configured grid on each B stage; exact-value null calibrations reuse prior bootstrap replicate fit records and continue the saved random generator state. Changed floating-point profile coordinates create distinct cache entries.",
            "Checkpoint resume is restricted to the same run definition, source-code fingerprints, Python implementation/version and a bootstrap schedule that preserves the earlier schedule as an exact prefix.",
            "The checkpoint file contains fitted optimizer outcomes and PRNG state; protect it as working research data, keep it with the corresponding case input, and do not treat a synthetically generated checkpoint as measured motor evidence.",
            "The endpoint shift compares finite-B estimates at adjacent scheduled B values; a small shift can occur by chance and is not a rigorous upper confidence bound on distance to the infinite-B endpoint.",
            "The critical-value Monte Carlo interval width is measured in likelihood-ratio units and is distinct from the endpoint shift measured in the fitted parameter's physical units.",
            "The exact order-statistic Monte Carlo interval can have an unbounded upper limit when B is small; such a checkpoint cannot satisfy the finite critical-value precision target.",
            "The number of seeds is limited and does not establish an upper bound on all random-seed variation.",
            "The procedure is conditional on the supplied thermal model, known Gaussian measurement covariance, calibration run design, optimizer and 56.219 grid/bisection settings.",
            "The bounded coordinate optimizer is not a global optimizer; boundary-limited sets, failed fits and nonconverged endpoint fits prevent a stable verdict.",
            "Synthetic CI examples do not establish real motor thermal accuracy, nominal coverage, HIL or physical validation.",
        ],
        "verdict": overall_status,
    }



_CHECKPOINT_FORMAT = "servo-motor-thermal-bootstrap-checkpoint"
_CHECKPOINT_VERSION = 2


def _canonical_sha256(value):
    encoded = json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _checkpoint_source_fingerprint():
    paths = [
        Path(__file__).resolve(),
        Path(__file__).with_name(
            "servo_motor_thermal_profile_bootstrap_validation.py"
        ).resolve(),
        Path(__file__).with_name(
            "servo_motor_thermal_profile_bootstrap.py"
        ).resolve(),
        Path(__file__).with_name(
            "servo_motor_thermal_joint_inference.py"
        ).resolve(),
        Path(__file__).with_name(
            "servo_motor_thermal_model.py"
        ).resolve(),
        Path(__file__).with_name(
            "servo_motor_lptn.py"
        ).resolve(),
    ]
    fingerprints = {}
    for path in paths:
        if not path.is_file():
            raise ValueError(f"checkpoint source dependency is missing: {path.name}")
        fingerprints[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return _canonical_sha256(fingerprints)


def _checkpoint_environment():
    return {
        "python_implementation": platform.python_implementation(),
        "python_version": list(sys.version_info[:3]),
        "random_state_version": random.Random.VERSION,
    }


def _checkpoint_run_fingerprint(case):
    identity = copy.deepcopy(case)
    identity.pop("bootstrap_replicate_schedule", None)
    return _canonical_sha256(identity)


def _canonical_checkpoint_path(path):
    """Return the single filesystem path identity used by checkpoint locks and I/O.

    resolve(strict=False) expands '~', makes the path absolute, folds dot/parent
    segments, and resolves symlinks in existing path components even when the
    final checkpoint file has not been created yet.
    """
    checkpoint_path = Path(path).expanduser().resolve(strict=False)
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    return checkpoint_path


def _ensure_checkpoint_single_link(path):
    """Return a canonical checkpoint path only when an existing file has one name.

    Per-path sidecar locks cannot coordinate two hard-link names for the same
    inode. Reject that ambiguous identity rather than silently allowing two
    independent lock files to guard one checkpoint object.
    """
    checkpoint_path = _canonical_checkpoint_path(path)
    try:
        file_info = os.stat(str(checkpoint_path), follow_symlinks=False)
    except FileNotFoundError:
        return checkpoint_path

    if not stat.S_ISREG(file_info.st_mode):
        raise ValueError(
            f"bootstrap checkpoint must be a regular file: {checkpoint_path}"
        )
    link_count = file_info.st_nlink
    if link_count != 1:
        raise ValueError(
            "bootstrap checkpoint hard-link aliases are unsupported: "
            f"expected exactly one hard link, found {link_count}: {checkpoint_path}"
        )
    return checkpoint_path


def _validate_checkpoint_lock_parent(dir_fd, parent_path):
    """Require the opened parent directory to be owned and not group/world writable."""
    directory_info = os.fstat(dir_fd)
    if not stat.S_ISDIR(directory_info.st_mode):
        raise RuntimeError(
            f"checkpoint lock parent is not a directory: {parent_path}"
        )
    if directory_info.st_uid != os.geteuid():
        raise RuntimeError(
            "checkpoint lock parent directory must be owned by the effective user: "
            f"{parent_path}"
        )
    if directory_info.st_mode & 0o022:
        raise RuntimeError(
            "checkpoint lock parent directory must not be group/world writable: "
            f"{parent_path}"
        )
    return directory_info


def _verify_checkpoint_lock_identity(fd, lock_name, dir_fd, lock_path):
    """Fail closed unless the sidecar is owned, singly linked, regular and still named."""
    descriptor_info = os.fstat(fd)
    try:
        path_info = os.stat(
            lock_name, dir_fd=dir_fd, follow_symlinks=False
        )
    except OSError as exc:
        raise RuntimeError(
            f"checkpoint lock sidecar path changed during lock acquisition: {lock_path}"
        ) from exc

    if not stat.S_ISREG(descriptor_info.st_mode) or not stat.S_ISREG(path_info.st_mode):
        raise RuntimeError(
            f"checkpoint lock sidecar must remain a regular file: {lock_path}"
        )
    if (descriptor_info.st_dev, descriptor_info.st_ino) != (
        path_info.st_dev, path_info.st_ino
    ):
        raise RuntimeError(
            f"checkpoint lock sidecar path changed during lock acquisition: {lock_path}"
        )
    if descriptor_info.st_uid != os.geteuid() or path_info.st_uid != os.geteuid():
        raise RuntimeError(
            f"checkpoint lock sidecar must be owned by the effective user: {lock_path}"
        )
    if descriptor_info.st_nlink != 1 or path_info.st_nlink != 1:
        raise RuntimeError(
            "checkpoint lock sidecar must have exactly one hard link: "
            f"{lock_path}"
        )


@contextmanager
def _checkpoint_lock(path, case):
    """Hold an exclusive process lock for one checkpoint's full run lifecycle.

    The persistent sidecar is opened relative to a pinned parent-directory FD.
    The parent must be owned by the effective UID and not group/world writable;
    the sidecar must be an owned, singly-linked regular file before it is
    chmodded or its diagnostic metadata is changed.

    The sidecar file is intentionally persistent: deleting it after unlock can
    split cooperating processes across different inodes. Kernel lock ownership,
    not sidecar existence or its diagnostic JSON, is authoritative. These
    checks do not isolate malicious processes running as the same UID or root.
    """
    if fcntl is None:
        raise RuntimeError(
            "checkpoint locking requires POSIX fcntl.flock; "
            "omit --checkpoint to run without persistent checkpointing"
        )

    if not hasattr(os, "O_DIRECTORY") or not hasattr(os, "O_NOFOLLOW"):
        raise RuntimeError(
            "checkpoint locking requires POSIX O_DIRECTORY and O_NOFOLLOW support"
        )

    checkpoint_path = _ensure_checkpoint_single_link(path)
    parent_path = checkpoint_path.parent
    lock_name = checkpoint_path.name + ".lock"
    lock_path = parent_path / lock_name

    parent_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    if hasattr(os, "O_CLOEXEC"):
        parent_flags |= os.O_CLOEXEC
    parent_fd = os.open(str(parent_path), parent_flags)
    try:
        _validate_checkpoint_lock_parent(parent_fd, parent_path)

        flags = os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW
        if hasattr(os, "O_CLOEXEC"):
            flags |= os.O_CLOEXEC
        fd = os.open(lock_name, flags, 0o600, dir_fd=parent_fd)
        acquired = False
        try:
            _validate_checkpoint_lock_parent(parent_fd, parent_path)
            _verify_checkpoint_lock_identity(fd, lock_name, parent_fd, lock_path)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                if exc.errno in (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK):
                    raise RuntimeError(
                        f"checkpoint is already locked by another process: {lock_path}"
                    ) from exc
                raise
            acquired = True

            # Recheck checkpoint identity, the pinned directory and sidecar
            # after acquiring the kernel lock, before mutating lock metadata.
            _ensure_checkpoint_single_link(checkpoint_path)
            _validate_checkpoint_lock_parent(parent_fd, parent_path)
            _verify_checkpoint_lock_identity(fd, lock_name, parent_fd, lock_path)
            os.fchmod(fd, 0o600)
            _validate_checkpoint_lock_parent(parent_fd, parent_path)
            _verify_checkpoint_lock_identity(fd, lock_name, parent_fd, lock_path)

            metadata = {
                "format": "robot-servo-bootstrap-checkpoint-lock",
                "format_version": 1,
                "pid": os.getpid(),
                "hostname": socket.gethostname(),
                "started_at_utc": time.strftime(
                    "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
                ),
                "run_definition_sha256": _checkpoint_run_fingerprint(case),
            }
            payload = (
                json.dumps(metadata, ensure_ascii=False, sort_keys=True) + "\n"
            ).encode("utf-8")
            os.ftruncate(fd, 0)
            os.lseek(fd, 0, os.SEEK_SET)
            view = memoryview(payload)
            while view:
                written = os.write(fd, view)
                if written <= 0:
                    raise OSError("failed to write checkpoint lock metadata")
                view = view[written:]
            os.fsync(fd)
            _validate_checkpoint_lock_parent(parent_fd, parent_path)
            _verify_checkpoint_lock_identity(fd, lock_name, parent_fd, lock_path)
            _verify_checkpoint_parent_path(parent_fd, parent_path)
            yield parent_fd
        finally:
            try:
                if acquired:
                    fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)
    finally:
        os.close(parent_fd)


def _checkpoint_nonnegative_integer(value):
    """Parse a JSON integer-valued non-negative count without coercion."""
    if type(value) not in (int, float):
        raise ValueError(
            "bootstrap checkpoint resume_count must be a non-negative integer"
        )
    if isinstance(value, float) and (
        not math.isfinite(value) or not value.is_integer()
    ):
        raise ValueError(
            "bootstrap checkpoint resume_count must be a non-negative integer"
        )
    if value < 0:
        raise ValueError(
            "bootstrap checkpoint resume_count must be a non-negative integer"
        )
    return int(value)

def _checkpoint_integer(value, name, minimum, maximum):
    """Parse a JSON integer-valued number while excluding bool and fractions."""
    if type(value) not in (int, float):
        raise ValueError(
            f"{name} must be an integer from {minimum} through {maximum}"
        )
    if type(value) is float and (
        not math.isfinite(value) or not value.is_integer()
    ):
        raise ValueError(
            f"{name} must be an integer from {minimum} through {maximum}"
        )
    if value < minimum or value > maximum:
        raise ValueError(
            f"{name} must be an integer from {minimum} through {maximum}"
        )
    return int(value)


def _checkpoint_integer_list(values, name, minimum, maximum, min_length, max_length):
    """Validate and normalize a checkpoint JSON array of unique integer values."""
    if not isinstance(values, list) or not min_length <= len(values) <= max_length:
        raise ValueError(
            f"{name} must contain {min_length} through {max_length} integers"
        )
    result = [
        _checkpoint_integer(item, f"{name}[]", minimum, maximum)
        for item in values
    ]
    if len(set(result)) != len(result):
        raise ValueError(f"{name} must contain unique values")
    return result



def _checkpoint_unbounded_integer(value, name):
    """Normalize a JSON integer value without imposing an artificial range."""
    if type(value) not in (int, float):
        raise ValueError(f"{name} must be an integer")
    if type(value) is float and (
        not math.isfinite(value) or not value.is_integer()
    ):
        raise ValueError(f"{name} must be an integer")
    return int(value)


def _checkpoint_finite_number(value, name, minimum=None):
    """Validate a finite JSON number, excluding booleans."""
    if type(value) not in (int, float):
        raise ValueError(f"{name} must be a finite number")
    if type(value) is float and not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be at least {minimum}")
    return value


def _checkpoint_replicate_cache(value):
    """Validate and normalize every persisted cache entry, including unused ones."""
    if not isinstance(value, dict):
        raise ValueError("bootstrap checkpoint replicate_cache must be an object")

    normalized_cache = {}
    state_fields = {
        "state_version",
        "case_fingerprint",
        "seed",
        "null_value",
        "attempt_records",
        "rng_state",
        "observed",
    }
    attempt_fields = {
        "lr",
        "failed",
        "nonnested_numerical",
        "unrestricted_nonconverged",
        "constrained_nonconverged",
        "optimizer_fit_invocations",
        "optimizer_sweeps_completed",
    }
    observed_fields = {
        "unrestricted_fit",
        "constrained_observed_fit",
        "observed_lr",
        "null_means",
        "optimizer_fit_invocations",
        "optimizer_sweeps_completed",
    }

    for cache_key, raw_state in value.items():
        prefix = f"bootstrap checkpoint replicate_cache entry {cache_key}"
        if (
            not isinstance(cache_key, str)
            or len(cache_key) != 64
            or any(character not in "0123456789abcdef" for character in cache_key)
        ):
            raise ValueError(f"{prefix} has an invalid SHA-256 cache key")
        if not isinstance(raw_state, dict) or set(raw_state) != state_fields:
            raise ValueError(f"{prefix} has malformed replicate-state fields")

        state = dict(raw_state)
        state["state_version"] = _checkpoint_integer(
            state["state_version"], f"{prefix}.state_version", 2, 2
        )
        fingerprint = state["case_fingerprint"]
        if (
            not isinstance(fingerprint, str)
            or len(fingerprint) != 64
            or any(character not in "0123456789abcdef" for character in fingerprint)
        ):
            raise ValueError(
                f"{prefix}.case_fingerprint must be a 64-character lowercase SHA-256 digest"
            )
        state["seed"] = _checkpoint_unbounded_integer(
            state["seed"], f"{prefix}.seed"
        )
        state["null_value"] = _checkpoint_finite_number(
            state["null_value"], f"{prefix}.null_value"
        )

        raw_attempts = state["attempt_records"]
        if (
            not isinstance(raw_attempts, list)
            or not 1 <= len(raw_attempts) <= 500
        ):
            raise ValueError(
                f"{prefix}.attempt_records must contain 1 through 500 records"
            )
        normalized_attempts = []
        for index, raw_attempt in enumerate(raw_attempts):
            attempt_name = f"{prefix}.attempt_records[{index}]"
            if (
                not isinstance(raw_attempt, dict)
                or set(raw_attempt) != attempt_fields
                or not isinstance(raw_attempt["failed"], bool)
            ):
                raise ValueError(f"{attempt_name} has malformed fields")
            attempt = dict(raw_attempt)
            for counter_name in (
                "nonnested_numerical",
                "unrestricted_nonconverged",
                "constrained_nonconverged",
                "optimizer_fit_invocations",
                "optimizer_sweeps_completed",
            ):
                attempt[counter_name] = _checkpoint_unbounded_integer(
                    attempt[counter_name], f"{attempt_name}.{counter_name}"
                )
                if attempt[counter_name] < 0:
                    raise ValueError(
                        f"{attempt_name}.{counter_name} must be non-negative"
                    )
            likelihood_ratio = attempt["lr"]
            if attempt["failed"]:
                if likelihood_ratio is not None:
                    raise ValueError(
                        f"{attempt_name}.lr must be null for a failed replicate"
                    )
            else:
                attempt["lr"] = _checkpoint_finite_number(
                    likelihood_ratio, f"{attempt_name}.lr", minimum=0.0
                )
            normalized_attempts.append(attempt)
        state["attempt_records"] = normalized_attempts

        raw_rng_state = state["rng_state"]
        if not isinstance(raw_rng_state, list) or len(raw_rng_state) != 3:
            raise ValueError(f"{prefix}.rng_state must contain three elements")
        rng_version = _checkpoint_unbounded_integer(
            raw_rng_state[0], f"{prefix}.rng_state[0]"
        )
        if not isinstance(raw_rng_state[1], list):
            raise ValueError(f"{prefix}.rng_state[1] must be an array")
        rng_words = [
            _checkpoint_unbounded_integer(item, f"{prefix}.rng_state[1][]")
            for item in raw_rng_state[1]
        ]
        gaussian_value = raw_rng_state[2]
        if gaussian_value is not None:
            gaussian_value = float(_checkpoint_finite_number(
                gaussian_value, f"{prefix}.rng_state[2]"
            ))
        normalized_rng_state = [rng_version, rng_words, gaussian_value]
        try:
            random.Random().setstate(
                (rng_version, tuple(rng_words), gaussian_value)
            )
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{prefix}.rng_state is not a valid PRNG state") from exc
        state["rng_state"] = normalized_rng_state

        raw_observed = state["observed"]
        if (
            not isinstance(raw_observed, dict)
            or not observed_fields.issubset(raw_observed)
        ):
            raise ValueError(f"{prefix}.observed has malformed observed-fit fields")
        observed = dict(raw_observed)
        if not isinstance(observed["unrestricted_fit"], dict):
            raise ValueError(f"{prefix}.observed.unrestricted_fit must be an object")
        if not isinstance(observed["constrained_observed_fit"], dict):
            raise ValueError(
                f"{prefix}.observed.constrained_observed_fit must be an object"
            )
        observed["observed_lr"] = _checkpoint_finite_number(
            observed["observed_lr"], f"{prefix}.observed.observed_lr", minimum=0.0
        )
        if not isinstance(observed["null_means"], list):
            raise ValueError(f"{prefix}.observed.null_means must be an array")
        normalized_means = []
        for row_index, row in enumerate(observed["null_means"]):
            if not isinstance(row, list):
                raise ValueError(
                    f"{prefix}.observed.null_means[{row_index}] must be an array"
                )
            normalized_means.append([
                _checkpoint_finite_number(
                    item,
                    f"{prefix}.observed.null_means[{row_index}][]",
                )
                for item in row
            ])
        observed["null_means"] = normalized_means
        for counter_name in (
            "optimizer_fit_invocations",
            "optimizer_sweeps_completed",
        ):
            observed[counter_name] = _checkpoint_unbounded_integer(
                observed[counter_name],
                f"{prefix}.observed.{counter_name}",
            )
            if observed[counter_name] < 0:
                raise ValueError(
                    f"{prefix}.observed.{counter_name} must be non-negative"
                )
        state["observed"] = observed
        normalized_cache[cache_key] = state

    return normalized_cache

def _verify_checkpoint_parent_path(dir_fd, parent_path):
    """Require the canonical parent pathname to keep naming the pinned directory."""
    descriptor_info = os.fstat(dir_fd)
    try:
        path_info = os.stat(str(parent_path))
    except OSError as exc:
        raise RuntimeError(
            f"checkpoint parent directory changed during checkpoint I/O: {parent_path}"
        ) from exc
    if (
        not stat.S_ISDIR(descriptor_info.st_mode)
        or not stat.S_ISDIR(path_info.st_mode)
        or (descriptor_info.st_dev, descriptor_info.st_ino)
        != (path_info.st_dev, path_info.st_ino)
    ):
        raise RuntimeError(
            f"checkpoint parent directory changed during checkpoint I/O: {parent_path}"
        )
    return descriptor_info


def _checkpoint_entry_stat_at(dir_fd, checkpoint_name, checkpoint_path):
    """Return a regular, single-link checkpoint entry relative to a pinned directory."""
    try:
        info = os.stat(
            checkpoint_name, dir_fd=dir_fd, follow_symlinks=False
        )
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(
            f"bootstrap checkpoint must be a regular file: {checkpoint_path}"
        )
    if info.st_nlink != 1:
        raise ValueError(
            "bootstrap checkpoint hard-link aliases are unsupported: "
            f"expected exactly one hard link, found {info.st_nlink}: {checkpoint_path}"
        )
    return info


def _read_checkpoint_at(dir_fd, checkpoint_path):
    """Read and identity-check a checkpoint through its pinned parent directory FD."""
    parent_path = checkpoint_path.parent
    checkpoint_name = checkpoint_path.name
    _verify_checkpoint_parent_path(dir_fd, parent_path)
    initial_info = _checkpoint_entry_stat_at(
        dir_fd, checkpoint_name, checkpoint_path
    )
    if initial_info is None:
        return None

    flags = os.O_RDONLY | os.O_NOFOLLOW
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    fd = os.open(checkpoint_name, flags, dir_fd=dir_fd)
    try:
        descriptor_info = os.fstat(fd)
        current_info = _checkpoint_entry_stat_at(
            dir_fd, checkpoint_name, checkpoint_path
        )
        if (
            current_info is None
            or (descriptor_info.st_dev, descriptor_info.st_ino)
            != (current_info.st_dev, current_info.st_ino)
            or (initial_info.st_dev, initial_info.st_ino)
            != (current_info.st_dev, current_info.st_ino)
            or not stat.S_ISREG(descriptor_info.st_mode)
            or descriptor_info.st_nlink != 1
        ):
            raise RuntimeError(
                f"bootstrap checkpoint entry changed while opening: {checkpoint_path}"
            )

        stream_fd, fd = fd, None
        with os.fdopen(stream_fd, "r", encoding="utf-8") as stream:
            checkpoint = json.load(stream)

        _verify_checkpoint_parent_path(dir_fd, parent_path)
        final_info = _checkpoint_entry_stat_at(
            dir_fd, checkpoint_name, checkpoint_path
        )
        if (
            final_info is None
            or (final_info.st_dev, final_info.st_ino)
            != (initial_info.st_dev, initial_info.st_ino)
        ):
            raise RuntimeError(
                f"bootstrap checkpoint entry changed while reading: {checkpoint_path}"
            )
        return checkpoint
    finally:
        if fd is not None:
            os.close(fd)


def _load_or_create_checkpoint(path, case, parent_dir_fd=None):
    path = Path(path)
    if parent_dir_fd is None:
        path = _ensure_checkpoint_single_link(path)
        checkpoint_exists = path.exists()
    else:
        _verify_checkpoint_parent_path(parent_dir_fd, path.parent)
        checkpoint_exists = (
            _checkpoint_entry_stat_at(parent_dir_fd, path.name, path) is not None
        )
    schedule = _integer_list(
        case.get("bootstrap_replicate_schedule"),
        "bootstrap_replicate_schedule", 20, 500, 2, 8,
    )
    if schedule != sorted(schedule):
        raise ValueError(
            "bootstrap_replicate_schedule must be strictly increasing"
        )
    current_seeds = _integer_list(
        case.get("random_seeds"), "random_seeds",
        -2147483648, 2147483647, 2, 5,
    )
    run_fingerprint = _checkpoint_run_fingerprint(case)
    source_fingerprint = _checkpoint_source_fingerprint()
    environment = _checkpoint_environment()
    if checkpoint_exists:
        try:
            if parent_dir_fd is None:
                checkpoint = json.loads(path.read_text(encoding="utf-8"))
            else:
                checkpoint = _read_checkpoint_at(parent_dir_fd, path)
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"cannot read bootstrap checkpoint: {exc}") from exc
        if (
            not isinstance(checkpoint, dict)
            or checkpoint.get("format") != _CHECKPOINT_FORMAT
            or checkpoint.get("format_version") != _CHECKPOINT_VERSION
        ):
            raise ValueError("unsupported or malformed bootstrap checkpoint format")
        stored_integrity = checkpoint.get("integrity_sha256")
        integrity_payload = dict(checkpoint)
        integrity_payload.pop("integrity_sha256", None)
        if (
            not isinstance(stored_integrity, str)
            or stored_integrity != _canonical_sha256(integrity_payload)
        ):
            raise ValueError("bootstrap checkpoint integrity check failed")
        if checkpoint.get("run_definition_sha256") != run_fingerprint:
            raise ValueError("bootstrap checkpoint does not match the current run definition")
        if checkpoint.get("source_fingerprint_sha256") != source_fingerprint:
            raise ValueError("bootstrap checkpoint source-code fingerprint mismatch")
        if checkpoint.get("environment") != environment:
            raise ValueError("bootstrap checkpoint Python environment mismatch")
        previous_status = checkpoint.get("status")
        if type(previous_status) is not str or previous_status not in (
            "IN_PROGRESS",
            "COMPLETED",
        ):
            raise ValueError(
                "unsupported or malformed bootstrap checkpoint status"
            )
        if (
            "completed_overall_status" in checkpoint
            and type(checkpoint["completed_overall_status"]) is not str
        ):
            raise ValueError(
                "bootstrap checkpoint completed_overall_status must be a string"
            )
        if (
            previous_status == "COMPLETED"
            and "completed_overall_status" not in checkpoint
        ):
            raise ValueError(
                "bootstrap checkpoint completed_overall_status is required for COMPLETED status"
            )
        if "bootstrap_replicate_schedule" not in checkpoint:
            raise ValueError("bootstrap checkpoint bootstrap_replicate_schedule is required")
        previous_schedule = _checkpoint_integer_list(
            checkpoint["bootstrap_replicate_schedule"],
            "bootstrap checkpoint bootstrap_replicate_schedule",
            20, 500, 2, 8,
        )
        if previous_schedule != sorted(previous_schedule):
            raise ValueError(
                "bootstrap checkpoint bootstrap_replicate_schedule must be strictly increasing"
            )
        if (
            len(schedule) < len(previous_schedule)
            or schedule[:len(previous_schedule)] != previous_schedule
        ):
            raise ValueError(
                "resumed bootstrap schedule must preserve the checkpoint schedule as an exact prefix"
            )
        checkpoint["replicate_cache"] = _checkpoint_replicate_cache(
            checkpoint.get("replicate_cache")
        )
        if "random_seeds" not in checkpoint:
            raise ValueError("bootstrap checkpoint random_seeds is required")
        previous_seeds = _checkpoint_integer_list(
            checkpoint["random_seeds"],
            "bootstrap checkpoint random_seeds",
            -2147483648, 2147483647, 2, 5,
        )
        if previous_seeds != current_seeds:
            raise ValueError(
                "bootstrap checkpoint random_seeds do not match the current run definition"
            )
        if "resume_count" not in checkpoint:
            raise ValueError("bootstrap checkpoint resume_count is required")
        previous_resume_count = _checkpoint_nonnegative_integer(
            checkpoint["resume_count"]
        )
        checkpoint["bootstrap_replicate_schedule"] = schedule
        checkpoint["random_seeds"] = previous_seeds
        checkpoint["status"] = "IN_PROGRESS"
        checkpoint["resume_count"] = previous_resume_count + 1
        return checkpoint, True

    checkpoint = {
        "format": _CHECKPOINT_FORMAT,
        "format_version": _CHECKPOINT_VERSION,
        "run_definition_sha256": run_fingerprint,
        "source_fingerprint_sha256": source_fingerprint,
        "environment": environment,
        "bootstrap_replicate_schedule": schedule,
        "random_seeds": current_seeds,
        "status": "IN_PROGRESS",
        "resume_count": 0,
        "replicate_cache": {},
    }
    return checkpoint, False


_CHECKPOINT_DURABILITY_MODES = ("os-fsync", "macos-fullfsync")


def _validate_checkpoint_durability_mode(durability_mode):
    if durability_mode not in _CHECKPOINT_DURABILITY_MODES:
        raise ValueError(
            "checkpoint durability must be one of: "
            + ", ".join(_CHECKPOINT_DURABILITY_MODES)
        )
    if durability_mode == "macos-fullfsync":
        if sys.platform != "darwin":
            raise ValueError(
                "macos-fullfsync checkpoint durability is only available on macOS"
            )
        if fcntl is None or getattr(fcntl, "F_FULLFSYNC", None) is None:
            raise ValueError(
                "macos-fullfsync requires CPython/platform fcntl.F_FULLFSYNC support"
            )


def _validate_checkpoint_durability_policy(policy):
    """Validate the complete version-1 durability policy contract.

    The platform records where the policy was created; it is not required to
    match the current runtime for the portable os-fsync mode.
    """
    expected_fields = {
        "policy_version",
        "requested_mode",
        "platform",
        "file_sync_api",
        "parent_directory_sync_api",
    }
    if not isinstance(policy, dict) or set(policy) != expected_fields:
        raise ValueError(
            "malformed checkpoint durability policy metadata fields"
        )
    policy_version = policy.get("policy_version")
    # JSON has one numeric data model: 1 and 1.0 are the same integral value.
    # bool is deliberately excluded even though bool subclasses int in Python.
    if type(policy_version) not in (int, float) or policy_version != 1:
        raise ValueError(
            "unsupported or malformed checkpoint durability policy metadata"
        )

    requested_mode = policy.get("requested_mode")
    if (
        not isinstance(requested_mode, str)
        or requested_mode not in _CHECKPOINT_DURABILITY_MODES
    ):
        raise ValueError(
            "checkpoint durability policy has an unknown requested_mode"
        )

    platform = policy.get("platform")
    if (
        not isinstance(platform, str)
        or not platform
        or platform.strip() != platform
    ):
        raise ValueError(
            "checkpoint durability policy has an invalid platform"
        )
    if requested_mode == "macos-fullfsync" and platform != "darwin":
        raise ValueError(
            "macos-fullfsync checkpoint durability policy must record platform darwin"
        )

    expected_sync_api = (
        "fcntl.F_FULLFSYNC"
        if requested_mode == "macos-fullfsync"
        else "os.fsync"
    )
    if (
        policy.get("file_sync_api") != expected_sync_api
        or policy.get("parent_directory_sync_api") != expected_sync_api
    ):
        raise ValueError(
            "checkpoint durability policy sync APIs do not match requested_mode"
        )
    return requested_mode


def _resolve_checkpoint_durability_mode(requested_mode, checkpoint):
    """Resolve an explicit CLI mode or inherit the mode persisted in a checkpoint.

    Legacy v2 checkpoints without durability metadata retain the historical
    os-fsync default. Version-1 metadata is validated as a complete contract.
    """
    stored_mode = None
    if checkpoint is not None and "durability_policy" in checkpoint:
        stored_mode = _validate_checkpoint_durability_policy(
            checkpoint["durability_policy"]
        )

    durability_mode = (
        requested_mode
        if requested_mode is not None
        else (stored_mode if stored_mode is not None else "os-fsync")
    )
    _validate_checkpoint_durability_mode(durability_mode)
    return durability_mode


def _checkpoint_durability_policy(durability_mode):
    _validate_checkpoint_durability_mode(durability_mode)
    if durability_mode == "macos-fullfsync":
        sync_api = "fcntl.F_FULLFSYNC"
    else:
        sync_api = "os.fsync"
    return {
        "policy_version": 1,
        "requested_mode": durability_mode,
        "platform": sys.platform,
        "file_sync_api": sync_api,
        "parent_directory_sync_api": sync_api,
    }


def _sync_checkpoint_descriptor(fd, durability_mode):
    _validate_checkpoint_durability_mode(durability_mode)
    if durability_mode == "macos-fullfsync":
        # F_FULLFSYNC includes fsync semantics and requests a device-cache flush.
        # It is intentionally opt-in because it can be substantially slower.
        fcntl.fcntl(fd, fcntl.F_FULLFSYNC)
    else:
        os.fsync(fd)


def _fsync_directory(directory_path, durability_mode="os-fsync"):
    """Sync a directory, preserving explicit durability-mode failure semantics."""
    directory_path = Path(directory_path)
    # O_DIRECTORY is a non-portable extension. On platforms without it, open
    # read-only and verify the descriptor type before syncing it.
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    directory_fd = os.open(str(directory_path), flags)
    try:
        if not stat.S_ISDIR(os.fstat(directory_fd).st_mode):
            raise OSError(
                errno.ENOTDIR,
                f"opened path is not a directory: {directory_path}",
                str(directory_path),
            )
        _sync_checkpoint_descriptor(directory_fd, durability_mode)
    finally:
        os.close(directory_fd)


def _sync_checkpoint_directory_descriptor(parent_dir_fd, durability_mode):
    """Sync a duplicate of the pinned parent FD and close it before output publication."""
    directory_fd = os.dup(parent_dir_fd)
    try:
        if not stat.S_ISDIR(os.fstat(directory_fd).st_mode):
            raise OSError(errno.ENOTDIR, "pinned checkpoint descriptor is not a directory")
        _sync_checkpoint_descriptor(directory_fd, durability_mode)
    finally:
        closing_fd, directory_fd = directory_fd, None
        os.close(closing_fd)


def _save_checkpoint_atomic_at(path, checkpoint_payload, durability_mode, parent_dir_fd):
    """Atomically save through one pinned directory FD, including cleanup and directory sync."""
    path = Path(path)
    parent_path = path.parent
    checkpoint_name = path.name
    _verify_checkpoint_parent_path(parent_dir_fd, parent_path)
    initial_info = _checkpoint_entry_stat_at(
        parent_dir_fd, checkpoint_name, path
    )
    initial_identity = (
        (initial_info.st_dev, initial_info.st_ino)
        if initial_info is not None else None
    )

    temporary_name = None
    temporary_fd = None
    temporary_created = False
    try:
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW
        if hasattr(os, "O_CLOEXEC"):
            flags |= os.O_CLOEXEC
        for _ in range(128):
            candidate = f".{checkpoint_name}.{secrets.token_hex(8)}.tmp"
            try:
                temporary_fd = os.open(
                    candidate, flags, 0o600, dir_fd=parent_dir_fd
                )
                temporary_name = candidate
                temporary_created = True
                break
            except FileExistsError:
                continue
        if temporary_fd is None or temporary_name is None:
            raise FileExistsError(
                errno.EEXIST,
                "unable to allocate a unique checkpoint temporary file",
                str(path),
            )

        os.fchmod(temporary_fd, 0o600)
        remaining = memoryview(checkpoint_payload)
        while remaining:
            written = os.write(temporary_fd, remaining)
            if written is None or written <= 0:
                raise OSError("checkpoint temporary write made no forward progress")
            remaining = remaining[written:]
        _sync_checkpoint_descriptor(temporary_fd, durability_mode)

        closing_fd, temporary_fd = temporary_fd, None
        os.close(closing_fd)

        # Parent-path replacement is detected before replace. All operations,
        # including the finally cleanup, remain anchored to the original directory.
        _verify_checkpoint_parent_path(parent_dir_fd, parent_path)
        current_info = _checkpoint_entry_stat_at(
            parent_dir_fd, checkpoint_name, path
        )
        current_identity = (
            (current_info.st_dev, current_info.st_ino)
            if current_info is not None else None
        )
        if current_identity != initial_identity:
            raise RuntimeError(
                "bootstrap checkpoint target inode changed during atomic save: "
                f"{path}"
            )

        os.replace(
            temporary_name,
            checkpoint_name,
            src_dir_fd=parent_dir_fd,
            dst_dir_fd=parent_dir_fd,
        )
        temporary_created = False
        _sync_checkpoint_directory_descriptor(parent_dir_fd, durability_mode)
        _verify_checkpoint_parent_path(parent_dir_fd, parent_path)
    finally:
        if temporary_fd is not None:
            closing_fd, temporary_fd = temporary_fd, None
            os.close(closing_fd)
        if temporary_created and temporary_name is not None:
            try:
                os.unlink(temporary_name, dir_fd=parent_dir_fd)
            except FileNotFoundError:
                pass


def _save_checkpoint_atomic(path, checkpoint, durability_mode="os-fsync", parent_dir_fd=None):
    _validate_checkpoint_durability_mode(durability_mode)
    checkpoint["durability_policy"] = _checkpoint_durability_policy(
        durability_mode
    )
    path = Path(path)
    if parent_dir_fd is None:
        path = _ensure_checkpoint_single_link(path)
        try:
            initial_info = os.stat(str(path), follow_symlinks=False)
            initial_identity = (initial_info.st_dev, initial_info.st_ino)
        except FileNotFoundError:
            initial_identity = None
    integrity_payload = dict(checkpoint)
    integrity_payload.pop("integrity_sha256", None)
    checkpoint["integrity_sha256"] = _canonical_sha256(integrity_payload)
    rendered = json.dumps(
        checkpoint, ensure_ascii=False, indent=2, allow_nan=False
    ) + "\n"
    if parent_dir_fd is not None:
        _save_checkpoint_atomic_at(
            path, rendered.encode("utf-8"), durability_mode, parent_dir_fd
        )
        return
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n",
            dir=str(path.parent), prefix=f".{path.name}.",
            suffix=".tmp", delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(rendered)
            temporary.flush()
            _sync_checkpoint_descriptor(temporary.fileno(), durability_mode)
        # Refuse a hard-link alias that appeared while the temporary file was written.
        _ensure_checkpoint_single_link(path)
        try:
            current_info = os.stat(str(path), follow_symlinks=False)
            current_identity = (current_info.st_dev, current_info.st_ino)
        except FileNotFoundError:
            current_identity = None
        if current_identity != initial_identity:
            raise RuntimeError(
                "bootstrap checkpoint target inode changed during atomic save: "
                f"{path}"
            )
        os.replace(temporary_path, path)
        temporary_path = None
        _fsync_directory(path.parent, durability_mode)
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except FileNotFoundError:
                pass


def _same_resolved_file_identity(left, right):
    """Compare normalized pathnames and existing filesystem object identities."""
    left_path = Path(left).expanduser().resolve(strict=False)
    right_path = Path(right).expanduser().resolve(strict=False)
    if left_path == right_path:
        return True
    try:
        return os.path.samefile(str(left_path), str(right_path))
    except FileNotFoundError:
        return False


def _validate_cli_checkpoint_output_paths(checkpoint_path, output_path):
    """Reject result destinations that could replace checkpoint or lock objects.

    resolve(strict=False) detects relative/absolute and symlink aliases. samefile
    additionally detects existing hard-link aliases, which path resolution alone
    cannot identify. This is a preflight guard, not protection against a hostile
    process changing filesystem names after validation.
    """
    if checkpoint_path is None or output_path is None:
        return
    checkpoint = _canonical_checkpoint_path(checkpoint_path)
    protected_paths = (
        ("checkpoint", checkpoint),
        (
            "checkpoint lock sidecar",
            checkpoint.with_name(checkpoint.name + ".lock"),
        ),
    )
    for protected_kind, protected_path in protected_paths:
        if _same_resolved_file_identity(output_path, protected_path):
            raise ValueError(
                "--output must not refer to the checkpoint file or its lock "
                f"sidecar (including symlink/hard-link aliases); conflicts with "
                f"{protected_kind}: {protected_path}"
            )


def _verify_output_parent_path(dir_fd, parent_path):
    """Require the resolved output parent pathname to keep naming the pinned directory."""
    descriptor_info = os.fstat(dir_fd)
    try:
        path_info = os.stat(str(parent_path))
    except OSError as exc:
        raise RuntimeError(
            f"CLI output parent directory changed during publication: {parent_path}"
        ) from exc
    if (
        not stat.S_ISDIR(descriptor_info.st_mode)
        or not stat.S_ISDIR(path_info.st_mode)
        or (descriptor_info.st_dev, descriptor_info.st_ino)
        != (path_info.st_dev, path_info.st_ino)
    ):
        raise RuntimeError(
            f"CLI output parent directory changed during publication: {parent_path}"
        )
    return descriptor_info


def _output_entry_stat_at(parent_dir_fd, output_name, output_path):
    """Return a regular output entry relative to its pinned parent directory."""
    try:
        info = os.stat(
            output_name, dir_fd=parent_dir_fd, follow_symlinks=False
        )
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise OSError(
            errno.EINVAL,
            "CLI output target must be a regular file",
            str(output_path),
        )
    return info


def _sync_output_directory_descriptor(parent_dir_fd):
    """Sync and close a duplicate of the pinned output directory descriptor."""
    directory_fd = os.dup(parent_dir_fd)
    try:
        if not stat.S_ISDIR(os.fstat(directory_fd).st_mode):
            raise OSError(errno.ENOTDIR, "pinned CLI output descriptor is not a directory")
        os.fsync(directory_fd)
    finally:
        closing_fd, directory_fd = directory_fd, None
        os.close(closing_fd)


def _open_output_parent_directory_without_symlink_components(parent_path):
    """Open an absolute directory path one no-follow component at a time.

    Each openat-style call resolves exactly one component relative to an
    already pinned directory FD. O_NOFOLLOW therefore applies to every
    traversed component, not only to the final component of a multi-part path.
    """
    parent_path = Path(parent_path)
    if not parent_path.is_absolute():
        raise ValueError(
            "POSIX CLI output parent directory must be an absolute resolved path"
        )
    nofollow_flag = getattr(os, "O_NOFOLLOW", 0)
    directory_flag = getattr(os, "O_DIRECTORY", 0)
    if not nofollow_flag or not directory_flag:
        raise RuntimeError(
            "POSIX CLI output publication requires O_NOFOLLOW and O_DIRECTORY"
        )
    if not _OS_OPEN_SUPPORTS_DIR_FD:
        raise RuntimeError(
            "POSIX CLI output publication requires open() dir_fd support"
        )

    flags = os.O_RDONLY | nofollow_flag | directory_flag
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC

    current_fd = os.open(os.sep, flags)
    try:
        for component in parent_path.parts[1:]:
            if component in ("", ".", os.sep):
                continue
            next_fd = os.open(component, flags, dir_fd=current_fd)
            previous_fd, current_fd = current_fd, next_fd
            try:
                os.close(previous_fd)
            except BaseException:
                try:
                    os.close(current_fd)
                except OSError:
                    pass
                current_fd = None
                raise
        result_fd, current_fd = current_fd, None
        return result_fd
    finally:
        if current_fd is not None:
            os.close(current_fd)


def _write_output_atomic_dirfd(output_path, rendered):
    """Atomically publish output using one pinned parent-directory FD on POSIX."""
    parent_path = output_path.parent
    output_name = output_path.name
    parent_dir_fd = _open_output_parent_directory_without_symlink_components(
        parent_path
    )
    try:
        if not stat.S_ISDIR(os.fstat(parent_dir_fd).st_mode):
            raise OSError(
                errno.ENOTDIR,
                f"opened CLI output parent is not a directory: {parent_path}",
                str(parent_path),
            )
        _verify_output_parent_path(parent_dir_fd, parent_path)

        initial_info = _output_entry_stat_at(
            parent_dir_fd, output_name, output_path
        )
        initial_identity = (
            (initial_info.st_dev, initial_info.st_ino)
            if initial_info is not None else None
        )
        output_mode = (
            stat.S_IMODE(initial_info.st_mode)
            if initial_info is not None else 0o600
        )

        temporary_name = None
        temporary_fd = None
        temporary_created = False
        try:
            flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW
            if hasattr(os, "O_CLOEXEC"):
                flags |= os.O_CLOEXEC
            for _ in range(128):
                candidate = f".{output_name}.{secrets.token_hex(8)}.tmp"
                try:
                    temporary_fd = os.open(
                        candidate, flags, 0o600, dir_fd=parent_dir_fd
                    )
                    temporary_name = candidate
                    temporary_created = True
                    break
                except FileExistsError:
                    continue
            if temporary_fd is None or temporary_name is None:
                raise FileExistsError(
                    errno.EEXIST,
                    "unable to allocate a unique CLI output temporary file",
                    str(output_path),
                )

            os.fchmod(temporary_fd, output_mode)
            remaining = memoryview(rendered.encode("utf-8"))
            while remaining:
                written = os.write(temporary_fd, remaining)
                if written is None or written <= 0:
                    raise OSError("CLI output temporary write made no forward progress")
                remaining = remaining[written:]
            os.fsync(temporary_fd)

            closing_fd, temporary_fd = temporary_fd, None
            os.close(closing_fd)

            # Detect a directory-path or target-inode change before publication.
            # This is a precondition check, not an atomic compare-and-swap.
            _verify_output_parent_path(parent_dir_fd, parent_path)
            current_info = _output_entry_stat_at(
                parent_dir_fd, output_name, output_path
            )
            current_identity = (
                (current_info.st_dev, current_info.st_ino)
                if current_info is not None else None
            )
            if current_identity != initial_identity:
                raise RuntimeError(
                    f"CLI output target changed during atomic save: {output_path}"
                )

            os.replace(
                temporary_name,
                output_name,
                src_dir_fd=parent_dir_fd,
                dst_dir_fd=parent_dir_fd,
            )
            temporary_created = False
            _sync_output_directory_descriptor(parent_dir_fd)
            _verify_output_parent_path(parent_dir_fd, parent_path)
        finally:
            if temporary_fd is not None:
                closing_fd, temporary_fd = temporary_fd, None
                os.close(closing_fd)
            if temporary_created and temporary_name is not None:
                try:
                    os.unlink(temporary_name, dir_fd=parent_dir_fd)
                except FileNotFoundError:
                    pass
    finally:
        os.close(parent_dir_fd)


def _write_output_atomic_path(path, rendered):
    """Keep the existing Windows path-based implementation pending native handle work."""
    output_path = Path(path).expanduser().resolve(strict=False)
    if output_path.exists():
        output_info = output_path.stat()
        if not stat.S_ISREG(output_info.st_mode):
            raise OSError(errno.EINVAL, "CLI output target must be a regular file", str(output_path))
        output_mode = stat.S_IMODE(output_info.st_mode)
    else:
        output_mode = 0o600
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n",
            dir=str(output_path.parent), prefix=f".{output_path.name}.",
            suffix=".tmp", delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(rendered)
            temporary.flush()
            os.fchmod(temporary.fileno(), output_mode)
            os.fsync(temporary.fileno())
        os.replace(temporary_path, output_path)
        temporary_path = None
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except FileNotFoundError:
                pass


def _write_output_atomic(path, rendered):
    """Atomically publish CLI output, pinning the parent directory on POSIX.

    Existing regular-file permission bits are preserved. New result files are
    owner-only (0600). POSIX temp creation, replace, directory sync and cleanup
    are relative to one pinned parent-directory FD. Windows retains the prior
    path-based implementation until a native HANDLE design is implemented and
    validated. A failure after replace can leave a visible result whose
    directory-entry crash durability is unconfirmed.
    """
    output_path = Path(path).expanduser().resolve(strict=False)
    if os.name == "posix":
        _write_output_atomic_dirfd(output_path, rendered)
    else:
        _write_output_atomic_path(output_path, rendered)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--checkpoint", type=Path,
        help="atomically persisted JSON checkpoint; path is normalized before exclusive sidecar locking",
    )
    parser.add_argument(
        "--checkpoint-every-replicates", type=int, default=5,
        help="persist after this many newly completed bootstrap replicates (1-100)",
    )
    parser.add_argument(
        "--checkpoint-durability",
        choices=_CHECKPOINT_DURABILITY_MODES,
        default=None,
        help=(
            "checkpoint sync policy: os-fsync (default for new/legacy checkpoints), "
            "or macos-fullfsync (macOS-only device-cache flush request; may be slower). "
            "When resuming a checkpoint and omitted, reuse its recorded policy."
        ),
    )
    args = parser.parse_args()
    checkpoint = None
    checkpoint_resumed = False
    checkpoint_writes = 0
    callback_count = 0
    try:
        case = json.loads(args.input_json.read_text(encoding="utf-8"))
        interval = _integer(
            args.checkpoint_every_replicates,
            "checkpoint_every_replicates", 1, 100,
        )
        if args.checkpoint_durability is not None:
            _validate_checkpoint_durability_mode(args.checkpoint_durability)
        if (
            args.checkpoint is None
            and args.checkpoint_durability not in (None, "os-fsync")
        ):
            raise ValueError("--checkpoint-durability requires --checkpoint")
        if args.checkpoint is not None:
            # Use exactly the same canonical path for sidecar locking, every
            # checkpoint read/write, and the path reported in the CLI result.
            args.checkpoint = _canonical_checkpoint_path(args.checkpoint)
            if args.output is not None:
                # Validate before opening the sidecar: replacing either the
                # checkpoint or its lock inode would destroy recovery/locking.
                _validate_cli_checkpoint_output_paths(
                    args.checkpoint, args.output
                )
        lock_context = (
            _checkpoint_lock(args.checkpoint, case)
            if args.checkpoint is not None
            else nullcontext()
        )
        with lock_context as checkpoint_parent_fd:
            cache = {}
            progress_callback = None
            if args.checkpoint is not None:
                checkpoint, checkpoint_resumed = _load_or_create_checkpoint(
                    args.checkpoint, case, parent_dir_fd=checkpoint_parent_fd
                )
                args.checkpoint_durability = _resolve_checkpoint_durability_mode(
                    args.checkpoint_durability, checkpoint
                )
                cache = checkpoint["replicate_cache"]
                _save_checkpoint_atomic(
                    args.checkpoint, checkpoint, args.checkpoint_durability,
                    parent_dir_fd=checkpoint_parent_fd,
                )
                checkpoint_writes += 1
    
                def _persist_progress(updated_cache):
                    nonlocal callback_count, checkpoint_writes
                    checkpoint["replicate_cache"] = updated_cache
                    callback_count += 1
                    if callback_count >= interval:
                        _save_checkpoint_atomic(
                            args.checkpoint, checkpoint, args.checkpoint_durability,
                            parent_dir_fd=checkpoint_parent_fd,
                        )
                        checkpoint_writes += 1
                        callback_count = 0
    
                progress_callback = _persist_progress
    
            try:
                result = assess_bootstrap_profile_precision(
                    case, cache, progress_callback
                )
            except Exception:
                if checkpoint is not None:
                    checkpoint["replicate_cache"] = cache
                    _save_checkpoint_atomic(
                        args.checkpoint, checkpoint, args.checkpoint_durability,
                        parent_dir_fd=checkpoint_parent_fd,
                    )
                    checkpoint_writes += 1
                raise
    
            if checkpoint is not None:
                checkpoint["replicate_cache"] = cache
                checkpoint["status"] = "COMPLETED"
                checkpoint["completed_overall_status"] = result["overall_status"]
                _save_checkpoint_atomic(
                    args.checkpoint, checkpoint, args.checkpoint_durability,
                    parent_dir_fd=checkpoint_parent_fd,
                )
                checkpoint_writes += 1
                result["checkpointing"] = {
                    "enabled": True,
                    "resumed_existing_checkpoint": checkpoint_resumed,
                    "checkpoint_format_version": _CHECKPOINT_VERSION,
                    "checkpoint_path": str(args.checkpoint),
                    "durability_policy": checkpoint["durability_policy"],
                    "checkpoint_every_new_replicates": interval,
                    "checkpoint_write_count": checkpoint_writes,
                    "resume_count": checkpoint["resume_count"],
                    "cache_entries": len(cache),
                    "status": checkpoint["status"],
                }
            else:
                result["checkpointing"] = {
                    "enabled": False,
                    "in_memory_cache_only": True,
                    "cache_entries": len(cache),
                }
    
            rendered = json.dumps(
                result, ensure_ascii=False, indent=2, allow_nan=False
            ) + "\n"
            if args.output:
                _write_output_atomic(args.output, rendered)
            else:
                print(rendered, end="")
    except (OSError, json.JSONDecodeError, ValueError, KeyError, RuntimeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
