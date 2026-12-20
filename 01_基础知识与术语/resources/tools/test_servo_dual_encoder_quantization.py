import math
import unittest

from servo_dual_encoder_quantization import (
    assess_dual_encoder_quantization,
    incremental_quadrature_counts_per_revolution,
)


def assess(**overrides):
    args = dict(
        motor_counts_per_motor_revolution=4000,
        load_counts_per_load_revolution=8192,
        gear_ratio_motor_per_load=100.0,
        sample_period_ns=1_000_000,
        motor_quantization_error_fraction_lsb=0.5,
        load_quantization_error_fraction_lsb=0.5,
        motor_reference_clock_id="joint-clock-v2",
        load_reference_clock_id="joint-clock-v2",
        motor_alignment_revision="align-v8",
        load_alignment_revision="align-v8",
        position_residual_budget_rad=0.001,
        velocity_residual_budget_rad_s=1.0,
        acceleration_residual_budget_rad_s2=2000.0,
    )
    args.update(overrides)
    return assess_dual_encoder_quantization(**args)


class DualEncoderQuantizationTests(unittest.TestCase):
    def test_incremental_quadrature_x4(self):
        self.assertEqual(incremental_quadrature_counts_per_revolution(500, 4), 2000)

    def test_incremental_quadrature_x2(self):
        self.assertEqual(incremental_quadrature_counts_per_revolution(500, 2), 1000)

    def test_incremental_quadrature_x1(self):
        self.assertEqual(incremental_quadrature_counts_per_revolution(500, 1), 500)

    def test_invalid_quadrature_multiplier(self):
        with self.assertRaisesRegex(ValueError, "decode_multiplier"):
            incremental_quadrature_counts_per_revolution(500, 3)

    def test_boolean_line_cycles_rejected(self):
        with self.assertRaisesRegex(ValueError, "line_cycles"):
            incremental_quadrature_counts_per_revolution(True, 4)

    def test_nonpositive_line_cycles_rejected(self):
        with self.assertRaisesRegex(ValueError, "line_cycles"):
            incremental_quadrature_counts_per_revolution(0, 4)

    def test_resolution_overflow_rejected(self):
        with self.assertRaisesRegex(ValueError, "exact_float_range"):
            incremental_quadrature_counts_per_revolution(2**52, 4)

    def test_valid_quantization_budget(self):
        result = assess()
        self.assertTrue(result.accepted)
        self.assertEqual(result.status, "WITHIN_DECLARED_QUANTIZATION_BUDGETS")

    def test_motor_lsb_reflected_through_gear_ratio(self):
        result = assess()
        expected = 2 * math.pi / (4000 * 100)
        self.assertAlmostEqual(result.motor_output_angle_lsb_rad, expected)

    def test_load_lsb(self):
        result = assess()
        self.assertAlmostEqual(result.load_angle_lsb_rad, 2 * math.pi / 8192)

    def test_position_residual_bound_sums_each_encoder(self):
        result = assess()
        expected = 0.5 * result.motor_output_angle_lsb_rad + 0.5 * result.load_angle_lsb_rad
        self.assertAlmostEqual(result.position_residual_quantization_bound_rad, expected)

    def test_velocity_bound_uses_two_sample_quantization(self):
        result = assess()
        expected = 2 * result.position_residual_quantization_bound_rad / 0.001
        self.assertAlmostEqual(result.velocity_residual_quantization_bound_rad_s, expected)

    def test_acceleration_bound_uses_second_difference(self):
        result = assess()
        expected = 4 * result.position_residual_quantization_bound_rad / (0.001 ** 2)
        self.assertAlmostEqual(result.acceleration_residual_quantization_bound_rad_s2, expected)

    def test_shorter_sample_period_increases_velocity_bound(self):
        slow = assess(sample_period_ns=2_000_000)
        fast = assess(sample_period_ns=1_000_000)
        self.assertAlmostEqual(fast.velocity_residual_quantization_bound_rad_s,
                               2 * slow.velocity_residual_quantization_bound_rad_s)

    def test_shorter_sample_period_increases_acceleration_bound_quadratically(self):
        slow = assess(sample_period_ns=2_000_000)
        fast = assess(sample_period_ns=1_000_000)
        self.assertAlmostEqual(fast.acceleration_residual_quantization_bound_rad_s2,
                               4 * slow.acceleration_residual_quantization_bound_rad_s2)

    def test_higher_encoder_counts_reduce_quantization(self):
        low = assess(motor_counts_per_motor_revolution=2000,
                     load_counts_per_load_revolution=4096)
        high = assess(motor_counts_per_motor_revolution=4000,
                      load_counts_per_load_revolution=8192)
        self.assertLess(high.position_residual_quantization_bound_rad,
                        low.position_residual_quantization_bound_rad)

    def test_full_count_error_fraction(self):
        result = assess(motor_quantization_error_fraction_lsb=1.0,
                        load_quantization_error_fraction_lsb=1.0)
        self.assertAlmostEqual(result.position_residual_quantization_bound_rad,
                               result.motor_output_angle_lsb_rad + result.load_angle_lsb_rad)

    def test_position_budget_exceeded(self):
        result = assess(position_residual_budget_rad=1e-8)
        self.assertIn("position_residual_quantization_budget_exceeded", result.violations)

    def test_velocity_budget_exceeded(self):
        result = assess(velocity_residual_budget_rad_s=1e-8)
        self.assertIn("velocity_residual_quantization_budget_exceeded", result.violations)

    def test_acceleration_budget_exceeded(self):
        result = assess(acceleration_residual_budget_rad_s2=1e-8)
        self.assertIn("acceleration_residual_quantization_budget_exceeded", result.violations)

    def test_clock_mismatch_indeterminate(self):
        self.assertEqual(assess(load_reference_clock_id="other-clock").reason,
                         "reference_clock_mismatch")

    def test_alignment_mismatch_indeterminate(self):
        self.assertEqual(assess(load_alignment_revision="align-v9").reason,
                         "alignment_revision_mismatch")

    def test_zero_sample_period_rejected(self):
        self.assertEqual(assess(sample_period_ns=0).reason, "invalid_sample_period")

    def test_boolean_sample_period_rejected(self):
        self.assertEqual(assess(sample_period_ns=True).reason, "invalid_sample_period")

    def test_negative_motor_counts_rejected(self):
        self.assertEqual(assess(motor_counts_per_motor_revolution=-1).reason,
                         "invalid_motor_counts_per_revolution")

    def test_boolean_counts_rejected(self):
        self.assertEqual(assess(load_counts_per_load_revolution=True).reason,
                         "invalid_load_counts_per_revolution")

    def test_zero_gear_ratio_rejected(self):
        self.assertEqual(assess(gear_ratio_motor_per_load=0).reason,
                         "invalid_gear_ratio")

    def test_nonfinite_ratio_rejected(self):
        self.assertEqual(assess(gear_ratio_motor_per_load=math.inf).reason,
                         "invalid_gear_ratio")

    def test_oversized_integer_ratio_rejected_without_overflow(self):
        self.assertEqual(assess(gear_ratio_motor_per_load=10**1000).reason,
                         "invalid_gear_ratio")

    def test_negative_error_fraction_rejected(self):
        self.assertEqual(assess(motor_quantization_error_fraction_lsb=-0.1).reason,
                         "invalid_motor_quantization_error_fraction")

    def test_error_fraction_above_one_rejected(self):
        self.assertEqual(assess(load_quantization_error_fraction_lsb=1.1).reason,
                         "invalid_load_quantization_error_fraction")

    def test_negative_budget_rejected(self):
        self.assertEqual(assess(position_residual_budget_rad=-1).reason,
                         "invalid_position_residual_budget")

    def test_boolean_budget_rejected(self):
        self.assertEqual(assess(velocity_residual_budget_rad_s=True).reason,
                         "invalid_velocity_residual_budget")

    def test_no_statistical_independence_assumption(self):
        self.assertFalse(assess().statistical_independence_assumed)
        self.assertEqual(assess().bound_method, "deterministic_worst_case_sum")

    def test_float_quadrature_multiplier_rejected(self):
        with self.assertRaisesRegex(ValueError, "decode_multiplier"):
            incremental_quadrature_counts_per_revolution(500, 4.0)

    def test_oversized_sample_period_rejected(self):
        self.assertEqual(assess(sample_period_ns=10**1000).reason,
                         "invalid_sample_period")


if __name__ == "__main__":
    unittest.main()
