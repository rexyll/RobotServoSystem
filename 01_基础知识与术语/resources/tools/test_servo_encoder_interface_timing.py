import unittest
from fractions import Fraction

from servo_encoder_interface_timing import assess_quadrature_interface_timing


class InterfaceTimingTests(unittest.TestCase):
    def assess(self, **overrides):
        args = dict(
            line_cycles_per_revolution=1000,
            max_abs_speed_rpm=3000,
            duty_cycle_min_basis_points=4700,
            duty_cycle_max_basis_points=5300,
            minimum_ab_phase_separation_millidegrees=60_000,
            encoder_max_cycle_rate_hz=100_000,
            receiver_max_quadrature_edge_rate_hz=250_000,
            receiver_min_high_pulse_ns=8000,
            receiver_min_low_pulse_ns=8000,
            receiver_min_ab_phase_separation_ns=3000,
            input_filter_min_pulse_ns=7000,
            max_relative_channel_skew_ns=100,
        )
        args.update(overrides)
        return assess_quadrature_interface_timing(**args)

    def test_valid_contract_is_compatible(self):
        result = self.assess()
        self.assertTrue(result.accepted)
        self.assertEqual(result.status, "COMPATIBLE")
        self.assertTrue(all(c.status == "PASS" for c in result.constraints))

    def test_cycle_rate_is_lines_times_rpm_over_sixty(self):
        self.assertEqual(self.assess().cycle_rate_hz, Fraction(50_000, 1))

    def test_quadrature_edge_rate_is_four_times_cycle_rate(self):
        self.assertEqual(self.assess().quadrature_edge_rate_hz, Fraction(200_000, 1))

    def test_cycle_period_is_exact(self):
        self.assertEqual(self.assess().cycle_period_ns, Fraction(20_000, 1))

    def test_minimum_high_pulse_uses_minimum_duty(self):
        self.assertEqual(self.assess().minimum_high_pulse_ns, Fraction(9400, 1))

    def test_minimum_low_pulse_uses_one_minus_maximum_duty(self):
        self.assertEqual(self.assess().minimum_low_pulse_ns, Fraction(9400, 1))

    def test_minimum_phase_separation_uses_electrical_angle(self):
        self.assertEqual(self.assess().minimum_ab_phase_separation_ns, Fraction(10_000, 3))

    def test_channel_skew_reduces_usable_phase_separation(self):
        self.assertEqual(self.assess().phase_separation_after_skew_ns, Fraction(9700, 3))

    def test_filter_threshold_raises_effective_high_requirement(self):
        result = self.assess(input_filter_min_pulse_ns=10_000)
        c = next(x for x in result.constraints if x.name == "receiver_high_pulse_width")
        self.assertEqual(c.required, Fraction(10_000, 1))
        self.assertEqual(c.status, "FAIL")

    def test_filter_threshold_raises_effective_low_requirement(self):
        result = self.assess(input_filter_min_pulse_ns=10_000)
        c = next(x for x in result.constraints if x.name == "receiver_low_pulse_width")
        self.assertEqual(c.required, Fraction(10_000, 1))
        self.assertEqual(c.status, "FAIL")

    def test_encoder_cycle_rate_limit_is_checked_separately(self):
        result = self.assess(encoder_max_cycle_rate_hz=49_999)
        c = next(x for x in result.constraints if x.name == "encoder_cycle_rate")
        self.assertEqual(c.status, "FAIL")

    def test_receiver_edge_rate_limit_is_checked_separately(self):
        result = self.assess(receiver_max_quadrature_edge_rate_hz=199_999)
        c = next(x for x in result.constraints if x.name == "receiver_quadrature_edge_rate")
        self.assertEqual(c.status, "FAIL")

    def test_high_pulse_width_limit_is_checked(self):
        result = self.assess(receiver_min_high_pulse_ns=9500)
        c = next(x for x in result.constraints if x.name == "receiver_high_pulse_width")
        self.assertEqual(c.status, "FAIL")

    def test_low_pulse_width_limit_is_checked(self):
        result = self.assess(receiver_min_low_pulse_ns=9500)
        c = next(x for x in result.constraints if x.name == "receiver_low_pulse_width")
        self.assertEqual(c.status, "FAIL")

    def test_phase_separation_limit_is_checked(self):
        result = self.assess(receiver_min_ab_phase_separation_ns=3300)
        c = next(x for x in result.constraints if x.name == "receiver_ab_phase_separation")
        self.assertEqual(c.status, "FAIL")

    def test_channel_skew_can_consume_phase_margin(self):
        result = self.assess(max_relative_channel_skew_ns=500)
        c = next(x for x in result.constraints if x.name == "receiver_ab_phase_separation")
        self.assertEqual(c.status, "FAIL")

    def test_zero_skew_preserves_source_phase_separation(self):
        result = self.assess(max_relative_channel_skew_ns=0)
        self.assertEqual(result.phase_separation_after_skew_ns,
                         result.minimum_ab_phase_separation_ns)

    def test_zero_filter_and_skew_are_allowed(self):
        self.assertEqual(self.assess(input_filter_min_pulse_ns=0,
                                     max_relative_channel_skew_ns=0).status,
                         "COMPATIBLE")

    def test_exact_cycle_rate_capacity_boundary_passes(self):
        c = next(x for x in self.assess(encoder_max_cycle_rate_hz=50_000).constraints
                 if x.name == "encoder_cycle_rate")
        self.assertEqual(c.status, "PASS")
        self.assertEqual(c.margin, 0)

    def test_exact_receiver_edge_rate_boundary_passes(self):
        c = next(x for x in self.assess(receiver_max_quadrature_edge_rate_hz=200_000).constraints
                 if x.name == "receiver_quadrature_edge_rate")
        self.assertEqual(c.status, "PASS")
        self.assertEqual(c.margin, 0)

    def test_exact_high_and_low_pulse_boundaries_pass(self):
        result = self.assess(receiver_min_high_pulse_ns=9400,
                             receiver_min_low_pulse_ns=9400)
        self.assertEqual(result.status, "COMPATIBLE")

    def test_exact_phase_boundary_passes(self):
        result = self.assess(max_relative_channel_skew_ns=0,
                             minimum_ab_phase_separation_millidegrees=54_000,
                             receiver_min_ab_phase_separation_ns=3000)
        self.assertEqual(result.status, "COMPATIBLE")

    def test_higher_speed_reduces_time_margins(self):
        slow = self.assess(max_abs_speed_rpm=1500)
        fast = self.assess(max_abs_speed_rpm=3000)
        self.assertLess(fast.minimum_high_pulse_ns, slow.minimum_high_pulse_ns)
        self.assertLess(fast.minimum_low_pulse_ns, slow.minimum_low_pulse_ns)
        self.assertLess(fast.minimum_ab_phase_separation_ns,
                        slow.minimum_ab_phase_separation_ns)

    def test_higher_line_resolution_reduces_period(self):
        low = self.assess(line_cycles_per_revolution=1000)
        high = self.assess(line_cycles_per_revolution=2000)
        self.assertEqual(high.cycle_period_ns, low.cycle_period_ns / 2)

    def test_duty_cycle_extremes_are_conservative(self):
        result = self.assess(duty_cycle_min_basis_points=4000,
                             duty_cycle_max_basis_points=6000)
        self.assertEqual(result.minimum_high_pulse_ns, Fraction(8000, 1))
        self.assertEqual(result.minimum_low_pulse_ns, Fraction(8000, 1))

    def test_asymmetric_duty_cycle_uses_distinct_bounds(self):
        result = self.assess(duty_cycle_min_basis_points=4500,
                             duty_cycle_max_basis_points=5500)
        self.assertEqual(result.minimum_high_pulse_ns, Fraction(9000, 1))
        self.assertEqual(result.minimum_low_pulse_ns, Fraction(9000, 1))

    def test_all_five_constraint_margins_are_reported(self):
        result = self.assess()
        self.assertEqual(len(result.constraints), 5)
        self.assertTrue(all(isinstance(c.margin, Fraction) for c in result.constraints))

    def test_multiple_violations_are_all_reported(self):
        result = self.assess(encoder_max_cycle_rate_hz=40_000,
                             receiver_max_quadrature_edge_rate_hz=100_000,
                             receiver_min_high_pulse_ns=12_000)
        self.assertEqual(result.status, "INCOMPATIBLE")
        self.assertGreaterEqual(sum(c.status == "FAIL" for c in result.constraints), 3)

    def test_invalid_zero_line_resolution_is_indeterminate(self):
        self.assertEqual(self.assess(line_cycles_per_revolution=0).status, "INDETERMINATE")

    def test_invalid_boolean_speed_is_indeterminate(self):
        self.assertEqual(self.assess(max_abs_speed_rpm=True).status, "INDETERMINATE")

    def test_invalid_float_line_resolution_is_indeterminate(self):
        self.assertEqual(self.assess(line_cycles_per_revolution=1000.0).reason,
                         "invalid_line_cycles_per_revolution")

    def test_invalid_duty_minimum_is_indeterminate(self):
        self.assertEqual(self.assess(duty_cycle_min_basis_points=0).status, "INDETERMINATE")

    def test_invalid_duty_maximum_is_indeterminate(self):
        self.assertEqual(self.assess(duty_cycle_max_basis_points=10_000).status, "INDETERMINATE")

    def test_reversed_duty_range_is_indeterminate(self):
        self.assertEqual(self.assess(duty_cycle_min_basis_points=6000,
                                     duty_cycle_max_basis_points=4000).status,
                         "INDETERMINATE")

    def test_invalid_phase_angle_is_indeterminate(self):
        self.assertEqual(self.assess(minimum_ab_phase_separation_millidegrees=0).status,
                         "INDETERMINATE")
        self.assertEqual(self.assess(minimum_ab_phase_separation_millidegrees=180_001).status,
                         "INDETERMINATE")

    def test_invalid_negative_filter_threshold_is_indeterminate(self):
        self.assertEqual(self.assess(input_filter_min_pulse_ns=-1).status,
                         "INDETERMINATE")

    def test_invalid_negative_channel_skew_is_indeterminate(self):
        self.assertEqual(self.assess(max_relative_channel_skew_ns=-1).status,
                         "INDETERMINATE")

    def test_invalid_receiver_pulse_requirement_is_indeterminate(self):
        self.assertEqual(self.assess(receiver_min_high_pulse_ns=0).status,
                         "INDETERMINATE")

    def test_out_of_range_integer_is_indeterminate(self):
        self.assertEqual(self.assess(line_cycles_per_revolution=2**53 + 1).status,
                         "INDETERMINATE")

    def test_fractional_timing_values_are_preserved(self):
        result = self.assess(line_cycles_per_revolution=1024,
                             max_abs_speed_rpm=3000,
                             duty_cycle_min_basis_points=4166,
                             duty_cycle_max_basis_points=5834)
        self.assertIsInstance(result.minimum_high_pulse_ns, Fraction)
        self.assertIsInstance(result.minimum_low_pulse_ns, Fraction)

    def test_any_failed_constraint_makes_overall_result_incompatible(self):
        result = self.assess(receiver_max_quadrature_edge_rate_hz=100_000)
        self.assertEqual(result.status, "INCOMPATIBLE")
        self.assertTrue(any(c.status == "FAIL" for c in result.constraints))


if __name__ == "__main__":
    unittest.main()
