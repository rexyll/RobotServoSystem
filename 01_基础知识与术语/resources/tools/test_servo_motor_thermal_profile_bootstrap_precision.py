import unittest
from unittest.mock import patch

from servo_motor_thermal_profile_bootstrap_precision import (
    assess_bootstrap_profile_precision,
)
from test_servo_motor_thermal_profile_bootstrap import _input


def _side_interval(width=0.04, unbounded=False, ambiguous=False,
                   failed=0, nonconverged=0):
    return {
        "lower_value": 1.0,
        "upper_value": None if unbounded else 1.0 + width,
        "upper_bound_unbounded": unbounded,
    }


def _fake_interval(case, shift_by_b=False, wide_mc_at_b=False,
                   topology_by_seed=False, ambiguous=False,
                   boundary_limited=False, budget_exhausted=False):
    bootstrap = case["bootstrap_case"]
    count = bootstrap["bootstrap_replicates"]
    seed = bootstrap["random_seed"]
    shift = 0.03 if shift_by_b and count >= 40 else 0.0
    lower_estimate = 0.30 + shift
    upper_estimate = 0.70 + shift
    width = 0.20 if wide_mc_at_b and count >= 40 else 0.04
    component = {
        "component_index": 1,
        "lower_endpoint_estimate": lower_estimate,
        "upper_endpoint_estimate": upper_estimate,
        "lower_endpoint_search_bound_limited": boundary_limited,
        "upper_endpoint_search_bound_limited": boundary_limited,
        "lower_endpoint_bracket": None if boundary_limited else {
            "bracket_width": 0.002,
            "tolerance_reached": True,
            "accepted_side_parameter_value": 0.31 + shift,
            "rejected_side_parameter_value": 0.29 + shift,
            "accepted_side_monte_carlo_ambiguous": ambiguous,
            "rejected_side_monte_carlo_ambiguous": False,
        },
        "upper_endpoint_bracket": None if boundary_limited else {
            "bracket_width": 0.002,
            "tolerance_reached": True,
            "accepted_side_parameter_value": 0.69 + shift,
            "rejected_side_parameter_value": 0.71 + shift,
            "accepted_side_monte_carlo_ambiguous": False,
            "rejected_side_monte_carlo_ambiguous": ambiguous,
        },
    }
    components = [component]
    if topology_by_seed and seed == 202:
        second = dict(component)
        second["component_index"] = 2
        second["lower_endpoint_estimate"] = 0.82
        second["upper_endpoint_estimate"] = 0.90
        components.append(second)
    points = []
    for value in (0.29 + shift, 0.31 + shift, 0.69 + shift, 0.71 + shift):
        points.append({
            "parameter_value": value,
            "bootstrap_cutoff_monte_carlo_interval": _side_interval(width),
            "bootstrap_acceptance_monte_carlo_ambiguous": ambiguous,
            "bootstrap_failed_replicates": 0,
            "bootstrap_unrestricted_nonconverged_fit_count": 0,
            "bootstrap_constrained_nonconverged_fit_count": 0,
        })
    return {
        "case_id": case["case_id"],
        "confidence_level": 0.95,
        "confidence_set": {"components": components},
        "profile_evaluations": points,
        "search_diagnostics": {
            "profile_points_evaluated": 7,
            "point_budget_exhausted": budget_exhausted,
        },
    }


def _case(**overrides):
    case = {
        "operation": "bootstrap_profile_precision_assessment",
        "case_id": "SYN-BOOTSTRAP-PRECISION",
        "adaptive_interval_case": {
            "operation": "adaptive_parametric_bootstrap_profile_interval",
            "case_id": "SYN-ADAPTIVE-INTERVAL",
            "bootstrap_case": _input(replicates=20, seed=20261210),
            "initial_grid_points": 5,
            "max_refinement_iterations": 5,
            "max_total_profile_points": 30,
            "parameter_tolerance": 0.005,
        },
        "bootstrap_replicate_schedule": [20, 40, 80],
        "random_seeds": [101, 202],
        "minimum_bootstrap_replicates": 40,
        "required_consecutive_stable_increments": 2,
        "endpoint_stability_tolerance": 0.01,
        "maximum_critical_value_mc_interval_width": 0.05,
        "maximum_configuration_runs": 10,
    }
    case.update(overrides)
    return case


