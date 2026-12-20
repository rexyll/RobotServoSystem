import unittest
from fractions import Fraction

from servo_encoder_sampling_adequacy import assess_quadrature_sampling_adequacy


class QuadratureSamplingAdequacyTests(unittest.TestCase):
    def assess(self, timestamps, **overrides):
        args = dict(
            line_cycles_per_revolution=15_000,
            max_abs_speed_rpm=1,
            per_timestamp_uncertainty_ns=0,
        )
        args.update(overrides)
        return assess_quadrature_sampling_adequacy(timestamps, **args)

    def test_max_state_transition_rate_is_x4(self):
        result = self.assess([0, 100], line_cycles_per_revolution=1024, max_abs_speed_rpm=3000)
        self.assertEqual(result.max_state_transition_rate_hz, Fraction(204_800, 1))

    def test_minimum_edge_interval_uses_four_states_per_line_cycle(self):
        result = self.assess([0, 100], line_cycles_per_revolution=1000, max_abs_speed_rpm=3000)
        self.assertEqual(result.minimum_edge_interval_ns, Fraction(15_000_000_000, 3_000_000))

    def test_gap_strictly_below_edge_period_is_guaranteed(self):
        result = self.assess([0, 999_999])
        self.assertEqual(result.status, "SUFFICIENT_FOR_AT_MOST_ONE_STATE_CHANGE")
        self.assertEqual(result.gaps[0].status, "GUARANTEED_AT_MOST_ONE_STATE_CHANGE")

    def test_gap_equal_to_edge_period_is_not_guaranteed(self):
        result = self.assess([0, 1_000_000])
        self.assertEqual(result.status, "NOT_GUARANTEED")
        self.assertEqual(result.gaps[0].margin_ns, Fraction(0, 1))

    def test_gap_above_edge_period_is_not_guaranteed(self):
        result = self.assess([0, 1_000_001])
        self.assertEqual(result.gaps[0].status, "NOT_GUARANTEED")
        self.assertLess(result.gaps[0].margin_ns, 0)

    def test_timestamp_uncertainty_is_added_at_both_endpoints(self):
        result = self.assess([0, 999_998], per_timestamp_uncertainty_ns=1)
        self.assertEqual(result.gaps[0].worst_case_gap_ns, 1_000_000)
        self.assertEqual(result.gaps[0].status, "NOT_GUARANTEED")

    def test_uncertainty_can_move_observed_gap_outside_bound(self):
        result = self.assess([0, 999_996], per_timestamp_uncertainty_ns=2)
        self.assertEqual(result.gaps[0].worst_case_gap_ns, 1_000_000)
        self.assertEqual(result.status, "NOT_GUARANTEED")

    def test_uncertainty_margin_is_reported_exactly(self):
        result = self.assess([0, 999_990], per_timestamp_uncertainty_ns=2)
        self.assertEqual(result.gaps[0].margin_ns, Fraction(6, 1))

    def test_each_gap_is_assessed_independently(self):
        result = self.assess([0, 100, 1_000_100, 1_000_200])
        self.assertEqual(result.guaranteed_gap_count, 2)
        self.assertEqual(result.unproven_gap_count, 1)
        self.assertEqual(
            [gap.status for gap in result.gaps],
            [
                "GUARANTEED_AT_MOST_ONE_STATE_CHANGE",
                "NOT_GUARANTEED",
                "GUARANTEED_AT_MOST_ONE_STATE_CHANGE",
            ],
        )

    def test_one_unproven_gap_makes_overall_result_not_guaranteed(self):
        result = self.assess([0, 10, 1_000_010])
        self.assertEqual(result.status, "NOT_GUARANTEED")

    def test_higher_line_resolution_shortens_minimum_edge_interval(self):
        lower = self.assess([0, 100], line_cycles_per_revolution=1000)
        higher = self.assess([0, 100], line_cycles_per_revolution=2000)
        self.assertEqual(higher.minimum_edge_interval_ns, lower.minimum_edge_interval_ns / 2)

    def test_higher_maximum_speed_shortens_minimum_edge_interval(self):
        lower = self.assess([0, 100], max_abs_speed_rpm=1)
        higher = self.assess([0, 100], max_abs_speed_rpm=2)
        self.assertEqual(higher.minimum_edge_interval_ns, lower.minimum_edge_interval_ns / 2)

    def test_direction_is_irrelevant_to_absolute_speed_bound(self):
        result = self.assess([0, 999_999], max_abs_speed_rpm=1)
        self.assertEqual(result.max_abs_speed_rpm, 1)
        self.assertEqual(result.status, "SUFFICIENT_FOR_AT_MOST_ONE_STATE_CHANGE")

    def test_two_samples_are_sufficient_for_one_gap(self):
        result = self.assess([0, 10])
        self.assertTrue(result.accepted)
        self.assertEqual(len(result.gaps), 1)

    def test_multiple_samples_return_all_gaps(self):
        result = self.assess([0, 10, 20, 30])
        self.assertEqual(len(result.gaps), 3)

    def test_sample_interval_index_is_one_based(self):
        result = self.assess([0, 10, 20])
        self.assertEqual([gap.sample_index for gap in result.gaps], [1, 2])

    def test_zero_time_uncertainty_preserves_observed_gap(self):
        result = self.assess([0, 100], per_timestamp_uncertainty_ns=0)
        self.assertEqual(result.gaps[0].worst_case_gap_ns, 100)

    def test_fractional_minimum_edge_interval_is_exact(self):
        result = self.assess([0, 1], line_cycles_per_revolution=1024, max_abs_speed_rpm=3000)
        self.assertEqual(result.minimum_edge_interval_ns, Fraction(15_000_000_000, 3_072_000))

    def test_fractional_boundary_is_compared_without_float_rounding(self):
        period = Fraction(15_000_000_000, 3_072_000)
        safe_gap = period.numerator // period.denominator
        result = self.assess([0, safe_gap], line_cycles_per_revolution=1024, max_abs_speed_rpm=3000)
        self.assertEqual(result.gaps[0].status, "GUARANTEED_AT_MOST_ONE_STATE_CHANGE")

    def test_zero_uncertainty_is_allowed(self):
        self.assertTrue(self.assess([0, 1], per_timestamp_uncertainty_ns=0).accepted)

    def test_negative_uncertainty_is_rejected(self):
        self.assertEqual(self.assess([0, 1], per_timestamp_uncertainty_ns=-1).reason, "invalid_per_timestamp_uncertainty")

    def test_boolean_uncertainty_is_rejected(self):
        self.assertEqual(self.assess([0, 1], per_timestamp_uncertainty_ns=True).reason, "invalid_per_timestamp_uncertainty")

    def test_too_large_uncertainty_is_rejected(self):
        self.assertEqual(self.assess([0, 1], per_timestamp_uncertainty_ns=2**53 + 1).reason, "invalid_per_timestamp_uncertainty")

    def test_zero_line_cycles_is_rejected(self):
        self.assertEqual(self.assess([0, 1], line_cycles_per_revolution=0).reason, "invalid_line_cycles_per_revolution")

    def test_boolean_line_cycles_is_rejected(self):
        self.assertEqual(self.assess([0, 1], line_cycles_per_revolution=True).reason, "invalid_line_cycles_per_revolution")

    def test_float_line_cycles_is_rejected(self):
        self.assertEqual(self.assess([0, 1], line_cycles_per_revolution=1024.0).reason, "invalid_line_cycles_per_revolution")

    def test_negative_maximum_speed_is_rejected(self):
        self.assertEqual(self.assess([0, 1], max_abs_speed_rpm=-1).reason, "invalid_max_abs_speed_rpm")

    def test_zero_maximum_speed_is_rejected(self):
        self.assertEqual(self.assess([0, 1], max_abs_speed_rpm=0).reason, "invalid_max_abs_speed_rpm")

    def test_boolean_maximum_speed_is_rejected(self):
        self.assertEqual(self.assess([0, 1], max_abs_speed_rpm=True).reason, "invalid_max_abs_speed_rpm")

    def test_float_maximum_speed_is_rejected(self):
        self.assertEqual(self.assess([0, 1], max_abs_speed_rpm=100.0).reason, "invalid_max_abs_speed_rpm")

    def test_too_large_line_cycles_is_rejected(self):
        self.assertEqual(self.assess([0, 1], line_cycles_per_revolution=2**53 + 1).reason, "invalid_line_cycles_per_revolution")

    def test_negative_sample_timestamp_is_rejected(self):
        self.assertEqual(self.assess([-1, 0]).reason, "invalid_sample_timestamp")

    def test_boolean_sample_timestamp_is_rejected(self):
        self.assertEqual(self.assess([0, True]).reason, "invalid_sample_timestamp")

    def test_float_sample_timestamp_is_rejected(self):
        self.assertEqual(self.assess([0, 1.0]).reason, "invalid_sample_timestamp")

    def test_nonmonotonic_sample_timestamps_are_rejected(self):
        self.assertEqual(self.assess([0, 2, 1]).reason, "sample_timestamps_not_strictly_increasing")

    def test_duplicate_sample_timestamps_are_rejected(self):
        self.assertEqual(self.assess([0, 1, 1]).reason, "sample_timestamps_not_strictly_increasing")

    def test_too_large_sample_timestamp_is_rejected(self):
        self.assertEqual(self.assess([0, 2**53 + 1]).reason, "invalid_sample_timestamp")

    def test_empty_timestamps_are_rejected(self):
        self.assertEqual(self.assess([]).reason, "at_least_two_sample_timestamps_required")

    def test_single_timestamp_is_rejected(self):
        self.assertEqual(self.assess([1]).reason, "at_least_two_sample_timestamps_required")

    def test_non_sequence_timestamps_are_rejected(self):
        self.assertEqual(self.assess("012").reason, "sample_timestamps_must_be_tuple_or_list")

    def test_sample_limit_is_enforced(self):
        timestamps = list(range(100_001))
        self.assertEqual(self.assess(timestamps).reason, "sample_limit_exceeded")

    def test_input_sequence_is_not_modified(self):
        timestamps = [0, 100, 200]
        before = timestamps[:]
        self.assess(timestamps)
        self.assertEqual(timestamps, before)


if __name__ == "__main__":
    unittest.main()
