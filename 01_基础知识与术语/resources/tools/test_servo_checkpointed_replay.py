import dataclasses
import math
import unittest

from servo_chronological_replay import MeasurementEvent, replay_delayed_measurements
from servo_checkpointed_replay import build_replay_checkpoints, replay_with_checkpoints


class CheckpointBuildTests(unittest.TestCase):
    def setUp(self):
        self.events = tuple(
            MeasurementEvent(
                i * 1_000_000_000,
                i * 1_000_000_000 + 100_000_000,
                "enc-A",
                i,
                1.0 + i * 0.98 + (0.03 if i % 2 else -0.02),
            )
            for i in range(1, 13)
        )

    def build(self, **overrides):
        args = dict(
            initial_timestamp_ns=0,
            initial_position=0.0,
            initial_velocity=1.0,
            prior_events=self.events,
            alpha=0.45,
            beta=0.2,
            checkpoint_interval_count=3,
        )
        args.update(overrides)
        return build_replay_checkpoints(**args)

    def test_baseline_and_periodic_checkpoints(self):
        result = self.build()
        self.assertTrue(result.accepted)
        self.assertEqual([cp.event_count for cp in result.checkpoints], [0, 3, 6, 9, 12])

    def test_partial_final_checkpoint_is_retained(self):
        result = self.build(prior_events=self.events[:10], checkpoint_interval_count=4)
        self.assertEqual([cp.event_count for cp in result.checkpoints], [0, 4, 8, 10])

    def test_empty_event_log_has_baseline_only(self):
        self.assertEqual([cp.event_count for cp in self.build(prior_events=()).checkpoints], [0])

    def test_checkpoint_digests_exist(self):
        result = self.build()
        self.assertTrue(all(len(cp.prefix_digest) == 64 for cp in result.checkpoints))
        self.assertTrue(all(len(cp.state_digest) == 64 for cp in result.checkpoints))

    def test_boolean_interval_rejected(self):
        self.assertEqual(self.build(checkpoint_interval_count=True).reason, "invalid_checkpoint_interval_count")

    def test_zero_interval_rejected(self):
        self.assertEqual(self.build(checkpoint_interval_count=0).reason, "invalid_checkpoint_interval_count")

    def test_prior_events_must_be_chronological(self):
        result = self.build(prior_events=(self.events[1], self.events[0]))
        self.assertEqual(result.reason, "prior_events_not_strictly_chronological")

    def test_duplicate_source_sequence_rejected(self):
        duplicate = MeasurementEvent(13_000_000_000, 13_100_000_000, "enc-A", 1, 14.0)
        result = self.build(prior_events=self.events + (duplicate,))
        self.assertEqual(result.reason, "duplicate_source_sequence")

    def test_invalid_baseline_rejected(self):
        self.assertEqual(self.build(initial_position=math.nan).reason, "invalid_initial_position")


