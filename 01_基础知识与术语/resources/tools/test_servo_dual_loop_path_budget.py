import math
import unittest

from servo_dual_loop_path_budget import FeedbackPath, assess_dual_loop_path_budgets


def path(role="main_position", side="load", **kw):
    args = dict(
        path_id=role + "-encoder",
        loop_role=role,
        sensor_side=side,
        reference_clock_id="axis-clock-v1",
        alignment_revision="encoder-align-v4",
        sample_rate_hz=5000.0 if role == "main_position" else 10000.0,
        crossover_frequency_hz=100.0 if role == "main_position" else 200.0,
        feedback_age_ns=100_000 if role == "main_position" else 80_000,
        filter_group_delay_ns=50_000 if role == "main_position" else 20_000,
        filter_delay_already_in_age=False,
        minimum_sample_rate_ratio=5.0,
        maximum_delay_phase_lag_deg=10.0,
    )
    args.update(kw)
    return FeedbackPath(**args)


def assess(main=None, auxiliary=None, skew_budget=100_000):
    return assess_dual_loop_path_budgets(
        main or path(),
        auxiliary or path("auxiliary_velocity", "motor"),
        skew_budget,
    )


class DualLoopPathBudgetTests(unittest.TestCase):
    def test_reference_architecture_within_declared_budgets(self):
        result = assess()
        self.assertTrue(result.accepted)
        self.assertEqual(result.status, "WITHIN_DECLARED_FEEDBACK_PATH_BUDGETS")
        self.assertEqual(result.main_position_path.sensor_side, "load")
        self.assertEqual(result.auxiliary_velocity_path.sensor_side, "motor")

    def test_main_path_uses_load_side_encoder(self):
        self.assertEqual(assess(main=path(side="motor")).reason,
                         "main_position_path_must_use_load_side_encoder")

    def test_auxiliary_path_uses_motor_side_encoder(self):
        self.assertEqual(assess(auxiliary=path("auxiliary_velocity", "load")).reason,
                         "auxiliary_velocity_path_must_use_motor_side_encoder")

    def test_main_role_must_be_position(self):
        self.assertEqual(assess(main=path(role="auxiliary_velocity", side="load")).status,
                         "INDETERMINATE")

    def test_auxiliary_role_must_be_velocity(self):
        self.assertEqual(assess(auxiliary=path("main_position", "motor")).status,
                         "INDETERMINATE")

    def test_path_ids_must_be_distinct(self):
        aux = path("auxiliary_velocity", "motor", path_id="main_position-encoder")
        self.assertEqual(assess(auxiliary=aux).reason, "feedback_path_ids_must_be_distinct")

    def test_reference_clock_must_match(self):
        aux = path("auxiliary_velocity", "motor", reference_clock_id="other-clock")
        self.assertEqual(assess(auxiliary=aux).reason, "reference_clock_mismatch")

    def test_alignment_revision_must_match(self):
        aux = path("auxiliary_velocity", "motor", alignment_revision="align-v5")
        self.assertEqual(assess(auxiliary=aux).reason, "alignment_revision_mismatch")

    def test_filter_delay_is_added_when_not_in_age(self):
        result = assess()
        self.assertEqual(result.main_position_path.effective_feedback_age_ns, 150_000)
        self.assertAlmostEqual(result.main_position_path.delay_phase_lag_deg, 5.4)

    def test_filter_delay_is_not_double_counted(self):
        result = assess(main=path(feedback_age_ns=150_000, filter_group_delay_ns=50_000,
                                  filter_delay_already_in_age=True))
        self.assertEqual(result.main_position_path.effective_feedback_age_ns, 150_000)

    def test_filter_delay_added_for_auxiliary_path(self):
        result = assess()
        self.assertEqual(result.auxiliary_velocity_path.effective_feedback_age_ns, 100_000)
        self.assertAlmostEqual(result.auxiliary_velocity_path.delay_phase_lag_deg, 7.2)

    def test_sample_rate_ratio_is_frequency_ratio(self):
        result = assess()
        self.assertAlmostEqual(result.main_position_path.sample_rate_ratio, 50.0)

    def test_sample_rate_ratio_exact_budget_is_inclusive(self):
        main = path(sample_rate_hz=500.0, crossover_frequency_hz=100.0,
                    minimum_sample_rate_ratio=5.0)
        self.assertTrue(assess(main=main).accepted)

    def test_sample_rate_ratio_below_budget(self):
        main = path(sample_rate_hz=400.0, crossover_frequency_hz=100.0,
                    minimum_sample_rate_ratio=5.0)
        result = assess(main=main)
        self.assertIn("sample_rate_ratio_below_budget", result.violations)

    def test_delay_phase_lag_budget_exceeded(self):
        main = path(feedback_age_ns=1_000_000, filter_group_delay_ns=0,
                    maximum_delay_phase_lag_deg=10.0)
        result = assess(main=main)
        self.assertIn("delay_phase_lag_exceeds_budget", result.violations)

    def test_delay_phase_lag_budget_exact_boundary_is_inclusive(self):
        main = path(feedback_age_ns=277_777, filter_group_delay_ns=0,
                    maximum_delay_phase_lag_deg=10.0)
        result = assess(main=main)
        self.assertNotIn("delay_phase_lag_exceeds_budget", result.violations)

    def test_feedback_age_skew_budget_exceeded(self):
        aux = path("auxiliary_velocity", "motor", feedback_age_ns=500_000,
                   filter_group_delay_ns=0, filter_delay_already_in_age=True)
        result = assess(auxiliary=aux, skew_budget=100_000)
        self.assertIn("feedback_age_skew_exceeds_budget", result.violations)

    def test_feedback_age_skew_budget_boundary_is_inclusive(self):
        aux = path("auxiliary_velocity", "motor", feedback_age_ns=250_000,
                   filter_group_delay_ns=0, filter_delay_already_in_age=True)
        result = assess(auxiliary=aux, skew_budget=100_000)
        self.assertNotIn("feedback_age_skew_exceeds_budget", result.violations)

    def test_negative_feedback_age_rejected(self):
        self.assertEqual(assess(main=path(feedback_age_ns=-1)).status, "INDETERMINATE")

    def test_boolean_feedback_age_rejected(self):
        self.assertEqual(assess(main=path(feedback_age_ns=True)).status, "INDETERMINATE")

    def test_negative_filter_delay_rejected(self):
        self.assertEqual(assess(main=path(filter_group_delay_ns=-1)).status, "INDETERMINATE")

    def test_boolean_filter_delay_inclusion_flag_rejected(self):
        self.assertEqual(assess(main=path(filter_delay_already_in_age=1)).status,
                         "INDETERMINATE")

    def test_nonpositive_sample_rate_rejected(self):
        self.assertEqual(assess(main=path(sample_rate_hz=0)).status, "INDETERMINATE")

    def test_nonpositive_crossover_rejected(self):
        self.assertEqual(assess(main=path(crossover_frequency_hz=0)).status, "INDETERMINATE")

    def test_nonfinite_sample_rate_rejected(self):
        self.assertEqual(assess(main=path(sample_rate_hz=math.inf)).status, "INDETERMINATE")

    def test_large_integer_input_rejected_without_overflow(self):
        self.assertEqual(assess(main=path(sample_rate_hz=10**1000)).status,
                         "INDETERMINATE")

    def test_negative_minimum_ratio_rejected(self):
        self.assertEqual(assess(main=path(minimum_sample_rate_ratio=-1)).status,
                         "INDETERMINATE")

    def test_negative_phase_budget_rejected(self):
        self.assertEqual(assess(main=path(maximum_delay_phase_lag_deg=-1)).status,
                         "INDETERMINATE")

    def test_negative_age_skew_budget_rejected(self):
        self.assertEqual(assess(skew_budget=-1).status, "INDETERMINATE")

    def test_boolean_age_skew_budget_rejected(self):
        self.assertEqual(assess(skew_budget=True).status, "INDETERMINATE")

    def test_stability_is_never_assessed(self):
        self.assertFalse(assess().stability_assessed)

    def test_multiple_budget_violations_are_reported(self):
        main = path(sample_rate_hz=100, feedback_age_ns=1_000_000,
                    filter_group_delay_ns=0, maximum_delay_phase_lag_deg=1)
        result = assess(main=main, skew_budget=0)
        self.assertIn("sample_rate_ratio_below_budget", result.violations)
        self.assertIn("delay_phase_lag_exceeds_budget", result.violations)


if __name__ == "__main__":
    unittest.main()
