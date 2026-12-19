from dataclasses import replace
import unittest

from servo_dual_feedback_calibration import (
    assess_dual_feedback, calibrate_reference_offsets,
    initialize_dual_feedback_state, make_calibration, make_sample,
    make_state, validate_calibration,
)

class CalibrationTests(unittest.TestCase):
    def test_default_calibration_valid(self):
        self.assertTrue(validate_calibration(make_calibration())[0])

    def test_missing_encoder_identity_rejected(self):
        self.assertEqual(validate_calibration(make_calibration(load_encoder_id=""))[1],
                         "missing_axis_encoder_or_calibration_identity")

    def test_zero_scale_rejected(self):
        self.assertEqual(validate_calibration(make_calibration(motor_counts_per_revolution=0))[1],
                         "non_positive_encoder_scale")

    def test_non_finite_scale_rejected(self):
        self.assertEqual(validate_calibration(make_calibration(load_counts_per_unit=float("nan")))[1],
                         "non_finite_dual_feedback_calibration")

    def test_non_numeric_scale_rejected(self):
        self.assertEqual(validate_calibration(make_calibration(load_counts_per_unit="1000"))[1],
                         "non_finite_dual_feedback_calibration")

    def test_bad_direction_rejected(self):
        self.assertEqual(validate_calibration(make_calibration(motor_direction=0))[1],
                         "invalid_feedback_direction_sign")

    def test_boolean_direction_rejected(self):
        self.assertEqual(validate_calibration(make_calibration(load_direction=True))[1],
                         "invalid_feedback_direction_sign")

    def test_nonpositive_tolerance_rejected(self):
        self.assertEqual(validate_calibration(make_calibration(position_tolerance_units=0))[1],
                         "invalid_feedback_tolerance")

    def test_negative_skew_budget_rejected(self):
        self.assertEqual(validate_calibration(make_calibration(max_timestamp_skew_ns=-1))[1],
                         "invalid_max_timestamp_skew")

class ReferenceCalibrationTests(unittest.TestCase):
    def test_common_datum_derives_both_offsets(self):
        ok, reason, cfg = calibrate_reference_offsets(make_calibration(),
            motor_count=6000, load_count=5500, reference_position_units=5.0)
        self.assertTrue(ok)
        self.assertIn("not_written_to_hardware", reason)
        self.assertAlmostEqual(cfg.motor_zero_count, 1000.0)
        self.assertAlmostEqual(cfg.load_zero_count, 500.0)

    def test_negative_directions_supported(self):
        ok, _, cfg = calibrate_reference_offsets(make_calibration(
            motor_direction=-1, load_direction=-1), motor_count=6000,
            load_count=5500, reference_position_units=5.0)
        self.assertTrue(ok)
        self.assertAlmostEqual(cfg.motor_zero_count, 11000.0)
        self.assertAlmostEqual(cfg.load_zero_count, 10500.0)

    def test_nonfinite_reference_rejected(self):
        ok, reason, cfg = calibrate_reference_offsets(make_calibration(),
            motor_count=100, load_count=100, reference_position_units=float("nan"))
        self.assertFalse(ok)
        self.assertIsNone(cfg)
        self.assertEqual(reason, "invalid_reference_axis_position")

    def test_boolean_reference_count_rejected(self):
        self.assertEqual(calibrate_reference_offsets(make_calibration(),
            motor_count=True, load_count=100, reference_position_units=0.0)[1],
            "invalid_reference_encoder_count")

class StateTests(unittest.TestCase):
    def test_paired_previous_counts_initialize(self):
        ok, _, state = initialize_dual_feedback_state(make_calibration(),
            operation_epoch="epoch-A", last_sample_window_id="win-10",
            last_sequence=10, previous_motor_count=100, previous_load_count=100)
        self.assertTrue(ok)
        self.assertEqual(state.previous_motor_count, 100)

    def test_previous_counts_must_be_paired(self):
        self.assertEqual(initialize_dual_feedback_state(make_calibration(),
            operation_epoch="epoch-A", last_sample_window_id="win-10",
            previous_motor_count=100)[1], "incomplete_previous_feedback_pair")

    def test_boolean_sequence_rejected(self):
        self.assertEqual(initialize_dual_feedback_state(make_calibration(),
            operation_epoch="epoch-A", last_sample_window_id="win-10",
            last_sequence=True)[1], "invalid_dual_feedback_sequence")

    def test_invalid_previous_count_rejected(self):
        self.assertEqual(initialize_dual_feedback_state(make_calibration(),
            operation_epoch="epoch-A", last_sample_window_id="win-10",
            previous_motor_count=False, previous_load_count=100)[1],
            "invalid_previous_feedback_count")

