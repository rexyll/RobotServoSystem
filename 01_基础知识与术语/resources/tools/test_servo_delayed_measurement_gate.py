import math
import unittest

from servo_delayed_measurement_gate import (
    StateHistoryEntry,
    assess_delayed_measurement,
)


class DelayedMeasurementDecisionTests(unittest.TestCase):
    def setUp(self):
        self.history = (
            StateHistoryEntry(1_000_000, 10.0, 0.2),
            StateHistoryEntry(2_000_000, 12.0, 0.3),
            StateHistoryEntry(3_000_000, 14.0, 0.4),
        )

    def assess(self, **overrides):
        args = dict(
            source_id="encoder-A",
            sequence_number=42,
            measurement_timestamp_ns=2_000_000,
            arrival_timestamp_ns=3_500_000,
            estimator_timestamp_ns=3_000_000,
            measured_position=12.1,
            measurement_error_bound=0.1,
            history=self.history,
            max_history_age_ns=5_000_000,
            max_absolute_residual_gate=1.0,
            seen_packet_keys=(),
        )
        args.update(overrides)
        return assess_delayed_measurement(**args)

    def test_oosm_in_history_is_accepted_for_retro_replay(self):
        result = self.assess()
        self.assertTrue(result.accepted)
        self.assertEqual(result.status, "ACCEPT_FOR_RETRO_REPLAY")
        self.assertTrue(result.replay_required)

    def test_oosm_does_not_apply_state_correction(self):
        self.assertFalse(self.assess().state_correction_applied)

    def test_measurement_age_uses_arrival_minus_measurement_time(self):
        self.assertEqual(self.assess().measurement_age_ns, 1_500_000)

    def test_oosm_lag_uses_estimator_minus_measurement_time(self):
        self.assertEqual(self.assess().out_of_sequence_lag_ns, 1_000_000)

    def test_residual_is_signed(self):
        self.assertAlmostEqual(self.assess(measured_position=11.8).residual, -0.2)

    def test_residual_gate_is_sum_of_absolute_bounds(self):
        result = self.assess()
        self.assertAlmostEqual(result.combined_uncertainty_bound, 0.4)
        self.assertAlmostEqual(result.applied_residual_gate, 0.4)

    def test_residual_at_gate_boundary_is_accepted(self):
        history = (
            StateHistoryEntry(1_000_000, 10.0, 0.25),
            StateHistoryEntry(2_000_000, 12.0, 0.25),
            StateHistoryEntry(3_000_000, 14.0, 0.4),
        )
        result = self.assess(
            measured_position=12.375,
            measurement_error_bound=0.125,
            history=history,
        )
        self.assertTrue(result.accepted)

    def test_residual_above_gate_is_rejected(self):
        result = self.assess(measured_position=12.400001)
        self.assertFalse(result.accepted)
        self.assertEqual(result.status, "REJECT_RESIDUAL_GATE")

    def test_configured_gate_caps_uncertainty_sum(self):
        result = self.assess(max_absolute_residual_gate=0.25)
        self.assertAlmostEqual(result.applied_residual_gate, 0.25)

    def test_duplicate_packet_is_rejected(self):
        result = self.assess(seen_packet_keys=(("encoder-A", 42),))
        self.assertEqual(result.status, "REJECT_DUPLICATE")

    def test_packet_from_different_source_is_not_duplicate(self):
        self.assertTrue(self.assess(
            source_id="encoder-B",
            seen_packet_keys=(("encoder-A", 42),),
        ).accepted)

    def test_current_epoch_measurement_is_in_sequence(self):
        result = self.assess(
            measurement_timestamp_ns=3_000_000,
            arrival_timestamp_ns=3_500_000,
            measured_position=14.1,
        )
        self.assertEqual(result.status, "ACCEPT_IN_SEQUENCE")
        self.assertFalse(result.replay_required)

    def test_future_epoch_waits_for_estimator(self):
        result = self.assess(measurement_timestamp_ns=4_000_000, arrival_timestamp_ns=4_500_000)
        self.assertEqual(result.status, "WAIT_FOR_ESTIMATOR_TIME")
        self.assertFalse(result.accepted)

    def test_measurement_after_arrival_is_indeterminate(self):
        result = self.assess(
            measurement_timestamp_ns=4_000_000,
            arrival_timestamp_ns=3_500_000,
        )
        self.assertEqual(result.reason, "measurement_timestamp_after_arrival")

    def test_measurement_older_than_history_is_rejected(self):
        self.assertEqual(
            self.assess(measurement_timestamp_ns=500_000).status,
            "REJECT_OUTSIDE_HISTORY",
        )

    def test_lag_over_maximum_history_age_is_rejected(self):
        self.assertEqual(
            self.assess(max_history_age_ns=999_999).status,
            "REJECT_OUTSIDE_HISTORY",
        )

    def test_timestamp_inside_window_without_exact_checkpoint_is_indeterminate(self):
        result = self.assess(measurement_timestamp_ns=2_500_000)
        self.assertEqual(result.reason, "measurement_epoch_not_in_history")

    def test_empty_history_is_indeterminate(self):
        self.assertEqual(self.assess(history=()).reason, "invalid_or_empty_state_history")

    def test_history_must_be_strictly_increasing(self):
        history = (
            StateHistoryEntry(1_000_000, 10.0, 0.1),
            StateHistoryEntry(1_000_000, 11.0, 0.1),
            StateHistoryEntry(3_000_000, 14.0, 0.1),
        )
        self.assertEqual(
            self.assess(history=history).reason,
            "history_timestamps_not_strictly_increasing",
        )

    def test_history_cannot_end_after_estimator_time(self):
        history = (
            StateHistoryEntry(1_000_000, 10.0, 0.1),
            StateHistoryEntry(2_000_000, 12.0, 0.1),
            StateHistoryEntry(4_000_000, 15.0, 0.1),
        )
        self.assertEqual(self.assess(history=history).reason, "history_contains_future_state")

    def test_history_must_end_at_estimator_time(self):
        self.assertEqual(
            self.assess(history=self.history[:-1]).reason,
            "history_does_not_end_at_estimator_time",
        )

    def test_non_history_entry_is_rejected(self):
        self.assertEqual(
            self.assess(history=(self.history[0], "invalid", self.history[-1])).reason,
            "invalid_state_history_entry_type",
        )


