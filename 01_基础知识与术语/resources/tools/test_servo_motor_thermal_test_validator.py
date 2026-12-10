import copy
import unittest

from servo_motor_thermal_test_validator import validate_thermal_test_dataset


def base_case():
    channels = [
        {"channel_id": "T_WINDING", "quantity": "temperature", "unit": "degC", "instrument_or_sensor_id": "TC-01", "measurement_location": "winding_slot_embedded", "expected_period_s": 1.0, "maximum_valid_sample_gap_s": 2.0, "clock_id": "DAQ-MASTER", "calibration_status": "not_required_synthetic"},
        {"channel_id": "T_AMBIENT", "quantity": "temperature", "unit": "degC", "instrument_or_sensor_id": "RTD-01", "measurement_location": "ambient_near_motor_inlet", "expected_period_s": 1.0, "maximum_valid_sample_gap_s": 2.0, "clock_id": "DAQ-MASTER", "calibration_status": "not_required_synthetic"},
        {"channel_id": "TORQUE", "quantity": "torque", "unit": "N*m", "instrument_or_sensor_id": "TORQUE-01", "measurement_location": "motor_output_shaft", "expected_period_s": 1.0, "maximum_valid_sample_gap_s": 2.0, "clock_id": "DAQ-MASTER", "calibration_status": "not_required_synthetic"},
    ]
    return {
        "case_id": "SYN-THERMAL-RUN-001",
        "evidence_type": "synthetic_calculation",
        "test_date": "2026-12-10",
        "run_configuration": {
            "motor_identity": "SYN-MOTOR",
            "drive_identity": "SYN-DRIVE",
            "drive_firmware": "SYN-FW",
            "mounting_configuration": "synthetic_fixture",
            "cooling_configuration": "synthetic_natural_convection",
            "load_profile_id": "SYN-PROFILE",
            "ambient_temperature_c": 25.0
        },
        "timebase": {
            "clock_id": "DAQ-MASTER",
            "synchronization_method": "shared_hardware_clock",
            "maximum_alignment_uncertainty_s": 0.001
        },
        "maximum_allowed_channel_skew_s": 0.01,
        "channels": channels,
        "samples": [
            {"channel_id": channel, "time_s": time, "value": value, "sample_state": "valid"}
            for channel, values in {
                "T_WINDING": [25.0, 30.0, 34.0],
                "T_AMBIENT": [25.0, 25.1, 25.1],
                "TORQUE": [0.0, 1.5, 1.5]
            }.items()
            for time, value in enumerate(values)
        ],
        "raw_data_files": []
    }


class ThermalTestDatasetValidatorTests(unittest.TestCase):
    def test_accepts_valid_synthetic_dataset_and_warns_no_raw_waveforms(self):
        result = validate_thermal_test_dataset(base_case())
        self.assertEqual(result["channel_count"], 3)
        self.assertEqual(result["sample_count"], 9)
        self.assertEqual(result["valid_sample_count"], 9)
        self.assertTrue(any("No raw high-bandwidth" in item for item in result["warnings"]))

    def test_rejects_expired_calibration(self):
        case = base_case()
        sensor = case["channels"][0]
        sensor.update({"calibration_status": "valid", "calibration_certificate_ref": "CAL-CERT-01", "calibration_valid_until": "2026-12-09"})
        with self.assertRaisesRegex(ValueError, "expired"):
            validate_thermal_test_dataset(case)

    def test_rejects_clock_mismatch_or_alignment_uncertainty(self):
        case = base_case()
        case["channels"][0]["clock_id"] = "INSTRUMENT-CLOCK"
        with self.assertRaisesRegex(ValueError, "common clock_id"):
            validate_thermal_test_dataset(case)
        case = base_case()
        case["timebase"]["maximum_alignment_uncertainty_s"] = 0.1
        with self.assertRaisesRegex(ValueError, "exceeds"):
            validate_thermal_test_dataset(case)

    def test_rejects_gap_beyond_declared_limit_and_duplicate_timestamp(self):
        case = base_case()
        case["samples"].append({"channel_id": "T_WINDING", "time_s": 5.0, "value": 35.0, "sample_state": "valid"})
        with self.assertRaisesRegex(ValueError, "exceeds declared maximum"):
            validate_thermal_test_dataset(case)
        case = base_case()
        case["samples"].append({"channel_id": "T_WINDING", "time_s": 1.0, "value": 31.0, "sample_state": "valid"})
        with self.assertRaisesRegex(ValueError, "duplicate timestamps"):
            validate_thermal_test_dataset(case)

    def test_rejects_missing_required_run_metadata_and_unknown_channel(self):
        case = base_case()
        case["run_configuration"].pop("drive_firmware")
        with self.assertRaisesRegex(ValueError, "missing required fields"):
            validate_thermal_test_dataset(case)
        case = base_case()
        case["samples"][0]["channel_id"] = "UNKNOWN"
        with self.assertRaisesRegex(ValueError, "unknown channel"):
            validate_thermal_test_dataset(case)

    def test_rejects_missing_calibration_reference_for_measured_case(self):
        case = base_case()
        case["evidence_type"] = "measured"
        case["channels"][0]["calibration_status"] = "valid"
        case["channels"][0]["calibration_valid_until"] = "2027-12-31"
        with self.assertRaisesRegex(ValueError, "calibration_certificate_ref"):
            validate_thermal_test_dataset(case)

    def test_rejects_invalid_or_nonfinite_sample(self):
        case = base_case()
        case["samples"][0]["sample_state"] = "unknown"
        with self.assertRaisesRegex(ValueError, "sample_state"):
            validate_thermal_test_dataset(case)
        case = base_case()
        case["samples"][0]["value"] = float("nan")
        with self.assertRaisesRegex(ValueError, "finite"):
            validate_thermal_test_dataset(case)


if __name__ == "__main__":
    unittest.main()
