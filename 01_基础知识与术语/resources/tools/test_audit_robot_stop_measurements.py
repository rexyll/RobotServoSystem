import unittest

from audit_robot_stop_measurements import (
    audit_measurement_rows,
    confidence_of_sample_maximum,
    minimum_independent_trials_for_tolerance,
)


BASE = {
    "campaign_id": "C1",
    "scenario_id": "S1",
    "trial_id": "T1",
    "configuration_id": "CFG1",
    "robot_model": "Robot-X",
    "robot_serial": "R-001",
    "controller_firmware": "CTRL-1",
    "drive_firmware": "DRV-1",
    "motion_program_hash": "sha256:program",
    "stop_function": "SS1",
    "stop_variant": "SS1-r",
    "axis_id": "A1",
    "axis_required": "yes",
    "expected_required_axis_count": "2",
    "t0_event_definition": "hardware trigger edge",
    "t0_clock_id": "DAQ-CLOCK-1",
    "t0_timestamp_ns": "1000000000",
    "t_stop_command_timestamp_ns": "1010000000",
    "t_sto_active_timestamp_ns": "1250000000",
    "t_velocity_below_threshold_timestamp_ns": "1300000000",
    "t_mechanical_standstill_timestamp_ns": "1400000000",
    "t_hold_verified_timestamp_ns": "",
    "stop_distance_tcp_path_mm": "120",
    "stop_distance_hazard_direction_mm": "80",
    "stop_envelope_mm": "140",
    "measurement_device_id": "DAQ-1",
    "calibration_status": "valid",
    "uncertainty_time_ms": "0.2",
    "uncertainty_distance_mm": "0.5",
    "data_basis": "measured",
    "validity": "valid",
    "evidence_file": "raw/T1.csv",
    "raw_data_sha256": "abc123",
}


def row(axis="A1", trial="T1", t_stop="1400000000", **overrides):
    item = dict(BASE)
    item["axis_id"] = axis
    item["trial_id"] = trial
    item["t_mechanical_standstill_timestamp_ns"] = t_stop
    item.update(overrides)
    return item


def codes(report, section):
    return {entry["code"] for entry in report[section]}


class StatisticalPlanningTests(unittest.TestCase):
    def test_95_95_distribution_free_plan_requires_59_independent_samples(self):
        self.assertEqual(minimum_independent_trials_for_tolerance(0.95, 0.95), 59)

    def test_sample_maximum_confidence_calculation(self):
        confidence = confidence_of_sample_maximum(59, 0.95)
        self.assertGreaterEqual(confidence, 0.95)
        self.assertLess(confidence, 0.96)

    def test_invalid_targets_are_rejected(self):
        with self.assertRaises(ValueError):
            minimum_independent_trials_for_tolerance(1.0, 0.95)
        with self.assertRaises(ValueError):
            confidence_of_sample_maximum(0, 0.95)


class MeasurementAuditTests(unittest.TestCase):
    def test_group_stop_time_uses_latest_required_axis(self):
        report = audit_measurement_rows([
            row("A1", "T1", "1400000000"),
            row("A2", "T1", "1500000000"),
        ])
        self.assertTrue(report["ok"])
        self.assertEqual(report["trial_results"][0]["latest_required_axis_stop_time_ms"], 500.0)

    def test_required_axis_coverage_mismatch_is_error(self):
        report = audit_measurement_rows([row("A1", "T1")])
        self.assertIn("REQUIRED_AXIS_COVERAGE_MISMATCH", codes(report, "errors"))

    def test_duplicate_trial_axis_is_error(self):
        report = audit_measurement_rows([row("A1", "T1"), row("A1", "T1")])
        self.assertIn("DUPLICATE_TRIAL_AXIS", codes(report, "errors"))

    def test_mechanical_stop_before_trigger_is_error(self):
        report = audit_measurement_rows([row("A1", "T1", "900000000")])
        self.assertIn("INVALID_TIME_OR_UNCERTAINTY", codes(report, "errors"))

    def test_sto_timestamp_is_separate_endpoint(self):
        item = row("A1", "T1")
        item["t_sto_active_timestamp_ns"] = "1450000000"
        report = audit_measurement_rows([item, row("A2", "T1", "1500000000")])
        self.assertTrue(report["ok"])
        self.assertEqual(report["trial_results"][0]["latest_required_axis_stop_time_ms"], 500.0)

    def test_synthetic_data_is_not_admitted_to_measurement_statistics(self):
        report = audit_measurement_rows([
            row("A1", "T1", data_basis="synthetic"),
            row("A2", "T1", data_basis="synthetic"),
        ])
        self.assertEqual(report["accepted_axis_rows"], 0)
        self.assertIn("NON_MEASURED_DATA_BASIS", codes(report, "warnings"))

    def test_invalid_trial_is_retained_but_excluded(self):
        report = audit_measurement_rows([
            row("A1", "T1", validity="invalid"),
            row("A2", "T1", validity="invalid"),
        ])
        self.assertEqual(report["accepted_axis_rows"], 0)
        self.assertIn("INVALID_TRIAL_RETAINED", codes(report, "warnings"))

    def test_missing_calibration_is_warning(self):
        report = audit_measurement_rows([
            row("A1", "T1", calibration_status="expired"),
            row("A2", "T1", calibration_status="expired"),
        ])
        self.assertIn("CALIBRATION_NOT_VALID", codes(report, "warnings"))

    def test_no_data_file_is_not_claimed_as_valid_evidence(self):
        report = audit_measurement_rows([
            row("A1", "T1", evidence_file="TBD"),
            row("A2", "T1", evidence_file="TBD"),
        ])
        self.assertIn("MISSING_RAW_EVIDENCE", codes(report, "warnings"))

    def test_small_n_is_warning_not_automatic_pass(self):
        report = audit_measurement_rows([
            row("A1", "T1"), row("A2", "T1"),
            row("A1", "T2", "1450000000"), row("A2", "T2", "1500000000"),
        ])
        self.assertIn("SAMPLE_COUNT_BELOW_PLANNING_TARGET", codes(report, "warnings"))
        self.assertFalse(report["scenario_summary"][0]["sample_count_meets_distribution_free_planning_target"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
