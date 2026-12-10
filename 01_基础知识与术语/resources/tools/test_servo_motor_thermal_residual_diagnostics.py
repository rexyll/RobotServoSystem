import copy
import unittest

from servo_motor_thermal_residual_diagnostics import diagnose_thermal_residuals


def base_case():
    records = []
    residuals = [0.0, 0.1, 0.2, 0.4, 0.5, 0.7, 0.8, 1.0, 1.1, 1.3, 1.4, 1.6]
    for i, residual in enumerate(residuals):
        measured = 30.0 + i * 0.5
        records.append({
            "time_s": float(i),
            "measured_temperature_c": {"winding": measured, "housing": 27.0 + i * 0.2},
            "predicted_temperature_c": {"winding": measured + residual, "housing": 27.0 + i * 0.2 + residual * 0.5},
            "operating_conditions": {"speed_rpm": 500.0 + i * 100.0, "torque_nm": 1.0 + i * 0.2}
        })
    return {
        "case_id": "SYN-RESIDUAL-001",
        "evidence_type": "synthetic_calculation",
        "diagnostic_factor_ids": ["speed_rpm", "torque_nm"],
        "equal_count_bin_count": 4,
        "maximum_autocorrelation_lag": 3,
        "validation_runs": [{"run_id": "VAL-01", "profile_id": "PROFILE-A", "run_status": "complete", "records": records}]
    }


class ThermalResidualDiagnosticsTests(unittest.TestCase):
    def test_reports_bias_trend_lags_runs_and_factor_bins(self):
        result = diagnose_thermal_residuals(base_case())
        self.assertEqual(result["run_count"], 1)
        winding = next(x for x in result["diagnostics_by_run_and_node"] if x["node_id"] == "winding")
        expected_residuals = [0.0, 0.1, 0.2, 0.4, 0.5, 0.7, 0.8, 1.0, 1.1, 1.3, 1.4, 1.6]
        self.assertAlmostEqual(winding["bias_c"], sum(expected_residuals) / len(expected_residuals))
        self.assertGreater(winding["residual_trend_slope_c_per_s"], 0)
        self.assertEqual(set(winding["lag_autocorrelation"]), {"1", "2", "3"})
        self.assertEqual(len(winding["factor_diagnostics"]["speed_rpm"]["equal_count_bins"]), 4)
        self.assertEqual(winding["residual_definition"], "predicted_minus_measured_c")

    def test_keeps_runs_separate_for_autocorrelation(self):
        case = base_case()
        second = copy.deepcopy(case["validation_runs"][0])
        second["run_id"] = "VAL-02"
        second["profile_id"] = "PROFILE-B"
        second["records"] = [
            dict(row, time_s=row["time_s"] + 100.0)
            for row in second["records"]
        ]
        case["validation_runs"].append(second)
        result = diagnose_thermal_residuals(case)
        self.assertEqual(result["run_count"], 2)
        self.assertEqual(len(result["diagnostics_by_run_and_node"]), 4)

    def test_reports_small_sign_count_without_runs_test_p_value(self):
        case = base_case()
        for index, record in enumerate(case["validation_runs"][0]["records"]):
            residual = -0.2 if index == 0 else 0.2
            record["predicted_temperature_c"]["winding"] = record["measured_temperature_c"]["winding"] + residual
        result = diagnose_thermal_residuals(case)
        winding = next(x for x in result["diagnostics_by_run_and_node"] if x["node_id"] == "winding")
        self.assertIsNone(winding["sign_runs_test"]["two_sided_p_value_normal_approximation"])

    def test_rejects_incomplete_or_duplicate_run_ids(self):
        case = base_case()
        case["validation_runs"][0]["run_status"] = "partial"
        with self.assertRaisesRegex(ValueError, "run_status='complete'"):
            diagnose_thermal_residuals(case)
        case = base_case()
        case["validation_runs"].append(copy.deepcopy(case["validation_runs"][0]))
        with self.assertRaisesRegex(ValueError, "run ids must be unique"):
            diagnose_thermal_residuals(case)

    def test_rejects_node_mismatch_and_non_monotonic_time(self):
        case = base_case()
        case["validation_runs"][0]["records"][0]["predicted_temperature_c"].pop("housing")
        with self.assertRaisesRegex(ValueError, "node ids must match"):
            diagnose_thermal_residuals(case)
        case = base_case()
        case["validation_runs"][0]["records"][1]["time_s"] = 0.0
        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            diagnose_thermal_residuals(case)

    def test_rejects_invalid_factor_values_and_configuration(self):
        case = base_case()
        case["validation_runs"][0]["records"][0]["operating_conditions"]["speed_rpm"] = float("nan")
        with self.assertRaisesRegex(ValueError, "finite JSON number"):
            diagnose_thermal_residuals(case)
        case = base_case()
        case["equal_count_bin_count"] = 1
        with self.assertRaisesRegex(ValueError, "2 through 10"):
            diagnose_thermal_residuals(case)

    def test_rejects_wrong_evidence_and_missing_run_records(self):
        case = base_case()
        case["evidence_type"] = "guess"
        with self.assertRaisesRegex(ValueError, "evidence_type"):
            diagnose_thermal_residuals(case)
        case = base_case()
        case["validation_runs"][0]["records"] = []
        with self.assertRaisesRegex(ValueError, "at least three"):
            diagnose_thermal_residuals(case)


if __name__ == "__main__":
    unittest.main()
