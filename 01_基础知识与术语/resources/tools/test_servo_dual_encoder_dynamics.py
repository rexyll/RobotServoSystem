import math
import unittest

from servo_dual_encoder_dynamics import (
    AlignedEncoderPair,
    analyze_dual_encoder_dynamics,
)


class DualEncoderDynamicResidualTests(unittest.TestCase):
    def setUp(self):
        self.samples = (
            AlignedEncoderPair(0, 0.0, 0.0),
            AlignedEncoderPair(1_000_000_000, 10.0, 1.0),
            AlignedEncoderPair(2_000_000_000, 20.0, 2.0),
            AlignedEncoderPair(3_000_000_000, 30.0, 3.0),
        )

    def assess(self, **overrides):
        args = dict(
            samples=self.samples,
            reference_clock_id="clock-axis-1",
            alignment_id="alignment-v3",
            angle_unit="rad",
            coordinate_frame_id="joint-1-output",
            gear_ratio_motor_per_load=10.0,
            direction_sign=1,
            zero_offset=0.0,
            position_residual_limit=0.01,
            velocity_residual_limit=0.01,
            acceleration_residual_limit=0.01,
            velocity_direction_deadband=0.001,
        )
        args.update(overrides)
        return analyze_dual_encoder_dynamics(**args)

    def test_ideal_constant_speed_sequence_is_consistent(self):
        result = self.assess()
        self.assertTrue(result.accepted)
        self.assertEqual(result.status, "WITHIN_DECLARED_DYNAMIC_CONSISTENCY_BOUNDS")
        self.assertEqual(result.position_residuals, (0.0, 0.0, 0.0, 0.0))
        self.assertEqual(result.velocity_residuals, (0.0, 0.0, 0.0))
        self.assertEqual(result.acceleration_residuals, (0.0, 0.0))

    def test_constant_position_offset_only_affects_position_residual(self):
        samples = tuple(
            AlignedEncoderPair(s.timestamp_ns, s.motor_position, s.load_position + 0.2)
            for s in self.samples
        )
        result = self.assess(samples=samples, position_residual_limit=0.25)
        self.assertAlmostEqual(result.max_abs_position_residual, 0.2)
        self.assertAlmostEqual(result.max_abs_velocity_residual, 0.0)
        self.assertAlmostEqual(result.max_abs_acceleration_residual, 0.0)

    def test_linear_position_residual_produces_velocity_residual(self):
        samples = tuple(
            AlignedEncoderPair(s.timestamp_ns, s.motor_position,
                               s.load_position + index * 0.1)
            for index, s in enumerate(self.samples)
        )
        result = self.assess(samples=samples, position_residual_limit=1.0,
                             velocity_residual_limit=0.11)
        for value in result.velocity_residuals:
            self.assertAlmostEqual(value, 0.1)
        self.assertAlmostEqual(result.max_abs_acceleration_residual, 0.0)

    def test_changing_velocity_residual_produces_acceleration_residual(self):
        residuals = (0.0, 0.0, 0.2, 0.6)
        samples = tuple(
            AlignedEncoderPair(s.timestamp_ns, s.motor_position,
                               s.load_position + residuals[index])
            for index, s in enumerate(self.samples)
        )
        result = self.assess(samples=samples, position_residual_limit=1.0,
                             velocity_residual_limit=1.0,
                             acceleration_residual_limit=0.21)
        self.assertAlmostEqual(result.velocity_residuals[0], 0.0)
        self.assertAlmostEqual(result.velocity_residuals[1], 0.2)
        self.assertAlmostEqual(result.velocity_residuals[2], 0.4)
        self.assertAlmostEqual(result.acceleration_residuals[0], 0.2)
        self.assertAlmostEqual(result.acceleration_residuals[1], 0.2)

    def test_actual_nonuniform_timestamp_intervals_are_used(self):
        samples = (
            AlignedEncoderPair(0, 0.0, 0.0),
            AlignedEncoderPair(500_000_000, 5.0, 0.5),
            AlignedEncoderPair(2_000_000_000, 20.0, 2.0),
        )
        result = self.assess(samples=samples)
        self.assertEqual(result.velocity_residuals, (0.0, 0.0))
        self.assertEqual(result.acceleration_residuals, (0.0,))

    def test_negative_direction_sign_is_supported(self):
        samples = (
            AlignedEncoderPair(0, 0.0, 0.0),
            AlignedEncoderPair(1_000_000_000, 10.0, -1.0),
            AlignedEncoderPair(2_000_000_000, 20.0, -2.0),
        )
        result = self.assess(samples=samples, direction_sign=-1)
        self.assertTrue(result.accepted)
        self.assertEqual(result.position_residuals, (0.0, 0.0, 0.0))

    def test_velocity_residual_budget_exceeded(self):
        samples = (
            AlignedEncoderPair(0, 0.0, 0.0),
            AlignedEncoderPair(1_000_000_000, 10.0, 1.2),
            AlignedEncoderPair(2_000_000_000, 20.0, 2.4),
        )
        result = self.assess(samples=samples, position_residual_limit=1.0,
                             velocity_residual_limit=0.1)
        self.assertFalse(result.accepted)
        self.assertIn("velocity_residual_budget_exceeded", result.violations)

    def test_position_and_velocity_violations_are_reported_separately(self):
        samples = (
            AlignedEncoderPair(0, 0.0, 0.2),
            AlignedEncoderPair(1_000_000_000, 10.0, 1.4),
            AlignedEncoderPair(2_000_000_000, 20.0, 2.6),
        )
        result = self.assess(samples=samples, position_residual_limit=0.1,
                             velocity_residual_limit=0.1)
        self.assertIn("position_residual_budget_exceeded", result.violations)
        self.assertIn("velocity_residual_budget_exceeded", result.violations)

    def test_rms_metrics_are_descriptive_aggregates(self):
        samples = (
            AlignedEncoderPair(0, 0.0, 0.0),
            AlignedEncoderPair(1_000_000_000, 10.0, 1.1),
            AlignedEncoderPair(2_000_000_000, 20.0, 2.1),
        )
        result = self.assess(samples=samples, position_residual_limit=1.0)
        expected = math.sqrt((0.0**2 + 0.1**2 + 0.1**2) / 3.0)
        self.assertAlmostEqual(result.position_residual_rms, expected)

    def test_gear_ratio_and_zero_offset_are_applied_to_whole_sequence(self):
        samples = (
            AlignedEncoderPair(0, 0.0, 0.25),
            AlignedEncoderPair(1_000_000_000, 100.0, 10.25),
            AlignedEncoderPair(2_000_000_000, 200.0, 20.25),
        )
        result = self.assess(samples=samples, zero_offset=0.25)
        self.assertEqual(result.position_residuals, (0.0, 0.0, 0.0))

    def test_acceleration_residual_budget_exceeded(self):
        residuals = (0.0, 0.0, 0.2, 0.8)
        samples = tuple(
            AlignedEncoderPair(
                sample.timestamp_ns,
                sample.motor_position,
                sample.load_position + residuals[index],
            )
            for index, sample in enumerate(self.samples)
        )
        result = self.assess(
            samples=samples,
            position_residual_limit=1.0,
            velocity_residual_limit=1.0,
            acceleration_residual_limit=0.1,
        )
        self.assertFalse(result.accepted)
        self.assertIn("acceleration_residual_budget_exceeded", result.violations)

    def test_reversal_indices_are_detected_from_motor_derived_velocity(self):
        samples = (
            AlignedEncoderPair(0, 0.0, 0.0),
            AlignedEncoderPair(1_000_000_000, 10.0, 1.0),
            AlignedEncoderPair(2_000_000_000, 5.0, 0.5),
            AlignedEncoderPair(3_000_000_000, -5.0, -0.5),
        )
        result = self.assess(samples=samples)
        self.assertEqual(result.reversal_sample_indices, (2,))
        self.assertAlmostEqual(result.reversal_position_residual_abs_max, 0.0)

    def test_reversal_residual_peak_is_reported_without_cause_attribution(self):
        samples = (
            AlignedEncoderPair(0, 0.0, 0.0),
            AlignedEncoderPair(1_000_000_000, 10.0, 1.0),
            AlignedEncoderPair(2_000_000_000, 5.0, 0.8),
            AlignedEncoderPair(3_000_000_000, -5.0, -0.5),
        )
        result = self.assess(samples=samples, position_residual_limit=1.0)
        self.assertEqual(result.reversal_sample_indices, (2,))
        self.assertAlmostEqual(result.reversal_position_residual_abs_max, 0.3)
        self.assertFalse(result.fault_cause_identified)

    def test_zero_velocity_deadband_suppresses_small_motion_sign(self):
        samples = (
            AlignedEncoderPair(0, 0.0, 0.0),
            AlignedEncoderPair(1_000_000_000, 0.001, 0.0001),
            AlignedEncoderPair(2_000_000_000, -10.0, -1.0),
        )
        result = self.assess(samples=samples, velocity_direction_deadband=0.01)
        self.assertEqual(result.reversal_sample_indices, ())

    def test_feedback_switch_is_never_recommended(self):
        self.assertFalse(self.assess().feedback_switch_recommended)

    def test_alignment_metadata_is_returned(self):
        result = self.assess()
        self.assertEqual(result.reference_clock_id, "clock-axis-1")
        self.assertEqual(result.alignment_id, "alignment-v3")
        self.assertEqual(result.coordinate_frame_id, "joint-1-output")


