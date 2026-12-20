import math
import unittest

from servo_dual_encoder_consistency import assess_dual_encoder_consistency


class DualEncoderConsistencyTests(unittest.TestCase):
    def assess(self, **overrides):
        args = dict(
            motor_encoder_id="motor-enc-1",
            load_encoder_id="load-enc-1",
            reference_clock_id="axis-clock-domain-A",
            motor_alignment_id="alignment-rev-7",
            load_alignment_id="alignment-rev-7",
            motor_timestamp_ns=5_000_000,
            load_timestamp_ns=5_000_000,
            expected_aligned_timestamp_ns=5_000_000,
            motor_angle_unit="rad",
            load_angle_unit="rad",
            coordinate_frame_id="joint-1-output-frame",
            motor_position=100.0,
            load_position=2.0,
            gear_ratio_motor_per_load=50.0,
            direction_sign=1,
            zero_offset=0.0,
            motor_position_error_bound=0.0,
            load_position_error_bound=0.0,
            gear_ratio_error_bound=0.0,
            zero_offset_error_bound=0.0,
            mechanical_allowance=0.0,
            max_residual_uncertainty_bound=0.1,
        )
        args.update(overrides)
        return assess_dual_encoder_consistency(**args)

    def test_exact_ratio_match(self):
        result = self.assess()
        self.assertTrue(result.accepted)
        self.assertAlmostEqual(result.predicted_load_position_nominal, 2.0)
        self.assertAlmostEqual(result.residual_nominal, 0.0)
        self.assertEqual(result.status, "WITHIN_DECLARED_CONSISTENCY_BAND")

    def test_direction_sign_negative(self):
        result = self.assess(direction_sign=-1, load_position=-2.0)
        self.assertTrue(result.accepted)
        self.assertAlmostEqual(result.predicted_load_position_nominal, -2.0)

    def test_zero_offset_is_applied(self):
        result = self.assess(zero_offset=0.25, load_position=2.25)
        self.assertAlmostEqual(result.predicted_load_position_nominal, 2.25)
        self.assertAlmostEqual(result.residual_nominal, 0.0)

    def test_residual_outside_mechanical_band_is_disagreement(self):
        result = self.assess(load_position=2.2, mechanical_allowance=0.05)
        self.assertFalse(result.accepted)
        self.assertEqual(result.status, "DUAL_ENCODER_DISAGREEMENT")
        self.assertAlmostEqual(result.distance_to_mechanical_band, 0.15)

    def test_residual_at_band_boundary_is_consistent(self):
        self.assertTrue(self.assess(load_position=2.05, mechanical_allowance=0.05).accepted)

    def test_residual_interval_overlaps_band(self):
        result = self.assess(
            load_position=2.08,
            load_position_error_bound=0.04,
            mechanical_allowance=0.05,
        )
        self.assertTrue(result.accepted)
        self.assertLessEqual(result.residual_min, 0.05)
        self.assertGreaterEqual(result.residual_max, 0.05)

    def test_motor_encoder_uncertainty_expands_prediction_interval(self):
        baseline = self.assess()
        uncertain = self.assess(motor_position_error_bound=0.5)
        self.assertGreater(
            uncertain.predicted_load_position_max - uncertain.predicted_load_position_min,
            baseline.predicted_load_position_max - baseline.predicted_load_position_min,
        )

    def test_load_encoder_uncertainty_expands_residual_interval(self):
        baseline = self.assess()
        uncertain = self.assess(load_position_error_bound=0.02)
        self.assertAlmostEqual(uncertain.residual_min, baseline.residual_min - 0.02)
        self.assertAlmostEqual(uncertain.residual_max, baseline.residual_max + 0.02)

    def test_gear_ratio_uncertainty_expands_prediction_interval(self):
        baseline = self.assess()
        uncertain = self.assess(gear_ratio_error_bound=0.5)
        self.assertGreater(
            uncertain.predicted_load_position_max - uncertain.predicted_load_position_min,
            baseline.predicted_load_position_max - baseline.predicted_load_position_min,
        )

    def test_zero_offset_uncertainty_expands_prediction_interval(self):
        baseline = self.assess()
        uncertain = self.assess(zero_offset_error_bound=0.01)
        self.assertAlmostEqual(uncertain.predicted_load_position_min,
                               baseline.predicted_load_position_min - 0.01)
        self.assertAlmostEqual(uncertain.predicted_load_position_max,
                               baseline.predicted_load_position_max + 0.01)

    def test_uncertainty_width_budget_is_enforced(self):
        result = self.assess(
            motor_position_error_bound=0.5,
            max_residual_uncertainty_bound=0.001,
        )
        self.assertFalse(result.accepted)
        self.assertEqual(result.reason, "residual_uncertainty_budget_exceeded")

    def test_all_uncertainty_terms_contribute_without_rss(self):
        result = self.assess(
            motor_position_error_bound=0.1,
            load_position_error_bound=0.02,
            gear_ratio_error_bound=0.1,
            zero_offset_error_bound=0.005,
            max_residual_uncertainty_bound=1.0,
        )
        self.assertGreater(result.residual_uncertainty_half_width, 0.02)
        self.assertLess(result.residual_uncertainty_half_width, 0.04)

    def test_no_source_selection_or_failover_is_recommended(self):
        result = self.assess()
        self.assertFalse(result.source_selection_performed)
        self.assertFalse(result.feedback_switch_recommended)


