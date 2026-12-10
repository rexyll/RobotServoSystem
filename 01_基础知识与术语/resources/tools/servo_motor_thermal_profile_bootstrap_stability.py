#!/usr/bin/env python3
"""Assess grid-density and random-seed stability of bootstrap profile intervals."""
from __future__ import annotations

import argparse
import copy
import json
import math
import platform
from pathlib import Path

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
    normalized = [
        _integer(value, f"{name}[]", minimum, maximum) for value in values
    ]
    if len(set(normalized)) != len(normalized):
        raise ValueError(f"{name} must contain unique values")
    return normalized


def _endpoint_mc_ambiguous(component):
    for endpoint_key in ("lower_endpoint_bracket", "upper_endpoint_bracket"):
        bracket = component.get(endpoint_key)
        if bracket and (
            bracket.get("accepted_side_monte_carlo_ambiguous")
            or bracket.get("rejected_side_monte_carlo_ambiguous")
        ):
            return True
    return False


def _compare_intervals(reference, candidate, tolerance, comparison_id, factor):
    reference_components = reference["confidence_set"]["components"]
    candidate_components = candidate["confidence_set"]["components"]
    reference_count = len(reference_components)
    candidate_count = len(candidate_components)
    topology_matches = reference_count == candidate_count
    component_differences = []
    finite_endpoint_shifts = []
    boundary_status_changes = 0
    endpoint_mc_ambiguous = False

    if topology_matches:
        for index, (left, right) in enumerate(
            zip(reference_components, candidate_components), start=1
        ):
            lower_boundary_changed = (
                left["lower_endpoint_search_bound_limited"]
                != right["lower_endpoint_search_bound_limited"]
            )
            upper_boundary_changed = (
                left["upper_endpoint_search_bound_limited"]
                != right["upper_endpoint_search_bound_limited"]
            )
            boundary_status_changes += int(lower_boundary_changed)
            boundary_status_changes += int(upper_boundary_changed)
            lower_shift = None
            upper_shift = None
            if not lower_boundary_changed and not left["lower_endpoint_search_bound_limited"]:
                lower_shift = abs(
                    left["lower_endpoint_estimate"] - right["lower_endpoint_estimate"]
                )
                finite_endpoint_shifts.append(lower_shift)
            if not upper_boundary_changed and not left["upper_endpoint_search_bound_limited"]:
                upper_shift = abs(
                    left["upper_endpoint_estimate"] - right["upper_endpoint_estimate"]
                )
                finite_endpoint_shifts.append(upper_shift)
            endpoint_mc_ambiguous = (
                endpoint_mc_ambiguous
                or _endpoint_mc_ambiguous(left)
                or _endpoint_mc_ambiguous(right)
            )
            component_differences.append({
                "component_index": index,
                "lower_endpoint_absolute_shift": lower_shift,
                "upper_endpoint_absolute_shift": upper_shift,
                "lower_search_boundary_status_changed": lower_boundary_changed,
                "upper_search_boundary_status_changed": upper_boundary_changed,
            })

    reference_budget = reference["search_diagnostics"]["point_budget_exhausted"]
    candidate_budget = candidate["search_diagnostics"]["point_budget_exhausted"]
    budget_exhausted = reference_budget or candidate_budget
    maximum_shift = max(finite_endpoint_shifts) if finite_endpoint_shifts else None

    if not topology_matches or boundary_status_changes or budget_exhausted:
        status = "INCONCLUSIVE_TOPOLOGY_BOUNDARY_OR_BUDGET"
    elif endpoint_mc_ambiguous:
        status = "INCONCLUSIVE_ENDPOINT_MONTE_CARLO_AMBIGUITY"
    elif maximum_shift is not None and maximum_shift > tolerance:
        status = "SENSITIVE_BEYOND_DECLARED_TOLERANCE"
    else:
        status = "STABLE_WITHIN_DECLARED_TOLERANCE"

    return {
        "comparison_id": comparison_id,
        "factor": factor,
        "reference_run_id": reference["run_id"],
        "candidate_run_id": candidate["run_id"],
        "reference_component_count": reference_count,
        "candidate_component_count": candidate_count,
        "component_topology_matches": topology_matches,
        "component_endpoint_differences": component_differences,
        "finite_endpoint_shifts": finite_endpoint_shifts,
        "maximum_finite_endpoint_absolute_shift": maximum_shift,
        "endpoint_stability_tolerance": tolerance,
        "boundary_status_change_count": boundary_status_changes,
        "endpoint_monte_carlo_ambiguity_present": endpoint_mc_ambiguous,
        "search_point_budget_exhausted": budget_exhausted,
        "status": status,
    }


