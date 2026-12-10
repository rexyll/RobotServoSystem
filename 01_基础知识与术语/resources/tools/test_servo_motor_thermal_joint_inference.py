import copy
import unittest

from servo_motor_thermal_model import calculate_thermal_case
from servo_motor_thermal_joint_inference import (
    _correlation_cholesky,
    profile_thermal_parameters,
    propagate_joint_thermal_uncertainty,
)


def thermal_case(segments):
    return {
        "case_id": "SYN-PROFILE-RUN",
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
            {"segment": name, "duration_s": duration, "copper_loss_ref_w": power, "other_loss_w": 0.0}
            for name, duration, power in segments
        ],
    }


class JointThermalInferenceTests(unittest.TestCase):
    def test_perfectly_correlated_gaussian_copula_samples(self):
        case = {
            "operation": "joint_uncertainty",
            "case_id": "SYN-JOINT-01",
            "evidence_type": "synthetic_calculation",
            "model_type": "single_node_winding",
            "dependence_model": "gaussian_copula",
            "latent_normal_correlation_matrix": [[1.0, 1.0], [1.0, 1.0]],
            "draw_count": 50,
            "random_seed": 1234,
            "nominal_case": thermal_case([("load", 5.0, 4.0)]),
            "uncertainty_inputs": [
                {"id": "ambient", "target": {"kind": "case_parameter", "field": "ambient_temperature_c"},
                 "distribution": {"type": "normal", "mean": 25.0, "standard_deviation": 0.5}},
                {"id": "initial", "target": {"kind": "case_parameter", "field": "initial_winding_temperature_c"},
                 "distribution": {"type": "normal", "mean": 25.0, "standard_deviation": 1.0}},
            ],
        }
        result = propagate_joint_thermal_uncertainty(case)
        self.assertEqual(result["dependence_model"], "gaussian_copula")
        self.assertAlmostEqual(result["sample_input_pearson_correlation_matrix"][0][1], 1.0, places=10)
        self.assertEqual(result["requested_draw_count"], 50)
        self.assertIn("peak_temperature_c/winding", result["output_summaries"])

    def test_non_psd_latent_matrix_is_rejected(self):
        matrix = [[1.0, 0.9, 0.9], [0.9, 1.0, -0.9], [0.9, -0.9, 1.0]]
        with self.assertRaisesRegex(ValueError, "positive semidefinite"):
            _correlation_cholesky(matrix, 3)

    def test_asymmetric_latent_matrix_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "symmetric"):
            _correlation_cholesky([[1.0, 0.2], [0.1, 1.0]], 2)

    def test_independent_marginal_mode_remains_supported(self):
        case = {
            "operation": "joint_uncertainty",
            "evidence_type": "synthetic_calculation",
            "model_type": "single_node_winding",
            "dependence_model": "independent_marginals",
            "draw_count": 50,
            "random_seed": 7,
            "nominal_case": thermal_case([("load", 5.0, 4.0)]),
            "uncertainty_inputs": [
                {"id": "ambient", "target": {"kind": "case_parameter", "field": "ambient_temperature_c"},
                 "distribution": {"type": "normal", "mean": 25.0, "standard_deviation": 0.2}}
            ],
        }
        first = propagate_joint_thermal_uncertainty(case)
        second = propagate_joint_thermal_uncertainty(case)
        self.assertEqual(first, second)
        self.assertEqual(first["dependence_model"], "independent_marginals")
        self.assertIsNone(first["latent_normal_correlation_matrix"])

    def test_profile_likelihood_uses_calibration_runs_and_refits_nuisance(self):
        truth = {"thermal_resistance_winding_to_ambient_k_per_w": 0.5,
                 "thermal_capacitance_winding_equivalent_j_per_k": 50.0}
        profiles = [
            [("warmup", 10.0, 5.0), ("loaded", 15.0, 10.0)],
            [("warmup", 5.0, 8.0), ("loaded", 20.0, 4.0)],
        ]
        runs = []
        for index, segments in enumerate(profiles):
            model_case = thermal_case(segments)
            model_case.update(truth)
            output = calculate_thermal_case(copy.deepcopy(model_case))
            observations = []
            for point in output["temperature_trace_final_cycle"]:
                observations.append({
                    "output_key": f"segment_end_temperature_c/{point['segment']}/winding",
                    "measured_temperature_c": point["winding_temperature_end_c"],
                    "measurement_standard_uncertainty_c": 0.05,
                })
            runs.append({"run_id": f"cal-{index+1}", "model_case": model_case,
                         "observations": observations})
        case = {
            "operation": "profile_likelihood",
            "case_id": "SYN-PROFILE-01",
            "evidence_type": "synthetic_calculation",
            "model_type": "single_node_winding",
            "confidence_level": 0.95,
            "profile_grid_points": 5,
            "max_optimizer_sweeps": 30,
            "calibration_runs": runs,
            "fitted_parameters": [
                {"id": "Rth", "target": {"kind": "case_parameter",
                 "field": "thermal_resistance_winding_to_ambient_k_per_w"},
                 "initial_value": 0.55, "lower_bound": 0.2, "upper_bound": 0.8,
                 "characteristic_scale": 0.3},
                {"id": "Cth", "target": {"kind": "case_parameter",
                 "field": "thermal_capacitance_winding_equivalent_j_per_k"},
                 "initial_value": 55.0, "lower_bound": 20.0, "upper_bound": 100.0,
                 "characteristic_scale": 40.0},
            ],
        }
        result = profile_thermal_parameters(case)
        self.assertEqual(result["fitting_data_scope"], "calibration_runs_only")
        self.assertLess(result["best_fit"]["chi_square"], 1e-2)
        rth_profile = result["parameter_profiles"]["Rth"]["profile_points"]
        self.assertTrue(any(point["nuisance_parameter_estimates"] for point in rth_profile))
        profiled_cth = [point["nuisance_parameter_estimates"]["Cth"] for point in rth_profile]
        self.assertGreater(len(set(round(value, 6) for value in profiled_cth)), 1)
        self.assertIn(result["parameter_profiles"]["Rth"]["confidence_interval"]["status"],
                      {"closed_within_search_bounds", "not_closed_within_search_bounds"})

    def test_profile_rejects_invalid_measurement_uncertainty(self):
        case = {
            "operation": "profile_likelihood",
            "evidence_type": "synthetic_calculation",
            "model_type": "single_node_winding",
            "calibration_runs": [{"run_id": "r1", "model_case": thermal_case([("load", 2.0, 1.0)]),
              "observations": [{"output_key": "peak_temperature_c/winding",
                "measured_temperature_c": 25.1, "measurement_standard_uncertainty_c": 0.0}]}],
            "fitted_parameters": [{"id": "Rth", "target": {"kind": "case_parameter",
              "field": "thermal_resistance_winding_to_ambient_k_per_w"},
              "initial_value": 0.5, "lower_bound": 0.2, "upper_bound": 0.8,
              "characteristic_scale": 0.2}],
        }
        with self.assertRaisesRegex(ValueError, "must be > 0"):
            profile_thermal_parameters(case)

    def test_profile_requires_unique_calibration_run_ids(self):
        case = {
            "operation": "profile_likelihood",
            "evidence_type": "synthetic_calculation",
            "model_type": "single_node_winding",
            "calibration_runs": [
                {"run_id": "same", "model_case": thermal_case([("load", 2.0, 1.0)]),
                 "observations": [{"output_key": "peak_temperature_c/winding",
                   "measured_temperature_c": 25.1, "measurement_standard_uncertainty_c": 0.1}]},
                {"run_id": "same", "model_case": thermal_case([("load", 3.0, 1.0)]),
                 "observations": [{"output_key": "peak_temperature_c/winding",
                   "measured_temperature_c": 25.1, "measurement_standard_uncertainty_c": 0.1}]},
            ],
            "fitted_parameters": [{"id": "Rth", "target": {"kind": "case_parameter",
              "field": "thermal_resistance_winding_to_ambient_k_per_w"},
              "initial_value": 0.5, "lower_bound": 0.2, "upper_bound": 0.8,
              "characteristic_scale": 0.2}],
        }
        with self.assertRaisesRegex(ValueError, "unique"):
            profile_thermal_parameters(case)


    def test_joint_uncertainty_runs_multi_node_lptn(self):
        case = {
            "operation": "joint_uncertainty",
            "case_id": "SYN-JOINT-LPTN-01",
            "evidence_type": "synthetic_calculation",
            "model_type": "multi_node_lptn",
            "dependence_model": "gaussian_copula",
            "latent_normal_correlation_matrix": [[1.0]],
            "draw_count": 50,
            "random_seed": 42,
            "nominal_case": {
                "case_id": "SYN-LPTN-JOINT-01",
                "evidence_type": "synthetic_calculation",
                "ambient_temperature_c": 25.0,
                "integration_step_s": 1.0,
                "max_cycle_count": 20,
                "periodic_convergence_tolerance_c": 0.1,
                "nodes": [
                    {"id": "winding", "heat_capacity_j_per_k": 100.0, "initial_temperature_c": 25.0},
                    {"id": "housing", "heat_capacity_j_per_k": 150.0, "initial_temperature_c": 25.0},
                ],
                "edges": [
                    {"id": "winding-housing", "node_a": "winding", "node_b": "housing",
                     "thermal_resistance_k_per_w": 0.2},
                    {"id": "housing-ambient", "node_a": "housing", "node_b": "ambient",
                     "thermal_resistance_k_per_w": 0.3},
                ],
                "loss_segments": [
                    {"segment": "loaded", "duration_s": 2.0, "loss_components": [
                        {"component": "winding-copper", "thermal_node_id": "winding",
                         "power_w": 12.0, "evidence_type": "synthetic_calculation"}
                    ]}
                ],
            },
            "uncertainty_inputs": [
                {"id": "winding_housing_Rth",
                 "target": {"kind": "edge_parameter", "edge_id": "winding-housing",
                            "field": "thermal_resistance_k_per_w"},
                 "distribution": {"type": "rectangular", "lower": 0.18, "upper": 0.22}}
            ],
        }
        result = propagate_joint_thermal_uncertainty(case)
        self.assertEqual(result["model_type"], "multi_node_lptn")
        self.assertIn("peak_temperature_c/winding", result["output_summaries"])
        self.assertEqual(result["input_uncertainty_count"], 1)


if __name__ == "__main__":
    unittest.main()
