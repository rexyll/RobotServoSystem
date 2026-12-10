import copy
import unittest
from unittest.mock import patch

from servo_motor_thermal_profile_bootstrap_stability import (
    assess_bootstrap_profile_interval_stability,
)
from test_servo_motor_thermal_profile_bootstrap import _input


def _component(lower=0.3, upper=0.7, lower_limited=False, upper_limited=False,
               ambiguous=False):
    lower_bracket = None if lower_limited else {
        "accepted_side_monte_carlo_ambiguous": ambiguous,
        "rejected_side_monte_carlo_ambiguous": False,
    }
    upper_bracket = None if upper_limited else {
        "accepted_side_monte_carlo_ambiguous": False,
        "rejected_side_monte_carlo_ambiguous": ambiguous,
    }
    return {
        "component_index": 1,
        "lower_endpoint_estimate": lower,
        "upper_endpoint_estimate": upper,
        "lower_endpoint_search_bound_limited": lower_limited,
        "upper_endpoint_search_bound_limited": upper_limited,
        "lower_endpoint_bracket": lower_bracket,
        "upper_endpoint_bracket": upper_bracket,
    }


def _fake_interval(case, shift_by_seed=False, topology_by_seed=False,
                   ambiguous_by_seed=False, budget_by_grid=False):
    grid = case["initial_grid_points"]
    seed = case["bootstrap_case"]["random_seed"]
    shift = 0.04 if shift_by_seed and seed == 202 else 0.0
    components = [_component(0.3 + shift, 0.7 + shift,
                             ambiguous=bool(ambiguous_by_seed and seed == 202))]
    if topology_by_seed and seed == 202:
        components.append(_component(0.82, 0.91))
    return {
        "case_id": case["case_id"],
        "confidence_level": 0.95,
        "confidence_set": {
            "components": components,
            "connected_components_detected": len(components),
        },
        "boundary_brackets": [],
        "profile_evaluations": [],
        "search_diagnostics": {
            "profile_points_evaluated": grid,
            "point_budget_exhausted": bool(budget_by_grid and grid == 5),
        },
    }


def _case(**overrides):
    case = {
        "operation": "bootstrap_profile_interval_stability_assessment",
        "case_id": "SYN-STABILITY",
        "adaptive_interval_case": {
            "operation": "adaptive_parametric_bootstrap_profile_interval",
            "case_id": "SYN-INTERVAL",
            "bootstrap_case": _input(),
            "initial_grid_points": 5,
            "max_refinement_iterations": 5,
            "max_total_profile_points": 30,
            "parameter_tolerance": 0.01,
        },
        "grid_point_counts": [5, 9],
        "random_seeds": [101, 202],
        "endpoint_stability_tolerance": 0.01,
        "repeat_baseline_for_reproducibility": True,
    }
    case.update(overrides)
    return case


class BootstrapProfileStabilityTests(unittest.TestCase):
    def test_stable_grid_and_seed_results_and_exact_reproducibility(self):
        with patch(
            "servo_motor_thermal_profile_bootstrap_stability.adaptive_bootstrap_profile_interval",
            side_effect=lambda value: _fake_interval(value),
        ):
            result = assess_bootstrap_profile_interval_stability(_case())
        self.assertEqual(result["overall_status"], "STABLE_WITHIN_DECLARED_TOLERANCE")
        self.assertTrue(result["grid_density_summary"]["all_comparisons_stable"])
        self.assertTrue(result["random_seed_summary"]["all_comparisons_stable"])
        self.assertEqual(
            result["exact_same_configuration_reproducibility"]["status"],
            "REPRODUCIBLE_IDENTICAL_RESULT",
        )
        self.assertEqual(len(result["configuration_results"]), 4)

    def test_detects_endpoint_sensitivity_to_random_seed(self):
        with patch(
            "servo_motor_thermal_profile_bootstrap_stability.adaptive_bootstrap_profile_interval",
            side_effect=lambda value: _fake_interval(value, shift_by_seed=True),
        ):
            result = assess_bootstrap_profile_interval_stability(_case())
        self.assertEqual(
            result["overall_status"], "SENSITIVE_TO_GRID_OR_RANDOM_SEED"
        )
        self.assertEqual(
            result["random_seed_summary"]["overall_status"],
            "SENSITIVE_BEYOND_DECLARED_TOLERANCE",
        )
        self.assertAlmostEqual(
            result["random_seed_summary"]["maximum_observed_finite_endpoint_shift"],
            0.04,
        )

    def test_component_topology_mismatch_is_inconclusive_not_stable(self):
        with patch(
            "servo_motor_thermal_profile_bootstrap_stability.adaptive_bootstrap_profile_interval",
            side_effect=lambda value: _fake_interval(value, topology_by_seed=True),
        ):
            result = assess_bootstrap_profile_interval_stability(_case())
        self.assertEqual(result["overall_status"], "INCONCLUSIVE_REQUIRES_REVIEW")
        self.assertGreater(
            result["random_seed_summary"]["status_counts"][
                "INCONCLUSIVE_TOPOLOGY_BOUNDARY_OR_BUDGET"
            ], 0
        )

    def test_endpoint_quantile_ambiguity_prevents_stable_verdict(self):
        with patch(
            "servo_motor_thermal_profile_bootstrap_stability.adaptive_bootstrap_profile_interval",
            side_effect=lambda value: _fake_interval(value, ambiguous_by_seed=True),
        ):
            result = assess_bootstrap_profile_interval_stability(_case())
        self.assertEqual(result["overall_status"], "INCONCLUSIVE_REQUIRES_REVIEW")
        self.assertGreater(
            result["random_seed_summary"]["status_counts"][
                "INCONCLUSIVE_ENDPOINT_MONTE_CARLO_AMBIGUITY"
            ], 0
        )

    def test_search_budget_exhaustion_prevents_stable_verdict(self):
        with patch(
            "servo_motor_thermal_profile_bootstrap_stability.adaptive_bootstrap_profile_interval",
            side_effect=lambda value: _fake_interval(value, budget_by_grid=True),
        ):
            result = assess_bootstrap_profile_interval_stability(_case())
        self.assertEqual(result["overall_status"], "INCONCLUSIVE_REQUIRES_REVIEW")

    def test_rejects_duplicate_seeds_duplicate_grid_and_excessive_matrix(self):
        with self.assertRaisesRegex(ValueError, "grid_point_counts must contain unique"):
            assess_bootstrap_profile_interval_stability(
                _case(grid_point_counts=[5, 5])
            )
        with self.assertRaisesRegex(ValueError, "random_seeds must contain unique"):
            assess_bootstrap_profile_interval_stability(
                _case(random_seeds=[101, 101])
            )
        with self.assertRaisesRegex(ValueError, "exceeds maximum_configuration_runs"):
            assess_bootstrap_profile_interval_stability(
                _case(
                    grid_point_counts=[3, 5, 7, 9, 11, 13],
                    random_seeds=[1, 2, 3, 4, 5],
                )
            )

    def test_rejects_nonpositive_endpoint_tolerance(self):
        with self.assertRaisesRegex(ValueError, "endpoint_stability_tolerance"):
            assess_bootstrap_profile_interval_stability(
                _case(endpoint_stability_tolerance=0.0)
            )


if __name__ == "__main__":
    unittest.main()
