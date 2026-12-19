import unittest

from servo_motor_gearbox_envelope import (
    MotorTorquePoint,
    assess_motor_gearbox_trajectory,
    make_gearbox,
    make_motor,
    make_segment,
    validate_gearbox_envelope,
    validate_motor_envelope,
)

class MotorEnvelopeValidationTests(unittest.TestCase):
    def test_default_motor_envelope_is_valid(self):
        self.assertEqual(validate_motor_envelope(make_motor()),
                         (True, "motor_envelope_valid"))

    def test_empty_motor_curve_is_rejected(self):
        self.assertEqual(validate_motor_envelope(
            make_motor(torque_speed_points=()))[1],
            "missing_motor_envelope_identity_or_points")

    def test_motor_curve_speeds_must_increase_strictly(self):
        points = (MotorTorquePoint(0, 10, 15),
                  MotorTorquePoint(1000, 8, 12),
                  MotorTorquePoint(1000, 5, 10))
        self.assertEqual(validate_motor_envelope(
            make_motor(torque_speed_points=points))[1],
            "motor_speed_points_not_strictly_increasing")

    def test_intermittent_torque_must_not_be_below_continuous(self):
        points = (MotorTorquePoint(0, 10, 9),
                  MotorTorquePoint(1000, 5, 8))
        self.assertEqual(validate_motor_envelope(
            make_motor(torque_speed_points=points))[1],
            "intermittent_torque_below_continuous_torque")

    def test_motor_curve_non_finite_values_are_rejected(self):
        points = (MotorTorquePoint(0, 10, 20),
                  MotorTorquePoint(1000, float("nan"), 15))
        self.assertEqual(validate_motor_envelope(
            make_motor(torque_speed_points=points))[1],
            "non_finite_motor_torque_speed_point")

    def test_negative_intermediate_point_is_rejected(self):
        points = (MotorTorquePoint(0, 10, 20),
                  MotorTorquePoint(1000, -1, 15))
        self.assertEqual(validate_motor_envelope(
            make_motor(torque_speed_points=points))[1],
            "negative_motor_torque_speed_point")

    def test_invalid_intermittent_time_budget_is_rejected(self):
        self.assertEqual(validate_motor_envelope(
            make_motor(max_intermittent_time_per_cycle_s=0))[1],
            "invalid_motor_intermittent_time_budget")

class GearboxEnvelopeValidationTests(unittest.TestCase):
    def test_default_gearbox_envelope_is_valid(self):
        self.assertEqual(validate_gearbox_envelope(make_gearbox()),
                         (True, "gearbox_envelope_valid"))

    def test_non_positive_ratio_is_rejected(self):
        self.assertEqual(validate_gearbox_envelope(
            make_gearbox(ratio=0))[1],
            "invalid_gear_ratio_or_speed_limit")

    def test_efficiency_above_one_is_rejected(self):
        self.assertEqual(validate_gearbox_envelope(
            make_gearbox(efficiency_motor_to_load=1.1))[1],
            "invalid_motor_to_load_efficiency")

    def test_efficiency_must_be_positive(self):
        self.assertEqual(validate_gearbox_envelope(
            make_gearbox(efficiency_load_to_motor=0))[1],
            "invalid_load_to_motor_efficiency")

    def test_non_finite_rating_is_rejected(self):
        self.assertEqual(validate_gearbox_envelope(
            make_gearbox(momentary_peak_output_torque_nm=float("inf")))[1],
            "non_finite_gearbox_rating")

    def test_repeated_peak_must_not_exceed_momentary_peak(self):
        self.assertEqual(validate_gearbox_envelope(
            make_gearbox(repeated_peak_output_torque_nm=180,
                         momentary_peak_output_torque_nm=160))[1],
            "repeated_peak_exceeds_momentary_peak")

    def test_average_torque_metric_must_be_explicit(self):
        self.assertEqual(validate_gearbox_envelope(
            make_gearbox(average_torque_metric="UNKNOWN"))[1],
            "unknown_average_torque_metric")