class DualEncoderAlignmentAndMetadataTests(unittest.TestCase):
    def assess(self, **overrides):
        args = dict(
            motor_encoder_id="motor-A",
            load_encoder_id="load-A",
            reference_clock_id="clock-A",
            motor_alignment_id="sync-rev-2",
            load_alignment_id="sync-rev-2",
            motor_timestamp_ns=1_000,
            load_timestamp_ns=1_000,
            expected_aligned_timestamp_ns=1_000,
            motor_angle_unit="deg",
            load_angle_unit="deg",
            coordinate_frame_id="joint-A-output",
            motor_position=360.0,
            load_position=36.0,
            gear_ratio_motor_per_load=10.0,
            direction_sign=1,
            zero_offset=0.0,
            motor_position_error_bound=0.0,
            load_position_error_bound=0.0,
            gear_ratio_error_bound=0.0,
            zero_offset_error_bound=0.0,
            mechanical_allowance=0.0,
            max_residual_uncertainty_bound=0.0,
        )
        args.update(overrides)
        return assess_dual_encoder_consistency(**args)

    def test_motor_and_load_timestamps_must_match(self):
        self.assertEqual(self.assess(load_timestamp_ns=1_001).reason,
                         "encoder_timestamps_not_equal")

    def test_timestamp_must_match_expected_aligned_epoch(self):
        self.assertEqual(self.assess(expected_aligned_timestamp_ns=999).reason,
                         "encoder_timestamp_not_at_expected_alignment")

    def test_alignment_revision_must_match(self):
        self.assertEqual(self.assess(load_alignment_id="sync-rev-3").reason,
                         "alignment_id_mismatch")

    def test_angle_units_must_match(self):
        self.assertEqual(self.assess(load_angle_unit="rad").reason,
                         "angle_unit_mismatch")

    def test_encoder_ids_must_be_distinct(self):
        self.assertEqual(self.assess(load_encoder_id="motor-A").reason,
                         "encoder_ids_must_be_distinct")

    def test_coordinate_frame_is_reported(self):
        self.assertEqual(self.assess().coordinate_frame_id, "joint-A-output")

    def test_measurement_timestamp_is_reported(self):
        self.assertEqual(self.assess().measurement_timestamp_ns, 1_000)


class DualEncoderInputValidationTests(unittest.TestCase):
    def test_invalid_gear_ratio_zero(self):
        self.assertEqual(DualEncoderConsistencyTests().assess(
            gear_ratio_motor_per_load=0
        ).reason, "invalid_gear_ratio")

    def test_gear_ratio_uncertainty_cannot_include_zero(self):
        self.assertEqual(DualEncoderConsistencyTests().assess(
            gear_ratio_error_bound=50.0
        ).reason, "gear_ratio_interval_includes_zero")

    def test_boolean_direction_sign_rejected(self):
        self.assertEqual(DualEncoderConsistencyTests().assess(
            direction_sign=True
        ).reason, "invalid_direction_sign")

    def test_direction_sign_must_be_plus_or_minus_one(self):
        self.assertEqual(DualEncoderConsistencyTests().assess(
            direction_sign=0
        ).reason, "invalid_direction_sign")

    def test_nan_motor_position_rejected(self):
        self.assertEqual(DualEncoderConsistencyTests().assess(
            motor_position=math.nan
        ).reason, "invalid_motor_position")

    def test_infinite_load_position_rejected(self):
        self.assertEqual(DualEncoderConsistencyTests().assess(
            load_position=math.inf
        ).reason, "invalid_load_position")

    def test_negative_motor_uncertainty_rejected(self):
        self.assertEqual(DualEncoderConsistencyTests().assess(
            motor_position_error_bound=-0.1
        ).reason, "invalid_motor_position_error_bound")

    def test_negative_load_uncertainty_rejected(self):
        self.assertEqual(DualEncoderConsistencyTests().assess(
            load_position_error_bound=-0.1
        ).reason, "invalid_load_position_error_bound")

    def test_negative_ratio_uncertainty_rejected(self):
        self.assertEqual(DualEncoderConsistencyTests().assess(
            gear_ratio_error_bound=-0.1
        ).reason, "invalid_gear_ratio_error_bound")

    def test_negative_offset_uncertainty_rejected(self):
        self.assertEqual(DualEncoderConsistencyTests().assess(
            zero_offset_error_bound=-0.1
        ).reason, "invalid_zero_offset_error_bound")

    def test_negative_mechanical_allowance_rejected(self):
        self.assertEqual(DualEncoderConsistencyTests().assess(
            mechanical_allowance=-0.1
        ).reason, "invalid_mechanical_allowance")

    def test_invalid_boolean_timestamp_rejected(self):
        self.assertEqual(DualEncoderConsistencyTests().assess(
            motor_timestamp_ns=True
        ).reason, "invalid_motor_timestamp")

    def test_blank_reference_clock_rejected(self):
        self.assertEqual(DualEncoderConsistencyTests().assess(
            reference_clock_id=" "
        ).reason, "invalid_reference_clock_id")


if __name__ == "__main__":
    unittest.main()
