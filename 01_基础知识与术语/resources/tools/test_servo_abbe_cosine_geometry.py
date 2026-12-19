import math
import unittest

from servo_abbe_cosine_geometry import (
    assess_axis_geometry,
    initialize_axis_geometry_state,
    make_config,
    make_sample,
    make_state,
    validate_geometry_config,
)


class GeometryConfigurationTests(unittest.TestCase):
    def test_default_geometry_config_is_valid(self):
        self.assertEqual(validate_geometry_config(make_config()),
                         (True, "axis_geometry_config_valid"))

    def test_missing_geometry_identity_is_rejected(self):
        self.assertEqual(validate_geometry_config(
            make_config(geometry_id=""))[1],
            "missing_axis_geometry_identity")

    def test_non_finite_offset_is_rejected(self):
        self.assertEqual(validate_geometry_config(
            make_config(pitch_abbe_offset_mm=float("nan")))[1],
            "non_finite_axis_geometry_parameter")

    def test_non_numeric_offset_is_rejected(self):
        self.assertEqual(validate_geometry_config(
            make_config(yaw_abbe_offset_mm="50"))[1],
            "non_finite_axis_geometry_parameter")

    def test_negative_offsets_are_valid_signed_lever_arms(self):
        self.assertEqual(validate_geometry_config(
            make_config(pitch_abbe_offset_mm=-100.0))[0], True)

    def test_alignment_angle_at_ninety_degrees_is_rejected(self):
        self.assertEqual(validate_geometry_config(
            make_config(encoder_alignment_angle_rad=math.pi / 2))[1],
            "encoder_alignment_angle_outside_projection_domain")

    def test_negative_error_budget_is_rejected(self):
        self.assertEqual(validate_geometry_config(
            make_config(max_position_error_budget_mm=-0.001))[1],
            "invalid_position_error_budget")

    def test_non_finite_error_budget_is_rejected(self):
        self.assertEqual(validate_geometry_config(
            make_config(max_position_error_budget_mm=float("inf")))[1],
            "invalid_position_error_budget")


class GeometryStateTests(unittest.TestCase):
    def test_state_initializes(self):
        ok, reason, state = initialize_axis_geometry_state(
            make_config(), operation_epoch="epoch-A",
            last_sample_window_id="window-1", last_sequence=7)
        self.assertTrue(ok)
        self.assertEqual(reason, "axis_geometry_state_initialized")
        self.assertEqual(state.last_sequence, 7)

    def test_boolean_sequence_is_rejected(self):
        ok, reason, state = initialize_axis_geometry_state(
            make_config(), operation_epoch="epoch-A",
            last_sample_window_id="window-1", last_sequence=True)
        self.assertFalse(ok)
        self.assertIsNone(state)
        self.assertEqual(reason, "invalid_axis_geometry_sequence")

    def test_missing_state_identity_is_rejected(self):
        ok, reason, state = initialize_axis_geometry_state(
            make_config(), operation_epoch="", last_sample_window_id="window-1")
        self.assertFalse(ok)
        self.assertIsNone(state)
        self.assertEqual(reason, "missing_axis_geometry_state_identity")


