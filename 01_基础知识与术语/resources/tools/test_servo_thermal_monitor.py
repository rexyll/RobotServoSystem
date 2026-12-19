import unittest

from servo_thermal_monitor import (
    assess_thermal_snapshot,
    make_config,
    make_snapshot,
    make_state,
    validate_config,
)

class ThermalMonitorConfigTests(unittest.TestCase):
    def test_valid_configuration_is_accepted(self):
        self.assertEqual(validate_config(make_config()),
                         (True, "thermal_monitor_configuration_valid"))

    def test_warning_limit_must_be_lower_than_trip_limit(self):
        self.assertEqual(validate_config(make_config(warning_limit_pct=100))[1],
                         "invalid_thermal_warning_trip_thresholds")

    def test_sensor_without_drive_support_is_rejected(self):
        self.assertEqual(validate_config(make_config(
            sensor_type="KTY", sensor_coverage="ONE_WINDING",
            sensor_supported_by_drive=False,
            sensor_trip_temperature_c=140.0))[1],
            "motor_sensor_not_supported_by_drive")

    def test_ptc_sensor_cannot_have_analog_temperature_threshold(self):
        self.assertEqual(validate_config(make_config(
            sensor_type="PTC_SWITCH", sensor_coverage="THREE_PHASE",
            sensor_supported_by_drive=True,
            sensor_trip_temperature_c=140.0))[1],
            "ptc_switch_has_no_analog_temperature_threshold")

    def test_sensor_metadata_without_sensor_is_rejected(self):
        self.assertEqual(validate_config(make_config(sensor_coverage="ONE_WINDING"))[1],
                         "sensor_coverage_without_sensor")

    def test_non_finite_threshold_is_rejected(self):
        self.assertEqual(validate_config(make_config(drive_trip_limit_pct=float("inf")))[1],
                         "non_finite_thermal_threshold")

class ThermalMonitorIdentityTests(unittest.TestCase):
    def test_unknown_thermal_initialization_is_rejected(self):
        config = make_config()
        result = assess_thermal_snapshot(config, make_state(config,
            initialization_basis="PERSISTED_MODEL_STATE"),
            make_snapshot())
        self.assertEqual(result.overall_status, "NORMAL")
        with self.assertRaisesRegex(ValueError, "untrusted_thermal_initialization_basis"):
            make_state(config, initialization_basis="UNKNOWN")

    def test_ptc_switch_cannot_be_used_as_absolute_temperature_initialization(self):
        config = make_config(sensor_type="PTC_SWITCH",
            sensor_coverage="THREE_PHASE", sensor_supported_by_drive=True)
        ok, reason, state = __import__("servo_thermal_monitor").initialize_monitor_state(
            config, operation_epoch="epoch-1", last_sequence=10,
            last_sample_window_id="window-10",
            initialization_basis="SUPPORTED_TEMPERATURE_SENSOR")
        self.assertFalse(ok)
        self.assertEqual(reason, "ptc_switch_cannot_initialize_absolute_temperature")
        self.assertIsNone(state)

    def test_valid_samples_advance_state_across_successive_windows(self):
        config = make_config()
        state = make_state(config)
        first = assess_thermal_snapshot(config, state, make_snapshot())
        self.assertTrue(first.accepted)
        self.assertEqual(first.next_state.last_sequence, 11)
        self.assertEqual(first.next_state.last_sample_window_id, "window-11")
        second = assess_thermal_snapshot(config, first.next_state,
            make_snapshot(sequence=12, sample_window_id="window-12",
                          motor_model_utilization_pct=55.0))
        self.assertTrue(second.accepted)
        self.assertEqual(second.next_state.last_sequence, 12)
        self.assertEqual(second.next_state.last_sample_window_id, "window-12")

    def test_motor_identity_mismatch_is_rejected(self):
        config = make_config()
        result = assess_thermal_snapshot(config, make_state(config),
                                         make_snapshot(motor_id="motor-B"))
        self.assertEqual(result.reason, "motor_identity_mismatch")

    def test_drive_identity_mismatch_is_rejected(self):
        config = make_config()
        result = assess_thermal_snapshot(config, make_state(config),
                                         make_snapshot(drive_id="drive-B"))
        self.assertEqual(result.reason, "drive_identity_mismatch")

    def test_model_revision_mismatch_is_rejected(self):
        config = make_config()
        result = assess_thermal_snapshot(config, make_state(config),
                                         make_snapshot(model_revision="rev-old"))
        self.assertEqual(result.reason, "thermal_model_revision_mismatch")

    def test_operation_epoch_change_preserves_prior_model_state(self):
        config = make_config()
        state = make_state(config)
        result = assess_thermal_snapshot(config, state,
                                         make_snapshot(operation_epoch="epoch-2"))
        self.assertEqual(result.reason,
                         "thermal_operation_epoch_mismatch_preserve_model_state")
        self.assertEqual(state.last_sequence, 10)

    def test_sequence_gap_is_rejected(self):
        config = make_config()
        result = assess_thermal_snapshot(config, make_state(config),
                                         make_snapshot(sequence=12))
        self.assertEqual(result.reason, "thermal_sequence_gap_or_regression")

    def test_duplicate_window_is_rejected(self):
        config = make_config()
        result = assess_thermal_snapshot(config, make_state(config),
                                         make_snapshot(sample_window_id="window-10"))
        self.assertEqual(result.reason, "missing_or_duplicate_thermal_sample_window")

