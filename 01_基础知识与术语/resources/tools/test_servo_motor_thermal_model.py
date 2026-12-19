import math
import unittest

from servo_motor_thermal_model import calculate_thermal_case


def base_case():
    return {
        "case_id": "SYN-THERMAL-ONE-NODE",
        "evidence_type": "synthetic_calculation",
        "ambient_temperature_c": 25.0,
        "initial_winding_temperature_c": 25.0,
        "reference_temperature_c": 25.0,
        "copper_temperature_coefficient_per_c": 0.00393,
        "thermal_resistance_winding_to_ambient_k_per_w": 0.5,
        "thermal_capacitance_winding_equivalent_j_per_k": 100.0,
        "max_cycle_count": 10000,
        "periodic_convergence_tolerance_c": 1e-7,
        "loss_segments": [
            {"segment": "loaded", "duration_s": 5.0, "copper_loss_ref_w": 20.0, "other_loss_w": 3.0},
            {"segment": "dwell", "duration_s": 5.0, "copper_loss_ref_w": 2.0, "other_loss_w": 1.0},
        ],
    }


class ServoMotorThermalModelTests(unittest.TestCase):
    def test_zero_loss_temperature_remains_ambient(self):
        case = base_case()
        for segment in case["loss_segments"]:
            segment.update({"copper_loss_ref_w": 0.0, "other_loss_w": 0.0})
        result = calculate_thermal_case(case)
        self.assertTrue(result["periodic_steady_state_reached"])
        self.assertAlmostEqual(result["cycle_end_temperature_c"], 25.0)

    def test_constant_loss_matches_first_order_steady_state(self):
        case = base_case()
        case["loss_segments"] = [
            {"segment": "constant", "duration_s": 10.0, "copper_loss_ref_w": 10.0, "other_loss_w": 0.0}
        ]
        case["copper_temperature_coefficient_per_c"] = 0.0
        result = calculate_thermal_case(case)
        self.assertTrue(result["periodic_steady_state_reached"])
        self.assertAlmostEqual(result["cycle_end_temperature_c"], 30.0, places=5)
        self.assertAlmostEqual(result["peak_winding_temperature_in_final_cycle_c"], 30.0, places=5)

    def test_temperature_dependent_copper_loss_increases_equilibrium(self):
        no_feedback = base_case()
        no_feedback["loss_segments"] = [
            {"segment": "constant", "duration_s": 10.0, "copper_loss_ref_w": 10.0, "other_loss_w": 0.0}
        ]
        no_feedback["copper_temperature_coefficient_per_c"] = 0.0
        with_feedback = dict(no_feedback)
        with_feedback["loss_segments"] = [dict(no_feedback["loss_segments"][0])]
        with_feedback["copper_temperature_coefficient_per_c"] = 0.00393
        a = calculate_thermal_case(no_feedback)
        b = calculate_thermal_case(with_feedback)
        self.assertGreater(b["cycle_end_temperature_c"], a["cycle_end_temperature_c"])

    def test_segment_trace_covers_cycle_and_records_peak(self):
        result = calculate_thermal_case(base_case())
        trace = result["temperature_trace_final_cycle"]
        self.assertEqual(len(trace), 2)
        self.assertAlmostEqual(trace[0]["time_start_s"], 0.0)
        self.assertAlmostEqual(trace[-1]["time_end_s"], 10.0)
        self.assertGreater(result["peak_winding_temperature_in_final_cycle_c"], 25.0)

    def test_rejects_unstable_temperature_feedback(self):
        case = base_case()
        case["thermal_resistance_winding_to_ambient_k_per_w"] = 100.0
        case["loss_segments"] = [
            {"segment": "hot", "duration_s": 1.0, "copper_loss_ref_w": 10.0, "other_loss_w": 0.0}
        ]
        with self.assertRaisesRegex(ValueError, "not stable"):
            calculate_thermal_case(case)

    def test_rejects_invalid_loss_or_duration(self):
        case = base_case()
        case["loss_segments"][0]["copper_loss_ref_w"] = -1.0
        with self.assertRaisesRegex(ValueError, ">= 0"):
            calculate_thermal_case(case)
        case = base_case()
        case["loss_segments"][0]["duration_s"] = 0.0
        with self.assertRaisesRegex(ValueError, "> 0"):
            calculate_thermal_case(case)

    def test_requires_explicit_evidence_type(self):
        case = base_case()
        case.pop("evidence_type")
        with self.assertRaisesRegex(ValueError, "evidence_type"):
            calculate_thermal_case(case)

    def test_periodic_nonconvergence_is_reported_not_hidden(self):
        case = base_case()
        case["max_cycle_count"] = 1
        case["periodic_convergence_tolerance_c"] = 1e-15
        result = calculate_thermal_case(case)
        self.assertFalse(result["periodic_steady_state_reached"])
        self.assertEqual(result["cycles_simulated"], 1)

    def test_cycle_average_loss_energy_is_reported(self):
        result = calculate_thermal_case(base_case())
        self.assertAlmostEqual(result["nominal_cycle_copper_energy_at_reference_temperature_j"], 110.0)
        self.assertAlmostEqual(result["nominal_cycle_other_loss_energy_j"], 20.0)
        self.assertAlmostEqual(result["nominal_cycle_copper_loss_average_w"], 11.0)
        self.assertAlmostEqual(result["nominal_cycle_other_loss_average_w"], 2.0)

    def test_empty_loss_segments_are_rejected(self):
        case = base_case()
        case["loss_segments"] = []
        with self.assertRaisesRegex(ValueError, "non-empty"):
            calculate_thermal_case(case)

    def test_boolean_cycle_count_is_rejected(self):
        case = base_case()
        case["max_cycle_count"] = True
        with self.assertRaisesRegex(ValueError, "positive integer"):
            calculate_thermal_case(case)

    def test_high_initial_temperature_is_not_treated_as_ambient(self):
        case = base_case()
        case["initial_winding_temperature_c"] = 100.0
        case["max_cycle_count"] = 1
        case["loss_segments"] = [
            {"segment": "cooling", "duration_s": 1.0,
             "copper_loss_ref_w": 0.0, "other_loss_w": 0.0}
        ]
        result = calculate_thermal_case(case)
        self.assertGreater(result["cycle_start_temperature_c"], 25.0)
        self.assertLess(result["cycle_end_temperature_c"], 100.0)

    def test_model_result_is_not_a_product_rating_verdict(self):
        result = calculate_thermal_case(base_case())
        self.assertEqual(result["verdict"],
                         "NOT_A_MOTOR_RATING_OR_CONTINUOUS_DUTY_VERDICT")
        self.assertGreaterEqual(len(result["limitations"]), 5)

    def test_rejects_nonfinite_and_invalid_thermal_parameters(self):
        case = base_case()
        case["ambient_temperature_c"] = float("nan")
        with self.assertRaisesRegex(ValueError, "finite"):
            calculate_thermal_case(case)
        case = base_case()
        case["thermal_capacitance_winding_equivalent_j_per_k"] = 0.0
        with self.assertRaisesRegex(ValueError, "> 0"):
            calculate_thermal_case(case)


if __name__ == "__main__":
    unittest.main()