class AbbeErrorTests(unittest.TestCase):
    def test_zero_rotation_produces_zero_abbe_error(self):
        config = make_config()
        result = assess_axis_geometry(config, make_state(config), make_sample())
        self.assertEqual(result.total_abbe_error_mm, 0.0)
        self.assertEqual(result.pitch_abbe_error_mm, 0.0)
        self.assertEqual(result.yaw_abbe_error_mm, 0.0)

    def test_pitch_component_uses_offset_times_sine_angle_change(self):
        config = make_config(pitch_abbe_offset_mm=100.0, yaw_abbe_offset_mm=0.0)
        result = assess_axis_geometry(config, make_state(config),
            make_sample(pitch_end_rad=0.001))
        self.assertAlmostEqual(result.pitch_abbe_error_mm,
                               100.0 * math.sin(0.001))
        self.assertEqual(result.yaw_abbe_error_mm, 0.0)

    def test_yaw_component_uses_declared_sign_convention(self):
        config = make_config(pitch_abbe_offset_mm=0.0, yaw_abbe_offset_mm=80.0)
        result = assess_axis_geometry(config, make_state(config),
            make_sample(yaw_end_rad=0.002))
        self.assertAlmostEqual(result.yaw_abbe_error_mm,
                               -80.0 * math.sin(0.002))

    def test_negative_rotation_reverses_abbe_error_sign(self):
        config = make_config(pitch_abbe_offset_mm=100.0, yaw_abbe_offset_mm=0.0)
        positive = assess_axis_geometry(config, make_state(config),
            make_sample(pitch_end_rad=0.001))
        negative = assess_axis_geometry(config, make_state(config),
            make_sample(pitch_end_rad=-0.001))
        self.assertAlmostEqual(positive.pitch_abbe_error_mm,
                               -negative.pitch_abbe_error_mm)

    def test_nonzero_static_pitch_has_no_incremental_abbe_error(self):
        config = make_config(pitch_abbe_offset_mm=100.0, yaw_abbe_offset_mm=0.0)
        result = assess_axis_geometry(config, make_state(config),
            make_sample(pitch_start_rad=0.01, pitch_end_rad=0.01))
        self.assertAlmostEqual(result.pitch_abbe_error_mm, 0.0)

    def test_abbe_error_uses_change_in_sine_not_end_angle_only(self):
        config = make_config(pitch_abbe_offset_mm=100.0, yaw_abbe_offset_mm=0.0)
        result = assess_axis_geometry(config, make_state(config),
            make_sample(pitch_start_rad=0.01, pitch_end_rad=0.02))
        expected = 100.0 * (math.sin(0.02) - math.sin(0.01))
        self.assertAlmostEqual(result.pitch_abbe_error_mm, expected)

    def test_combined_pitch_and_yaw_are_reported_separately(self):
        config = make_config(pitch_abbe_offset_mm=100.0, yaw_abbe_offset_mm=40.0)
        result = assess_axis_geometry(config, make_state(config),
            make_sample(pitch_end_rad=0.001, yaw_end_rad=0.002))
        self.assertAlmostEqual(result.total_abbe_error_mm,
            result.pitch_abbe_error_mm + result.yaw_abbe_error_mm)

    def test_zero_offsets_remove_abbe_sensitivity(self):
        config = make_config(pitch_abbe_offset_mm=0.0, yaw_abbe_offset_mm=0.0)
        result = assess_axis_geometry(config, make_state(config),
            make_sample(pitch_end_rad=0.1, yaw_end_rad=-0.1))
        self.assertEqual(result.total_abbe_error_mm, 0.0)

    def test_small_angle_result_approaches_linear_approximation(self):
        config = make_config(pitch_abbe_offset_mm=120.0, yaw_abbe_offset_mm=0.0)
        result = assess_axis_geometry(config, make_state(config),
            make_sample(pitch_end_rad=1e-5))
        self.assertAlmostEqual(result.pitch_abbe_error_mm, 120.0e-5, delta=1e-12)


class CosineErrorTests(unittest.TestCase):
    def test_parallel_encoder_axis_has_no_cosine_error(self):
        config = make_config(encoder_alignment_angle_rad=0.0)
        result = assess_axis_geometry(config, make_state(config), make_sample())
        self.assertAlmostEqual(result.cosine_reading_error_mm, 0.0)
        self.assertAlmostEqual(result.encoder_reported_travel_mm, 100.0)

    def test_skewed_encoder_axis_underreads_signed_travel(self):
        angle = math.radians(1.0)
        config = make_config(encoder_alignment_angle_rad=angle)
        result = assess_axis_geometry(config, make_state(config),
                                      make_sample(nominal_axis_travel_mm=100.0))
        self.assertAlmostEqual(result.cosine_reading_error_mm,
                               100.0 * (math.cos(angle) - 1.0))
        self.assertLess(result.encoder_reported_travel_mm, 100.0)

    def test_cosine_error_changes_sign_with_reverse_travel(self):
        angle = math.radians(1.0)
        config = make_config(encoder_alignment_angle_rad=angle)
        forward = assess_axis_geometry(config, make_state(config),
                                       make_sample(nominal_axis_travel_mm=100.0))
        reverse = assess_axis_geometry(config, make_state(config),
                                        make_sample(nominal_axis_travel_mm=-100.0))
        self.assertAlmostEqual(forward.cosine_reading_error_mm,
                               -reverse.cosine_reading_error_mm)

    def test_cosine_error_is_even_in_alignment_angle(self):
        positive = assess_axis_geometry(make_config(encoder_alignment_angle_rad=0.01),
            make_state(make_config(encoder_alignment_angle_rad=0.01)), make_sample())
        negative_cfg = make_config(encoder_alignment_angle_rad=-0.01)
        negative = assess_axis_geometry(negative_cfg, make_state(negative_cfg), make_sample())
        self.assertAlmostEqual(positive.cosine_reading_error_mm,
                               negative.cosine_reading_error_mm)


