import copy
import unittest
from unittest.mock import patch

from servo_motor_thermal_profile_bootstrap_validation import (
    adaptive_bootstrap_profile_interval,
    pointwise_bootstrap_coverage_assessment,
    quantile_monte_carlo_interval,
)
from test_servo_motor_thermal_profile_bootstrap import _input


class BootstrapValidationTests(unittest.TestCase):
    def test_small_tail_bootstrap_sample_has_unbounded_quantile_mc_upper_limit(self):
        result = quantile_monte_carlo_interval(
            [float(value) for value in range(1, 21)], 0.95
        )
        self.assertTrue(result["upper_bound_unbounded"])
        self.assertIsNone(result["upper_value"])
        self.assertEqual(result["bootstrap_sample_count"], 20)
        self.assertGreaterEqual(result["lower_order_statistic_rank_1_based"], 1)

    def test_adaptive_search_detects_and_refines_two_disconnected_components(self):
        def fake_calibration(candidate):
            value = candidate["null_values"][0]
            accepted = (0.2 <= value <= 0.4) or (0.6 <= value <= 0.8)
            return {
                "null_value_calibrations": [{
                    "observed_likelihood_ratio_statistic": 0.0 if accepted else 1.0,
                    "bootstrap_critical_value": 0.5,
                    "bootstrap_accepts_null": accepted,
                    "bootstrap_likelihood_ratio_statistics": [0.3] * 20,
                    "bootstrap_valid_replicates": 20,
                    "bootstrap_failed_replicates": 0,
                    "bootstrap_unrestricted_nonconverged_fit_count": 0,
                    "bootstrap_constrained_nonconverged_fit_count": 0,
                    "confidence_level": 0.95,
                    "asymptotic_chi_square_critical_value": 3.8414588207,
                    "asymptotic_accepts_null": accepted,
                    "null_value_at_parameter_search_boundary": False,
                }]
            }

        case = {
            "operation": "adaptive_parametric_bootstrap_profile_interval",
            "bootstrap_case": _input(),
            "initial_grid_points": 11,
            "max_refinement_iterations": 10,
            "max_total_profile_points": 60,
            "parameter_tolerance": 0.005,
        }
        with patch(
            "servo_motor_thermal_profile_bootstrap_validation.calibrate_profile_likelihood_thresholds",
            side_effect=fake_calibration,
        ):
            result = adaptive_bootstrap_profile_interval(case)
        self.assertEqual(
            result["confidence_set"]["connected_components_detected"], 2
        )
        components = result["confidence_set"]["components"]
        self.assertAlmostEqual(components[0]["lower_endpoint_estimate"], 0.2, delta=0.01)
        self.assertAlmostEqual(components[0]["upper_endpoint_estimate"], 0.4, delta=0.01)
        self.assertAlmostEqual(components[1]["lower_endpoint_estimate"], 0.6, delta=0.01)
        self.assertAlmostEqual(components[1]["upper_endpoint_estimate"], 0.8, delta=0.01)
        self.assertTrue(all(item["tolerance_reached"] for item in result["boundary_brackets"]))

    def test_adaptive_search_rejects_invalid_grid_and_point_budget(self):
        base = {
            "operation": "adaptive_parametric_bootstrap_profile_interval",
            "bootstrap_case": _input(),
            "initial_grid_points": 2,
        }
        with self.assertRaisesRegex(ValueError, "initial_grid_points"):
            adaptive_bootstrap_profile_interval(base)
        base["initial_grid_points"] = 3
        base["max_total_profile_points"] = 2
        with self.assertRaisesRegex(ValueError, "max_total_profile_points"):
            adaptive_bootstrap_profile_interval(base)

    def test_pointwise_coverage_simulation_reports_wilson_intervals(self):
        case = {
            "operation": "pointwise_parametric_bootstrap_coverage_assessment",
            "bootstrap_case": _input(replicates=20, seed=7654),
            "data_generation_parameter_values": {"Rth": 0.5, "Cth": 50.0},
            "coverage_replicates": 2,
            "inner_bootstrap_replicates": 20,
            "confidence_levels": [0.90],
            "random_seed": 20261211,
        }
        result = pointwise_bootstrap_coverage_assessment(case)
        item = result["coverage_results"][0]
        self.assertEqual(item["nominal_confidence_level"], 0.90)
        self.assertEqual(item["outer_replicates"], 2)
        self.assertIn(
            "wilson_95_percent_monte_carlo_interval", item["bootstrap"]
        )
        self.assertEqual(len(result["replicate_records"]), 2)
        lower, upper = item["bootstrap"]["wilson_95_percent_monte_carlo_interval"]
        self.assertLessEqual(lower, upper)
        self.assertLessEqual(item["bootstrap"]["accepted_true_null_count"], 2)

    def test_coverage_requires_complete_truth_vector(self):
        case = {
            "operation": "pointwise_parametric_bootstrap_coverage_assessment",
            "bootstrap_case": _input(),
            "data_generation_parameter_values": {"Rth": 0.5},
            "coverage_replicates": 2,
            "confidence_levels": [0.95],
        }
        with self.assertRaisesRegex(ValueError, "exactly every fitted parameter id"):
            pointwise_bootstrap_coverage_assessment(case)


if __name__ == "__main__":
    unittest.main()
