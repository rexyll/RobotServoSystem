import unittest
from fractions import Fraction

from servo_encoder_rs422_tee_echo import assess_rs422_tee_stub_echo


class RS422TeeEchoTests(unittest.TestCase):
    def assess(self, **overrides):
        args = dict(
            stub_length_mm=300, velocity_factor_permille=780,
            z_left_milliohm=100_000, z_right_milliohm=100_000,
            z_stub_milliohm=100_000, load_milliohm=None,
            rise_time_ns=20, fall_time_ns=15,
        )
        args.update(overrides)
        return assess_rs422_tee_stub_echo(**args)

    def test_equal_impedance_tee_initial_reflection_is_minus_one_third(self):
        self.assertEqual(self.assess().tee_reflection_coefficient, Fraction(-1, 3))

    def test_equal_impedance_launch_into_stub_is_two_thirds(self):
        self.assertEqual(self.assess().launch_voltage_coefficient_into_stub, Fraction(2, 3))

    def test_open_end_reflection_is_positive_one(self):
        self.assertEqual(self.assess(load_milliohm=None).load_reflection_coefficient, 1)

    def test_short_end_reflection_is_negative_one(self):
        self.assertEqual(self.assess(load_milliohm=0).load_reflection_coefficient, -1)

    def test_matched_stub_end_has_no_echo(self):
        r = self.assess(load_milliohm=100_000)
        self.assertEqual(r.first_echo_coefficient_left, 0)
        self.assertEqual(r.first_echo_coefficient_right, 0)

    def test_equal_impedance_return_tee_reflection_is_minus_one_third(self):
        self.assertEqual(self.assess().return_junction_reflection_coefficient, Fraction(-1, 3))

    def test_open_stub_first_echo_is_four_ninths(self):
        self.assertEqual(self.assess().first_echo_coefficient_left, Fraction(4, 9))

    def test_short_stub_first_echo_is_negative_four_ninths(self):
        self.assertEqual(self.assess(load_milliohm=0).first_echo_coefficient_left, Fraction(-4, 9))

    def test_open_stub_echo_splits_equally_into_two_trunks(self):
        r = self.assess()
        self.assertEqual(r.first_echo_coefficient_left, r.first_echo_coefficient_right)

    def test_open_stub_echo_is_two_thirds_of_initial_right_trunk_launch(self):
        self.assertEqual(
            self.assess().first_echo_relative_to_initial_right_trunk_launch,
            Fraction(2, 3),
        )

    def test_asymmetric_echo_ratio_uses_initial_right_trunk_launch_baseline(self):
        r = self.assess(
            z_left_milliohm=100_000,
            z_right_milliohm=120_000,
            z_stub_milliohm=80_000,
        )
        self.assertEqual(r.tee_reflection_coefficient, Fraction(-13, 37))
        self.assertEqual(r.launch_voltage_coefficient_into_stub, Fraction(24, 37))
        self.assertEqual(r.return_junction_reflection_coefficient, Fraction(-7, 37))
        self.assertEqual(r.first_echo_coefficient_left, Fraction(720, 1369))
        self.assertEqual(r.first_echo_coefficient_right, Fraction(720, 1369))
        self.assertEqual(
            r.first_echo_relative_to_initial_right_trunk_launch,
            Fraction(30, 37),
        )

    def test_receiver_like_high_impedance_has_positive_load_reflection(self):
        r = self.assess(load_milliohm=4_000_000)
        self.assertGreater(r.load_reflection_coefficient, 0)
        self.assertLess(r.load_reflection_coefficient, 1)

    def test_higher_resistive_load_moves_reflection_toward_open(self):
        a = self.assess(load_milliohm=1_000_000)
        b = self.assess(load_milliohm=4_000_000)
        self.assertGreater(b.load_reflection_coefficient, a.load_reflection_coefficient)

    def test_delay_uses_length_and_velocity_factor(self):
        r = self.assess()
        self.assertEqual(r.one_way_delay_ns, Fraction(300_000_000_000, 299_792_458 * 780))

    def test_round_trip_is_twice_one_way(self):
        r = self.assess()
        self.assertEqual(r.round_trip_delay_ns, 2 * r.one_way_delay_ns)

    def test_echo_edge_ratio_uses_fastest_edge(self):
        r = self.assess(rise_time_ns=30, fall_time_ns=10)
        self.assertEqual(r.fastest_edge_ns, 10)
        self.assertEqual(r.echo_arrival_to_edge_ratio, r.round_trip_delay_ns / 10)

    def test_echo_after_edge_when_delay_is_longer(self):
        r = self.assess(stub_length_mm=1000, velocity_factor_permille=1000,
                        rise_time_ns=1, fall_time_ns=1)
        self.assertEqual(r.first_echo_timing_status, "ARRIVES_AFTER_FASTEST_EDGE_TIME")

    def test_zero_length_echo_arrives_within_edge(self):
        r = self.assess(stub_length_mm=0)
        self.assertEqual(r.round_trip_delay_ns, 0)
        self.assertEqual(r.first_echo_timing_status, "ARRIVES_WITHIN_FASTEST_EDGE_TIME")

    def test_next_echo_ratio_is_load_times_return_reflection(self):
        r = self.assess()
        self.assertEqual(r.next_echo_to_first_echo_ratio,
                         r.load_reflection_coefficient * r.return_junction_reflection_coefficient)

    def test_asymmetric_trunks_change_initial_reflection(self):
        a = self.assess()
        b = self.assess(z_right_milliohm=120_000)
        self.assertNotEqual(a.tee_reflection_coefficient, b.tee_reflection_coefficient)

    def test_asymmetric_trunks_change_return_reflection(self):
        a = self.assess()
        b = self.assess(z_right_milliohm=120_000)
        self.assertNotEqual(a.return_junction_reflection_coefficient,
                            b.return_junction_reflection_coefficient)

    def test_invalid_length_rejected(self):
        self.assertFalse(self.assess(stub_length_mm=-1).valid)

    def test_bool_is_not_accepted_as_integer(self):
        self.assertFalse(self.assess(stub_length_mm=True).valid)

    def test_invalid_velocity_factor_rejected(self):
        self.assertFalse(self.assess(velocity_factor_permille=1001).valid)

    def test_zero_characteristic_impedance_rejected(self):
        self.assertFalse(self.assess(z_stub_milliohm=0).valid)

    def test_invalid_load_rejected(self):
        self.assertFalse(self.assess(load_milliohm=-1).valid)

    def test_zero_edge_time_rejected(self):
        self.assertFalse(self.assess(rise_time_ns=0).valid)

    def test_fraction_outputs_are_exact(self):
        r = self.assess(load_milliohm=4_000_000)
        self.assertIsInstance(r.first_echo_coefficient_left, Fraction)
        self.assertIsInstance(r.round_trip_delay_ns, Fraction)

    def test_result_is_labeled_as_first_order_model(self):
        self.assertEqual(self.assess().status, "CALCULATED_FIRST_ORDER_IDEAL_TEE_MODEL")


if __name__ == "__main__":
    unittest.main()
