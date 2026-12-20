import math
import unittest

from servo_feedback_delay_stability import assess_feedback_delay


class FeedbackDelayPhaseMarginTests(unittest.TestCase):
    def assess(self, **overrides):
        args = dict(
            baseline_phase_margin_deg=60.0,
            gain_crossover_frequency_hz=100.0,
            incremental_delay_ns=500_000,
            delay_variation_bound_ns=100_000,
            minimum_required_phase_margin_deg=35.0,
            single_gain_crossover_confirmed=True,
        )
        args.update(overrides)
        return assess_feedback_delay(**args)

    def test_nominal_phase_loss(self):
        result = self.assess()
        self.assertAlmostEqual(result.phase_loss_deg_nominal, 18.0)
        self.assertAlmostEqual(result.phase_margin_nominal_deg, 42.0)

    def test_conservative_delay_includes_variation_bound(self):
        result = self.assess()
        self.assertEqual(result.delay_upper_bound_ns, 600_000)
        self.assertAlmostEqual(result.phase_loss_deg_upper, 21.6)
        self.assertAlmostEqual(result.phase_margin_conservative_deg, 38.4)

    def test_within_declared_phase_budget(self):
        result = self.assess()
        self.assertTrue(result.accepted)
        self.assertEqual(result.status, "WITHIN_DECLARED_PHASE_BUDGET")

    def test_delay_budget_to_minimum(self):
        result = self.assess(
            baseline_phase_margin_deg=60.0,
            gain_crossover_frequency_hz=100.0,
            minimum_required_phase_margin_deg=30.0,
        )
        self.assertAlmostEqual(result.delay_budget_ns_to_minimum, 833_333_333.3333334)

    def test_boundary_equal_to_minimum_is_accepted(self):
        result = self.assess(
            baseline_phase_margin_deg=60.0,
            gain_crossover_frequency_hz=100.0,
            incremental_delay_ns=500_000,
            delay_variation_bound_ns=0,
            minimum_required_phase_margin_deg=42.0,
        )
        self.assertTrue(result.accepted)
        self.assertAlmostEqual(result.phase_margin_conservative_deg, 42.0)

    def test_variation_bound_can_exceed_phase_budget(self):
        result = self.assess(
            baseline_phase_margin_deg=60.0,
            gain_crossover_frequency_hz=100.0,
            incremental_delay_ns=500_000,
            delay_variation_bound_ns=300_000,
            minimum_required_phase_margin_deg=35.0,
        )
        self.assertFalse(result.accepted)
        self.assertIn("phase_margin_budget_exceeded", result.violations)

    def test_delay_exceeds_phase_budget(self):
        result = self.assess(
            incremental_delay_ns=1_000_000,
            delay_variation_bound_ns=0,
            minimum_required_phase_margin_deg=30.0,
        )
        self.assertFalse(result.accepted)

    def test_preexisting_baseline_margin_below_minimum(self):
        result = self.assess(
            baseline_phase_margin_deg=20.0,
            incremental_delay_ns=0,
            delay_variation_bound_ns=0,
            minimum_required_phase_margin_deg=30.0,
        )
        self.assertFalse(result.accepted)
        self.assertIn("baseline_phase_margin_below_required", result.violations)
        self.assertLess(result.delay_budget_ns_to_minimum, 0.0)

    def test_higher_crossover_frequency_consumes_more_margin(self):
        low = self.assess(gain_crossover_frequency_hz=50.0)
        high = self.assess(gain_crossover_frequency_hz=100.0)
        self.assertAlmostEqual(high.phase_loss_deg_nominal, 2 * low.phase_loss_deg_nominal)

    def test_zero_incremental_delay_has_no_added_phase_loss(self):
        result = self.assess(incremental_delay_ns=0, delay_variation_bound_ns=0)
        self.assertEqual(result.phase_loss_deg_nominal, 0.0)
        self.assertEqual(result.phase_margin_nominal_deg, 60.0)

    def test_single_crossover_assumption_required(self):
        result = self.assess(single_gain_crossover_confirmed=False)
        self.assertEqual(result.status, "INDETERMINATE")
        self.assertEqual(result.reason, "single_gain_crossover_assumption_not_confirmed")

    def test_invalid_single_crossover_flag_type(self):
        result = self.assess(single_gain_crossover_confirmed=1)
        self.assertEqual(result.reason, "invalid_single_gain_crossover_flag")

    def test_invalid_boolean_phase_margin(self):
        result = self.assess(baseline_phase_margin_deg=True)
        self.assertEqual(result.reason, "invalid_baseline_phase_margin")

    def test_nan_phase_margin(self):
        result = self.assess(baseline_phase_margin_deg=math.nan)
        self.assertEqual(result.reason, "invalid_baseline_phase_margin")

    def test_infinite_frequency(self):
        result = self.assess(gain_crossover_frequency_hz=math.inf)
        self.assertEqual(result.reason, "invalid_gain_crossover_frequency")

    def test_zero_frequency(self):
        result = self.assess(gain_crossover_frequency_hz=0)
        self.assertEqual(result.reason, "invalid_gain_crossover_frequency")

    def test_negative_delay(self):
        result = self.assess(incremental_delay_ns=-1)
        self.assertEqual(result.reason, "invalid_incremental_delay")

    def test_boolean_delay_rejected(self):
        result = self.assess(incremental_delay_ns=True)
        self.assertEqual(result.reason, "invalid_incremental_delay")

    def test_negative_variation_bound(self):
        result = self.assess(delay_variation_bound_ns=-1)
        self.assertEqual(result.reason, "invalid_delay_variation_bound")

    def test_phase_margin_out_of_range(self):
        result = self.assess(baseline_phase_margin_deg=181)
        self.assertEqual(result.reason, "baseline_phase_margin_out_of_range")

    def test_minimum_margin_out_of_range(self):
        result = self.assess(minimum_required_phase_margin_deg=-1)
        self.assertEqual(result.reason, "minimum_phase_margin_out_of_range")