class CoordinatesTests(unittest.TestCase):
    def test_first_sample_is_baseline_only(self):
        cfg = make_calibration()
        state = make_state(cfg, previous_motor_count=None, previous_load_count=None)
        result = assess_dual_feedback(cfg, state, make_sample())
        self.assertEqual(result.status, "BASELINE_ONLY")
        self.assertIsNone(result.motor_delta_units)

    def test_matching_positions_and_deltas(self):
        cfg = make_calibration()
        result = assess_dual_feedback(cfg, make_state(cfg), make_sample())
        self.assertEqual(result.status, "POSITION_COORDINATES_MATCH")
        self.assertAlmostEqual(result.motor_position_units, 20.0)
        self.assertAlmostEqual(result.load_position_units, 20.0)
        self.assertAlmostEqual(result.motor_delta_units, 10.0)
        self.assertAlmostEqual(result.load_delta_units, 10.0)

    def test_absolute_offset_separated_from_increment_error(self):
        cfg = make_calibration(load_zero_count=1000.0)
        result = assess_dual_feedback(cfg, make_state(cfg), make_sample())
        self.assertEqual(result.status, "POSITION_OFFSET_MISMATCH")
        self.assertAlmostEqual(result.motor_delta_units, result.load_delta_units)
        self.assertAlmostEqual(result.position_error_units, 1.0)

    def test_scale_or_mechanical_delta_mismatch_not_diagnosed(self):
        cfg = make_calibration(axis_units_per_motor_revolution=9.5)
        result = assess_dual_feedback(cfg, make_state(cfg), make_sample())
        self.assertEqual(result.status, "SCALE_OR_MECHANICAL_DELTA_MISMATCH")
        self.assertIn("not_cause_diagnosis", result.reason)

    def test_opposite_directions_identified(self):
        cfg = make_calibration()
        result = assess_dual_feedback(cfg, make_state(cfg),
                                      make_sample(load_count=0))
        self.assertEqual(result.status, "DIRECTION_MISMATCH")

    def test_consistent_negative_motion(self):
        cfg = make_calibration()
        result = assess_dual_feedback(cfg, make_state(cfg),
                                      make_sample(motor_count=0, load_count=0))
        self.assertEqual(result.status, "POSITION_COORDINATES_MATCH")
        self.assertAlmostEqual(result.motor_delta_units, -10.0)
        self.assertAlmostEqual(result.load_delta_units, -10.0)

    def test_calibrated_reference_coordinate(self):
        _, _, cfg = calibrate_reference_offsets(make_calibration(),
            motor_count=6000, load_count=5500, reference_position_units=5.0)
        state = make_state(cfg, previous_motor_count=6000, previous_load_count=5500)
        result = assess_dual_feedback(cfg, state,
            make_sample(motor_count=16000, load_count=15500))
        self.assertEqual(result.status, "POSITION_COORDINATES_MATCH")
        self.assertAlmostEqual(result.motor_position_units, 15.0)

