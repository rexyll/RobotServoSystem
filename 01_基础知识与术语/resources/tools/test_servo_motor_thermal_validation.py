import copy
import unittest

from servo_motor_thermal_validation import evaluate_validation_case


def base_case():
    return {
        "case_id": "SYN-THERMAL-VALIDATION-001",
        "model_id": "LPTN-SYN-01",
        "evidence_type": "synthetic_calculation",
        "calibration_run_ids": ["CAL-RUN-01"],
        "calibration_profile_ids": ["CAL-PROFILE-01"],
        "maximum_allowed_time_alignment_uncertainty_s": 0.01,
        "validation_runs": [
            {
                "run_id": "VAL-RUN-01",
                "profile_id": "VAL-PROFILE-01",
                "run_status": "complete",
                "configuration_signature": "SYN-MOTOR-MOUNT-COOLING-A",
                "records": [
                    {"time_s": 0.0, "cycle_id": "C1", "measured_temperature_c": {"winding": 25.0, "housing": 25.0}, "predicted_temperature_c": {"winding": 25.2, "housing": 25.1}, "measurement_standard_uncertainty_c": {"winding": 0.1, "housing": 0.2}, "prediction_samples_c": {"winding": [25.0 + i * 0.004 for i in range(50)]}},
                    {"time_s": 1.0, "cycle_id": "C1", "measured_temperature_c": {"winding": 27.0, "housing": 25.5}, "predicted_temperature_c": {"winding": 27.3, "housing": 25.7}, "measurement_standard_uncertainty_c": {"winding": 0.1, "housing": 0.2}, "prediction_samples_c": {"winding": [27.0 + i * 0.004 for i in range(50)]}},
                    {"time_s": 2.0, "cycle_id": "C1", "measured_temperature_c": {"winding": 29.0, "housing": 26.0}, "predicted_temperature_c": {"winding": 29.4, "housing": 26.2}, "measurement_standard_uncertainty_c": {"winding": 0.1, "housing": 0.2}, "prediction_samples_c": {"winding": [29.0 + i * 0.004 for i in range(50)]}}
                ]
            },
            {
                "run_id": "VAL-RUN-02",
                "profile_id": "VAL-PROFILE-02",
                "run_status": "complete",
                "configuration_signature": "SYN-MOTOR-MOUNT-COOLING-A",
                "records": [
                    {"time_s": 0.0, "measured_temperature_c": {"winding": 25.0, "housing": 25.0}, "predicted_temperature_c": {"winding": 25.1, "housing": 25.0}},
                    {"time_s": 1.0, "measured_temperature_c": {"winding": 26.0, "housing": 25.3}, "predicted_temperature_c": {"winding": 26.2, "housing": 25.4}}
                ]
            }
        ]
    }


class ThermalModelValidationTests(unittest.TestCase):
    def test_metrics_and_complete_run_holdout(self):
        result = evaluate_validation_case(base_case())
        self.assertEqual(result["validation_run_count"], 2)
        self.assertEqual(result["validation_profile_count"], 2)
        self.assertAlmostEqual(result["metrics_by_node"]["winding"]["bias_predicted_minus_measured_c"], 0.24)
        self.assertGreater(result["metrics_by_node"]["winding"]["rmse_c"], 0)
        self.assertEqual(result["metrics_by_node"]["winding"]["prediction_interval_point_count"], 3)
        self.assertEqual(result["metrics_by_node"]["winding"]["cycle_drift_sample_count"], 1)
        self.assertEqual(result["verdict"], "METRICS_ONLY_NO_AUTOMATIC_PASS_FAIL_OR_GENERAL_VALIDATION_CLAIM")

    def test_rejects_run_overlap_with_calibration(self):
        case = base_case()
        case["validation_runs"][0]["run_id"] = "CAL-RUN-01"
        with self.assertRaisesRegex(ValueError, "overlap calibration runs"):
            evaluate_validation_case(case)

    def test_rejects_profile_overlap_with_calibration(self):
        case = base_case()
        case["validation_runs"][0]["profile_id"] = "CAL-PROFILE-01"
        with self.assertRaisesRegex(ValueError, "overlaps a calibration profile"):
            evaluate_validation_case(case)

    def test_requires_complete_runs_and_strict_timestamps(self):
        case = base_case()
        case["validation_runs"][0]["run_status"] = "partial"
        with self.assertRaisesRegex(ValueError, "run_status='complete'"):
            evaluate_validation_case(case)
        case = base_case()
        case["validation_runs"][0]["records"][1]["time_s"] = 0.0
        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            evaluate_validation_case(case)

    def test_rejects_excessive_time_alignment_uncertainty(self):
        case = base_case()
        case["validation_runs"][0]["records"][1]["time_alignment_uncertainty_s"] = 0.02
        with self.assertRaisesRegex(ValueError, "exceeds the declared limit"):
            evaluate_validation_case(case)

    def test_requires_same_measured_and_predicted_nodes(self):
        case = base_case()
        case["validation_runs"][0]["records"][0]["predicted_temperature_c"].pop("housing")
        with self.assertRaisesRegex(ValueError, "node ids must match"):
            evaluate_validation_case(case)

    def test_rejects_too_few_prediction_samples(self):
        case = base_case()
        case["validation_runs"][0]["records"][0]["prediction_samples_c"]["winding"] = [1.0, 2.0]
        with self.assertRaisesRegex(ValueError, "at least 20 Monte Carlo samples"):
            evaluate_validation_case(case)

    def test_rejects_non_finite_or_negative_uncertainty(self):
        case = base_case()
        case["validation_runs"][0]["records"][0]["measurement_standard_uncertainty_c"]["winding"] = -0.1
        with self.assertRaisesRegex(ValueError, ">= 0"):
            evaluate_validation_case(case)
        case = base_case()
        case["validation_runs"][0]["records"][0]["measured_temperature_c"]["winding"] = float("nan")
        with self.assertRaisesRegex(ValueError, "finite JSON number"):
            evaluate_validation_case(case)


if __name__ == "__main__":
    unittest.main()