class CheckpointedReplayEquivalenceTests(unittest.TestCase):
    def setUp(self):
        self.events = tuple(
            MeasurementEvent(
                i * 1_000_000_000,
                i * 1_000_000_000 + 100_000_000,
                "enc-A",
                i,
                1.0 + i * 0.98 + (0.03 if i % 2 else -0.02),
            )
            for i in range(1, 13)
        )
        self.new_event = MeasurementEvent(6_500_000_000, 13_000_000_000, "enc-A", 99, 7.34)

    def full_replay(self):
        return replay_delayed_measurements(
            initial_timestamp_ns=0,
            initial_position=0.0,
            initial_velocity=1.0,
            current_timestamp_ns=14_000_000_000,
            prior_events=self.events,
            new_event=self.new_event,
            alpha=0.45,
            beta=0.2,
            max_history_age_ns=10_000_000_000,
            max_replay_event_count=100,
        )

    def checkpointed(self, interval, **overrides):
        build = build_replay_checkpoints(
            0, 0.0, 1.0, self.events, 0.45, 0.2, interval
        )
        self.assertTrue(build.accepted, build.reason)
        args = dict(
            initial_timestamp_ns=0,
            initial_position=0.0,
            initial_velocity=1.0,
            current_timestamp_ns=14_000_000_000,
            prior_events=self.events,
            new_event=self.new_event,
            checkpoints=build.checkpoints,
            alpha=0.45,
            beta=0.2,
            max_history_age_ns=10_000_000_000,
            max_replay_event_count=100,
            checkpoint_interval_count=interval,
        )
        args.update(overrides)
        return replay_with_checkpoints(**args), build

    def test_checkpointed_result_matches_full_replay_for_multiple_intervals(self):
        full = self.full_replay()
        for interval in (1, 2, 3, 4, 5, 6, 12, 20):
            with self.subTest(interval=interval):
                result, _ = self.checkpointed(interval)
                self.assertTrue(result.accepted, result.reason)
                self.assertAlmostEqual(result.final_position, full.final_position, places=12)
                self.assertAlmostEqual(result.final_velocity, full.final_velocity, places=12)
                self.assertEqual(result.processing_order, full.processing_order)

    def test_replay_count_matches_checkpoint_interval_formula(self):
        total_merged = len(self.events) + 1
        expected = {1: 6, 2: 6, 3: 6, 4: 4, 5: 5, 6: 6, 12: 0, 20: 0}
        for interval, checkpoint_count in expected.items():
            with self.subTest(interval=interval):
                result, _ = self.checkpointed(interval)
                self.assertEqual(result.selected_checkpoint_event_count, checkpoint_count)
                self.assertEqual(result.reprocessed_event_count, total_merged - checkpoint_count)
                self.assertEqual(result.pre_insert_replayed_event_count, 6 - checkpoint_count)

    def test_checkpoint_storage_count_decreases_with_larger_interval(self):
        counts = [len(self.checkpointed(k)[1].checkpoints) for k in (1, 2, 3, 4, 6, 12, 20)]
        self.assertEqual(counts, [13, 7, 5, 4, 3, 2, 2])

    def test_affected_suffix_is_independent_of_checkpoint_interval(self):
        results = [self.checkpointed(k)[0] for k in (1, 2, 4, 12)]
        self.assertEqual({item.affected_suffix_event_count for item in results}, {7})

    def test_checkpoint_digest_detects_corrupted_state(self):
        _, build = self.checkpointed(3)
        corrupted = dataclasses.replace(build.checkpoints[2], position=999.0)
        checkpoints = build.checkpoints[:2] + (corrupted,) + build.checkpoints[3:]
        result = replay_with_checkpoints(
            0, 0.0, 1.0, 14_000_000_000, self.events, self.new_event,
            checkpoints, 0.45, 0.2, 10_000_000_000, 100, 3
        )
        self.assertEqual(result.reason, "checkpoint_state_digest_mismatch")

    def test_checkpoint_gain_mismatch_rejected(self):
        _, build = self.checkpointed(3)
        result = replay_with_checkpoints(
            0, 0.0, 1.0, 14_000_000_000, self.events, self.new_event,
            build.checkpoints, 0.5, 0.2, 10_000_000_000, 100, 3
        )
        self.assertEqual(result.reason, "checkpoint_gain_mismatch")

    def test_checkpoint_rejects_changed_prefix_event_value(self):
        _, build = self.checkpointed(3)
        changed = list(self.events)
        changed[0] = dataclasses.replace(changed[0], measured_position=99.0)
        result = replay_with_checkpoints(
            0, 0.0, 1.0, 14_000_000_000, tuple(changed), self.new_event,
            build.checkpoints, 0.45, 0.2, 10_000_000_000, 100, 3
        )
        self.assertEqual(result.reason, "checkpoint_prefix_digest_mismatch")

    def test_checkpoint_interval_mismatch_rejected(self):
        _, build = self.checkpointed(3)
        result = replay_with_checkpoints(
            0, 0.0, 1.0, 14_000_000_000, self.events, self.new_event,
            build.checkpoints, 0.45, 0.2, 10_000_000_000, 100, 2
        )
        self.assertEqual(result.reason, "checkpoint_interval_mismatch")

    def test_checkpoint_baseline_mismatch_rejected(self):
        _, build = self.checkpointed(3)
        result = replay_with_checkpoints(
            0, 1.0, 1.0, 14_000_000_000, self.events, self.new_event,
            build.checkpoints, 0.45, 0.2, 10_000_000_000, 100, 3
        )
        self.assertEqual(result.reason, "checkpoint_baseline_mismatch")

    def test_checkpoint_missing_baseline_rejected(self):
        _, build = self.checkpointed(3)
        result = replay_with_checkpoints(
            0, 0.0, 1.0, 14_000_000_000, self.events, self.new_event,
            build.checkpoints[1:], 0.45, 0.2, 10_000_000_000, 100, 3
        )
        self.assertEqual(result.reason, "baseline_checkpoint_missing")

    def test_replay_budget_applies_to_reprocessed_suffix(self):
        result, _ = self.checkpointed(3, max_replay_event_count=6)
        self.assertEqual(result.status, "REJECT_REPLAY_BUDGET")

    def test_history_age_uses_measurement_timestamp(self):
        result, _ = self.checkpointed(3, max_history_age_ns=7_499_999_999)
        self.assertEqual(result.status, "REJECT_HISTORY_WINDOW")

    def test_in_sequence_measurement_uses_final_checkpoint(self):
        new_event = MeasurementEvent(13_000_000_000, 13_500_000_000, "enc-A", 99, 13.0)
        build = build_replay_checkpoints(0, 0.0, 1.0, self.events, 0.45, 0.2, 3)
        result = replay_with_checkpoints(
            0, 0.0, 1.0, 14_000_000_000, self.events, new_event,
            build.checkpoints, 0.45, 0.2, 10_000_000_000, 10, 3
        )
        self.assertEqual(result.selected_checkpoint_event_count, 12)
        self.assertEqual(result.reprocessed_event_count, 1)

    def test_future_event_waits_for_current_time(self):
        future = MeasurementEvent(15_000_000_000, 15_100_000_000, "enc-A", 99, 15.0)
        build = build_replay_checkpoints(0, 0.0, 1.0, self.events, 0.45, 0.2, 3)
        result = replay_with_checkpoints(
            0, 0.0, 1.0, 14_000_000_000, self.events, future,
            build.checkpoints, 0.45, 0.2, 10_000_000_000, 10, 3
        )
        self.assertEqual(result.status, "WAIT_FOR_CURRENT_TIME")

    def test_new_event_must_be_latest_arrival(self):
        older = dataclasses.replace(self.new_event, arrival_timestamp_ns=12_000_000_000)
        build = build_replay_checkpoints(0, 0.0, 1.0, self.events, 0.45, 0.2, 3)
        result = replay_with_checkpoints(
            0, 0.0, 1.0, 14_000_000_000, self.events, older,
            build.checkpoints, 0.45, 0.2, 10_000_000_000, 100, 3
        )
        self.assertEqual(result.reason, "new_event_is_not_latest_arrival")

    def test_non_chronological_prior_event_log_rejected(self):
        build = build_replay_checkpoints(0, 0.0, 1.0, self.events, 0.45, 0.2, 3)
        unordered = (self.events[1], self.events[0]) + self.events[2:]
        result = replay_with_checkpoints(
            0, 0.0, 1.0, 14_000_000_000, unordered, self.new_event,
            build.checkpoints, 0.45, 0.2, 10_000_000_000, 100, 3
        )
        self.assertEqual(result.reason, "prior_events_not_strictly_chronological")

    def test_invalid_checkpoint_type_rejected(self):
        _, build = self.checkpointed(3)
        result = replay_with_checkpoints(
            0, 0.0, 1.0, 14_000_000_000, self.events, self.new_event,
            ("bad",) + build.checkpoints[1:], 0.45, 0.2, 10_000_000_000, 100, 3
        )
        self.assertEqual(result.reason, "invalid_checkpoint_type")

    def test_boolean_replay_budget_rejected(self):
        result, _ = self.checkpointed(3, max_replay_event_count=True)
        self.assertEqual(result.reason, "invalid_max_replay_event_count")


if __name__ == "__main__":
    unittest.main()
