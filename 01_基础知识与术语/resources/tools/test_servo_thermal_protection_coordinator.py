import unittest

from servo_thermal_protection_coordinator import (
    assess_thermal_protection,
    initialize_protection_state,
    make_config,
    make_sample,
    make_state,
    validate_policy,
)

class ThermalProtectionPolicyTests(unittest.TestCase):
    def test_default_policy_is_valid(self):
        self.assertEqual(validate_policy(make_config()),
                         (True, "thermal_protection_policy_valid"))

    def test_motor_recovery_threshold_must_be_below_warning(self):
        self.assertEqual(validate_policy(make_config(motor_recovery_pct=80.0))[1],
                         "invalid_motor_warning_trip_recovery_order")

    def test_drive_trip_must_be_above_warning(self):
        self.assertEqual(validate_policy(make_config(drive_trip_pct=80.0))[1],
                         "invalid_drive_warning_trip_recovery_order")

    def test_non_finite_threshold_is_rejected(self):
        self.assertEqual(validate_policy(make_config(motor_trip_pct=float("nan")))[1],
                         "non_finite_thermal_policy_threshold")

    def test_recovery_dwell_must_be_positive(self):
        self.assertEqual(validate_policy(make_config(recovery_dwell_s=0.0))[1],
                         "invalid_recovery_dwell")

    def test_recovery_metadata_without_trip_latch_is_rejected(self):
        ok, reason, state = initialize_protection_state(
            make_config(), operation_epoch="epoch-1", last_sequence=10,
            last_sample_window_id="window-10", trip_latched=False,
            fault_acknowledged=True, recovery_elapsed_s=0.0)
        self.assertFalse(ok)
        self.assertIsNone(state)
        self.assertEqual(reason, "recovery_metadata_without_latched_trip")

    def test_invalid_initial_recovery_duration_is_rejected(self):
        self.assertEqual(initialize_protection_state(
            make_config(), operation_epoch="epoch-1", last_sequence=10,
            last_sample_window_id="window-10", recovery_elapsed_s=-1.0)[1],
            "invalid_recovery_elapsed_time")

class NormalWarningAndDeratingTests(unittest.TestCase):
    def test_normal_thermal_state(self):
        result = assess_thermal_protection(make_config(), make_state(make_config()),
                                           make_sample())
        self.assertEqual(result.status, "NORMAL")
        self.assertEqual(result.effective_current_scale, 1.0)
        self.assertFalse(result.trip_latched)

    def test_motor_warning_is_reported_separately(self):
        config = make_config(motor_warning_pct=75.0)
        result = assess_thermal_protection(config, make_state(config),
            make_sample(motor_utilization_pct=75.0))
        self.assertEqual(result.status, "WARNING")
        self.assertEqual(result.motor_status, "WARNING")
        self.assertEqual(result.drive_status, "NORMAL")

    def test_drive_warning_is_reported_separately(self):
        config = make_config(drive_warning_pct=70.0, drive_recovery_pct=60.0)
        result = assess_thermal_protection(config, make_state(config),
            make_sample(drive_utilization_pct=75.0))
        self.assertEqual(result.status, "WARNING")
        self.assertEqual(result.motor_status, "NORMAL")
        self.assertEqual(result.drive_status, "WARNING")

    def test_warning_does_not_infer_a_current_limit(self):
        config = make_config(motor_warning_pct=75.0)
        result = assess_thermal_protection(config, make_state(config),
            make_sample(motor_utilization_pct=78.0))
        self.assertEqual(result.status, "WARNING")
        self.assertEqual(result.effective_current_scale, 1.0)

    def test_motor_oem_derating_profile_is_applied_as_explicit_input(self):
        config = make_config()
        result = assess_thermal_protection(config, make_state(config),
            make_sample(motor_current_scale_from_oem_profile=0.75))
        self.assertEqual(result.status, "DERATED")
        self.assertEqual(result.effective_current_scale, 0.75)

    def test_drive_derating_and_motor_derating_use_minimum(self):
        config = make_config()
        result = assess_thermal_protection(config, make_state(config),
            make_sample(motor_current_scale_from_oem_profile=0.8,
                        drive_current_scale_from_oem_profile=0.6))
        self.assertEqual(result.status, "DERATED")
        self.assertEqual(result.effective_current_scale, 0.6)

    def test_restricted_cooling_requires_an_explicit_oem_derating_profile(self):
        config = make_config()
        result = assess_thermal_protection(config, make_state(config),
            make_sample(cooling_state="RESTRICTED"))
        self.assertFalse(result.accepted)
        self.assertEqual(result.reason,
                         "cooling_restriction_without_oem_derating_profile")

    def test_restricted_cooling_with_oem_derating_is_derated(self):
        config = make_config()
        result = assess_thermal_protection(config, make_state(config),
            make_sample(cooling_state="RESTRICTED",
                        drive_current_scale_from_oem_profile=0.7))
        self.assertEqual(result.status, "DERATED")
        self.assertEqual(result.effective_current_scale, 0.7)

    def test_oem_profile_can_request_zero_current_scale(self):
        config = make_config()
        result = assess_thermal_protection(config, make_state(config),
            make_sample(motor_current_scale_from_oem_profile=0.0))
        self.assertTrue(result.accepted)
        self.assertEqual(result.status, "DERATED")
        self.assertEqual(result.effective_current_scale, 0.0)

    def test_oem_derating_scale_above_one_is_rejected(self):
        config = make_config()
        result = assess_thermal_protection(config, make_state(config),
            make_sample(motor_current_scale_from_oem_profile=1.1))
        self.assertEqual(result.reason, "invalid_oem_derating_profile_scale")