class DualEncoderDynamicInputValidationTests(unittest.TestCase):
    def base(self):
        return dict(
            samples=(
                AlignedEncoderPair(0, 0.0, 0.0),
                AlignedEncoderPair(1_000_000_000, 10.0, 1.0),
                AlignedEncoderPair(2_000_000_000, 20.0, 2.0),
            ),
            reference_clock_id="clock-A",
            alignment_id="alignment-A",
            angle_unit="rad",
            coordinate_frame_id="joint-A",
            gear_ratio_motor_per_load=10.0,
            direction_sign=1,
            zero_offset=0.0,
            position_residual_limit=0.1,
            velocity_residual_limit=0.1,
            acceleration_residual_limit=0.1,
            velocity_direction_deadband=0.001,
        )

    def assess(self, **overrides):
        args = self.base()
        args.update(overrides)
        return analyze_dual_encoder_dynamics(**args)

    def test_fewer_than_three_samples_rejected(self):
        self.assertEqual(self.assess(samples=self.base()["samples"][:2]).reason,
                         "at_least_three_aligned_samples_required")

    def test_non_container_samples_rejected(self):
        self.assertEqual(self.assess(samples="bad").reason,
                         "at_least_three_aligned_samples_required")

    def test_invalid_sample_type_rejected(self):
        self.assertEqual(self.assess(samples=(self.base()["samples"][0], "bad",
                                              self.base()["samples"][2])).reason,
                         "invalid_aligned_sample_type")

    def test_duplicate_timestamps_rejected(self):
        samples = (
            AlignedEncoderPair(0, 0.0, 0.0),
            AlignedEncoderPair(0, 10.0, 1.0),
            AlignedEncoderPair(2_000_000_000, 20.0, 2.0),
        )
        self.assertEqual(self.assess(samples=samples).reason,
                         "sample_timestamps_not_strictly_increasing")

    def test_boolean_timestamp_rejected(self):
        samples = (
            AlignedEncoderPair(True, 0.0, 0.0),
            AlignedEncoderPair(1_000_000_000, 10.0, 1.0),
            AlignedEncoderPair(2_000_000_000, 20.0, 2.0),
        )
        self.assertEqual(self.assess(samples=samples).reason,
                         "invalid_sample_timestamp")

    def test_nan_motor_position_rejected(self):
        samples = (
            AlignedEncoderPair(0, 0.0, 0.0),
            AlignedEncoderPair(1_000_000_000, math.nan, 1.0),
            AlignedEncoderPair(2_000_000_000, 20.0, 2.0),
        )
        self.assertEqual(self.assess(samples=samples).reason,
                         "invalid_motor_position")

    def test_infinite_load_position_rejected(self):
        samples = (
            AlignedEncoderPair(0, 0.0, 0.0),
            AlignedEncoderPair(1_000_000_000, 10.0, math.inf),
            AlignedEncoderPair(2_000_000_000, 20.0, 2.0),
        )
        self.assertEqual(self.assess(samples=samples).reason,
                         "invalid_load_position")

    def test_zero_gear_ratio_rejected(self):
        self.assertEqual(self.assess(gear_ratio_motor_per_load=0).reason,
                         "invalid_gear_ratio")

    def test_boolean_direction_sign_rejected(self):
        self.assertEqual(self.assess(direction_sign=True).reason,
                         "invalid_direction_sign")

    def test_negative_threshold_rejected(self):
        self.assertEqual(self.assess(position_residual_limit=-1.0).reason,
                         "invalid_position_residual_limit")

    def test_empty_alignment_id_rejected(self):
        self.assertEqual(self.assess(alignment_id=" ").reason,
                         "invalid_alignment_id")

    def test_empty_reference_clock_rejected(self):
        self.assertEqual(self.assess(reference_clock_id="").reason,
                         "invalid_reference_clock_id")


if __name__ == "__main__":
    unittest.main()