class MotorThermalStatusTests(unittest.TestCase):
    def test_model_utilization_normal(self):
        config = make_config()
        result = assess_thermal_snapshot(config, make_state(config),
            make_snapshot(motor_model_utilization_pct=70,
                          drive_thermal_utilization_pct=65))
        self.assertEqual(result.overall_status, "NORMAL")
        self.assertEqual(result.motor_status, "NORMAL")
        self.assertEqual(result.drive_status, "NORMAL")

    def test_motor_model_warning_is_separate_from_drive_warning(self):
        config = make_config(warning_limit_pct=70, trip_limit_pct=100)
        result = assess_thermal_snapshot(config, make_state(config),
            make_snapshot(motor_model_utilization_pct=75,
                          drive_thermal_utilization_pct=50))
        self.assertEqual(result.overall_status, "WARNING")
        self.assertEqual(result.motor_status, "WARNING")
        self.assertEqual(result.drive_status, "NORMAL")

    def test_motor_model_trip_is_reported(self):
        config = make_config()
        result = assess_thermal_snapshot(config, make_state(config),
            make_snapshot(motor_model_utilization_pct=101))
        self.assertEqual(result.overall_status, "TRIP")
        self.assertEqual(result.motor_status, "TRIP")

    def test_drive_thermal_trip_does_not_masquerade_as_motor_trip(self):
        config = make_config()
        result = assess_thermal_snapshot(config, make_state(config),
            make_snapshot(motor_model_utilization_pct=40,
                          drive_thermal_utilization_pct=105))
        self.assertEqual(result.overall_status, "TRIP")
        self.assertEqual(result.motor_status, "NORMAL")
        self.assertEqual(result.drive_status, "TRIP")

    def test_restricted_cooling_adds_warning(self):
        config = make_config()
        result = assess_thermal_snapshot(config, make_state(config),
            make_snapshot(cooling_state="RESTRICTED"))
        self.assertEqual(result.overall_status, "WARNING")

    def test_unknown_cooling_state_is_indeterminate(self):
        config = make_config()
        result = assess_thermal_snapshot(config, make_state(config),
            make_snapshot(cooling_state="UNKNOWN"))
        self.assertEqual(result.overall_status, "INDETERMINATE")

    def test_non_finite_motor_utilization_is_rejected(self):
        config = make_config()
        result = assess_thermal_snapshot(config, make_state(config),
            make_snapshot(motor_model_utilization_pct=float("nan")))
        self.assertEqual(result.reason, "invalid_thermal_snapshot_numeric_value")