class ContinuousEnvelopeTests(unittest.TestCase):
    def test_default_continuous_trajectory_is_accepted(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(), (make_segment(),))
        self.assertTrue(result.accepted)
        self.assertEqual(result.status, "CONTINUOUS_ENVELOPE")
        self.assertEqual(result.maximum_gearbox_output_torque_nm, 45.0)

    def test_motor_curve_interpolation_uses_speed(self):
        motor = make_motor()
        result = assess_motor_gearbox_trajectory(
            motor, make_gearbox(average_output_torque_limit_nm=70.0),
            (make_segment(motor_speed_rpm=1500.0, motor_torque_nm=7.5),))
        self.assertTrue(result.accepted)
        self.assertAlmostEqual(
            result.segment_assessments[0].motor_continuous_limit_nm, 7.5)

    def test_motor_speed_outside_curve_is_rejected(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(max_input_speed_rpm=4000.0,
                               max_average_input_speed_rpm=3500.0),
            (make_segment(motor_speed_rpm=3200.0),))
        self.assertEqual(result.status, "OUTSIDE_MOTOR_CURVE")

    def test_continuous_motor_torque_above_curve_is_rejected(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(),
            (make_segment(motor_torque_nm=10.0, peak_class="CONTINUOUS"),))
        self.assertEqual(result.status, "OUTSIDE_COMBINED_ENVELOPE")
        self.assertEqual(result.reason,
                         "intermittent_motor_torque_marked_as_continuous_duty")

    def test_intermittent_motor_zone_requires_explicit_time_budget(self):
        motor = make_motor(max_intermittent_time_per_cycle_s=None)
        result = assess_motor_gearbox_trajectory(
            motor, make_gearbox(),
            (make_segment(motor_torque_nm=12.0,
                          peak_class="REPEATED_PEAK"),))
        self.assertEqual(result.reason, "motor_intermittent_time_budget_missing")

    def test_intermittent_motor_zone_within_time_budget_is_accepted(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(average_output_torque_limit_nm=120.0),
            (make_segment(motor_torque_nm=12.0, peak_class="REPEATED_PEAK"),))
        self.assertTrue(result.accepted)
        self.assertEqual(result.status, "INTERMITTENT_PROFILE_USED")
        self.assertEqual(result.motor_intermittent_time_s, 2.0)

    def test_intermittent_motor_time_budget_is_enforced(self):
        segments = (
            make_segment(motor_torque_nm=12.0, peak_class="REPEATED_PEAK",
                         duration_s=3.0),
            make_segment(motor_torque_nm=12.0, peak_class="REPEATED_PEAK",
                         duration_s=3.0, sequence=2,
                         sample_window_id="cycle-1"),
        )
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(average_output_torque_limit_nm=120.0),
            segments)
        self.assertEqual(result.status, "OUTSIDE_MOTOR_INTERMITTENT_BUDGET")

class GearboxTorqueLimitTests(unittest.TestCase):
    def test_continuous_output_torque_limit_is_checked(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(rated_output_torque_nm=40.0),
            (make_segment(),))
        self.assertEqual(result.reason, "gearbox_peak_class_torque_limit_exceeded")

    def test_repeated_peak_limit_is_checked(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(repeated_peak_output_torque_nm=100.0),
            (make_segment(motor_torque_nm=12.0,
                          peak_class="REPEATED_PEAK"),))
        self.assertEqual(result.reason, "gearbox_peak_class_torque_limit_exceeded")

    def test_momentary_peak_limit_is_checked(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(repeated_peak_output_torque_nm=90.0,
                                       momentary_peak_output_torque_nm=100.0),
            (make_segment(motor_torque_nm=15.0,
                          peak_class="MOMENTARY_PEAK"),))
        self.assertEqual(result.reason, "gearbox_momentary_peak_torque_exceeded")

    def test_average_output_torque_limit_is_checked(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(average_output_torque_limit_nm=40.0),
            (make_segment(motor_torque_nm=5.0),))
        self.assertEqual(result.status, "OUTSIDE_GEARBOX_AVERAGE_TORQUE_LIMIT")

    def test_rms_equivalent_average_metric_is_used_only_when_configured(self):
        gearbox = make_gearbox(average_torque_metric="RMS_EQUIVALENT")
        segments = (
            make_segment(motor_torque_nm=2.0, duration_s=1.0),
            make_segment(motor_torque_nm=6.0, duration_s=1.0,
                         sequence=2, sample_window_id="cycle-1"),
        )
        result = assess_motor_gearbox_trajectory(
            make_motor(), gearbox, segments)
        expected_rms = ((18.0**2 + 54.0**2) / 2.0) ** 0.5
        self.assertAlmostEqual(result.average_gearbox_output_torque_nm,
                               expected_rms)

