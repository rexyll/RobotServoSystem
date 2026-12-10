import copy
import unittest

from servo_motor_lptn import calculate_lptn_case
from servo_motor_thermal_model import calculate_thermal_case
from servo_motor_thermal_profile_prediction import profile_wise_thermal_predictions


def thermal_case(segments):
    return {
        "case_id": "SYN-PRED-RUN",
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


def synthetic_input():
    calibration_a = thermal_case([("warmup", 5.0, 5.0), ("loaded", 10.0, 9.0)])
    calibration_b = thermal_case([("warmup", 8.0, 12.0), ("loaded", 15.0, 4.0)])
    observed_a = calculate_thermal_case(copy.deepcopy(calibration_a))
    observed_b = calculate_thermal_case(copy.deepcopy(calibration_b))
    observations_a = [
        {"output_key": f"segment_end_temperature_c/{item['segment']}/winding",
         "measured_temperature_c": item["winding_temperature_end_c"],
         "measurement_standard_uncertainty_c": 0.05}
        for item in observed_a["temperature_trace_final_cycle"]
    ]
    observations_b = [
        {"output_key": f"segment_end_temperature_c/{item['segment']}/winding",
         "measured_temperature_c": item["winding_temperature_end_c"],
         "measurement_standard_uncertainty_c": 0.05}
        for item in observed_b["temperature_trace_final_cycle"]
    ]
    validation_case = thermal_case([("loaded", 15.0, 6.0)])
    validation_result = calculate_thermal_case(copy.deepcopy(validation_case))
    validation_measured = validation_result["temperature_trace_final_cycle"][0]["winding_temperature_end_c"]
    return {
        "operation": "profile_wise_prediction",
        "case_id": "SYN-PROFILE-WISE-01",
        "evidence_type": "synthetic_calculation",
        "model_type": "single_node_winding",
        "confidence_level": 0.95,
        "profile_grid_points": 7,
        "joint_parameter_ids": ["Rth", "Cth"],
        "joint_grid_points": 7,
        "max_optimizer_sweeps": 12,
        "calibration_runs": [
            {"run_id": "cal-01", "model_case": calibration_a, "observations": observations_a},
            {"run_id": "cal-02", "model_case": calibration_b, "observations": observations_b}
        ],
        "fitted_parameters": [
            {"id": "Rth", "target": {"kind": "case_parameter",
             "field": "thermal_resistance_winding_to_ambient_k_per_w"},
             "initial_value": 0.55, "lower_bound": 0.2, "upper_bound": 0.8,
             "characteristic_scale": 0.3},
            {"id": "Cth", "target": {"kind": "case_parameter",
             "field": "thermal_capacitance_winding_equivalent_j_per_k"},
             "initial_value": 55.0, "lower_bound": 20.0, "upper_bound": 100.0,
             "characteristic_scale": 40.0}
        ],
        "prediction_scenarios": [
            {"scenario_id": "future-cycle", "model_case": thermal_case([("loaded", 20.0, 9.0)]),
             "output_keys": ["peak_temperature_c/winding",
                             "segment_end_temperature_c/loaded/winding"]}
        ],
        "held_out_validation_runs": [
            {"run_id": "validation-01", "model_case": validation_case, "observations": [
                {"output_key": "segment_end_temperature_c/loaded/winding",
                 "measured_temperature_c": validation_measured,
                 "measurement_standard_uncertainty_c": 0.05}
            ]}
        ]
    }


class ProfileWiseThermalPredictionTests(unittest.TestCase):
    def test_builds_one_dimensional_and_joint_parameter_prediction_sets(self):
        result = profile_wise_thermal_predictions(synthetic_input())
        self.assertEqual(result["fitting_data_scope"], "calibration_runs_only")
        self.assertEqual(result["two_parameter_joint_confidence_region"]["parameter_ids"],
                         ["Rth", "Cth"])
        self.assertGreater(result["two_parameter_joint_confidence_region"]["accepted_grid_point_count"], 0)
        scenario = result["prediction_scenarios"][0]
        key = "peak_temperature_c/winding"
        combined = scenario["combined_profile_wise_prediction_confidence_set"][key]
        joint = scenario["two_parameter_joint_region_prediction_confidence_set"][key]
        self.assertGreaterEqual(combined["upper"], combined["lower"])
        self.assertGreaterEqual(joint["upper"], joint["lower"])
        self.assertIn("Rth", scenario["profile_wise_intervals_by_parameter"])

    def test_validation_is_coverage_only_and_reports_guard_band_separately(self):
        result = profile_wise_thermal_predictions(synthetic_input())
        self.assertEqual(result["held_out_validation"]["run_count"], 1)
        row = result["held_out_validation"]["observation_checks"][0]
        self.assertIn("covered_combined_profile_wise", row)
        self.assertIn("covered_combined_profile_wise_with_measurement_guard_band", row)
        combined = next(item for item in result["held_out_validation"]["coverage_summary"]
                        if item["method"] == "combined_profile_wise")
        self.assertEqual(combined["observations"], 1)

    def test_changing_validation_value_does_not_change_parameter_fit(self):
        first = synthetic_input()
        second = copy.deepcopy(first)
        second["held_out_validation_runs"][0]["observations"][0]["measured_temperature_c"] += 10.0
        result_a = profile_wise_thermal_predictions(first)
        result_b = profile_wise_thermal_predictions(second)
        self.assertEqual(result_a["best_fit"]["parameter_estimates"],
                         result_b["best_fit"]["parameter_estimates"])
        self.assertTrue(result_a["held_out_validation"]["observation_checks"][0]["covered_combined_profile_wise"])
        self.assertFalse(result_b["held_out_validation"]["observation_checks"][0]["covered_combined_profile_wise"])

    def test_rejects_calibration_validation_run_overlap(self):
        case = synthetic_input()
        case["held_out_validation_runs"][0]["run_id"] = "cal-01"
        with self.assertRaisesRegex(ValueError, "must not overlap"):
            profile_wise_thermal_predictions(case)

    def test_rejects_invalid_joint_parameter_ids(self):
        case = synthetic_input()
        case["joint_parameter_ids"] = ["Rth", "missing"]
        with self.assertRaisesRegex(ValueError, "joint_parameter_ids"):
            profile_wise_thermal_predictions(case)

    def test_rejects_prediction_output_key_not_produced_by_model(self):
        case = synthetic_input()
        case["prediction_scenarios"][0]["output_keys"] = ["unknown-node-temperature"]
        with self.assertRaisesRegex(ValueError, "unknown output_keys"):
            profile_wise_thermal_predictions(case)

    def test_supports_multi_node_lptn_prediction_intervals(self):
        def lptn_case(duration, power):
            return {
                "case_id": "SYN-LPTN-PRED",
                "evidence_type": "synthetic_calculation",
                "ambient_temperature_c": 25.0,
                "integration_step_s": 1.0,
                "max_cycle_count": 2,
                "periodic_convergence_tolerance_c": 0.1,
                "nodes": [
                    {"id": "winding", "heat_capacity_j_per_k": 100.0, "initial_temperature_c": 25.0},
                    {"id": "housing", "heat_capacity_j_per_k": 150.0, "initial_temperature_c": 25.0}
                ],
                "edges": [
                    {"id": "winding-housing", "node_a": "winding", "node_b": "housing",
                     "thermal_resistance_k_per_w": 0.2},
                    {"id": "housing-ambient", "node_a": "housing", "node_b": "ambient",
                     "thermal_resistance_k_per_w": 0.3}
                ],
                "loss_segments": [
                    {"segment": "loaded", "duration_s": duration, "loss_components": [
                        {"component": "winding-copper", "thermal_node_id": "winding",
                         "power_w": power, "evidence_type": "synthetic_calculation"}
                    ]}
                ]
            }
        calibration = lptn_case(3.0, 12.0)
        solved = calculate_lptn_case(copy.deepcopy(calibration))
        observed = solved["temperature_trace_final_cycle"][0]["temperature_end_c"]["winding"]
        case = {
            "operation": "profile_wise_prediction",
            "evidence_type": "synthetic_calculation",
            "model_type": "multi_node_lptn",
            "joint_parameter_ids": ["Rwh", "Cw"],
            "profile_grid_points": 5,
            "joint_grid_points": 5,
            "max_optimizer_sweeps": 5,
            "calibration_runs": [{"run_id": "cal-lptn-01", "model_case": calibration,
                "observations": [{"output_key": "segment_end_temperature_c/loaded/winding",
                  "measured_temperature_c": observed, "measurement_standard_uncertainty_c": 0.1}]}],
            "fitted_parameters": [
                {"id": "Rwh", "target": {"kind": "edge_parameter", "edge_id": "winding-housing",
                  "field": "thermal_resistance_k_per_w"}, "initial_value": 0.2,
                  "lower_bound": 0.15, "upper_bound": 0.3, "characteristic_scale": 0.1},
                {"id": "Cw", "target": {"kind": "node_parameter", "node_id": "winding",
                  "field": "heat_capacity_j_per_k"}, "initial_value": 100.0,
                  "lower_bound": 70.0, "upper_bound": 130.0, "characteristic_scale": 30.0}
            ],
            "prediction_scenarios": [{"scenario_id": "future-lptn", "model_case": lptn_case(5.0, 10.0),
                "output_keys": ["peak_temperature_c/winding", "peak_temperature_c/housing"]}],
            "held_out_validation_runs": []
        }
        result = profile_wise_thermal_predictions(case)
        self.assertEqual(result["model_type"], "multi_node_lptn")
        self.assertIn("peak_temperature_c/winding",
                      result["prediction_scenarios"][0]["two_parameter_joint_region_prediction_confidence_set"])


if __name__ == "__main__":
    unittest.main()
