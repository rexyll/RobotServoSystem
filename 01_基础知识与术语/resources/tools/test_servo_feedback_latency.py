import math
import unittest

from servo_feedback_latency import (
    LatencyStage,
    assess_feedback_latency,
    moving_average_group_delay_ns,
)


class MovingAverageDelayTests(unittest.TestCase):
    def test_single_sample_has_zero_delay(self):
        self.assertEqual(moving_average_group_delay_ns(1, 1_000_000), 0.0)

    def test_even_window_delay(self):
        self.assertEqual(moving_average_group_delay_ns(4, 100_000), 150_000.0)

    def test_odd_window_delay(self):
        self.assertEqual(moving_average_group_delay_ns(5, 20_000), 40_000.0)

    def test_invalid_window_zero(self):
        with self.assertRaisesRegex(ValueError, "window_length"):
            moving_average_group_delay_ns(0, 1000)

    def test_invalid_window_bool(self):
        with self.assertRaises(ValueError):
            moving_average_group_delay_ns(True, 1000)

    def test_invalid_sample_period_zero(self):
        with self.assertRaisesRegex(ValueError, "sample_period"):
            moving_average_group_delay_ns(3, 0)

    def test_invalid_sample_period_negative(self):
        with self.assertRaises(ValueError):
            moving_average_group_delay_ns(3, -1)


class FeedbackLatencyTests(unittest.TestCase):
    def setUp(self):
        self.stages = (
            LatencyStage("decode", 20_000, 2_000),
            LatencyStage("transport", 50_000, 5_000),
            LatencyStage("scheduler", 10_000, 3_000),
        )

    def assess(self, **overrides):
        args = dict(
            measurement_timestamp_ns=1_000_000,
            controller_consume_timestamp_ns=1_100_000,
            timestamp_uncertainty_ns=2_000,
            stages=self.stages,
            max_pipeline_latency_ns=100_000,
            filter_group_delay_ns=0.0,
            filter_delay_already_in_timestamp=False,
            max_effective_feedback_age_ns=120_000,
            max_timestamp_uncertainty_ns=3_000,
        )
        args.update(overrides)
        return assess_feedback_latency(**args)

    def test_pipeline_nominal_sum(self):
        self.assertEqual(self.assess().pipeline_nominal_latency_ns, 80_000)

    def test_pipeline_upper_bound_sum(self):
        self.assertEqual(self.assess().pipeline_upper_bound_ns, 90_000)

    def test_observed_sample_age(self):
        self.assertEqual(self.assess().observed_sample_age_ns, 100_000)

    def test_within_all_budgets(self):
        r = self.assess()
        self.assertTrue(r.accepted)
        self.assertEqual(r.status, "WITHIN_DECLARED_BUDGETS")

    def test_filter_delay_adds_to_effective_age(self):
        r = self.assess(filter_group_delay_ns=15_000)
        self.assertEqual(r.effective_feedback_age_ns, 115_000)
        self.assertTrue(r.accepted)

    def test_filter_delay_exceeds_effective_age_budget(self):
        r = self.assess(filter_group_delay_ns=20_000)
        self.assertFalse(r.accepted)
        self.assertIn("effective_feedback_age_budget_exceeded", r.violations)

    def test_no_double_count_when_timestamp_already_includes_filter_delay(self):
        r = self.assess(
            filter_group_delay_ns=20_000,
            filter_delay_already_in_timestamp=True,
        )
        self.assertEqual(r.effective_feedback_age_ns, 100_000)
        self.assertTrue(r.accepted)

    def test_pipeline_budget_uses_conservative_upper_bound(self):
        r = self.assess(max_pipeline_latency_ns=89_999)
        self.assertFalse(r.accepted)
        self.assertIn("pipeline_latency_budget_exceeded", r.violations)

    def test_nominal_pipeline_below_budget_but_upper_bound_exceeds(self):
        r = self.assess(max_pipeline_latency_ns=85_000)
        self.assertFalse(r.accepted)
        self.assertEqual(r.pipeline_nominal_latency_ns, 80_000)
        self.assertEqual(r.pipeline_upper_bound_ns, 90_000)

    def test_timestamp_uncertainty_budget(self):
        r = self.assess(timestamp_uncertainty_ns=4_000)
        self.assertFalse(r.accepted)
        self.assertIn("timestamp_uncertainty_budget_exceeded", r.violations)

    def test_uncertainty_included_in_age_bound(self):
        r = self.assess(
            timestamp_uncertainty_ns=5_000,
            max_effective_feedback_age_ns=104_000,
            max_timestamp_uncertainty_ns=10_000,
        )
        self.assertIn("effective_feedback_age_budget_exceeded", r.violations)

    def test_multiple_violations_are_reported(self):
        r = self.assess(
            filter_group_delay_ns=30_000,
            max_pipeline_latency_ns=1,
            max_effective_feedback_age_ns=10,
            timestamp_uncertainty_ns=5_000,
            max_timestamp_uncertainty_ns=1,
        )
        self.assertEqual(len(r.violations), 3)

    def test_consume_before_measurement(self):
        r = self.assess(controller_consume_timestamp_ns=999_999)
        self.assertEqual(r.reason, "controller_consume_precedes_measurement")

    def test_invalid_negative_uncertainty(self):
        r = self.assess(timestamp_uncertainty_ns=-1)
        self.assertEqual(r.status, "INDETERMINATE")

    def test_invalid_nan_filter_delay(self):
        r = self.assess(filter_group_delay_ns=math.nan)
        self.assertEqual(r.reason, "invalid_filter_group_delay")

    def test_invalid_infinite_filter_delay(self):
        r = self.assess(filter_group_delay_ns=math.inf)
        self.assertEqual(r.reason, "invalid_filter_group_delay")

    def test_invalid_boolean_filter_delay(self):
        r = self.assess(filter_group_delay_ns=True)
        self.assertEqual(r.reason, "invalid_filter_group_delay")

    def test_invalid_stage_type(self):
        r = self.assess(stages=("decode",))
        self.assertEqual(r.reason, "invalid_latency_stage_type")

    def test_duplicate_stage_name(self):
        r = self.assess(stages=(
            LatencyStage("decode", 1), LatencyStage("decode", 2)
        ))
        self.assertEqual(r.reason, "duplicate_latency_stage_name")

    def test_negative_stage_jitter(self):
        r = self.assess(stages=(LatencyStage("decode", 1, -1),))
        self.assertEqual(r.reason, "invalid_stage_jitter_bound")

    def test_empty_stage_list_is_valid(self):
        r = self.assess(stages=())
        self.assertTrue(r.accepted)
        self.assertEqual(r.pipeline_upper_bound_ns, 0)

    def test_negative_pipeline_budget(self):
        r = self.assess(max_pipeline_latency_ns=-1)
        self.assertEqual(r.reason, "invalid_pipeline_latency_budget")

    def test_invalid_timestamp_type_bool(self):
        r = self.assess(measurement_timestamp_ns=True)
        self.assertEqual(r.reason, "invalid_measurement_timestamp")

    def test_non_integer_timestamp(self):
        r = self.assess(controller_consume_timestamp_ns=1_100_000.5)
        self.assertEqual(r.reason, "invalid_controller_consume_timestamp")

    def test_empty_stage_name(self):
        r = self.assess(stages=(LatencyStage(" ", 1),))
        self.assertEqual(r.reason, "invalid_latency_stage_name")


if __name__ == "__main__":
    unittest.main()