class BootstrapProfilePrecisionTests(unittest.TestCase):
    def test_stops_after_two_consecutive_stable_increments(self):
        with patch(
            "servo_motor_thermal_profile_bootstrap_precision.adaptive_bootstrap_profile_interval",
            side_effect=lambda value, *args: _fake_interval(value),
        ):
            result = assess_bootstrap_profile_precision(_case())
        self.assertEqual(result["overall_status"], "ADAPTIVE_STOP_CRITERIA_MET")
        self.assertEqual(
            result["experiment_design"]["bootstrap_replicate_schedule_evaluated"],
            [20, 40, 80],
        )
        self.assertTrue(
            result["adaptive_stopping"]["adaptive_stop_criteria_met"]
            if "adaptive_stop_criteria_met" in result["adaptive_stopping"]
            else result["adaptive_stopping"]["stop_reason"].startswith("MINIMUM_B")
        )
        self.assertEqual(
            result["adaptive_stopping"]["last_evaluated_bootstrap_replicates"], 80
        )

    def test_does_not_stop_when_critical_value_mc_interval_is_too_wide(self):
        with patch(
            "servo_motor_thermal_profile_bootstrap_precision.adaptive_bootstrap_profile_interval",
            side_effect=lambda value, *args: _fake_interval(value, wide_mc_at_b=True),
        ):
            result = assess_bootstrap_profile_precision(
                _case(bootstrap_replicate_schedule=[20, 40])
            )
        self.assertEqual(
            result["overall_status"],
            "MAX_BOOTSTRAP_REPLICATES_REACHED_WITHOUT_PRECISION_TARGET",
        )
        self.assertFalse(result["replicate_count_stages"][-1]["stage_precision_stable"])

    def test_detects_endpoint_shift_above_parameter_tolerance(self):
        with patch(
            "servo_motor_thermal_profile_bootstrap_precision.adaptive_bootstrap_profile_interval",
            side_effect=lambda value, *args: _fake_interval(value, shift_by_b=True),
        ):
            result = assess_bootstrap_profile_precision(
                _case(bootstrap_replicate_schedule=[20, 40])
            )
        self.assertEqual(
            result["overall_status"], "BOOTSTRAP_COUNT_SENSITIVE_AT_MAX_EVALUATED_B"
        )
        comparisons = result["replicate_count_stages"][-1]["within_seed_increment_comparisons"]
        self.assertTrue(any(
            item["status"] == "SENSITIVE_BEYOND_ENDPOINT_TOLERANCE"
            for item in comparisons
        ))

    def test_seed_topology_mismatch_prevents_stable_verdict(self):
        with patch(
            "servo_motor_thermal_profile_bootstrap_precision.adaptive_bootstrap_profile_interval",
            side_effect=lambda value, *args: _fake_interval(value, topology_by_seed=True),
        ):
            result = assess_bootstrap_profile_precision(
                _case(bootstrap_replicate_schedule=[20, 40])
            )
        self.assertNotEqual(result["overall_status"], "ADAPTIVE_STOP_CRITERIA_MET")
        seed_comparisons = result["replicate_count_stages"][-1]["between_seed_comparisons"]
        self.assertTrue(any(
            item["status"] == "INCONCLUSIVE_PRECISION_OR_TOPOLOGY"
            for item in seed_comparisons
        ))

    def test_endpoint_quantile_ambiguity_prevents_adaptive_stop(self):
        with patch(
            "servo_motor_thermal_profile_bootstrap_precision.adaptive_bootstrap_profile_interval",
            side_effect=lambda value, *args: _fake_interval(value, ambiguous=True),
        ):
            result = assess_bootstrap_profile_precision(
                _case(bootstrap_replicate_schedule=[20, 40])
            )
        self.assertNotEqual(result["overall_status"], "ADAPTIVE_STOP_CRITERIA_MET")
        self.assertIn(
            "ENDPOINT_SIDE_MONTE_CARLO_AMBIGUITY",
            result["replicate_count_stages"][-1]["stage_reasons"],
        )

    def test_search_boundary_and_profile_budget_prevent_stable_verdict(self):
        for options in ({"boundary_limited": True}, {"budget_exhausted": True}):
            with self.subTest(options=options):
                with patch(
                    "servo_motor_thermal_profile_bootstrap_precision.adaptive_bootstrap_profile_interval",
                    side_effect=lambda value, *args, options=options: _fake_interval(value, **options),
                ):
                    result = assess_bootstrap_profile_precision(
                        _case(bootstrap_replicate_schedule=[20, 40])
                    )
                self.assertNotEqual(
                    result["overall_status"], "ADAPTIVE_STOP_CRITERIA_MET"
                )

    def test_rejects_non_increasing_replicate_schedule_and_duplicate_seeds(self):
        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            assess_bootstrap_profile_precision(
                _case(bootstrap_replicate_schedule=[20, 40, 30])
            )
        with self.assertRaisesRegex(ValueError, "random_seeds must contain unique"):
            assess_bootstrap_profile_precision(_case(random_seeds=[101, 101]))

    def test_rejects_parameter_search_tolerance_looser_than_endpoint_target(self):
        case = _case()
        case["adaptive_interval_case"]["parameter_tolerance"] = 0.02
        with self.assertRaisesRegex(ValueError, "must not exceed endpoint_stability_tolerance"):
            assess_bootstrap_profile_precision(case)

    def test_rejects_configuration_matrix_over_budget(self):
        with self.assertRaisesRegex(ValueError, "exceeds maximum_configuration_runs"):
            assess_bootstrap_profile_precision(
                _case(
                    bootstrap_replicate_schedule=[20, 30, 40, 50, 60, 70],
                    random_seeds=[1, 2, 3],
                    maximum_configuration_runs=10,
                )
            )


if __name__ == "__main__":
    unittest.main()