class TripAndLatchTests(unittest.TestCase):
    def test_motor_thermal_trip_latches(self):
        config = make_config()
        result = assess_thermal_protection(config, make_state(config),
            make_sample(motor_utilization_pct=100.0))
        self.assertEqual(result.status, "TRIPPED_LATCHED")
        self.assertTrue(result.trip_latched)
        self.assertFalse(result.fault_acknowledged)

    def test_drive_thermal_trip_latches(self):
        config = make_config()
        result = assess_thermal_protection(config, make_state(config),
            make_sample(drive_utilization_pct=100.0))
        self.assertEqual(result.status, "TRIPPED_LATCHED")
        self.assertEqual(result.drive_status, "TRIP")

    def test_drive_hardware_trip_input_latches(self):
        config = make_config()
        result = assess_thermal_protection(config, make_state(config),
            make_sample(drive_trip_active=True))
        self.assertEqual(result.status, "TRIPPED_LATCHED")

    def test_motor_sensor_trip_latches(self):
        config = make_config(motor_sensor_required=True)
        result = assess_thermal_protection(config, make_state(config),
            make_sample(motor_sensor_state="TRIPPED"))
        self.assertEqual(result.status, "TRIPPED_LATCHED")
        self.assertEqual(result.motor_status, "TRIP")

    def test_required_sensor_absence_is_indeterminate(self):
        config = make_config(motor_sensor_required=True)
        result = assess_thermal_protection(config, make_state(config),
            make_sample(motor_sensor_state="NOT_PRESENT"))
        self.assertEqual(result.status, "INDETERMINATE")
        self.assertEqual(result.reason, "required_motor_sensor_unavailable")

    def test_sensor_open_is_not_interpreted_as_normal(self):
        config = make_config()
        result = assess_thermal_protection(config, make_state(config),
            make_sample(motor_sensor_state="OPEN"))
        self.assertEqual(result.reason, "motor_sensor_feedback_invalid")

    def test_trip_latch_is_preserved_when_sample_becomes_invalid(self):
        config = make_config()
        state = make_state(config, trip_latched=True)
        result = assess_thermal_protection(config, state,
            make_sample(motor_sensor_state="OPEN"))
        self.assertEqual(result.status, "INDETERMINATE")
        self.assertTrue(result.trip_latched)
        self.assertIsNone(result.next_state)

