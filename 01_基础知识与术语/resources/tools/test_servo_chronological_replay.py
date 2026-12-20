import math
import unittest

from servo_chronological_replay import (
    MeasurementEvent,
    replay_delayed_measurements,
)


class ChronologicalReplayTests(unittest.TestCase):
    def setUp(self):
        self.e1 = MeasurementEvent(1_000_000_000, 1_100_000_000, "enc-A", 1, 1.2)
        self.e2 = MeasurementEvent(2_000_000_000, 3_500_000_000, "enc-A", 2, 2.5)
        self.e3 = MeasurementEvent(3_000_000_000, 3_100_000_000, "enc-A", 3, 3.0)

    def replay(self, **overrides):
        args = dict(
            initial_timestamp_ns=0,
            initial_position=0.0,
            initial_velocity=1.0,
            current_timestamp_ns=4_000_000_000,
            prior_events=(self.e1, self.e3),
            new_event=self.e2,
            alpha=0.5,
            beta=0.25,
            max_history_age_ns=2_500_000_000,
            max_replay_event_count=10,
        )
        args.update(overrides)
        return replay_delayed_measurements(**args)

    def test_oosm_is_detected_from_measurement_time_not_arrival_order(self):
        self.assertTrue(self.replay().is_out_of_sequence)

    def test_events_are_replayed_in_measurement_time_order(self):
        result = self.replay()
        self.assertEqual(result.processing_order, (("enc-A", 1), ("enc-A", 2), ("enc-A", 3)))

    def test_replay_from_oosm_recomputes_affected_suffix(self):
        result = self.replay()
        self.assertEqual(result.affected_suffix_event_count, 2)
        self.assertEqual(result.total_reprocessed_event_count, 3)

    def test_alpha_beta_replay_final_state(self):
        result = self.replay()
        self.assertAlmostEqual(result.final_position, 4.253125)
        self.assertAlmostEqual(result.final_velocity, 1.021875)

    def test_replay_steps_capture_innovations_and_corrections(self):
        result = self.replay()
        self.assertAlmostEqual(result.replay_steps[1].predicted_position, 2.15)
        self.assertAlmostEqual(result.replay_steps[1].residual, 0.35)
        self.assertAlmostEqual(result.replay_steps[1].corrected_position, 2.325)
        self.assertAlmostEqual(result.replay_steps[1].corrected_velocity, 1.1375)

    def test_replay_marks_state_estimate_recomputed(self):
        self.assertTrue(self.replay().state_estimate_recomputed)

    def test_same_measurement_set_is_arrival_order_independent(self):
        result_a = self.replay(prior_events=(self.e1, self.e3))
        result_b = self.replay(prior_events=(self.e3, self.e1))
        self.assertEqual(result_a.processing_order, result_b.processing_order)
        self.assertAlmostEqual(result_a.final_position, result_b.final_position)
        self.assertAlmostEqual(result_a.final_velocity, result_b.final_velocity)

    def test_in_sequence_new_event_only_affects_last_suffix(self):
        e2_early = MeasurementEvent(2_000_000_000, 2_100_000_000, "enc-A", 2, 2.5)
        e3_late = MeasurementEvent(3_000_000_000, 3_100_000_000, "enc-A", 3, 3.0)
        result = self.replay(prior_events=(self.e1, e2_early), new_event=e3_late)
        self.assertFalse(result.is_out_of_sequence)
        self.assertEqual(result.affected_suffix_event_count, 1)

    def test_single_event_replay(self):
        result = self.replay(prior_events=(), new_event=self.e1, current_timestamp_ns=2_000_000_000)
        self.assertTrue(result.accepted)
        self.assertEqual(result.total_reprocessed_event_count, 1)

    def test_zero_gains_preserve_constant_velocity_prediction(self):
        result = self.replay(alpha=0.0, beta=0.0)
        self.assertAlmostEqual(result.final_position, 4.0)
        self.assertAlmostEqual(result.final_velocity, 1.0)

    def test_unit_alpha_replaces_position_at_each_measurement(self):
        result = self.replay(alpha=1.0, beta=0.0)
        self.assertAlmostEqual(result.replay_steps[0].corrected_position, 1.2)
        self.assertAlmostEqual(result.replay_steps[1].corrected_position, 2.5)

    def test_unit_beta_applies_full_velocity_residual_correction(self):
        result = self.replay(alpha=0.0, beta=1.0)
        self.assertAlmostEqual(result.replay_steps[0].corrected_velocity, 1.2)

    def test_event_arrival_is_not_used_for_state_propagation(self):
        original = self.replay()
        changed_arrivals = (
            MeasurementEvent(1_000_000_000, 3_200_000_000, "enc-A", 1, 1.2),
            MeasurementEvent(3_000_000_000, 3_300_000_000, "enc-A", 3, 3.0),
        )
        result = self.replay(prior_events=changed_arrivals)
        self.assertAlmostEqual(original.final_position, result.final_position)
        self.assertAlmostEqual(original.final_velocity, result.final_velocity)

    def test_history_age_uses_measurement_event_time(self):
        result = self.replay(max_history_age_ns=1_999_999_999)
        self.assertEqual(result.status, "REJECT_HISTORY_WINDOW")

    def test_replay_event_budget_is_enforced(self):
        result = self.replay(max_replay_event_count=2)
        self.assertEqual(result.status, "REJECT_REPLAY_BUDGET")

    def test_new_event_must_be_latest_arrival(self):
        result = self.replay(new_event=MeasurementEvent(
            2_000_000_000, 3_000_000_000, "enc-A", 2, 2.5
        ))
        self.assertEqual(result.reason, "new_event_is_not_latest_arrival")

    def test_future_arrival_waits_for_current_time(self):
        result = self.replay(current_timestamp_ns=3_400_000_000)
        self.assertEqual(result.status, "WAIT_FOR_CURRENT_TIME")

    def test_future_measurement_waits_for_current_time(self):
        future = MeasurementEvent(5_000_000_000, 5_100_000_000, "enc-A", 2, 5.0)
        result = self.replay(new_event=future, current_timestamp_ns=4_000_000_000)
        self.assertEqual(result.status, "WAIT_FOR_CURRENT_TIME")

    def test_duplicate_source_sequence_is_rejected(self):
        duplicate = MeasurementEvent(2_000_000_000, 3_500_000_000, "enc-A", 1, 2.5)
        result = self.replay(new_event=duplicate)
        self.assertEqual(result.reason, "duplicate_source_sequence")

    def test_duplicate_measurement_epoch_is_rejected(self):
        duplicate = MeasurementEvent(3_000_000_000, 3_500_000_000, "enc-B", 9, 3.1)
        result = self.replay(new_event=duplicate)
        self.assertEqual(result.reason, "duplicate_measurement_epoch")

    def test_measurement_before_initial_state_is_rejected(self):
        old = MeasurementEvent(0, 1, "enc-B", 4, 0.0)
        result = self.replay(prior_events=(), new_event=old)
        self.assertEqual(result.reason, "measurement_not_after_initial_state")

    def test_measurement_after_arrival_is_rejected(self):
        invalid = MeasurementEvent(3_000_000_000, 2_900_000_000, "enc-B", 4, 3.0)
        result = self.replay(new_event=invalid)
        self.assertEqual(result.reason, "measurement_time_after_arrival")

    def test_invalid_event_type_is_rejected(self):
        result = self.replay(new_event="not-an-event")
        self.assertEqual(result.reason, "invalid_new_event_type")

    def test_invalid_prior_event_type_is_rejected(self):
        result = self.replay(prior_events=("bad",), new_event=self.e2)
        self.assertEqual(result.reason, "invalid_measurement_event_type")

    def test_non_finite_measurement_is_rejected(self):
        invalid = MeasurementEvent(2_000_000_000, 3_500_000_000, "enc-B", 4, math.nan)
        result = self.replay(new_event=invalid)
        self.assertEqual(result.reason, "invalid_event_position")


