import copy
import unittest

from servo_motor_lptn import calculate_lptn_case
from servo_motor_thermal_model import calculate_thermal_case
from servo_motor_thermal_prediction_profile import prediction_and_validation_profile_likelihood


def single_node_case(segments):
    return {
        "case_id": "SYN-PPL-RUN",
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


def synthetic_input(measurement_sd=0.25, grid_points=21):
    calibration_a = single_node_case([("warmup", 5.0, 5.0), ("loaded", 10.0, 9.0)])
    calibration_b = single_node_case([("warmup", 8.0, 12.0), ("loaded", 15.0, 4.0)])
    observed_a = calculate_thermal_case(copy.deepcopy(calibration_a))
    observed_b = calculate_thermal_case(copy.deepcopy(calibration_b))
    observations_a = [
        {"output_key": f"segment_end_temperature_c/{item['segment']}/winding",
         "measured_temperature_c": item["winding_temperature_end_c"] + 0.08,
         "measurement_standard_uncertainty_c": 0.1}
        for item in observed_a["temperature_trace_final_cycle"]
    ]
    observations_b = [
        {"output_key": f"segment_end_temperature_c/{item['segment']}/winding",
         "measured_temperature_c": item["winding_temperature_end_c"] - 0.06,
         "measurement_standard_uncertainty_c": 0.1}
        for item in observed_b["temperature_trace_final_cycle"]
    ]
    prediction_case = single_node_case([("loaded", 20.0, 9.0)])
    return {
        "operation": "prediction_validation_profile_likelihood",
        "case_id": "SYN-PPL-VPL-01",
        "evidence_type": "synthetic_calculation",
        "model_type": "single_node_winding",
        "confidence_level": 0.95,
        "profile_grid_points": grid_points,
        "search_range_padding_standard_deviations": 5.0,
        "max_optimizer_sweeps": 2,
        "max_optimizer_starts": 2,
        "calibration_runs": [
            {"run_id": "cal-01", "model_case": calibration_a, "observations": observations_a},
            {"run_id": "cal-02", "model_case": calibration_b, "observations": observations_b},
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
        "prediction_scenarios": [
            {"scenario_id": "future-cycle", "model_case": prediction_case,
             "output_key": "peak_temperature_c/winding",
             "future_measurement_standard_uncertainty_c": measurement_sd}
        ],
    }


class PredictionValidationProfileTests(unittest.TestCase):
    def test_builds_ppl_and_vpl_sets_and_checks_published_identity(self):
        result = prediction_and_validation_profile_likelihood(synthetic_input())
        self.assertEqual(result["fitting_data_scope"], "calibration_runs_only")
        self.assertFalse(result["held_out_validation_observations_used_for_fitting"])
        scenario = result["prediction_scenarios"][0]
        self.assertGreater(scenario["prediction_confidence_interval"]["accepted_prediction_point_count"], 0)
        self.assertGreater(scenario["validation_confidence_interval"]["accepted_validation_point_count"], 0)
        self.assertLess(scenario["ppl_vpl_identity_max_absolute_chi_square_error"], 1e-8)
        self.assertIn("profile_points", scenario["prediction_confidence_interval"])
        self.assertIn("profile_points", scenario["validation_confidence_interval"])

    def test_future_measurement_uncertainty_does_not_change_calibration_fit(self):
        narrow = prediction_and_validation_profile_likelihood(synthetic_input(0.1))
        wide = prediction_and_validation_profile_likelihood(synthetic_input(0.8))
        self.assertEqual(narrow["best_fit"]["parameter_estimates"],
                         wide["best_fit"]["parameter_estimates"])
        narrow_vci = narrow["prediction_scenarios"][0]["validation_confidence_interval"]["bounding_range_c"]
        wide_vci = wide["prediction_scenarios"][0]["validation_confidence_interval"]["bounding_range_c"]
        self.assertGreaterEqual(wide_vci["upper"] - wide_vci["lower"],
                                narrow_vci["upper"] - narrow_vci["lower"])

    def test_rejects_unknown_prediction_output_key(self):
        case = synthetic_input()
        case["prediction_scenarios"][0]["output_key"] = "temperature_that_does_not_exist"
        with self.assertRaisesRegex(ValueError, "does not produce output_key"):
            prediction_and_validation_profile_likelihood(case)

    def test_rejects_nonpositive_future_measurement_uncertainty(self):
        case = synthetic_input()
        case["prediction_scenarios"][0]["future_measurement_standard_uncertainty_c"] = 0.0
        with self.assertRaisesRegex(ValueError, "must be > 0"):
            prediction_and_validation_profile_likelihood(case)

    def test_supports_multi_node_lptn_prediction_and_validation_profiles(self):
        def lptn_case(duration, power):
            return {
                "case_id": "SYN-LPTN-PPL",
                "evidence_type": "synthetic_calculation",
                "ambient_temperature_c": 25.0,
                "integration_step_s": 1.0,
                "max_cycle_count": 1,
                "periodic_convergence_tolerance_c": 100.0,
                "nodes": [
                    {"id": "winding", "heat_capacity_j_per_k": 100.0,
                     "initial_temperature_c": 25.0},
                    {"id": "housing", "heat_capacity_j_per_k": 150.0,
                     "initial_temperature_c": 25.0},
                ],
                "edges": [
                    {"id": "winding-housing", "node_a": "winding",
                     "node_b": "housing", "thermal_resistance_k_per_w": 0.2},
                    {"id": "housing-ambient", "node_a": "housing",
                     "node_b": "ambient", "thermal_resistance_k_per_w": 0.3},
                ],
                "loss_segments": [
                    {"segment": "loaded", "duration_s": duration, "loss_components": [
                        {"component": "winding-copper", "thermal_node_id": "winding",
                         "power_w": power, "evidence_type": "synthetic_calculation"}
                    ]}
                ],
            }
        calibration = lptn_case(3.0, 12.0)
        observed = calculate_lptn_case(copy.deepcopy(calibration))
        measured = observed["temperature_trace_final_cycle"][0]["temperature_end_c"]["winding"]
        case = {
            "operation": "prediction_validation_profile_likelihood",
            "evidence_type": "synthetic_calculation",
            "model_type": "multi_node_lptn",
            "profile_grid_points": 21,
            "max_optimizer_sweeps": 2,
            "max_optimizer_starts": 2,
            "calibration_runs": [{"run_id": "cal-lptn-01", "model_case": calibration,
                "observations": [{"output_key": "segment_end_temperature_c/loaded/winding",
                    "measured_temperature_c": measured + 0.1,
                    "measurement_standard_uncertainty_c": 0.2}]}],
            "fitted_parameters": [
                {"id": "Rwh", "target": {"kind": "edge_parameter",
                    "edge_id": "winding-housing", "field": "thermal_resistance_k_per_w"},
                    "initial_value": 0.2, "lower_bound": 0.15, "upper_bound": 0.3,
                    "characteristic_scale": 0.1},
                {"id": "Cw", "target": {"kind": "node_parameter",
                    "node_id": "winding", "field": "heat_capacity_j_per_k"},
                    "initial_value": 100.0, "lower_bound": 70.0, "upper_bound": 130.0,
                    "characteristic_scale": 30.0},
            ],
            "prediction_scenarios": [{"scenario_id": "future-lptn",
                "model_case": lptn_case(5.0, 10.0),
                "output_key": "peak_temperature_c/housing",
                "future_measurement_standard_uncertainty_c": 0.2}],
        }
        result = prediction_and_validation_profile_likelihood(case)
        self.assertEqual(result["model_type"], "multi_node_lptn")
        self.assertGreater(
            result["prediction_scenarios"][0]["validation_confidence_interval"]["accepted_validation_point_count"],
            0,
        )

    def test_result_is_deterministic_for_identical_input(self):
        case = synthetic_input()
        first = prediction_and_validation_profile_likelihood(case)
        second = prediction_and_validation_profile_likelihood(copy.deepcopy(case))
        self.assertEqual(first["best_fit"], second["best_fit"])
        self.assertEqual(
            first["prediction_scenarios"][0]["prediction_confidence_interval"],
            second["prediction_scenarios"][0]["prediction_confidence_interval"],
        )


if __name__ == "__main__":
    unittest.main()