class TemperatureSensorTests(unittest.TestCase):
    def test_ptc_trip_switch_overrides_thermal_model_warning(self):
        config = make_config(sensor_type="PTC_SWITCH",
            sensor_coverage="THREE_PHASE", sensor_supported_by_drive=True)
        result = assess_thermal_snapshot(config, make_state(config),
            make_snapshot(motor_model_utilization_pct=30,
                          motor_sensor_state="TRIPPED"))
        self.assertEqual(result.motor_status, "TRIP")

    def test_ptc_switch_open_is_indeterminate(self):
        config = make_config(sensor_type="PTC_SWITCH",
            sensor_coverage="THREE_PHASE", sensor_supported_by_drive=True)
        result = assess_thermal_snapshot(config, make_state(config),
            make_snapshot(motor_sensor_state="OPEN"))
        self.assertEqual(result.reason, "ptc_switch_feedback_invalid_or_missing")

    def test_ptc_switch_cannot_be_treated_as_analog_temperature(self):
        config = make_config(sensor_type="PTC_SWITCH",
            sensor_coverage="THREE_PHASE", sensor_supported_by_drive=True)
        result = assess_thermal_snapshot(config, make_state(config),
            make_snapshot(motor_sensor_state="NORMAL",
                          motor_sensor_temperature_c=125.0))
        self.assertEqual(result.reason,
                         "ptc_switch_is_not_analog_temperature_measurement")

    def test_analog_sensor_over_temperature_reports_motor_trip(self):
        config = make_config(sensor_type="PT1000",
            sensor_coverage="WINDING", sensor_supported_by_drive=True,
            sensor_trip_temperature_c=140.0)
        result = assess_thermal_snapshot(config, make_state(config),
            make_snapshot(motor_sensor_state="NORMAL",
                          motor_sensor_temperature_c=145.0))
        self.assertEqual(result.motor_status, "TRIP")

    def test_single_winding_sensor_coverage_is_not_silently_promoted(self):
        config = make_config(sensor_type="KTY",
            sensor_coverage="ONE_WINDING", sensor_supported_by_drive=True,
            sensor_trip_temperature_c=140.0)
        result = assess_thermal_snapshot(config, make_state(config),
            make_snapshot(motor_sensor_state="NORMAL",
                          motor_sensor_temperature_c=80.0))
        self.assertEqual(result.sensor_coverage, "ONE_WINDING")
        self.assertEqual(result.motor_status, "NORMAL")

    def test_analog_sensor_open_circuit_is_not_normal(self):
        config = make_config(sensor_type="PT100",
            sensor_coverage="WINDING", sensor_supported_by_drive=True,
            sensor_trip_temperature_c=140.0)
        result = assess_thermal_snapshot(config, make_state(config),
            make_snapshot(motor_sensor_state="OPEN",
                          motor_sensor_temperature_c=25.0))
        self.assertEqual(result.reason, "analog_motor_sensor_feedback_invalid")

    def test_ptc_short_circuit_is_indeterminate(self):
        config = make_config(sensor_type="PTC_SWITCH",
            sensor_coverage="THREE_PHASE", sensor_supported_by_drive=True)
        result = assess_thermal_snapshot(config, make_state(config),
            make_snapshot(motor_sensor_state="SHORT"))
        self.assertEqual(result.reason, "ptc_switch_feedback_invalid_or_missing")

    def test_motor_warning_threshold_is_inclusive(self):
        config = make_config(warning_limit_pct=80.0, trip_limit_pct=100.0)
        result = assess_thermal_snapshot(config, make_state(config),
            make_snapshot(motor_model_utilization_pct=80.0))
        self.assertEqual(result.motor_status, "WARNING")

    def test_drive_warning_threshold_is_inclusive(self):
        config = make_config(drive_warning_limit_pct=75.0,
                             drive_trip_limit_pct=100.0)
        result = assess_thermal_snapshot(config, make_state(config),
            make_snapshot(drive_thermal_utilization_pct=75.0))
        self.assertEqual(result.drive_status, "WARNING")

    def test_unexpected_sensor_data_without_sensor_config_is_rejected(self):
        config = make_config()
        result = assess_thermal_snapshot(config, make_state(config),
            make_snapshot(motor_sensor_state="NORMAL"))
        self.assertEqual(result.reason,
                         "unexpected_sensor_data_without_configured_sensor")

if __name__ == "__main__":
    unittest.main()
