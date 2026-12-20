import math
import unittest
from dataclasses import replace

from servo_encoder_error_budget import assess_velocity_candidate
from servo_encoder_mt_velocity import estimate_m_method, estimate_t_method
from servo_encoder_total_error_budget import assess_total_velocity_error_budget


class TotalErrorBudgetTests(unittest.TestCase):
    def setUp(self):
        self.m = estimate_m_method(0, 100_000_000, 0, 100, 1000, "clock-A")
        self.t = estimate_t_method([0, 10_000_000, 20_000_000], [0, 1, 2], 1000, 100, "clock-A")
        self.qm = assess_velocity_candidate(self.m, 1000.0)
        self.qt = assess_velocity_candidate(self.t, 1000.0)
        self.common = dict(
            reference_time_uncertainty_ns=0,
            max_abs_acceleration_rad_s2=2.0,
            allowed_total_error_budget_rad_s=10.0,
            estimate_reference_clock_id="clock-A",
            target_reference_clock_id="clock-A",
            estimate_alignment_revision="align-7",
            target_alignment_revision="align-7",
            estimate_positive_direction_convention="positive-is-CCW",
            target_positive_direction_convention="positive-is-CCW",
        )

    def assess(self, estimate=None, quantization=None, common_time=50_000_000, **overrides):
        args = dict(self.common)
        args.update(overrides)
        return assess_total_velocity_error_budget(
            estimate or self.m,
            quantization or self.qm,
            common_time,
            **args,
        )

    def test_midpoint_combines_quantization_and_acceleration_bound(self):
        result = self.assess()
        expected_dynamic = 2.0 * 0.025
        self.assertTrue(result.assessment_valid)
        self.assertTrue(result.eligible)
        self.assertEqual(result.status, "WITHIN_TOTAL_BUDGET")
        self.assertAlmostEqual(result.dynamic_alignment_error_bound_rad_s, expected_dynamic)
        self.assertAlmostEqual(
            result.total_error_bound_rad_s,
            result.quantization_error_bound_rad_s + expected_dynamic,
        )

    def test_exact_total_budget_boundary_is_eligible(self):
        preliminary = self.assess()
        result = self.assess(allowed_total_error_budget_rad_s=preliminary.total_error_bound_rad_s)
        self.assertTrue(result.eligible)
        self.assertEqual(result.remaining_budget_rad_s, 0.0)

    def test_budget_below_total_bound_is_over_budget(self):
        preliminary = self.assess()
        result = self.assess(allowed_total_error_budget_rad_s=preliminary.total_error_bound_rad_s - 1e-9)
        self.assertFalse(result.eligible)
        self.assertEqual(result.status, "OVER_TOTAL_BUDGET")

    def test_t_estimate_uses_asymmetric_quantization_bound(self):
        result = self.assess(self.t, self.qt, common_time=10_000_000)
        expected = max(
            self.t.velocity_rad_s - self.t.velocity_lower_bound_rad_s,
            self.t.velocity_upper_bound_rad_s - self.t.velocity_rad_s,
        )
        self.assertAlmostEqual(result.quantization_error_bound_rad_s, expected)

    def test_negative_direction_t_estimate(self):
        negative = estimate_t_method([0, 10_000_000, 20_000_000], [2, 1, 0], 1000, 100, "clock-A")
        q = assess_velocity_candidate(negative, 1000.0)
        result = self.assess(negative, q, common_time=10_000_000)
        self.assertTrue(result.assessment_valid)
        self.assertLess(negative.velocity_rad_s, 0.0)
        self.assertGreaterEqual(result.total_error_bound_rad_s, result.quantization_error_bound_rad_s)

    def test_target_before_measurement_interval(self):
        result = self.assess(common_time=0)
        self.assertAlmostEqual(result.mean_absolute_time_distance_s, 0.05)
        self.assertAlmostEqual(result.dynamic_alignment_error_bound_rad_s, 0.1)

    def test_target_after_measurement_interval(self):
        result = self.assess(common_time=200_000_000)
        self.assertAlmostEqual(result.mean_absolute_time_distance_s, 0.15)
        self.assertAlmostEqual(result.dynamic_alignment_error_bound_rad_s, 0.3)

    def test_target_inside_interval_off_midpoint(self):
        result = self.assess(common_time=25_000_000)
        self.assertAlmostEqual(result.mean_absolute_time_distance_s, 0.03125)

    def test_reference_uncertainty_uses_worst_endpoint(self):
        result = self.assess(common_time=50_000_000, reference_time_uncertainty_ns=20_000_000)
        low = (0.03**2 + 0.07**2) / (2.0 * 0.1)
        high = (0.07**2 + 0.03**2) / (2.0 * 0.1)
        self.assertAlmostEqual(result.mean_absolute_time_distance_s, max(low, high))

    def test_zero_uncertainty_uses_nominal_reference(self):
        exact = self.assess(common_time=40_000_000, reference_time_uncertainty_ns=0)
        uncertain = self.assess(common_time=40_000_000, reference_time_uncertainty_ns=10_000_000)
        self.assertGreaterEqual(uncertain.mean_absolute_time_distance_s, exact.mean_absolute_time_distance_s)

    def test_zero_acceleration_leaves_quantization_only(self):
        result = self.assess(max_abs_acceleration_rad_s2=0.0)
        self.assertEqual(result.dynamic_alignment_error_bound_rad_s, 0.0)
        self.assertEqual(result.total_error_bound_rad_s, result.quantization_error_bound_rad_s)

    def test_quantization_component_over_its_own_subbudget_can_still_be_reported(self):
        small_q_budget = assess_velocity_candidate(self.m, 0.0)
        self.assertFalse(small_q_budget.eligible)
        result = self.assess(self.m, small_q_budget)
        self.assertTrue(result.assessment_valid)

    def test_total_bound_uses_triangle_sum_not_rss(self):
        result = self.assess()
        rss = math.hypot(result.quantization_error_bound_rad_s, result.dynamic_alignment_error_bound_rad_s)
        self.assertGreaterEqual(result.total_error_bound_rad_s, rss)

    def test_reference_clock_mismatch_is_indeterminate(self):
        result = self.assess(target_reference_clock_id="clock-B")
        self.assertEqual(result.reason, "reference_clock_mismatch")

    def test_alignment_revision_mismatch_is_indeterminate(self):
        result = self.assess(target_alignment_revision="align-8")
        self.assertEqual(result.reason, "alignment_revision_mismatch")

    def test_direction_convention_mismatch_is_indeterminate(self):
        result = self.assess(target_positive_direction_convention="positive-is-CW")
        self.assertEqual(result.reason, "positive_direction_convention_mismatch")

    def test_invalid_alignment_label_is_indeterminate(self):
        result = self.assess(target_alignment_revision=" ")
        self.assertEqual(result.reason, "invalid_alignment_or_direction_metadata")

    def test_invalid_estimate_type_is_indeterminate(self):
        result = self.assess(estimate=object())
        self.assertEqual(result.reason, "estimate_type_mismatch")

    def test_invalid_quantization_assessment_type_is_indeterminate(self):
        result = self.assess(quantization=object())
        self.assertEqual(result.reason, "quantization_assessment_type_mismatch")

    def test_rejected_estimate_is_indeterminate(self):
        malformed = replace(self.m, accepted=False)
        result = self.assess(malformed, self.qm)
        self.assertEqual(result.reason, "estimate_not_accepted")

    def test_invalid_quantization_assessment_is_indeterminate(self):
        malformed = replace(self.qm, assessment_valid=False)
        result = self.assess(self.m, malformed)
        self.assertEqual(result.reason, "quantization_assessment_invalid")

    def test_quantization_eligibility_and_status_must_agree(self):
        malformed = replace(self.qm, status="OVER_BUDGET")
        result = self.assess(self.m, malformed)
        self.assertEqual(result.reason, "quantization_assessment_status_inconsistent")

    def test_quantization_method_mismatch_is_indeterminate(self):
        malformed = replace(self.qm, method="T")
        result = self.assess(self.m, malformed)
        self.assertEqual(result.reason, "quantization_method_mismatch")

    def test_quantization_interval_duration_mismatch_is_indeterminate(self):
        malformed = replace(self.qm, interval_duration_ns=99_999_999)
        result = self.assess(self.m, malformed)
        self.assertEqual(result.reason, "quantization_duration_mismatch")

    def test_quantization_reference_time_mismatch_is_indeterminate(self):
        malformed = replace(self.qm, reference_time_ns=40_000_000)
        result = self.assess(self.m, malformed)
        self.assertEqual(result.reason, "quantization_reference_time_mismatch")

    def test_quantization_point_estimate_mismatch_is_indeterminate(self):
        malformed = replace(self.qm, velocity_estimate_rad_s=12.0)
        result = self.assess(self.m, malformed)
        self.assertEqual(result.reason, "quantization_estimate_value_mismatch")

    def test_negative_quantization_bound_is_indeterminate(self):
        malformed = replace(self.qm, quantization_error_bound_rad_s=-1.0)
        result = self.assess(self.m, malformed)
        self.assertEqual(result.reason, "negative_quantization_error_bound")

    def test_negative_reference_uncertainty_is_indeterminate(self):
        result = self.assess(reference_time_uncertainty_ns=-1)
        self.assertEqual(result.reason, "invalid_reference_time_uncertainty")

    def test_boolean_reference_uncertainty_is_indeterminate(self):
        result = self.assess(reference_time_uncertainty_ns=True)
        self.assertEqual(result.reason, "invalid_reference_time_uncertainty")

    def test_reference_uncertainty_cannot_make_negative_timestamp(self):
        result = self.assess(common_time=0, reference_time_uncertainty_ns=1)
        self.assertEqual(result.reason, "reference_time_uncertainty_out_of_range")

    def test_reference_uncertainty_cannot_overflow_timestamp_range(self):
        result = self.assess(common_time=2**53, reference_time_uncertainty_ns=1)
        self.assertEqual(result.reason, "reference_time_uncertainty_out_of_range")

    def test_invalid_common_reference_time_is_indeterminate(self):
        result = self.assess(common_time=-1)
        self.assertEqual(result.reason, "invalid_common_reference_time")

    def test_boolean_common_reference_time_is_indeterminate(self):
        result = self.assess(common_time=True)
        self.assertEqual(result.reason, "invalid_common_reference_time")

    def test_negative_acceleration_bound_is_indeterminate(self):
        result = self.assess(max_abs_acceleration_rad_s2=-0.1)
        self.assertEqual(result.reason, "negative_acceleration_bound")

    def test_nan_acceleration_bound_is_indeterminate(self):
        result = self.assess(max_abs_acceleration_rad_s2=float("nan"))
        self.assertEqual(result.reason, "invalid_acceleration_bound")

    def test_boolean_acceleration_bound_is_indeterminate(self):
        result = self.assess(max_abs_acceleration_rad_s2=True)
        self.assertEqual(result.reason, "invalid_acceleration_bound")

    def test_negative_total_budget_is_indeterminate(self):
        result = self.assess(allowed_total_error_budget_rad_s=-0.1)
        self.assertEqual(result.reason, "negative_total_error_budget")

    def test_nan_total_budget_is_indeterminate(self):
        result = self.assess(allowed_total_error_budget_rad_s=float("nan"))
        self.assertEqual(result.reason, "invalid_total_error_budget")

    def test_boolean_total_budget_is_indeterminate(self):
        result = self.assess(allowed_total_error_budget_rad_s=True)
        self.assertEqual(result.reason, "invalid_total_error_budget")

    def test_huge_integer_budget_is_rejected_without_exception(self):
        result = self.assess(allowed_total_error_budget_rad_s=10**10000)
        self.assertEqual(result.status, "INDETERMINATE")

    def test_huge_acceleration_bound_overflow_is_indeterminate(self):
        result = self.assess(common_time=2**53 - 1, max_abs_acceleration_rad_s2=1e308)
        self.assertEqual(result.reason, "total_error_bound_arithmetic_overflow")


if __name__ == "__main__":
    unittest.main()