class ErrorBudgetTests(unittest.TestCase):
    def test_working_point_travel_includes_abbe_component(self):
        config = make_config(pitch_abbe_offset_mm=100.0, yaw_abbe_offset_mm=0.0)
        result = assess_axis_geometry(config, make_state(config),
            make_sample(nominal_axis_travel_mm=50.0, pitch_end_rad=0.001))
        self.assertAlmostEqual(result.working_point_travel_mm,
                               50.0 + 100.0 * math.sin(0.001))

    def test_encoder_minus_working_point_error_is_decomposed(self):
        config = make_config(pitch_abbe_offset_mm=100.0,
                             yaw_abbe_offset_mm=0.0,
                             encoder_alignment_angle_rad=0.01)
        result = assess_axis_geometry(config, make_state(config),
            make_sample(nominal_axis_travel_mm=100.0, pitch_end_rad=0.001))
        expected = result.cosine_reading_error_mm - result.total_abbe_error_mm
        self.assertAlmostEqual(result.encoder_minus_working_point_error_mm, expected)

    def test_conservative_bound_does_not_use_cancellation(self):
        config = make_config(pitch_abbe_offset_mm=100.0,
                             yaw_abbe_offset_mm=100.0,
                             encoder_alignment_angle_rad=0.01,
                             max_position_error_budget_mm=0.0001)
        result = assess_axis_geometry(config, make_state(config),
            make_sample(pitch_end_rad=0.001, yaw_end_rad=0.001))
        expected = (abs(result.cosine_reading_error_mm) +
                    abs(result.pitch_abbe_error_mm) +
                    abs(result.yaw_abbe_error_mm))
        self.assertAlmostEqual(result.conservative_error_bound_mm, expected)

    def test_budget_exceeded_is_reported(self):
        config = make_config(pitch_abbe_offset_mm=100.0,
                             max_position_error_budget_mm=0.0001)
        result = assess_axis_geometry(config, make_state(config),
            make_sample(pitch_end_rad=0.01))
        self.assertEqual(result.status, "GEOMETRY_ERROR_BUDGET_EXCEEDED")

    def test_budget_within_is_reported(self):
        config = make_config(pitch_abbe_offset_mm=0.0, yaw_abbe_offset_mm=0.0,
                             max_position_error_budget_mm=0.001)
        result = assess_axis_geometry(config, make_state(config), make_sample())
        self.assertEqual(result.status, "WITHIN_DECLARED_GEOMETRY_ERROR_BUDGET")

    def test_missing_budget_is_not_claimed_as_pass(self):
        config = make_config(max_position_error_budget_mm=None)
        result = assess_axis_geometry(config, make_state(config), make_sample())
        self.assertEqual(result.status, "GEOMETRY_ERROR_BUDGET_NOT_CONFIGURED")