class IntegrityTests(unittest.TestCase):
    def test_timestamp_skew_rejected(self):
        cfg = make_calibration()
        result = assess_dual_feedback(cfg, make_state(cfg),
                                      make_sample(load_timestamp_ns=1200000))
        self.assertEqual(result.reason, "feedback_timestamp_skew_exceeded")

    def test_clock_domain_mismatch_rejected(self):
        cfg = make_calibration()
        result = assess_dual_feedback(cfg, make_state(cfg),
                                      make_sample(load_clock_domain="CLOCK_REALTIME"))
        self.assertEqual(result.reason, "feedback_clock_domain_mismatch")

    def test_clock_epoch_mismatch_rejected(self):
        cfg = make_calibration()
        result = assess_dual_feedback(cfg, make_state(cfg),
                                      make_sample(load_clock_epoch="old-clock"))
        self.assertEqual(result.reason, "feedback_clock_epoch_mismatch")

    def test_stale_motor_feedback_rejected(self):
        cfg = make_calibration()
        result = assess_dual_feedback(cfg, make_state(cfg),
                                      make_sample(motor_quality="STALE"))
        self.assertEqual(result.reason, "motor_feedback_stale")

    def test_stale_load_feedback_rejected(self):
        cfg = make_calibration()
        result = assess_dual_feedback(cfg, make_state(cfg),
                                      make_sample(load_quality="STALE"))
        self.assertEqual(result.reason, "load_feedback_stale")

    def test_feedback_fault_rejected(self):
        cfg = make_calibration()
        result = assess_dual_feedback(cfg, make_state(cfg),
                                      make_sample(motor_quality="FAULT"))
        self.assertEqual(result.reason, "motor_feedback_fault")

    def test_unknown_quality_token_rejected(self):
        cfg = make_calibration()
        result = assess_dual_feedback(cfg, make_state(cfg),
                                      make_sample(load_quality="GOOD"))
        self.assertEqual(result.reason, "unknown_load_feedback_quality")


    def test_unhashable_feedback_quality_rejected(self):
        cfg = make_calibration()
        result = assess_dual_feedback(cfg, make_state(cfg),
                                      make_sample(load_quality=[]))
        self.assertEqual(result.reason, "unknown_load_feedback_quality")

    def test_negative_timestamp_rejected(self):
        cfg = make_calibration()
        result = assess_dual_feedback(cfg, make_state(cfg),
                                      make_sample(motor_timestamp_ns=-1))
        self.assertEqual(result.reason, "invalid_feedback_timestamp")

    def test_missing_clock_identity_rejected(self):
        cfg = make_calibration()
        result = assess_dual_feedback(cfg, make_state(cfg),
                                      make_sample(motor_clock_domain=""))
        self.assertEqual(result.reason, "missing_feedback_clock_identity")

class ContinuityTests(unittest.TestCase):
    def test_successive_sample_advances_state(self):
        cfg = make_calibration()
        first = assess_dual_feedback(cfg, make_state(cfg), make_sample())
        second = assess_dual_feedback(cfg, first.next_state,
            make_sample(sequence=12, sample_window_id="window-12",
                        motor_count=30000, load_count=30000))
        self.assertEqual(second.status, "POSITION_COORDINATES_MATCH")
        self.assertEqual(second.next_state.last_sequence, 12)

    def test_sequence_gap_rejected(self):
        cfg = make_calibration()
        self.assertEqual(assess_dual_feedback(cfg, make_state(cfg),
            make_sample(sequence=12)).reason,
            "dual_feedback_sequence_gap_or_regression")

    def test_duplicate_window_rejected(self):
        cfg = make_calibration()
        self.assertEqual(assess_dual_feedback(cfg, make_state(cfg),
            make_sample(sample_window_id="window-10")).reason,
            "missing_or_duplicate_sample_window")

    def test_old_epoch_rejected(self):
        cfg = make_calibration()
        self.assertEqual(assess_dual_feedback(cfg, make_state(cfg),
            make_sample(operation_epoch="old")).reason,
            "operation_epoch_mismatch")

    def test_wrong_axis_rejected(self):
        cfg = make_calibration()
        self.assertEqual(assess_dual_feedback(cfg, make_state(cfg),
            make_sample(axis_id="axis-B")).reason,
            "dual_feedback_sample_identity_mismatch")

    def test_wrong_encoder_rejected(self):
        cfg = make_calibration()
        self.assertEqual(assess_dual_feedback(cfg, make_state(cfg),
            make_sample(load_encoder_id="load-B")).reason,
            "dual_feedback_sample_identity_mismatch")

    def test_wrong_calibration_revision_rejected(self):
        cfg = make_calibration()
        self.assertEqual(assess_dual_feedback(cfg, make_state(cfg),
            make_sample(calibration_revision="cal-r0")).reason,
            "dual_feedback_sample_identity_mismatch")

    def test_wrong_state_revision_rejected(self):
        cfg = make_calibration()
        state = replace(make_state(cfg), calibration_revision="cal-r0")
        self.assertEqual(assess_dual_feedback(cfg, state, make_sample()).reason,
            "dual_feedback_state_calibration_identity_mismatch")

    def test_noninteger_count_rejected(self):
        cfg = make_calibration()
        self.assertEqual(assess_dual_feedback(cfg, make_state(cfg),
            make_sample(motor_count=20000.5)).reason,
            "invalid_feedback_position_count")

    def test_boolean_count_rejected(self):
        cfg = make_calibration()
        self.assertEqual(assess_dual_feedback(cfg, make_state(cfg),
            make_sample(load_count=True)).reason,
            "invalid_feedback_position_count")

if __name__ == "__main__":
    unittest.main()
