import unittest
from fractions import Fraction

from servo_encoder_rs422_termination import assess_rs422_termination_load


class RS422TerminationTests(unittest.TestCase):
    def assess(self, **overrides):
        args = dict(
            cable_differential_impedance_min_milliohm=100_000,
            cable_differential_impedance_max_milliohm=100_000,
            termination_nominal_milliohm=100_000,
            termination_tolerance_basis_points=0,
            receiver_differential_input_resistance_min_milliohm=24_000_000,
            receiver_count=1,
            driver_reference_test_load_milliohm=100_000,
        )
        args.update(overrides)
        return assess_rs422_termination_load(**args)

    def test_exact_termination_match_has_zero_reflection(self):
        r = self.assess()
        self.assertEqual(r.status, "CALCULATED")
        self.assertEqual(r.worst_case_reflection_coefficient, 0)
        self.assertEqual(r.worst_case_reflection_basis_points, 0)

    def test_nominal_100_ohm_load_plus_receiver_input_is_heavier_than_100_ohm(self):
        r = self.assess()
        expected = Fraction(1, 1) / (Fraction(1, 100_000) + Fraction(1, 24_000_000))
        self.assertEqual(r.total_differential_load_min_milliohm, expected)
        self.assertEqual(r.driver_load_relation, "HEAVIER_THAN_REFERENCE_TEST_LOAD")

    def test_termination_tolerance_expands_resistance_interval(self):
        r = self.assess(termination_tolerance_basis_points=100)
        self.assertEqual(r.termination_min_milliohm, Fraction(99_000))
        self.assertEqual(r.termination_max_milliohm, Fraction(101_000))

    def test_20_percent_termination_tolerance_gives_one_ninth_reflection(self):
        r = self.assess(termination_tolerance_basis_points=2_000)
        self.assertEqual(r.worst_case_reflection_coefficient, Fraction(1, 9))
        self.assertEqual(r.worst_case_reflection_basis_points, Fraction(10_000, 9))

    def test_relative_impedance_error_is_separate_from_reflection_coefficient(self):
        r = self.assess(termination_tolerance_basis_points=2_000)
        self.assertEqual(r.worst_case_relative_impedance_error, Fraction(1, 5))
        self.assertNotEqual(r.worst_case_relative_impedance_error,
                            r.worst_case_reflection_coefficient)

    def test_impedance_interval_extremes_are_checked(self):
        r = self.assess(
            cable_differential_impedance_min_milliohm=90_000,
            cable_differential_impedance_max_milliohm=110_000,
            termination_tolerance_basis_points=100,
        )
        self.assertEqual(r.worst_case_relative_impedance_error, Fraction(11, 90))
        self.assertEqual(r.worst_case_reflection_coefficient, Fraction(11, 191))

    def test_larger_impedance_interval_cannot_reduce_worst_reflection(self):
        narrow = self.assess(cable_differential_impedance_min_milliohm=98_000,
                             cable_differential_impedance_max_milliohm=102_000)
        wide = self.assess(cable_differential_impedance_min_milliohm=90_000,
                           cable_differential_impedance_max_milliohm=110_000)
        self.assertGreaterEqual(wide.worst_case_reflection_coefficient,
                                narrow.worst_case_reflection_coefficient)

    def test_more_receivers_reduce_total_load_resistance(self):
        one = self.assess(receiver_count=1)
        two = self.assess(receiver_count=2)
        self.assertLess(two.total_differential_load_min_milliohm,
                        one.total_differential_load_min_milliohm)

    def test_receiver_load_is_parallel_sum_of_differential_inputs(self):
        r = self.assess(receiver_count=4)
        self.assertEqual(r.receiver_load_min_milliohm, Fraction(6_000_000))

    def test_receiver_branch_is_reported(self):
        self.assertEqual(self.assess().receiver_branch_min_milliohm, Fraction(24_000_000))

    def test_bias_equivalent_load_reduces_total_resistance(self):
        base = self.assess()
        loaded = self.assess(bias_network_differential_resistance_min_milliohm=1_000_000)
        self.assertLess(loaded.total_differential_load_min_milliohm,
                        base.total_differential_load_min_milliohm)
        self.assertEqual(loaded.bias_load_min_milliohm, Fraction(1_000_000))

    def test_unterminated_end_has_unit_reflection_magnitude(self):
        r = self.assess(termination_nominal_milliohm=None,
                        termination_tolerance_basis_points=0)
        self.assertEqual(r.worst_case_reflection_coefficient, 1)
        self.assertEqual(r.worst_case_reflection_basis_points, 10_000)

    def test_unterminated_load_still_includes_receivers(self):
        r = self.assess(termination_nominal_milliohm=None,
                        termination_tolerance_basis_points=0, receiver_count=2)
        self.assertEqual(r.total_differential_load_min_milliohm, Fraction(12_000_000))

    def test_only_termination_load_is_calculated_when_receiver_count_zero(self):
        r = self.assess(receiver_count=0)
        self.assertEqual(r.total_differential_load_min_milliohm, Fraction(100_000))

    def test_bias_network_can_be_the_only_load_path(self):
        r = self.assess(termination_nominal_milliohm=None,
                        termination_tolerance_basis_points=0, receiver_count=0,
                        bias_network_differential_resistance_min_milliohm=470_000)
        self.assertEqual(r.total_differential_load_min_milliohm, Fraction(470_000))

    def test_open_circuit_without_any_load_is_indeterminate(self):
        r = self.assess(termination_nominal_milliohm=None,
                        termination_tolerance_basis_points=0, receiver_count=0)
        self.assertEqual(r.status, "INDETERMINATE")
        self.assertEqual(r.reason, "no_differential_load_path")

    def test_equal_reference_load_is_identified(self):
        self.assertEqual(self.assess(receiver_count=0).driver_load_relation,
                         "EQUAL_TO_REFERENCE_TEST_LOAD")

    def test_lighter_than_reference_load_is_identified(self):
        r = self.assess(termination_nominal_milliohm=120_000, receiver_count=0)
        self.assertEqual(r.driver_load_relation, "LIGHTER_THAN_REFERENCE_TEST_LOAD")

    def test_heavier_than_reference_load_is_identified(self):
        r = self.assess(termination_nominal_milliohm=90_000, receiver_count=0)
        self.assertEqual(r.driver_load_relation, "HEAVIER_THAN_REFERENCE_TEST_LOAD")

    def test_zero_receiver_count_is_allowed(self):
        self.assertEqual(self.assess(receiver_count=0).status, "CALCULATED")

    def test_negative_receiver_count_is_indeterminate(self):
        self.assertEqual(self.assess(receiver_count=-1).status, "INDETERMINATE")

    def test_receiver_count_over_limit_is_indeterminate(self):
        self.assertEqual(self.assess(receiver_count=65).status, "INDETERMINATE")

    def test_reversed_cable_impedance_interval_is_indeterminate(self):
        r = self.assess(cable_differential_impedance_min_milliohm=110_000,
                        cable_differential_impedance_max_milliohm=90_000)
        self.assertEqual(r.reason, "reversed_cable_differential_impedance_range")

    def test_zero_cable_impedance_is_indeterminate(self):
        self.assertEqual(self.assess(cable_differential_impedance_min_milliohm=0).status,
                         "INDETERMINATE")

    def test_negative_termination_tolerance_is_indeterminate(self):
        self.assertEqual(self.assess(termination_tolerance_basis_points=-1).status,
                         "INDETERMINATE")

    def test_full_100_percent_termination_tolerance_is_indeterminate(self):
        self.assertEqual(self.assess(termination_tolerance_basis_points=10_000).status,
                         "INDETERMINATE")

    def test_tolerance_without_termination_is_indeterminate(self):
        r = self.assess(termination_nominal_milliohm=None,
                        termination_tolerance_basis_points=1)
        self.assertEqual(r.reason, "tolerance_requires_termination_resistor")

    def test_zero_termination_resistance_is_indeterminate(self):
        self.assertEqual(self.assess(termination_nominal_milliohm=0).status,
                         "INDETERMINATE")

    def test_zero_receiver_input_resistance_is_indeterminate(self):
        self.assertEqual(self.assess(receiver_differential_input_resistance_min_milliohm=0).status,
                         "INDETERMINATE")

    def test_zero_driver_reference_load_is_indeterminate(self):
        self.assertEqual(self.assess(driver_reference_test_load_milliohm=0).status,
                         "INDETERMINATE")

    def test_zero_bias_resistance_is_indeterminate(self):
        self.assertEqual(self.assess(bias_network_differential_resistance_min_milliohm=0).status,
                         "INDETERMINATE")

    def test_float_input_is_rejected(self):
        self.assertEqual(self.assess(termination_nominal_milliohm=100_000.0).status,
                         "INDETERMINATE")

    def test_boolean_input_is_rejected(self):
        self.assertEqual(self.assess(receiver_count=True).status, "INDETERMINATE")

    def test_maximum_termination_tolerance_bound_is_exact(self):
        r = self.assess(termination_tolerance_basis_points=9_999)
        self.assertEqual(r.termination_min_milliohm, Fraction(10))
        self.assertEqual(r.termination_max_milliohm, Fraction(199_990))

    def test_reference_load_is_only_a_comparison_not_a_vod_claim(self):
        r = self.assess()
        self.assertEqual(r.status, "CALCULATED")
        self.assertEqual(r.driver_reference_test_load_milliohm, 100_000)
        self.assertEqual(r.driver_load_relation, "HEAVIER_THAN_REFERENCE_TEST_LOAD")


if __name__ == "__main__":
    unittest.main()