class IdentityAndContinuityTests(unittest.TestCase):
    def test_successive_samples_advance_state(self):
        config = make_config()
        first = assess_axis_geometry(config, make_state(config), make_sample())
        second = assess_axis_geometry(config, first.next_state,
            make_sample(sequence=12, sample_window_id="window-12"))
        self.assertTrue(second.accepted)
        self.assertEqual(second.next_state.last_sequence, 12)

    def test_axis_geometry_identity_mismatch_is_rejected(self):
        config = make_config()
        result = assess_axis_geometry(config, make_state(config),
            make_sample(geometry_id="axis-Y-geometry"))
        self.assertEqual(result.reason, "axis_geometry_sample_identity_mismatch")

    def test_calibration_revision_mismatch_is_rejected(self):
        config = make_config()
        result = assess_axis_geometry(config, make_state(config),
            make_sample(calibration_revision="geometry-r0"))
        self.assertEqual(result.reason, "axis_geometry_sample_identity_mismatch")

    def test_state_identity_mismatch_is_rejected(self):
        config = make_config()
        state = make_state(config, last_sequence=10)
        wrong = type(state)("axis-other", state.calibration_revision,
                            state.operation_epoch, state.last_sample_window_id,
                            state.last_sequence)
        result = assess_axis_geometry(config, wrong, make_sample())
        self.assertEqual(result.reason, "axis_geometry_state_identity_mismatch")

    def test_old_operation_epoch_is_rejected(self):
        config = make_config()
        result = assess_axis_geometry(config, make_state(config),
            make_sample(operation_epoch="old-epoch"))
        self.assertEqual(result.reason, "operation_epoch_mismatch")

    def test_duplicate_sample_window_is_rejected(self):
        config = make_config()
        result = assess_axis_geometry(config, make_state(config),
            make_sample(sample_window_id="window-10"))
        self.assertEqual(result.reason, "missing_or_duplicate_sample_window")

    def test_sequence_gap_is_rejected(self):
        config = make_config()
        result = assess_axis_geometry(config, make_state(config),
            make_sample(sequence=12))
        self.assertEqual(result.reason, "axis_geometry_sequence_gap_or_regression")

    def test_non_finite_sample_angle_is_rejected(self):
        config = make_config()
        result = assess_axis_geometry(config, make_state(config),
            make_sample(yaw_end_rad=float("nan")))
        self.assertEqual(result.reason, "non_finite_axis_geometry_sample")

    def test_stage_pitch_start_outside_model_domain_is_rejected(self):
        config = make_config()
        result = assess_axis_geometry(config, make_state(config),
            make_sample(pitch_start_rad=math.pi / 2))
        self.assertEqual(result.reason, "stage_angular_orientation_outside_model_domain")

    def test_stage_angle_outside_model_domain_is_rejected(self):
        config = make_config()
        result = assess_axis_geometry(config, make_state(config),
            make_sample(pitch_end_rad=math.pi / 2))
        self.assertEqual(result.reason, "stage_angular_orientation_outside_model_domain")




class AdditionalRobustnessTests(unittest.TestCase):
    def test_boolean_pitch_offset_is_rejected(self):
        self.assertEqual(validate_geometry_config(
            make_config(pitch_abbe_offset_mm=True))[1],
            "non_finite_axis_geometry_parameter")

    def test_boolean_encoder_alignment_angle_is_rejected(self):
        self.assertEqual(validate_geometry_config(
            make_config(encoder_alignment_angle_rad=False))[1],
            "non_finite_axis_geometry_parameter")

    def test_yaw_abbe_error_uses_both_start_and_end_angles(self):
        config = make_config(pitch_abbe_offset_mm=0.0, yaw_abbe_offset_mm=80.0)
        result = assess_axis_geometry(config, make_state(config),
            make_sample(yaw_start_rad=0.01, yaw_end_rad=0.02))
        expected = -80.0 * (math.sin(0.02) - math.sin(0.01))
        self.assertAlmostEqual(result.yaw_abbe_error_mm, expected)

    def test_boolean_stage_angle_is_rejected(self):
        config = make_config()
        result = assess_axis_geometry(config, make_state(config),
            make_sample(pitch_end_rad=True))
        self.assertEqual(result.reason, "non_finite_axis_geometry_sample")

    def test_non_finite_nominal_travel_is_rejected(self):
        config = make_config()
        result = assess_axis_geometry(config, make_state(config),
            make_sample(nominal_axis_travel_mm=float("inf")))
        self.assertEqual(result.reason, "non_finite_axis_geometry_sample")

    def test_manually_constructed_state_with_boolean_sequence_is_rejected(self):
        config = make_config()
        state = make_state(config)
        malformed = type(state)(
            state.geometry_id, state.calibration_revision,
            state.operation_epoch, state.last_sample_window_id, True)
        result = assess_axis_geometry(config, malformed, make_sample())
        self.assertEqual(result.reason,
                         "invalid_axis_geometry_state_continuity_metadata")

    def test_manually_constructed_state_with_empty_epoch_is_rejected(self):
        config = make_config()
        state = make_state(config)
        malformed = type(state)(
            state.geometry_id, state.calibration_revision,
            "", state.last_sample_window_id, state.last_sequence)
        result = assess_axis_geometry(config, malformed, make_sample(operation_epoch=""))
        self.assertEqual(result.reason,
                         "invalid_axis_geometry_state_continuity_metadata")

    def test_sample_with_empty_operation_epoch_is_rejected(self):
        config = make_config()
        result = assess_axis_geometry(config, make_state(config),
            make_sample(operation_epoch=""))
        self.assertEqual(result.reason, "missing_sample_operation_epoch")


if __name__ == "__main__":
    unittest.main()
