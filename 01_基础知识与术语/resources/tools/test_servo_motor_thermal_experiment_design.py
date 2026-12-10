import copy
import unittest

from servo_motor_thermal_experiment_design import analyze_thermal_experiment_design


def model_case(ambient, initial, duration_a, duration_b, copper_a, copper_b):
    return {
        "case_id": "SYN-THERMAL-DESIGN-CASE",
        "evidence_type": "synthetic_calculation",
        "ambient_temperature_c": ambient,
        "initial_winding_temperature_c": initial,
        "reference_temperature_c": 20.0,
        "copper_temperature_coefficient_per_c": 0.00393,
        "thermal_resistance_winding_to_ambient_k_per_w": 0.45,
        "thermal_capacitance_winding_equivalent_j_per_k": 120.0,
        "max_cycle_count": 1,
        "periodic_convergence_tolerance_c": 1e-6,
        "loss_segments": [
            {"segment": "loaded", "duration_s": duration_a, "copper_loss_ref_w": copper_a, "other_loss_w": 0.0},
            {"segment": "dwell", "duration_s": duration_b, "copper_loss_ref_w": copper_b, "other_loss_w": 0.1}
        ]
    }


def base_case():
    candidates = [
        {"id": "winding_Rth", "target": {"kind": "case_parameter", "field": "thermal_resistance_winding_to_ambient_k_per_w"}, "characteristic_scale": 0.45, "relative_perturbation": 0.01},
        {"id": "winding_Cth", "target": {"kind": "case_parameter", "field": "thermal_capacitance_winding_equivalent_j_per_k"}, "characteristic_scale": 120.0, "relative_perturbation": 0.01},
        {"id": "loaded_copper_loss", "target": {"kind": "loss_segment", "segment": "loaded", "field": "copper_loss_ref_w"}, "characteristic_scale": 15.0, "relative_perturbation": 0.01}
    ]
    settings = [
        ("RUN-1", "PROFILE-LOW", 22.0, 25.0, 1.0, 2.0, 5.0, 1.0, 500.0, 1.0),
        ("RUN-2", "PROFILE-MID", 30.0, 27.0, 4.0, 1.0, 18.0, 2.0, 1800.0, 2.0),
        ("RUN-3", "PROFILE-HIGH", 35.0, 30.0, 7.0, 2.0, 30.0, 3.0, 3000.0, 3.0),
        ("RUN-4", "PROFILE-REVERSE", 25.0, 28.0, 2.0, 5.0, 12.0, 1.5, 1200.0, -1.0)
    ]
    experiments = []
    for run, profile, ambient, initial, da, db, pa, pb, speed, torque in settings:
        experiments.append({
            "run_id": run, "profile_id": profile, "run_status": "planned",
            "operating_conditions": {"speed_rpm": speed, "torque_nm": torque},
            "measurement_standard_uncertainty_c": {"winding": 0.15},
            "model_case": model_case(ambient, initial, da, db, pa, pb)
        })
    return {
        "case_id": "SYN-THERMAL-DESIGN-001",
        "evidence_type": "synthetic_calculation",
        "model_type": "single_node_winding",
        "rank_relative_tolerance": 1e-8,
        "design_space": {"factors": [
            {"id": "speed_rpm", "minimum": 0.0, "maximum": 4000.0, "bin_count": 4, "unit": "rpm"},
            {"id": "torque_nm", "minimum": -2.0, "maximum": 4.0, "bin_count": 3, "unit": "N.m"}
        ]},
        "candidate_parameters": candidates,
        "experiments": experiments
    }