class CooldownAndResetTests(unittest.TestCase):
    def test_cooling_recovery_accumulates_dwell_time(self):
        config = make_config(recovery_dwell_s=30.0)
        state = make_state(config, trip_latched=True)
        result = assess_thermal_protection(config, state,
            make_sample(duration_s=10.0, motor_utilization_pct=60.0,
                        drive_utilization_pct=60.0))
        self.assertEqual(result.status, "COOLING_RECOVERY")
        self.assertEqual(result.recovery_elapsed_s, 10.0)
        self.assertTrue(result.trip_latched)

    def test_acknowledgement_alone_does_not_clear_trip(self):
        config = make_config(recovery_dwell_s=30.0)
        state = make_state(config, trip_latched=True)
        result = assess_thermal_protection(config, state,
            make_sample(acknowledge_fault=True,
                        motor_utilization_pct=90.0))
        self.assertEqual(result.status, "TRIPPED_LATCHED")
        self.assertTrue(result.fault_acknowledged)
        self.assertTrue(result.trip_latched)

    def test_cooldown_without_acknowledgement_is_not_reset_eligible(self):
        config = make_config(recovery_dwell_s=10.0)
        state = make_state(config, trip_latched=True)
        result = assess_thermal_protection(config, state,
            make_sample(duration_s=10.0, motor_utilization_pct=60.0,
                        drive_utilization_pct=60.0))
        self.assertEqual(result.status, "COOLING_RECOVERY")
        self.assertFalse(result.reset_request_permitted)

    def test_acknowledged_and_cooled_trip_becomes_reset_eligible(self):
        config = make_config(recovery_dwell_s=10.0)
        state = make_state(config, trip_latched=True)
        result = assess_thermal_protection(config, state,
            make_sample(duration_s=10.0, motor_utilization_pct=60.0,
                        drive_utilization_pct=60.0, acknowledge_fault=True))
        self.assertEqual(result.status, "RESET_ELIGIBLE")
        self.assertTrue(result.reset_request_permitted)
        self.assertTrue(result.trip_latched)

    def test_reset_completion_feedback_without_prerequisites_does_not_clear_trip(self):
        config = make_config(recovery_dwell_s=30.0)
        state = make_state(config, trip_latched=True)
        result = assess_thermal_protection(config, state,
            make_sample(reset_completed_feedback=True,
                        motor_utilization_pct=60.0,
                        drive_utilization_pct=60.0))
        self.assertEqual(result.status, "TRIPPED_LATCHED")
        self.assertTrue(result.trip_latched)
        self.assertFalse(result.reset_request_permitted)

    def test_external_reset_completion_feedback_clears_model_latch_only_after_eligibility(self):
        config = make_config(recovery_dwell_s=30.0)
        state = make_state(config, trip_latched=True,
                           fault_acknowledged=True, recovery_elapsed_s=29.0)
        result = assess_thermal_protection(config, state,
            make_sample(duration_s=1.0, motor_utilization_pct=60.0,
                        drive_utilization_pct=60.0,
                        acknowledge_fault=True,
                        reset_completed_feedback=True))
        self.assertEqual(result.status, "NORMAL")
        self.assertFalse(result.trip_latched)
        self.assertEqual(result.reason,
                         "external_reset_completion_feedback_confirmed")

    def test_recovery_dwell_resets_when_temperature_rises(self):
        config = make_config(recovery_dwell_s=30.0)
        state = make_state(config, trip_latched=True,
                           recovery_elapsed_s=20.0)
        result = assess_thermal_protection(config, state,
            make_sample(duration_s=2.0, motor_utilization_pct=90.0,
                        drive_utilization_pct=60.0))
        self.assertEqual(result.status, "TRIPPED_LATCHED")
        self.assertEqual(result.recovery_elapsed_s, 0.0)

    def test_recovery_dwell_resets_when_cooling_is_restricted(self):
        config = make_config(recovery_dwell_s=30.0)
        state = make_state(config, trip_latched=True,
                           recovery_elapsed_s=20.0)
        result = assess_thermal_protection(config, state,
            make_sample(duration_s=2.0, motor_utilization_pct=60.0,
                        drive_utilization_pct=60.0,
                        cooling_state="RESTRICTED",
                        motor_current_scale_from_oem_profile=0.8))
        self.assertEqual(result.status, "TRIPPED_LATCHED")
        self.assertEqual(result.recovery_elapsed_s, 0.0)

class ContinuityAndIdentityTests(unittest.TestCase):
    def test_successive_samples_advance_state(self):
        config = make_config()
        state = make_state(config)
        first = assess_thermal_protection(config, state, make_sample())
        self.assertTrue(first.accepted)
        second = assess_thermal_protection(config, first.next_state,
            make_sample(sequence=12, sample_window_id="window-12"))
        self.assertTrue(second.accepted)
        self.assertEqual(second.next_state.last_sequence, 12)

    def test_old_operation_epoch_preserves_trip_latch(self):
        config = make_config()
        state = make_state(config, trip_latched=True)
        result = assess_thermal_protection(config, state,
            make_sample(operation_epoch="old-epoch"))
        self.assertEqual(result.reason,
                         "operation_epoch_mismatch_preserve_latched_state")
        self.assertTrue(result.trip_latched)
        self.assertIsNone(result.next_state)

    def test_sequence_gap_is_rejected(self):
        config = make_config()
        result = assess_thermal_protection(config, make_state(config),
            make_sample(sequence=12))
        self.assertEqual(result.reason, "thermal_sequence_gap_or_regression")

    def test_non_boolean_event_flags_are_rejected(self):
        config = make_config()
        result = assess_thermal_protection(config, make_state(config),
            make_sample(drive_trip_active="false"))
        self.assertEqual(result.status, "INDETERMINATE")
        self.assertEqual(result.reason,
                         "invalid_thermal_protection_event_flag_type")

    def test_policy_revision_mismatch_is_rejected(self):
        config = make_config()
        result = assess_thermal_protection(config, make_state(config),
            make_sample(policy_revision="policy-r2"))
        self.assertEqual(result.reason, "thermal_policy_revision_mismatch")

    def test_motor_drive_identity_mismatch_is_rejected(self):
        config = make_config()
        result = assess_thermal_protection(config, make_state(config),
            make_sample(drive_id="drive-B"))
        self.assertEqual(result.reason, "drive_identity_mismatch")

if __name__ == "__main__":
    unittest.main()
