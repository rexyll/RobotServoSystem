import math
import unittest
from dataclasses import replace

from servo_encoder_error_budget import assess_velocity_candidate
from servo_encoder_mt_velocity import estimate_m_method, estimate_t_method


class ErrorBudgetTests(unittest.TestCase):
    def setUp(self):
        self.m = estimate_m_method(
            0, 100_000_000, 0, 100, 1000, "test-clock"
        )
        self.t = estimate_t_method(
            [0, 10_000_000, 20_000_000], [0, 1, 2], 1000, 100, "test-clock"
        )

    def test_m_candidate_within_budget_at_exact_boundary(self):
        bound = self.m.velocity_upper_bound_rad_s - self.m.velocity_rad_s
        result = assess_velocity_candidate(self.m, bound)
        self.assertTrue(result.assessment_valid)
        self.assertTrue(result.eligible)
        self.assertEqual(result.status, "WITHIN_BUDGET")
        self.assertEqual(result.remaining_budget_rad_s, 0.0)

    def test_m_candidate_over_budget(self):
        result = assess_velocity_candidate(self.m, 0.0)
        self.assertTrue(result.assessment_valid)
        self.assertFalse(result.eligible)
        self.assertEqual(result.status, "OVER_BUDGET")

    def test_m_quantization_bound_is_one_count_per_window(self):
        result = assess_velocity_candidate(self.m, 100.0)
        expected = (2.0 * math.pi / 1000.0) / 0.1
        self.assertAlmostEqual(result.quantization_error_bound_rad_s, expected)

    def test_t_candidate_within_budget(self):
        bound = max(
            self.t.velocity_rad_s - self.t.velocity_lower_bound_rad_s,
            self.t.velocity_upper_bound_rad_s - self.t.velocity_rad_s,
        )
        result = assess_velocity_candidate(self.t, bound)
        self.assertTrue(result.assessment_valid)
        self.assertTrue(result.eligible)
        self.assertEqual(result.method, "T")

    def test_t_candidate_over_budget(self):
        result = assess_velocity_candidate(self.t, 0.0)
        self.assertTrue(result.assessment_valid)
        self.assertFalse(result.eligible)

    def test_t_bound_uses_larger_asymmetric_side(self):
        result = assess_velocity_candidate(self.t, 100.0)
        expected = max(
            self.t.velocity_rad_s - self.t.velocity_lower_bound_rad_s,
            self.t.velocity_upper_bound_rad_s - self.t.velocity_rad_s,
        )
        self.assertAlmostEqual(result.quantization_error_bound_rad_s, expected)

    def test_negative_direction_t_candidate(self):
        estimate = estimate_t_method(
            [0, 10_000_000, 20_000_000], [2, 1, 0], 1000, 100, "test-clock"
        )
        result = assess_velocity_candidate(estimate, 100.0)
        self.assertTrue(result.assessment_valid)
        self.assertLess(result.velocity_estimate_rad_s, 0.0)
        self.assertGreaterEqual(result.quantization_error_bound_rad_s, 0.0)

    def test_budget_margin_is_reported(self):
        result = assess_velocity_candidate(self.m, 1.0)
        self.assertAlmostEqual(
            result.remaining_budget_rad_s,
            1.0 - result.quantization_error_bound_rad_s,
        )

    def test_invalid_estimate_is_indeterminate(self):
        invalid = estimate_m_method(10, 10, 0, 1, 1000, "test-clock")
        result = assess_velocity_candidate(invalid, 1.0)
        self.assertFalse(result.assessment_valid)
        self.assertIsNone(result.eligible)
        self.assertEqual(result.status, "INDETERMINATE")

    def test_zero_count_m_estimate_is_indeterminate(self):
        invalid = estimate_m_method(0, 100_000_000, 10, 10, 1000, "test-clock")
        result = assess_velocity_candidate(invalid, 1.0)
        self.assertEqual(result.status, "INDETERMINATE")

    def test_wrong_type_is_indeterminate(self):
        result = assess_velocity_candidate(object(), 1.0)
        self.assertEqual(result.reason, "estimate_type_mismatch")

    def test_negative_budget_is_indeterminate(self):
        self.assertEqual(assess_velocity_candidate(self.m, -1.0).status, "INDETERMINATE")

    def test_boolean_budget_is_rejected(self):
        self.assertEqual(assess_velocity_candidate(self.m, True).status, "INDETERMINATE")

    def test_nan_budget_is_rejected(self):
        self.assertEqual(assess_velocity_candidate(self.m, float("nan")).status, "INDETERMINATE")

    def test_infinite_budget_is_rejected(self):
        self.assertEqual(assess_velocity_candidate(self.m, float("inf")).status, "INDETERMINATE")

    def test_string_budget_is_rejected(self):
        self.assertEqual(assess_velocity_candidate(self.m, "0.1").status, "INDETERMINATE")

    def test_nonaccepted_estimate_is_indeterminate(self):
        result = assess_velocity_candidate(replace(self.m, accepted=False), 1.0)
        self.assertEqual(result.reason, "estimate_not_accepted")

    def test_non_boolean_accepted_flag_is_indeterminate(self):
        result = assess_velocity_candidate(replace(self.m, accepted=1), 1.0)
        self.assertEqual(result.reason, "estimate_not_accepted")

    def test_wrong_status_is_indeterminate(self):
        result = assess_velocity_candidate(replace(self.m, status="HELD"), 1.0)
        self.assertEqual(result.reason, "estimate_status_not_available")

    def test_unsupported_method_is_indeterminate(self):
        result = assess_velocity_candidate(replace(self.m, method="MT"), 1.0)
        self.assertEqual(result.reason, "unsupported_estimation_method")

    def test_reversed_interval_is_indeterminate(self):
        malformed = replace(
            self.m,
            velocity_lower_bound_rad_s=self.m.velocity_upper_bound_rad_s + 1.0,
        )
        self.assertEqual(assess_velocity_candidate(malformed, 1.0).reason, "velocity_interval_reversed")

    def test_estimate_outside_interval_is_indeterminate(self):
        malformed = replace(self.m, velocity_rad_s=self.m.velocity_upper_bound_rad_s + 1.0)
        self.assertEqual(assess_velocity_candidate(malformed, 1.0).reason, "velocity_estimate_outside_bounds")

    def test_nan_velocity_is_indeterminate(self):
        malformed = replace(self.m, velocity_rad_s=float("nan"))
        self.assertEqual(assess_velocity_candidate(malformed, 1.0).reason, "non_finite_velocity_bound")

    def test_infinite_lower_bound_is_indeterminate(self):
        malformed = replace(self.m, velocity_lower_bound_rad_s=float("-inf"))
        self.assertEqual(assess_velocity_candidate(malformed, 1.0).reason, "non_finite_velocity_bound")

    def test_bool_velocity_is_indeterminate(self):
        malformed = replace(self.m, velocity_rad_s=True)
        self.assertEqual(assess_velocity_candidate(malformed, 1.0).reason, "non_finite_velocity_bound")

    def test_negative_time_interval_is_indeterminate(self):
        malformed = replace(self.m, interval_start_ns=-1)
        self.assertEqual(assess_velocity_candidate(malformed, 1.0).reason, "invalid_estimate_interval")

    def test_zero_duration_is_indeterminate(self):
        malformed = replace(self.m, interval_end_ns=self.m.interval_start_ns)
        self.assertEqual(assess_velocity_candidate(malformed, 1.0).reason, "invalid_estimate_interval")

    def test_non_midpoint_reference_is_indeterminate(self):
        malformed = replace(self.m, reference_time_ns=self.m.reference_time_ns + 1)
        self.assertEqual(assess_velocity_candidate(malformed, 1.0).reason, "reference_time_not_interval_midpoint")

    def test_two_methods_are_assessed_independently(self):
        m_result = assess_velocity_candidate(self.m, 0.01)
        t_result = assess_velocity_candidate(self.t, 0.01)
        self.assertFalse(m_result.eligible)
        self.assertTrue(t_result.eligible)

    def test_reported_interval_and_reference_are_preserved(self):
        result = assess_velocity_candidate(self.t, 1.0)
        self.assertEqual(result.interval_duration_ns, 20_000_000)
        self.assertEqual(result.reference_time_ns, 10_000_000)

    def test_zero_budget_never_silently_accepts_positive_bound(self):
        result = assess_velocity_candidate(self.m, 0.0)
        self.assertFalse(result.eligible)
        self.assertGreater(result.quantization_error_bound_rad_s, 0.0)

    def test_huge_integer_budget_is_rejected_without_exception(self):
        result = assess_velocity_candidate(self.m, 10 ** 10000)
        self.assertEqual(result.status, "INDETERMINATE")

    def test_wrong_measurement_duration_metadata_is_indeterminate(self):
        malformed = replace(self.m, measured_period_ns=self.m.measured_period_ns + 1)
        self.assertEqual(assess_velocity_candidate(malformed, 1.0).reason, "invalid_estimate_measurement_metadata")

    def test_m_method_with_timer_uncertainty_is_indeterminate(self):
        malformed = replace(self.m, timer_period_uncertainty_ns=1)
        self.assertEqual(assess_velocity_candidate(malformed, 1.0).reason, "invalid_m_method_timer_metadata")

    def test_t_method_without_timer_quantization_is_indeterminate(self):
        malformed = replace(self.t, timer_period_uncertainty_ns=0)
        self.assertEqual(assess_velocity_candidate(malformed, 1.0).reason, "invalid_t_method_timer_metadata")

    def test_invalid_counts_per_revolution_is_indeterminate(self):
        malformed = replace(self.m, counts_per_revolution=0)
        self.assertEqual(assess_velocity_candidate(malformed, 1.0).reason, "invalid_estimate_measurement_metadata")


if __name__ == "__main__":
    unittest.main()