class ThermalExperimentDesignTests(unittest.TestCase):
    def test_computes_sensitivity_rank_condition_and_coverage(self):
        result = analyze_thermal_experiment_design(base_case())
        matrix = result["sensitivity_matrix"]
        self.assertEqual(result["experiment_count"], 4)
        self.assertEqual(result["unique_profile_count"], 4)
        self.assertEqual(matrix["parameter_order"], ["winding_Rth", "winding_Cth", "loaded_copper_loss"])
        self.assertEqual(matrix["numerical_rank"], 3)
        self.assertTrue(matrix["full_column_rank"])
        self.assertIsNotNone(matrix["condition_number"])
        self.assertEqual(result["operating_space_coverage"]["factor_count"], 2)
        self.assertGreater(result["operating_space_coverage"]["joint_bin_coverage_fraction"], 0)
        self.assertEqual(result["verdict"], "DESIGN_AND_LOCAL_SENSITIVITY_DIAGNOSTICS_ONLY_NOT_STRUCTURAL_IDENTIFIABILITY_OR_PHYSICAL_VALIDATION")

    def test_rejects_duplicate_run_ids_and_bad_parameter_ids(self):
        case = base_case()
        case["experiments"].append(copy.deepcopy(case["experiments"][0]))
        with self.assertRaisesRegex(ValueError, "run ids must be unique"):
            analyze_thermal_experiment_design(case)
        case = base_case()
        case["candidate_parameters"].append(copy.deepcopy(case["candidate_parameters"][0]))
        with self.assertRaisesRegex(ValueError, "parameter ids must be unique"):
            analyze_thermal_experiment_design(case)

    def test_rejects_unknown_target_and_missing_uncertainty(self):
        case = base_case()
        case["candidate_parameters"][0]["target"]["field"] = "unknown"
        with self.assertRaisesRegex(ValueError, "unsupported candidate parameter target"):
            analyze_thermal_experiment_design(case)
        case = base_case()
        case["experiments"][0]["measurement_standard_uncertainty_c"] = {}
        with self.assertRaisesRegex(ValueError, "missing measurement uncertainty"):
            analyze_thermal_experiment_design(case)

    def test_rejects_out_of_range_or_missing_design_factors(self):
        case = base_case()
        case["experiments"][0]["operating_conditions"]["speed_rpm"] = 5000
        with self.assertRaisesRegex(ValueError, "outside the declared design space"):
            analyze_thermal_experiment_design(case)
        case = base_case()
        case["experiments"][0]["operating_conditions"].pop("torque_nm")
        with self.assertRaisesRegex(ValueError, "missing design factor"):
            analyze_thermal_experiment_design(case)

    def test_rejects_bad_design_space_and_perturbation(self):
        case = base_case()
        case["design_space"]["factors"][0]["bin_count"] = 1
        with self.assertRaisesRegex(ValueError, "2 through 10"):
            analyze_thermal_experiment_design(case)
        case = base_case()
        case["candidate_parameters"][0]["relative_perturbation"] = 0.5
        with self.assertRaisesRegex(ValueError, "<= 0.1"):
            analyze_thermal_experiment_design(case)

    def test_rejects_duplicate_design_factor_ids(self):
        case = base_case()
        case["design_space"]["factors"].append(copy.deepcopy(case["design_space"]["factors"][0]))
        with self.assertRaisesRegex(ValueError, "factor ids must be unique"):
            analyze_thermal_experiment_design(case)

    def test_repeated_profiles_count_once_for_profile_coverage(self):
        case = base_case()
        case["experiments"][3]["profile_id"] = "PROFILE-LOW"
        result = analyze_thermal_experiment_design(case)
        self.assertEqual(result["experiment_count"], 4)
        self.assertEqual(result["unique_profile_count"], 3)

    def test_reports_rank_deficiency_without_false_full_rank(self):
        case = base_case()
        case["candidate_parameters"].append({
            "id": "duplicate_Rth_scale",
            "target": {"kind": "case_parameter", "field": "thermal_resistance_winding_to_ambient_k_per_w"},
            "characteristic_scale": 0.45,
            "relative_perturbation": 0.01
        })
        result = analyze_thermal_experiment_design(case)
        self.assertLess(result["sensitivity_matrix"]["numerical_rank"], 4)
        self.assertFalse(result["sensitivity_matrix"]["full_column_rank"])
        self.assertIsNone(result["sensitivity_matrix"]["condition_number"])

    def test_rejects_bad_uncertainty_and_nonconverged_is_reported(self):
        case = base_case()
        case["experiments"][0]["measurement_standard_uncertainty_c"]["winding"] = 0.0
        with self.assertRaisesRegex(ValueError, "must be > 0"):
            analyze_thermal_experiment_design(case)
        case = base_case()
        result = analyze_thermal_experiment_design(case)
        self.assertIn("RUN-1", result["non_periodic_steady_state_run_ids"])


if __name__ == "__main__":
    unittest.main()