class DelayedMeasurementInputValidationTests(unittest.TestCase):
    def assess(self, **overrides):
        args = dict(
            source_id="encoder-A",
            sequence_number=1,
            measurement_timestamp_ns=10,
            arrival_timestamp_ns=12,
            estimator_timestamp_ns=12,
            measured_position=1.0,
            measurement_error_bound=0.1,
            history=(
                StateHistoryEntry(10, 1.0, 0.1),
                StateHistoryEntry(12, 1.1, 0.1),
            ),
            max_history_age_ns=100,
            max_absolute_residual_gate=1.0,
            seen_packet_keys=(),
        )
        args.update(overrides)
        return assess_delayed_measurement(**args)

    def test_invalid_empty_source(self):
        self.assertEqual(self.assess(source_id=" ").reason, "invalid_source_id")

    def test_invalid_sequence_bool(self):
        self.assertEqual(self.assess(sequence_number=True).reason, "invalid_sequence_number")

    def test_negative_measurement_timestamp(self):
        self.assertEqual(self.assess(measurement_timestamp_ns=-1).reason, "invalid_measurement_timestamp")

    def test_invalid_boolean_arrival_time(self):
        self.assertEqual(self.assess(arrival_timestamp_ns=True).reason, "invalid_arrival_timestamp")

    def test_negative_estimator_time(self):
        self.assertEqual(self.assess(estimator_timestamp_ns=-1).reason, "invalid_estimator_timestamp")

    def test_nan_measurement(self):
        self.assertEqual(self.assess(measured_position=math.nan).reason, "invalid_measured_position")

    def test_negative_measurement_error_bound(self):
        self.assertEqual(self.assess(measurement_error_bound=-0.1).reason, "invalid_measurement_error_bound")

    def test_infinite_residual_gate(self):
        self.assertEqual(self.assess(max_absolute_residual_gate=math.inf).reason, "invalid_max_absolute_residual_gate")

    def test_invalid_seen_packet_keys_container(self):
        self.assertEqual(self.assess(seen_packet_keys="not-a-list").reason, "invalid_seen_packet_keys")

    def test_invalid_seen_packet_key(self):
        self.assertEqual(self.assess(seen_packet_keys=(("encoder-A", True),)).reason, "invalid_seen_packet_key")

    def test_invalid_history_timestamp(self):
        history = (StateHistoryEntry(-1, 1.0, 0.0), StateHistoryEntry(12, 1.1, 0.0))
        self.assertEqual(self.assess(history=history).reason, "invalid_history_timestamp")

    def test_invalid_history_position(self):
        history = (StateHistoryEntry(10, math.inf, 0.0), StateHistoryEntry(12, 1.1, 0.0))
        self.assertEqual(self.assess(history=history).reason, "invalid_history_predicted_position")

    def test_invalid_history_error_bound(self):
        history = (StateHistoryEntry(10, 1.0, -1.0), StateHistoryEntry(12, 1.1, 0.0))
        self.assertEqual(self.assess(history=history).reason, "invalid_history_prediction_error_bound")


if __name__ == "__main__":
    unittest.main()