def _comparison_summary(comparisons):
    status_counts = {}
    shifts = []
    for comparison in comparisons:
        status = comparison["status"]
        status_counts[status] = status_counts.get(status, 0) + 1
        value = comparison["maximum_finite_endpoint_absolute_shift"]
        if value is not None:
            shifts.append(value)
    if not comparisons:
        overall = "NOT_EVALUATED"
    elif all(item["status"] == "STABLE_WITHIN_DECLARED_TOLERANCE" for item in comparisons):
        overall = "STABLE_WITHIN_DECLARED_TOLERANCE"
    elif any(item["status"] == "SENSITIVE_BEYOND_DECLARED_TOLERANCE" for item in comparisons):
        overall = "SENSITIVE_BEYOND_DECLARED_TOLERANCE"
    else:
        overall = "INCONCLUSIVE_REQUIRES_REVIEW"
    return {
        "comparison_count": len(comparisons),
        "status_counts": status_counts,
        "maximum_observed_finite_endpoint_shift": max(shifts) if shifts else None,
        "mean_observed_finite_endpoint_shift": (
            sum(shifts) / len(shifts) if shifts else None
        ),
        "all_comparisons_stable": (
            bool(comparisons)
            and all(item["status"] == "STABLE_WITHIN_DECLARED_TOLERANCE"
                    for item in comparisons)
        ),
        "overall_status": overall,
    }


def run_records_by_key(records):
    return {
        (record["initial_grid_points"], record["random_seed"]): record
        for record in records
    }


