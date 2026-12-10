import copy
import unittest

from servo_motor_thermal_uncertainty import propagate_thermal_uncertainty


def base_case():
    return {
        "case_id": "SYN-THERMAL-UQ-001",
        "evidence_type": "synthetic_calculation",
        "model_type": "multi_node_lptn",
        "dependence_model": "independent_marginals",
        "draw_count": 60,
        "random_seed": 7,
        "include_samples": True,
        "nominal_case": {
            "case_id": "SYN-LPTN-001",
            "evidence_type": "synthetic_calculation",
            "ambient_temperature_c": 25.0,
            "integration_step_s": 1.0,
            "max_cycle_count": 20,
            "periodic_convergence_tolerance_c": 1e-6,
            "nodes": [
                {"id": "winding", "heat_capacity_j_per_k": 100.0, "initial_temperature_c": 25.0},
                {"id": "housing", "heat_capacity_j_per_k": 150.0, "initial_temperature_c": 25.0}
            ],
            "edges": [
                {"id": "winding-housing", "node_a": "winding", "node_b": "housing", "thermal_resistance_k_per_w": 0.2},
                {"id": "housing-ambient", "node_a": "housing", "node_b": "ambient", "thermal_resistance_k_per_w": 0.3}
            ],
            "loss_segments": [
                {"segment": "loaded", "duration_s": 2.0, "loss_components": [
                    {"component": "winding_copper", "thermal_node_id": "winding", "power_w": 12.0, "evidence_type": "synthetic_calculation"}
                ]}
            ]
        },
        "uncertainty_inputs": [
            {"id": "ambient", "target": {"kind": "case_parameter", "field": "ambient_temperature_c"}, "distribution": {"type": "normal", "mean": 25.0, "standard_deviation": 0.2}},
            {"id": "winding_capacity", "target": {"kind": "node_parameter", "node_id": "winding", "field": "heat_capacity_j_per_k"}, "distribution": {"type": "rectangular", "lower": 95.0, "upper": 105.0}},
            {"id": "winding_housing_resistance", "target": {"kind": "edge_parameter", "edge_id": "winding-housing", "field": "thermal_resistance_k_per_w"}, "distribution": {"type": "triangular", "lower": 0.18, "mode": 0.2, "upper": 0.22}},
            {"id": "copper_loss", "target": {"kind": "loss_component_power", "segment": "loaded", "component": "winding_copper", "field": "power_w"}, "distribution": {"type": "lognormal", "median": 12.0, "log_standard_deviation": 0.03}}
        ]
    }


class ThermalUncertaintyPropagationTests(unittest.TestCase):
    def test_reproducible_monte_carlo_and_quantiles(self):
        case = base_case()
        first = propagate_thermal_uncertainty(case)
        second = propagate_thermal_uncertainty(case)
        self.assertEqual(first["sampled_values_by_quantity"], second["sampled_values_by_quantity"])
        self.assertEqual(first["accepted_draw_count"], 60)
        key = "cycle_end_temperature_c/winding"
        self.assertLessEqual(first["output_summaries"][key]["quantile_2_5_percent"], first["output_summaries"][key]["median"])
        self.assertLessEqual(first["output_summaries"][key]["median"], first["output_summaries"][key]["quantile_97_5_percent"])
        self.assertEqual(len(first["sampled_values_by_quantity"][key]), 60)

    def test_each_uncertain_parameter_affects_input_output_sensitivity_report(self):
        result = propagate_thermal_uncertainty(base_case())
        self.assertIn("winding_capacity", result["input_output_pearson_sensitivity"])
        self.assertIn("peak_temperature_c/winding", result["input_output_pearson_sensitivity"]["copper_loss"])

    def test_rejects_correlated_or_unspecified_dependence_model(self):
        case = base_case()
        case["dependence_model"] = "unknown"
        with self.assertRaisesRegex(ValueError, "independent_marginals"):
            propagate_thermal_uncertainty(case)

    def test_rejects_invalid_draw_count_and_duplicate_uncertainty_ids(self):
        case = base_case()
        case["draw_count"] = 10
        with self.assertRaisesRegex(ValueError, "50 through 10000"):
            propagate_thermal_uncertainty(case)
        case = base_case()
        case["uncertainty_inputs"].append(copy.deepcopy(case["uncertainty_inputs"][0]))
        with self.assertRaisesRegex(ValueError, "unique non-empty strings"):
            propagate_thermal_uncertainty(case)

    def test_positive_model_parameters_require_positive_distribution_support(self):
        case = base_case()
        case["uncertainty_inputs"][1]["distribution"] = {"type": "normal", "mean": 100.0, "standard_deviation": 1.0}
        with self.assertRaisesRegex(ValueError, "unbounded support"):
            propagate_thermal_uncertainty(case)

    def test_rejects_unknown_node_edge_or_loss_target(self):
        case = base_case()
        case["uncertainty_inputs"][1]["target"]["node_id"] = "missing"
        with self.assertRaisesRegex(ValueError, "exactly one model input"):
            propagate_thermal_uncertainty(case)

    def test_supports_single_node_thermal_model(self):
        case = {
            "case_id": "SYN-THERMAL-UQ-ONE-NODE",
            "evidence_type": "synthetic_calculation",
            "model_type": "single_node_winding",
            "dependence_model": "independent_marginals",
            "draw_count": 50,
            "nominal_case": {
                "evidence_type": "synthetic_calculation",
                "ambient_temperature_c": 25.0,
                "initial_winding_temperature_c": 25.0,
                "reference_temperature_c": 20.0,
                "copper_temperature_coefficient_per_c": 0.00393,
                "thermal_resistance_winding_to_ambient_k_per_w": 0.5,
                "thermal_capacitance_winding_equivalent_j_per_k": 100.0,
                "loss_segments": [{"segment": "loaded", "duration_s": 5.0, "copper_loss_ref_w": 8.0, "other_loss_w": 0.0}]
            },
            "uncertainty_inputs": [
                {"id": "winding_rth", "target": {"kind": "case_parameter", "field": "thermal_resistance_winding_to_ambient_k_per_w"}, "distribution": {"type": "rectangular", "lower": 0.45, "upper": 0.55}},
                {"id": "winding_copper_loss", "target": {"kind": "loss_segment", "segment": "loaded", "field": "copper_loss_ref_w"}, "distribution": {"type": "triangular", "lower": 7.0, "mode": 8.0, "upper": 9.0}}
            ]
        }
        result = propagate_thermal_uncertainty(case)
        self.assertIn("cycle_end_temperature_c/winding", result["output_summaries"])


if __name__ == "__main__":
    unittest.main()
