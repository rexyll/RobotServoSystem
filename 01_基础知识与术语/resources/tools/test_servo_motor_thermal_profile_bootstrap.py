import copy
import unittest

from servo_motor_thermal_model import calculate_thermal_case
from servo_motor_thermal_profile_bootstrap import calibrate_profile_likelihood_thresholds


def _model_case(segments):
    return {
        "case_id": "SYN-BOOT-RUN",
        "evidence_type": "synthetic_calculation",
        "ambient_temperature_c": 25.0,
        "initial_winding_temperature_c": 25.0,
        "reference_temperature_c": 25.0,
        "copper_temperature_coefficient_per_c": 0.0,
        "thermal_resistance_winding_to_ambient_k_per_w": 0.5,
        "thermal_capacitance_winding_equivalent_j_per_k": 50.0,
        "max_cycle_count": 1,
        "periodic_convergence_tolerance_c": 5.0,
        "loss_segments": [
            {"segment": name, "duration_s": duration,
             "copper_loss_ref_w": power, "other_loss_w": 0.0}
            for name, duration, power in segments
        ],
    }


def _input(replicates=20, null_values=None, seed=12345):
    first = _model_case([("warmup", 5.0, 5.0), ("loaded", 10.0, 9.0)])
    second = _model_case([("warmup", 8.0, 12.0), ("loaded", 15.0, 4.0)])
    output_a = calculate_thermal_case(copy.deepcopy(first))
    output_b = calculate_thermal_case(copy.deepcopy(second))
    observations_a = [
        {"output_key": f"segment_end_temperature_c/{item['segment']}/winding",
         "measured_temperature_c": item["winding_temperature_end_c"] + 0.08,
         "measurement_standard_uncertainty_c": 0.1}
        for item in output_a["temperature_trace_final_cycle"]
    ]
    observations_b = [
        {"output_key": f"segment_end_temperature_c/{item['segment']}/winding",
         "measured_temperature_c": item["winding_temperature_end_c"] - 0.06,
         "measurement_standard_uncertainty_c": 0.1}
        for item in output_b["temperature_trace_final_cycle"]
    ]
    return {
        "operation": "parametric_bootstrap_profile_threshold",
        "case_id": "SYN-PROFILE-BOOTSTRAP-01",
        "evidence_type": "synthetic_calculation",
        "model_type": "single_node_winding",
        "confidence_level": 0.95,
        "bootstrap_replicates": replicates,
        "random_seed": seed,
        "max_optimizer_sweeps": 2,
        "max_optimizer_starts": 2,
        "calibration_runs": [
            {"run_id": "cal-a", "model_case": first, "observations": observations_a},
            {"run_id": "cal-b", "model_case": second, "observations": observations_b},
        ],
        "fitted_parameters": [
            {"id": "Rth",
             "target": {"kind": "case_parameter",
                        "field": "thermal_resistance_winding_to_ambient_k_per_w"},
             "initial_value": 0.55, "lower_bound": 0.2, "upper_bound": 0.8,
             "characteristic_scale": 0.3},
            {"id": "Cth",
             "target": {"kind": "case_parameter",
                        "field": "thermal_capacitance_winding_equivalent_j_per_k"},
             "initial_value": 55.0, "lower_bound": 20.0, "upper_bound": 100.0,
             "characteristic_scale": 40.0},
        ],
        "parameter_id": "Rth",
        "null_values": [0.2] if null_values is None else null_values,
    }


class ProfileBootstrapTests(unittest.TestCase):
    def test_bootstrap_calibrates_null_boundary_and_reports_lr_distribution(self):
        result = calibrate_profile_likelihood_thresholds(_input())
        self.assertEqual(result["fitting_data_scope"], "calibration_runs_only")
        self.assertEqual(result["bootstrap_design"]["replicates_requested_per_null_value"], 20)
        item = result["null_value_calibrations"][0]
        self.assertTrue(item["null_value_at_parameter_search_boundary"])
        self.assertEqual(item["bootstrap_valid_replicates"], 20)
        self.assertEqual(len(item["bootstrap_likelihood_ratio_statistics"]), 20)
        self.assertGreaterEqual(item["bootstrap_critical_value"], 0.0)
        self.assertIn("asymptotic_chi_square_critical_value", item)

    def test_same_seed_produces_identical_empirical_cutoff(self):
        case = _input(replicates=20, null_values=[0.5], seed=987)
        first = calibrate_profile_likelihood_thresholds(case)
        second = calibrate_profile_likelihood_thresholds(copy.deepcopy(case))
        self.assertEqual(
            first["null_value_calibrations"][0]["bootstrap_likelihood_ratio_statistics"],
            second["null_value_calibrations"][0]["bootstrap_likelihood_ratio_statistics"],
        )
        self.assertEqual(
            first["null_value_calibrations"][0]["bootstrap_critical_value"],
            second["null_value_calibrations"][0]["bootstrap_critical_value"],
        )

    def test_supports_known_correlated_observation_covariance(self):
        case = _input()
        covariance = [[0.01, 0.004], [0.004, 0.01]]
        for run in case["calibration_runs"]:
            run["measurement_covariance_c2"] = covariance
        result = calibrate_profile_likelihood_thresholds(case)
        summaries = result["measurement_error_model"]["run_covariance_summaries"]
        self.assertEqual(summaries[0]["error_model"], "known_covariance_gaussian")
        self.assertAlmostEqual(summaries[0]["correlation_matrix"][0][1], 0.4, places=10)

    def test_rejects_non_positive_definite_covariance(self):
        case = _input()
        for run in case["calibration_runs"]:
            run["measurement_covariance_c2"] = [[0.01, 0.02], [0.02, 0.01]]
        with self.assertRaisesRegex(ValueError, "positive definite"):
            calibrate_profile_likelihood_thresholds(case)

    def test_rejects_covariance_diagonal_inconsistent_with_observation_uncertainty(self):
        case = _input()
        for run in case["calibration_runs"]:
            run["measurement_covariance_c2"] = [[0.02, 0.0], [0.0, 0.01]]
        with self.assertRaisesRegex(ValueError, "covariance diagonal must equal"):
            calibrate_profile_likelihood_thresholds(case)

    def test_rejects_null_value_outside_search_bounds(self):
        case = _input(null_values=[0.1])
        with self.assertRaisesRegex(ValueError, "within the selected parameter search bounds"):
            calibrate_profile_likelihood_thresholds(case)

    def test_rejects_duplicate_null_values(self):
        case = _input(null_values=[0.5, 0.5])
        with self.assertRaisesRegex(ValueError, "null_values must be unique"):
            calibrate_profile_likelihood_thresholds(case)

    def test_rejects_too_few_bootstrap_replicates(self):
        case = _input(replicates=10)
        with self.assertRaisesRegex(ValueError, "20 through 500"):
            calibrate_profile_likelihood_thresholds(case)


if __name__ == "__main__":
    unittest.main()