def assess_bootstrap_profile_interval_stability(case):
    if not isinstance(case, dict) or case.get("operation") != "bootstrap_profile_interval_stability_assessment":
        raise ValueError(
            "operation must be bootstrap_profile_interval_stability_assessment"
        )
    adaptive_template = case.get("adaptive_interval_case")
    if not isinstance(adaptive_template, dict):
        raise ValueError("adaptive_interval_case must be an object")
    if adaptive_template.get("operation") != "adaptive_parametric_bootstrap_profile_interval":
        raise ValueError(
            "adaptive_interval_case.operation must be adaptive_parametric_bootstrap_profile_interval"
        )

    grid_counts = _integer_list(
        case.get("grid_point_counts"), "grid_point_counts", 3, 25, 2, 7
    )
    seeds = _integer_list(
        case.get("random_seeds"), "random_seeds", -2147483648,
        2147483647, 2, 5,
    )
    maximum_runs = _integer(
        case.get("maximum_configuration_runs", 25),
        "maximum_configuration_runs", 4, 35,
    )
    configuration_count = len(grid_counts) * len(seeds)
    repeat_same_seed = case.get("repeat_baseline_for_reproducibility", True)
    if not isinstance(repeat_same_seed, bool):
        raise ValueError("repeat_baseline_for_reproducibility must be boolean")
    total_runs = configuration_count + int(repeat_same_seed)
    if configuration_count > maximum_runs:
        raise ValueError(
            "grid_point_counts x random_seeds exceeds maximum_configuration_runs"
        )
    if total_runs > 36:
        raise ValueError("configuration and repeat runs must not exceed 36")

    tolerance = _positive_number(
        case.get("endpoint_stability_tolerance", 0.01),
        "endpoint_stability_tolerance",
    )
    adaptive_template = copy.deepcopy(adaptive_template)
    base_bootstrap = adaptive_template.get("bootstrap_case")
    if not isinstance(base_bootstrap, dict):
        raise ValueError("adaptive_interval_case.bootstrap_case must be an object")
    if base_bootstrap.get("operation") != "parametric_bootstrap_profile_threshold":
        raise ValueError(
            "adaptive_interval_case.bootstrap_case.operation must be parametric_bootstrap_profile_threshold"
        )

    run_results = {}
    run_records = []
    grid_counts_ordered = sorted(grid_counts)
    seeds_ordered = list(seeds)
    for grid_points in grid_counts_ordered:
        for seed in seeds_ordered:
            run_id = f"grid-{grid_points}-seed-{seed}"
            candidate = copy.deepcopy(adaptive_template)
            candidate["case_id"] = f"{case.get('case_id', 'BOOTSTRAP-STABILITY')}-{run_id}"
            candidate["initial_grid_points"] = grid_points
            candidate["bootstrap_case"]["random_seed"] = seed
            result = adaptive_bootstrap_profile_interval(candidate)
            run_results[(grid_points, seed)] = result
            profile_points = result.get("profile_evaluations", [])
            ambiguous_count = sum(
                bool(point.get("bootstrap_acceptance_monte_carlo_ambiguous"))
                for point in profile_points
            )
            endpoint_ambiguous_count = sum(
                _endpoint_mc_ambiguous(component)
                for component in result["confidence_set"]["components"]
            )
            record = {
                "run_id": run_id,
                "initial_grid_points": grid_points,
                "random_seed": seed,
                "confidence_level": result.get("confidence_level"),
                "confidence_set": result["confidence_set"],
                "confidence_set_component_count": _component_count(result),
                "boundary_bracket_count": len(result.get("boundary_brackets", [])),
                "profile_points_evaluated": result["search_diagnostics"]["profile_points_evaluated"],
                "point_budget_exhausted": result["search_diagnostics"]["point_budget_exhausted"],
                "bootstrap_mc_ambiguous_profile_point_count": ambiguous_count,
                "endpoint_mc_ambiguous_component_count": endpoint_ambiguous_count,
                "search_diagnostics": result["search_diagnostics"],
            }
            run_records.append(record)

    records_by_key = run_records_by_key(run_records)
    grid_comparisons = []
    for seed in seeds_ordered:
        densest_grid = max(grid_counts_ordered)
        reference = records_by_key[(densest_grid, seed)]
        for grid_points in grid_counts_ordered:
            if grid_points == densest_grid:
                continue
            candidate = records_by_key[(grid_points, seed)]
            grid_comparisons.append(_compare_intervals(
                reference, candidate, tolerance,
                f"grid-seed-{seed}-compare-{grid_points}-to-{densest_grid}",
                "initial_grid_density",
            ))

    seed_comparisons = []
    reference_seed = seeds_ordered[0]
    for grid_points in grid_counts_ordered:
        reference = records_by_key[(grid_points, reference_seed)]
        for seed in seeds_ordered[1:]:
            candidate = records_by_key[(grid_points, seed)]
            seed_comparisons.append(_compare_intervals(
                reference, candidate, tolerance,
                f"seed-grid-{grid_points}-compare-{seed}-to-{reference_seed}",
                "random_seed",
            ))

    grid_summary = _comparison_summary(grid_comparisons)
    seed_summary = _comparison_summary(seed_comparisons)
    exact_reproducibility = None
    if repeat_same_seed:
        baseline_grid = min(grid_counts_ordered)
        baseline_seed = seeds_ordered[0]
        baseline_case = copy.deepcopy(adaptive_template)
        baseline_case["case_id"] = (
            f"{case.get('case_id', 'BOOTSTRAP-STABILITY')}-grid-{baseline_grid}-seed-{baseline_seed}"
        )
        baseline_case["initial_grid_points"] = baseline_grid
        baseline_case["bootstrap_case"]["random_seed"] = baseline_seed
        repeated_result = adaptive_bootstrap_profile_interval(baseline_case)
        original_result = run_results[(baseline_grid, baseline_seed)]
        identical = json.dumps(
            original_result, sort_keys=True, separators=(",", ":")
        ) == json.dumps(
            repeated_result, sort_keys=True, separators=(",", ":")
        )
        exact_reproducibility = {
            "baseline_run_id": f"grid-{baseline_grid}-seed-{baseline_seed}",
            "repeated_run_id": "repeat-baseline",
            "same_grid_density": baseline_grid,
            "same_random_seed": baseline_seed,
            "full_result_json_identical": identical,
            "status": "REPRODUCIBLE_IDENTICAL_RESULT" if identical else "REPRODUCIBILITY_FAILURE",
        }

    if exact_reproducibility and not exact_reproducibility["full_result_json_identical"]:
        overall_status = "REPRODUCIBILITY_FAILURE"
    elif (
        grid_summary["overall_status"] == "SENSITIVE_BEYOND_DECLARED_TOLERANCE"
        or seed_summary["overall_status"] == "SENSITIVE_BEYOND_DECLARED_TOLERANCE"
    ):
        overall_status = "SENSITIVE_TO_GRID_OR_RANDOM_SEED"
    elif (
        grid_summary["overall_status"] != "STABLE_WITHIN_DECLARED_TOLERANCE"
        or seed_summary["overall_status"] != "STABLE_WITHIN_DECLARED_TOLERANCE"
    ):
        overall_status = "INCONCLUSIVE_REQUIRES_REVIEW"
    else:
        overall_status = "STABLE_WITHIN_DECLARED_TOLERANCE"

    return {
        "case_id": case.get("case_id", "UNNAMED-BOOTSTRAP-STABILITY"),
        "operation": "bootstrap_profile_interval_stability_assessment",
        "reproducibility_environment": {
            "python_implementation": platform.python_implementation(),
            "python_version": platform.python_version(),
            "random_generator": "random.Random (Python standard library)",
        },
        "stability_definition": {
            "endpoint_tolerance": tolerance,
            "component_count_must_match": True,
            "search_boundary_status_must_match": True,
            "endpoint_monte_carlo_ambiguity_prevents_stable_verdict": True,
            "search_point_budget_must_not_be_exhausted": True,
        },
        "experiment_design": {
            "factorial_design": "FULL_CROSS_PRODUCT_OF_GRID_DENSITIES_AND_RANDOM_SEEDS",
            "grid_point_counts": grid_counts_ordered,
            "random_seeds": seeds_ordered,
            "configuration_runs": configuration_count,
            "repeat_baseline_for_reproducibility": repeat_same_seed,
            "total_runs_including_exact_repeat": total_runs,
            "same_seed_reused_across_grid_densities_for_paired_comparison": True,
            "grid_sensitivity_reference": "densest supplied initial grid at each matched seed",
            "random_seed_sensitivity_reference": "first supplied random seed at each fixed grid density",
        },
        "configuration_results": run_records,
        "grid_density_comparisons": grid_comparisons,
        "random_seed_comparisons": seed_comparisons,
        "grid_density_summary": grid_summary,
        "random_seed_summary": seed_summary,
        "exact_same_configuration_reproducibility": exact_reproducibility,
        "overall_status": overall_status,
        "interpretation": (
            "Stability applies only to the tested grid densities, random seeds, "
            "bootstrap replicate count, optimizer settings, declared thermal model "
            "and measurement covariance. It is not a proof of global convergence "
            "or nominal statistical coverage."
        ),
        "limitations": [
            "The densest tested grid is a comparison reference, not a proven exact solution.",
            "A narrow disconnected confidence-set component can be missed by every tested initial grid.",
            "Endpoint stability is conditional on the 56.219 bisection tolerance and per-run search budget.",
            "Random-seed agreement across a small seed set does not bound all Monte Carlo error; increase bootstrap replicates and seeds for report-grade work.",
            "The current Python random.Random implementation and algorithm version are part of computational reproducibility; identical seeds do not guarantee bitwise equality across all Python or dependency versions.",
            "The optimizer remains a bounded coordinate search and is not globally convergent.",
            "All automated examples are synthetic_calculation and do not replace measured motor data, thermal bench tests, HIL or physical validation.",
        ],
        "verdict": overall_status,
    }


def _component_count(result):
    return len(result["confidence_set"]["components"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        case = json.loads(args.input_json.read_text(encoding="utf-8"))
        result = assess_bootstrap_profile_interval_stability(case)
        rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.write_text(rendered, encoding="utf-8")
        else:
            print(rendered, end="")
    except (OSError, json.JSONDecodeError, ValueError, KeyError, RuntimeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
