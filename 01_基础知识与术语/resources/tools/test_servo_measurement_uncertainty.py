import math
import unittest

from servo_measurement_uncertainty import calculate_uncertainty


def base_case():
    return {
        "case_id": "SYN-UNC-001",
        "measurand": "winding_temperature",
        "unit": "degC",
        "evidence_type": "synthetic_calculation",
        "measurement_result": 80.0,
        "coverage_factor": 2.0,
        "components": [
            {"id": "sensor_calibration", "evaluation_type": "B", "distribution": "normal", "input_unit": "degC", "sensitivity_coefficient": 1.0, "standard_uncertainty": 0.1},
            {"id": "daq_resolution", "evaluation_type": "B", "distribution": "rectangular", "input_unit": "degC", "sensitivity_coefficient": 1.0, "standard_uncertainty": 0.2},
        ],
        "correlations": []
    }


class MeasurementUncertaintyTests(unittest.TestCase):
    def test_uncorrelated_rss_and_expanded_uncertainty(self):
        result = calculate_uncertainty(base_case())
        expected = math.sqrt(0.1**2 + 0.2**2)
        self.assertAlmostEqual(result["combined_standard_uncertainty"], expected)
        self.assertAlmostEqual(result["expanded_uncertainty"], 2.0 * expected)
        self.assertAlmostEqual(result["relative_combined_standard_uncertainty"], expected / 80.0)

    def test_covariance_term_is_included(self):
        case = base_case()
        case["correlations"] = [{"component_a": "sensor_calibration", "component_b": "daq_resolution", "correlation_coefficient": 0.5}]
        result = calculate_uncertainty(case)
        expected = math.sqrt(0.1**2 + 0.2**2 + 2 * 0.5 * 0.1 * 0.2)
        self.assertAlmostEqual(result["combined_standard_uncertainty"], expected)

    def test_negative_correlation_reduces_combined_uncertainty(self):
        independent = calculate_uncertainty(base_case())
        case = base_case()
        case["correlations"] = [{"component_a": "sensor_calibration", "component_b": "daq_resolution", "correlation_coefficient": -0.5}]
        correlated = calculate_uncertainty(case)
        self.assertLess(correlated["combined_standard_uncertainty"], independent["combined_standard_uncertainty"])

    def test_rejects_non_positive_semidefinite_correlation_matrix(self):
        case = base_case()
        case["components"].append({"id": "mounting", "evaluation_type": "B", "distribution": "rectangular", "input_unit": "degC", "sensitivity_coefficient": 1.0, "standard_uncertainty": 0.05})
        case["correlations"] = [
            {"component_a": "sensor_calibration", "component_b": "daq_resolution", "correlation_coefficient": 0.9},
            {"component_a": "sensor_calibration", "component_b": "mounting", "correlation_coefficient": 0.9},
            {"component_a": "daq_resolution", "component_b": "mounting", "correlation_coefficient": -0.9},
        ]
        with self.assertRaisesRegex(ValueError, "positive semidefinite"):
            calculate_uncertainty(case)

    def test_rejects_duplicate_pairs_invalid_coefficients_and_negative_uncertainty(self):
        case = base_case()
        case["correlations"] = [
            {"component_a": "sensor_calibration", "component_b": "daq_resolution", "correlation_coefficient": 0.1},
            {"component_a": "daq_resolution", "component_b": "sensor_calibration", "correlation_coefficient": 0.2},
        ]
        with self.assertRaisesRegex(ValueError, "duplicate correlation"):
            calculate_uncertainty(case)
        case = base_case()
        case["components"][0]["standard_uncertainty"] = -0.1
        with self.assertRaisesRegex(ValueError, ">= 0"):
            calculate_uncertainty(case)
        case = base_case()
        case["correlations"] = [{"component_a": "sensor_calibration", "component_b": "daq_resolution", "correlation_coefficient": 1.2}]
        with self.assertRaisesRegex(ValueError, "between -1 and 1"):
            calculate_uncertainty(case)

    def test_rejects_unknown_component_or_invalid_coverage_factor(self):
        case = base_case()
        case["correlations"] = [{"component_a": "unknown", "component_b": "daq_resolution", "correlation_coefficient": 0.1}]
        with self.assertRaisesRegex(ValueError, "known component"):
            calculate_uncertainty(case)
        case = base_case()
        case["coverage_factor"] = 0.0
        with self.assertRaisesRegex(ValueError, "coverage_factor must be > 0"):
            calculate_uncertainty(case)


if __name__ == "__main__":
    unittest.main()
