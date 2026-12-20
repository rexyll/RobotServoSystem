import unittest
from fractions import Fraction

from servo_encoder_rs422_stub import assess_rs422_stub_timing


class RS422StubTimingTests(unittest.TestCase):
    def assess(self, **overrides):
        args = dict(
            stub_length_mm=300,
            cable_velocity_factor_permille=780,
            rise_time_ns_at_tap=20,
            fall_time_ns_at_tap=15,
        )
        args.update(overrides)
        return assess_rs422_stub_timing(**args)

    def test_nominal_stub_is_within_guideline(self):
        self.assertEqual(self.assess().status, "WITHIN_TIA_AN1031_TYPICAL_GUIDELINE")

    def test_fastest_local_edge_is_selected(self):
        self.assertEqual(self.assess().fastest_edge_time_ns_at_tap, 15)

    def test_faster_rise_edge_is_selected(self):
        r = self.assess(rise_time_ns_at_tap=10, fall_time_ns_at_tap=15)
        self.assertEqual(r.fastest_edge_time_ns_at_tap, 10)

    def test_one_way_delay_uses_length_and_velocity_factor(self):
        r = self.assess()
        self.assertEqual(r.one_way_stub_delay_ns,
                         Fraction(300_000_000_000, 299_792_458 * 780))

    def test_round_trip_delay_is_twice_one_way(self):
        r = self.assess()
        self.assertEqual(r.round_trip_stub_delay_ns, 2 * r.one_way_stub_delay_ns)

    def test_guideline_limit_is_one_eighth_fastest_edge(self):
        self.assertEqual(self.assess().guideline_one_way_delay_limit_ns,
                         Fraction(15, 8))

    def test_maximum_stub_length_is_exact(self):
        r = self.assess()
        self.assertEqual(r.maximum_stub_length_mm,
                         Fraction(15 * 299_792_458 * 780, 8_000_000_000))

    def test_stub_length_above_guideline_is_flagged(self):
        r = self.assess(stub_length_mm=450)
        self.assertEqual(r.status, "EXCEEDS_TIA_AN1031_TYPICAL_GUIDELINE")

    def test_equal_guideline_boundary_is_within(self):
        r = self.assess(
            stub_length_mm=299_792_458,
            cable_velocity_factor_permille=1000,
            rise_time_ns_at_tap=8_000_000,
            fall_time_ns_at_tap=9_000_000,
        )
        self.assertEqual(r.one_way_stub_delay_ns, Fraction(1_000_000))
        self.assertEqual(r.guideline_one_way_delay_limit_ns, Fraction(1_000_000))
        self.assertEqual(r.status, "WITHIN_TIA_AN1031_TYPICAL_GUIDELINE")

    def test_zero_length_stub_is_within_guideline(self):
        r = self.assess(stub_length_mm=0)
        self.assertEqual(r.one_way_stub_delay_ns, 0)
        self.assertEqual(r.guideline_limit_utilization_basis_points, 0)

    def test_transition_fraction_is_reported_exactly(self):
        r = self.assess()
        self.assertEqual(r.transition_time_fraction,
                         r.one_way_stub_delay_ns / 15)

    def test_guideline_utilization_is_reported(self):
        r = self.assess()
        self.assertEqual(r.guideline_limit_utilization_basis_points,
                         r.one_way_stub_delay_ns / Fraction(15, 8) * 10_000)

    def test_longer_stub_increases_delay(self):
        short = self.assess(stub_length_mm=100)
        long = self.assess(stub_length_mm=200)
        self.assertEqual(long.one_way_stub_delay_ns, 2 * short.one_way_stub_delay_ns)

    def test_slower_cable_velocity_increases_delay(self):
        fast = self.assess(cable_velocity_factor_permille=900)
        slow = self.assess(cable_velocity_factor_permille=700)
        self.assertGreater(slow.one_way_stub_delay_ns, fast.one_way_stub_delay_ns)

    def test_slower_velocity_reduces_maximum_stub_length(self):
        fast = self.assess(cable_velocity_factor_permille=900)
        slow = self.assess(cable_velocity_factor_permille=700)
        self.assertLess(slow.maximum_stub_length_mm, fast.maximum_stub_length_mm)

    def test_longer_edge_time_increases_guideline_length(self):
        fast = self.assess(rise_time_ns_at_tap=20, fall_time_ns_at_tap=15)
        slow = self.assess(rise_time_ns_at_tap=40, fall_time_ns_at_tap=30)
        self.assertEqual(slow.maximum_stub_length_mm, 2 * fast.maximum_stub_length_mm)

    def test_using_fastest_edge_is_conservative(self):
        r = self.assess(rise_time_ns_at_tap=50, fall_time_ns_at_tap=10)
        self.assertEqual(r.guideline_one_way_delay_limit_ns, Fraction(10, 8))

    def test_length_one_mm_has_exact_fractional_delay(self):
        r = self.assess(stub_length_mm=1)
        self.assertEqual(r.one_way_stub_delay_ns,
                         Fraction(1_000_000_000, 299_792_458 * 780))

    def test_float_stub_length_is_indeterminate(self):
        self.assertEqual(self.assess(stub_length_mm=300.0).status, "INDETERMINATE")

    def test_boolean_stub_length_is_indeterminate(self):
        self.assertEqual(self.assess(stub_length_mm=True).status, "INDETERMINATE")

    def test_negative_stub_length_is_indeterminate(self):
        self.assertEqual(self.assess(stub_length_mm=-1).status, "INDETERMINATE")

    def test_zero_velocity_factor_is_indeterminate(self):
        self.assertEqual(self.assess(cable_velocity_factor_permille=0).status,
                         "INDETERMINATE")

    def test_velocity_factor_above_speed_of_light_is_indeterminate(self):
        self.assertEqual(self.assess(cable_velocity_factor_permille=1001).status,
                         "INDETERMINATE")

    def test_float_velocity_factor_is_indeterminate(self):
        self.assertEqual(self.assess(cable_velocity_factor_permille=780.0).status,
                         "INDETERMINATE")

    def test_boolean_velocity_factor_is_indeterminate(self):
        self.assertEqual(self.assess(cable_velocity_factor_permille=True).status,
                         "INDETERMINATE")

    def test_zero_rise_time_is_indeterminate(self):
        self.assertEqual(self.assess(rise_time_ns_at_tap=0).status, "INDETERMINATE")

    def test_zero_fall_time_is_indeterminate(self):
        self.assertEqual(self.assess(fall_time_ns_at_tap=0).status, "INDETERMINATE")

    def test_negative_edge_time_is_indeterminate(self):
        self.assertEqual(self.assess(fall_time_ns_at_tap=-1).status,
                         "INDETERMINATE")

    def test_float_edge_time_is_indeterminate(self):
        self.assertEqual(self.assess(rise_time_ns_at_tap=15.0).status,
                         "INDETERMINATE")

    def test_boolean_edge_time_is_indeterminate(self):
        self.assertEqual(self.assess(fall_time_ns_at_tap=True).status,
                         "INDETERMINATE")

    def test_invalid_rise_time_reason_is_specific(self):
        r = self.assess(rise_time_ns_at_tap=0)
        self.assertEqual(r.reason, "invalid_rise_time_ns_at_tap")

    def test_invalid_fall_time_reason_is_specific(self):
        r = self.assess(fall_time_ns_at_tap=0)
        self.assertEqual(r.reason, "invalid_fall_time_ns_at_tap")

    def test_exact_large_length_remains_fractional_and_valid(self):
        r = self.assess(stub_length_mm=2**53)
        self.assertTrue(r.valid)
        self.assertEqual(r.status, "EXCEEDS_TIA_AN1031_TYPICAL_GUIDELINE")

    def test_out_of_range_large_length_is_indeterminate(self):
        self.assertEqual(self.assess(stub_length_mm=2**53 + 1).status,
                         "INDETERMINATE")

    def test_faster_edge_reduces_maximum_stub_length(self):
        slower = self.assess(rise_time_ns_at_tap=30, fall_time_ns_at_tap=25)
        faster = self.assess(rise_time_ns_at_tap=20, fall_time_ns_at_tap=15)
        self.assertLess(faster.maximum_stub_length_mm, slower.maximum_stub_length_mm)

    def test_one_way_delay_equal_to_limit_is_not_flagged(self):
        r = self.assess(
            stub_length_mm=299_792_458,
            cable_velocity_factor_permille=1000,
            rise_time_ns_at_tap=8_000_000,
            fall_time_ns_at_tap=8_000_000,
        )
        self.assertLessEqual(r.one_way_stub_delay_ns,
                             r.guideline_one_way_delay_limit_ns)

    def test_status_is_heuristic_not_generic_pass_fail(self):
        self.assertIn("TYPICAL_GUIDELINE", self.assess().status)


if __name__ == "__main__":
    unittest.main()