class StaleFeedbackMotionErrorTests(unittest.TestCase):
    def assess_motion(self, **overrides):
        args = dict(
            baseline_phase_margin_deg=60.0,
            gain_crossover_frequency_hz=100.0,
            incremental_delay_ns=100_000_000,
            delay_variation_bound_ns=20_000_000,
            minimum_required_phase_margin_deg=20.0,
            single_gain_crossover_confirmed=True,
            velocity_at_sample=2.0,
            acceleration=3.0,
        )
        args.update(overrides)
        return assess_feedback_delay(**args)

    def test_constant_velocity_position_change(self):
        result = self.assess_motion(acceleration=0.0)
        self.assertAlmostEqual(result.position_change_since_sample, 0.2)
        self.assertAlmostEqual(result.velocity_change_since_sample, 0.0)

    def test_constant_acceleration_position_change(self):
        result = self.assess_motion()
        self.assertAlmostEqual(result.position_change_since_sample, 0.215)
        self.assertAlmostEqual(result.velocity_change_since_sample, 0.3)

    def test_position_bound_uses_delay_upper_bound(self):
        result = self.assess_motion()
        self.assertAlmostEqual(result.position_error_upper_bound, 0.2616)

    def test_signed_velocity_and_acceleration(self):
        result = self.assess_motion(velocity_at_sample=-2.0, acceleration=-3.0)
        self.assertAlmostEqual(result.position_change_since_sample, -0.215)
        self.assertGreaterEqual(result.position_error_upper_bound, 0.0)

    def test_motion_estimate_is_optional(self):
        result = self.assess_motion(velocity_at_sample=None, acceleration=None)
        self.assertIsNone(result.position_change_since_sample)
        self.assertIsNone(result.position_error_upper_bound)

    def test_motion_inputs_must_be_paired(self):
        result = self.assess_motion(acceleration=None)
        self.assertEqual(result.reason, "motion_velocity_and_acceleration_must_be_paired")

    def test_invalid_velocity(self):
        result = self.assess_motion(velocity_at_sample=math.nan)
        self.assertEqual(result.reason, "invalid_velocity_at_sample")

    def test_invalid_acceleration(self):
        result = self.assess_motion(acceleration=math.inf)
        self.assertEqual(result.reason, "invalid_acceleration")


if __name__ == "__main__":
    unittest.main()
