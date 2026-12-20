import unittest

from servo_encoder_direction_segments import segment_encoder_direction_reversals
from servo_encoder_mt_velocity import estimate_t_method


class DirectionSegmentationTests(unittest.TestCase):
    def test_increasing_sequence_returns_one_forward_segment(self):
        result = segment_encoder_direction_reversals([0, 10, 20], [0, 1, 2])
        self.assertTrue(result.accepted)
        self.assertEqual(len(result.segments), 1)
        self.assertEqual(result.segments[0].direction, 1)

    def test_decreasing_sequence_returns_one_reverse_segment(self):
        result = segment_encoder_direction_reversals([0, 10, 20], [8, 7, 6])
        self.assertTrue(result.accepted)
        self.assertEqual(len(result.segments), 1)
        self.assertEqual(result.segments[0].direction, -1)

    def test_single_reversal_splits_into_two_segments(self):
        result = segment_encoder_direction_reversals([0, 10, 20, 30, 40], [0, 1, 2, 1, 0])
        self.assertEqual(result.status, "SEGMENTED_AT_REVERSALS")
        self.assertEqual(
            [(s.start_event_index, s.end_event_index, s.direction) for s in result.segments],
            [(0, 2, 1), (2, 4, -1)],
        )

    def test_multiple_reversals_split_each_monotonic_run(self):
        result = segment_encoder_direction_reversals(
            [0, 10, 20, 30, 40, 50], [0, 1, 0, 1, 2, 1]
        )
        self.assertEqual(
            [(s.start_event_index, s.end_event_index, s.direction) for s in result.segments],
            [(0, 1, 1), (1, 2, -1), (2, 4, 1), (4, 5, -1)],
        )

    def test_reversal_pivot_event_is_shared(self):
        result = segment_encoder_direction_reversals([0, 10, 20, 30], [3, 4, 3, 2])
        self.assertEqual(result.segments[0].edge_counts[-1], 4)
        self.assertEqual(result.segments[1].edge_counts[0], 4)
        self.assertEqual(result.segments[0].edge_timestamps_ns[-1], 10)
        self.assertEqual(result.segments[1].edge_timestamps_ns[0], 10)

    def test_each_original_edge_interval_is_assigned_once(self):
        timestamps = [0, 10, 20, 30, 40, 50, 60]
        counts = [0, 1, 2, 1, 0, 1, 2]
        result = segment_encoder_direction_reversals(timestamps, counts)
        covered_intervals = sum(
            len(segment.edge_counts) - 1 for segment in result.segments
        )
        self.assertEqual(covered_intervals, len(counts) - 1)

    def test_every_segment_is_strictly_monotonic(self):
        result = segment_encoder_direction_reversals(
            [0, 10, 20, 30, 40, 50], [5, 6, 5, 4, 5, 6]
        )
        for segment in result.segments:
            deltas = [
                b - a for a, b in zip(segment.edge_counts, segment.edge_counts[1:])
            ]
            self.assertTrue(all(d > 0 for d in deltas) or all(d < 0 for d in deltas))

    def test_each_segment_can_be_passed_to_t_estimator(self):
        result = segment_encoder_direction_reversals(
            [0, 10_000_000, 20_000_000, 30_000_000, 40_000_000],
            [0, 1, 2, 1, 0],
        )
        estimates = [
            estimate_t_method(
                segment.edge_timestamps_ns,
                segment.edge_counts,
                1000,
                100,
                "synthetic-clock",
            )
            for segment in result.segments
        ]
        self.assertTrue(all(estimate.accepted for estimate in estimates))
        self.assertEqual([estimate.direction for estimate in estimates], [1, -1])

    def test_single_direction_status_is_explicit(self):
        result = segment_encoder_direction_reversals([1, 3, 5], [10, 11, 12])
        self.assertEqual(result.status, "SINGLE_DIRECTION")
        self.assertEqual(result.reversal_pivot_indices, ())

    def test_reversal_status_and_pivot_indices_are_explicit(self):
        result = segment_encoder_direction_reversals(
            [0, 10, 20, 30, 40, 50], [10, 11, 10, 11, 10, 9]
        )
        self.assertEqual(result.status, "SEGMENTED_AT_REVERSALS")
        self.assertEqual(result.reversal_pivot_indices, (1, 2, 3, 4))

    def test_tuple_inputs_are_supported(self):
        result = segment_encoder_direction_reversals((0, 1, 2), (4, 5, 6))
        self.assertTrue(result.accepted)
        self.assertEqual(result.segments[0].edge_counts, (4, 5, 6))

    def test_input_sequences_are_not_modified(self):
        timestamps = [0, 1, 2, 3]
        counts = [0, 1, 0, 1]
        before_timestamps = timestamps[:]
        before_counts = counts[:]
        segment_encoder_direction_reversals(timestamps, counts)
        self.assertEqual(timestamps, before_timestamps)
        self.assertEqual(counts, before_counts)

    def test_pivot_indices_point_to_shared_turning_events(self):
        result = segment_encoder_direction_reversals([0, 1, 2, 3, 4], [0, 1, 0, 1, 0])
        self.assertEqual(result.reversal_pivot_indices, (1, 2, 3))
        for pivot, left, right in zip(
            result.reversal_pivot_indices, result.segments, result.segments[1:]
        ):
            self.assertEqual(left.end_event_index, pivot)
            self.assertEqual(right.start_event_index, pivot)

    def test_segment_event_arrays_are_immutable_tuples(self):
        result = segment_encoder_direction_reversals([0, 1, 2], [2, 1, 0])
        self.assertIsInstance(result.segments, tuple)
        self.assertIsInstance(result.segments[0].edge_counts, tuple)
        self.assertIsInstance(result.segments[0].edge_timestamps_ns, tuple)

    def test_one_event_is_indeterminate(self):
        result = segment_encoder_direction_reversals([0], [0])
        self.assertEqual(result.status, "INDETERMINATE")
        self.assertEqual(result.reason, "at_least_two_edge_events_required")

    def test_empty_sequences_are_indeterminate(self):
        result = segment_encoder_direction_reversals([], [])
        self.assertFalse(result.accepted)
        self.assertEqual(result.reason, "at_least_two_edge_events_required")

    def test_mismatched_lengths_are_indeterminate(self):
        result = segment_encoder_direction_reversals([0, 1, 2], [0, 1])
        self.assertEqual(result.reason, "timestamp_count_length_mismatch")

    def test_timestamp_sequence_type_is_required(self):
        result = segment_encoder_direction_reversals("012", [0, 1, 2])
        self.assertEqual(result.reason, "timestamps_must_be_tuple_or_list")

    def test_count_sequence_type_is_required(self):
        result = segment_encoder_direction_reversals([0, 1, 2], "012")
        self.assertEqual(result.reason, "counts_must_be_tuple_or_list")

    def test_boolean_timestamp_is_rejected(self):
        result = segment_encoder_direction_reversals([0, True, 2], [0, 1, 2])
        self.assertEqual(result.reason, "invalid_edge_timestamp")

    def test_boolean_count_is_rejected(self):
        result = segment_encoder_direction_reversals([0, 1, 2], [0, True, 2])
        self.assertEqual(result.reason, "invalid_unwrapped_edge_count")

    def test_float_timestamp_is_rejected(self):
        result = segment_encoder_direction_reversals([0, 1.5, 2], [0, 1, 2])
        self.assertEqual(result.reason, "invalid_edge_timestamp")

    def test_float_count_is_rejected(self):
        result = segment_encoder_direction_reversals([0, 1, 2], [0, 1.0, 2])
        self.assertEqual(result.reason, "invalid_unwrapped_edge_count")

    def test_negative_timestamp_is_rejected(self):
        result = segment_encoder_direction_reversals([-1, 1, 2], [0, 1, 2])
        self.assertEqual(result.reason, "invalid_edge_timestamp")

    def test_negative_unwrapped_count_is_rejected(self):
        result = segment_encoder_direction_reversals([0, 1, 2], [-1, 0, 1])
        self.assertEqual(result.reason, "invalid_unwrapped_edge_count")

    def test_timestamp_above_exact_integer_limit_is_rejected(self):
        result = segment_encoder_direction_reversals([0, 2**53 + 1], [0, 1])
        self.assertEqual(result.reason, "invalid_edge_timestamp")

    def test_count_above_exact_integer_limit_is_rejected(self):
        result = segment_encoder_direction_reversals([0, 1], [0, 2**53 + 1])
        self.assertEqual(result.reason, "invalid_unwrapped_edge_count")

    def test_duplicate_timestamps_are_rejected(self):
        result = segment_encoder_direction_reversals([0, 1, 1], [0, 1, 2])
        self.assertEqual(result.reason, "edge_timestamps_not_strictly_increasing")

    def test_decreasing_timestamps_are_rejected(self):
        result = segment_encoder_direction_reversals([0, 2, 1], [0, 1, 2])
        self.assertEqual(result.reason, "edge_timestamps_not_strictly_increasing")

    def test_zero_count_delta_is_rejected(self):
        result = segment_encoder_direction_reversals([0, 1, 2], [0, 1, 1])
        self.assertEqual(result.reason, "zero_count_transition_in_edge_event_stream")

    def test_alternating_directions_keep_two_event_minimum(self):
        result = segment_encoder_direction_reversals([0, 1, 2, 3], [0, 1, 0, 1])
        self.assertTrue(
            all(len(segment.edge_counts) >= 2 for segment in result.segments)
        )

    def test_event_limit_is_enforced(self):
        timestamps = list(range(100_001))
        counts = list(range(100_001))
        result = segment_encoder_direction_reversals(timestamps, counts)
        self.assertEqual(result.reason, "event_limit_exceeded")

    def test_multiple_reversals_preserve_each_interval_direction(self):
        counts = [0, 1, 2, 1, 0, 1, 2, 1, 0]
        timestamps = list(range(len(counts)))
        result = segment_encoder_direction_reversals(timestamps, counts)
        original_directions = [
            1 if b > a else -1 for a, b in zip(counts, counts[1:])
        ]
        segmented_directions = [
            segment.direction
            for segment in result.segments
            for _ in range(len(segment.edge_counts) - 1)
        ]
        self.assertEqual(segmented_directions, original_directions)


if __name__ == "__main__":
    unittest.main()