class ReplayInputValidationTests(unittest.TestCase):
    def base(self):
        return dict(
            initial_timestamp_ns=0,
            initial_position=0.0,
            initial_velocity=1.0,
            current_timestamp_ns=2_000_000_000,
            prior_events=(),
            new_event=MeasurementEvent(1_000_000_000, 1_100_000_000, "enc-A", 1, 1.2),
            alpha=0.5,
            beta=0.25,
            max_history_age_ns=2_000_000_000,
            max_replay_event_count=10,
        )

    def assess(self, **overrides):
        args = self.base()
        args.update(overrides)
        return replay_delayed_measurements(**args)

    def test_boolean_initial_timestamp_is_rejected(self):
        self.assertEqual(self.assess(initial_timestamp_ns=True).reason, "invalid_initial_timestamp")

    def test_boolean_current_timestamp_is_rejected(self):
        self.assertEqual(self.assess(current_timestamp_ns=True).reason, "invalid_current_timestamp")

    def test_current_time_before_initial_state_is_rejected(self):
        self.assertEqual(self.assess(initial_timestamp_ns=1, current_timestamp_ns=0).reason, "current_time_before_initial_state")

    def test_non_finite_initial_position_is_rejected(self):
        self.assertEqual(self.assess(initial_position=math.inf).reason, "invalid_initial_position")

    def test_non_finite_initial_velocity_is_rejected(self):
        self.assertEqual(self.assess(initial_velocity=math.nan).reason, "invalid_initial_velocity")

    def test_alpha_outside_declared_range_is_rejected(self):
        self.assertEqual(self.assess(alpha=1.1).reason, "invalid_alpha_gain")

    def test_beta_outside_declared_range_is_rejected(self):
        self.assertEqual(self.assess(beta=-0.1).reason, "invalid_beta_gain")

    def test_boolean_alpha_is_rejected(self):
        self.assertEqual(self.assess(alpha=True).reason, "invalid_alpha_gain")

    def test_invalid_max_replay_count_is_rejected(self):
        self.assertEqual(self.assess(max_replay_event_count=0).reason, "invalid_max_replay_event_count")

    def test_negative_history_age_is_rejected(self):
        self.assertEqual(self.assess(max_history_age_ns=-1).reason, "invalid_max_history_age")

    def test_non_container_prior_events_is_rejected(self):
        self.assertEqual(self.assess(prior_events="events").reason, "invalid_prior_events")


if __name__ == "__main__":
    unittest.main()