class PowerFlowAndSpeedTests(unittest.TestCase):
    def test_motor_to_load_efficiency_is_applied(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(efficiency_motor_to_load=0.8),
            (make_segment(),))
        self.assertEqual(result.maximum_gearbox_output_torque_nm, 40.0)

    def test_load_to_motor_backdrive_efficiency_is_applied_separately(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(efficiency_load_to_motor=0.8),
            (make_segment(power_flow="LOAD_TO_MOTOR"),))
        self.assertAlmostEqual(result.maximum_gearbox_output_torque_nm, 62.5)

    def test_instantaneous_gearbox_input_speed_limit_is_checked(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(max_input_speed_rpm=900.0),
            (make_segment(motor_speed_rpm=1000.0),))
        self.assertEqual(result.reason, "gearbox_max_input_speed_exceeded")

    def test_average_gearbox_input_speed_limit_is_checked(self):
        gearbox = make_gearbox(max_average_input_speed_rpm=1500.0)
        segments = (
            make_segment(motor_speed_rpm=1000.0, duration_s=1.0),
            make_segment(motor_speed_rpm=2200.0, duration_s=1.0,
                         sequence=2, sample_window_id="cycle-1"),
        )
        result = assess_motor_gearbox_trajectory(make_motor(), gearbox, segments)
        self.assertEqual(result.reason, "gearbox_average_input_speed_exceeded")

class TrajectoryIdentityTests(unittest.TestCase):
    def test_different_operation_epochs_are_rejected(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(),
            (make_segment(), make_segment(sequence=2, operation_epoch="epoch-2")))
        self.assertEqual(result.reason,
                         "mixed_asset_revision_epoch_or_sample_window")

    def test_different_sample_windows_are_rejected(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(),
            (make_segment(), make_segment(sequence=2, sample_window_id="cycle-2")))
        self.assertEqual(result.reason,
                         "mixed_asset_revision_epoch_or_sample_window")

    def test_motor_revision_mismatch_is_rejected(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(),
            (make_segment(motor_revision="motor-r0"),))
        self.assertEqual(result.reason, "motor_asset_or_revision_mismatch")

    def test_gearbox_revision_mismatch_is_rejected(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(),
            (make_segment(gearbox_revision="gear-r0"),))
        self.assertEqual(result.reason, "gearbox_asset_or_revision_mismatch")

    def test_sequence_gap_is_rejected(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(),
            (make_segment(), make_segment(sequence=3)))
        self.assertEqual(result.reason,
                         "trajectory_sequence_gap_or_regression")

    def test_missing_sample_window_is_rejected(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(),
            (make_segment(sample_window_id=""),))
        self.assertEqual(result.reason,
                         "missing_trajectory_identity_or_invalid_sequence")

    def test_unknown_peak_class_is_rejected(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(),
            (make_segment(peak_class="PEAK"),))
        self.assertEqual(result.reason, "unknown_peak_class")

    def test_unknown_power_flow_is_rejected(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(),
            (make_segment(power_flow="UNKNOWN"),))
        self.assertEqual(result.reason, "unknown_power_flow_direction")

    def test_negative_duration_is_rejected(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(),
            (make_segment(duration_s=-1),))
        self.assertEqual(result.reason,
                         "invalid_duration_speed_or_motor_torque")

    def test_non_finite_motor_torque_is_rejected(self):
        result = assess_motor_gearbox_trajectory(
            make_motor(), make_gearbox(),
            (make_segment(motor_torque_nm=float("nan")),))
        self.assertEqual(result.reason, "non_finite_trajectory_value")

if __name__ == "__main__":
    unittest.main()
