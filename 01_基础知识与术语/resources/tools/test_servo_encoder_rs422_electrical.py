import unittest

from servo_encoder_rs422_electrical import assess_rs422_differential_electrical_margin


class Rs422ElectricalMarginTests(unittest.TestCase):
    def assess(self, **overrides):
        args = dict(
            driver_min_vod_mv=2000,
            driver_max_vod_mv=3500,
            receiver_max_abs_threshold_mv=200,
            receiver_max_abs_differential_mv=14000,
            differential_noise_peak_mv=100,
            differential_offset_abs_max_mv=100,
            driver_common_mode_min_mv=2500,
            driver_common_mode_max_mv=3500,
            ground_offset_min_mv=-1000,
            ground_offset_max_mv=1000,
            common_mode_noise_peak_mv=500,
            receiver_common_mode_min_mv=-7000,
            receiver_common_mode_max_mv=7000,
            receiver_pin_min_mv=-11000,
            receiver_pin_max_mv=14000,
        )
        args.update(overrides)
        return assess_rs422_differential_electrical_margin(**args)

    def test_nominal_declared_contract_is_compatible(self):
        self.assertEqual(self.assess().status, "COMPATIBLE")

    def test_differential_minimum_subtracts_noise_and_offset(self):
        self.assertEqual(self.assess().differential_min_at_receiver_mv, 1800)

    def test_differential_maximum_adds_uncertainty(self):
        self.assertEqual(self.assess().differential_max_at_receiver_mv, 3700)

    def test_differential_minimum_threshold_failure(self):
        r = self.assess(driver_min_vod_mv=350, differential_noise_peak_mv=100,
                        differential_offset_abs_max_mv=100)
        c = next(x for x in r.constraints if x.name == "receiver_differential_minimum")
        self.assertEqual(c.status, "FAIL")

    def test_exact_differential_minimum_boundary_passes(self):
        r = self.assess(driver_min_vod_mv=400, differential_noise_peak_mv=100,
                        differential_offset_abs_max_mv=100)
        c = next(x for x in r.constraints if x.name == "receiver_differential_minimum")
        self.assertEqual(c.status, "PASS")
        self.assertEqual(c.margin, 0)

    def test_differential_maximum_limit_is_checked(self):
        r = self.assess(driver_max_vod_mv=13900, differential_noise_peak_mv=100,
                        differential_offset_abs_max_mv=100)
        c = next(x for x in r.constraints if x.name == "receiver_differential_absolute_maximum")
        self.assertEqual(c.status, "FAIL")

    def test_exact_differential_maximum_boundary_passes(self):
        r = self.assess(driver_max_vod_mv=13800, differential_noise_peak_mv=100,
                        differential_offset_abs_max_mv=100)
        c = next(x for x in r.constraints if x.name == "receiver_differential_absolute_maximum")
        self.assertEqual(c.status, "PASS")
        self.assertEqual(c.margin, 0)

    def test_common_mode_minimum_includes_ground_offset_and_noise(self):
        self.assertEqual(self.assess().receiver_common_mode_min_mv, 1000)

    def test_common_mode_maximum_includes_ground_offset_and_noise(self):
        self.assertEqual(self.assess().receiver_common_mode_max_mv, 5000)

    def test_common_mode_low_violation_is_reported(self):
        r = self.assess(ground_offset_min_mv=-9500)
        c = next(x for x in r.constraints if x.name == "receiver_common_mode_minimum")
        self.assertEqual(c.status, "FAIL")

    def test_common_mode_high_violation_is_reported(self):
        r = self.assess(ground_offset_max_mv=5000)
        c = next(x for x in r.constraints if x.name == "receiver_common_mode_maximum")
        self.assertEqual(c.status, "FAIL")

    def test_exact_common_mode_boundaries_pass(self):
        r = self.assess(driver_common_mode_min_mv=1000,
                        driver_common_mode_max_mv=5000,
                        ground_offset_min_mv=-1000,
                        ground_offset_max_mv=1000,
                        common_mode_noise_peak_mv=0)
        self.assertEqual(r.status, "COMPATIBLE")

    def test_pin_minimum_is_conservative_common_mode_minus_half_diff(self):
        self.assertEqual(self.assess().receiver_pin_min_mv, -850)

    def test_pin_maximum_is_conservative_common_mode_plus_half_diff(self):
        self.assertEqual(self.assess().receiver_pin_max_mv, 6850)

    def test_pin_minimum_absolute_limit_is_checked(self):
        r = self.assess(receiver_pin_min_mv=-800)
        c = next(x for x in r.constraints if x.name == "receiver_pin_minimum")
        self.assertEqual(c.status, "FAIL")

    def test_pin_maximum_absolute_limit_is_checked(self):
        r = self.assess(receiver_pin_max_mv=6800)
        c = next(x for x in r.constraints if x.name == "receiver_pin_maximum")
        self.assertEqual(c.status, "FAIL")

    def test_all_six_margins_are_reported(self):
        r = self.assess()
        self.assertEqual(len(r.constraints), 6)
        self.assertTrue(all(isinstance(c.margin, int) for c in r.constraints))

    def test_multiple_violations_are_not_hidden(self):
        r = self.assess(driver_min_vod_mv=250, ground_offset_min_mv=-10000,
                        receiver_pin_max_mv=5000)
        self.assertEqual(r.status, "INCOMPATIBLE")
        self.assertGreaterEqual(sum(c.status == "FAIL" for c in r.constraints), 3)

    def test_zero_noise_and_offset_are_allowed(self):
        self.assertEqual(self.assess(differential_noise_peak_mv=0,
                                     differential_offset_abs_max_mv=0,
                                     common_mode_noise_peak_mv=0).status,
                         "COMPATIBLE")

    def test_reversed_driver_vod_range_is_indeterminate(self):
        self.assertEqual(self.assess(driver_min_vod_mv=2000,
                                     driver_max_vod_mv=1000).status,
                         "INDETERMINATE")

    def test_zero_driver_minimum_vod_is_indeterminate(self):
        self.assertEqual(self.assess(driver_min_vod_mv=0).status, "INDETERMINATE")

    def test_negative_noise_is_indeterminate(self):
        self.assertEqual(self.assess(differential_noise_peak_mv=-1).status,
                         "INDETERMINATE")

    def test_boolean_is_not_accepted_as_integer(self):
        self.assertEqual(self.assess(driver_min_vod_mv=True).status, "INDETERMINATE")

    def test_float_is_not_accepted_as_integer(self):
        self.assertEqual(self.assess(driver_min_vod_mv=2000.0).status, "INDETERMINATE")

    def test_reversed_driver_common_mode_range_is_indeterminate(self):
        self.assertEqual(self.assess(driver_common_mode_min_mv=4000,
                                     driver_common_mode_max_mv=3000).status,
                         "INDETERMINATE")

    def test_reversed_ground_offset_range_is_indeterminate(self):
        self.assertEqual(self.assess(ground_offset_min_mv=1000,
                                     ground_offset_max_mv=-1000).status,
                         "INDETERMINATE")

    def test_reversed_receiver_common_mode_range_is_indeterminate(self):
        self.assertEqual(self.assess(receiver_common_mode_min_mv=7000,
                                     receiver_common_mode_max_mv=-7000).status,
                         "INDETERMINATE")

    def test_invalid_pin_range_is_indeterminate(self):
        self.assertEqual(self.assess(receiver_pin_min_mv=100,
                                     receiver_pin_max_mv=100).status,
                         "INDETERMINATE")

    def test_larger_noise_reduces_differential_margin(self):
        low = self.assess(differential_noise_peak_mv=50)
        high = self.assess(differential_noise_peak_mv=250)
        self.assertLess(high.differential_min_at_receiver_mv,
                        low.differential_min_at_receiver_mv)

    def test_larger_ground_offset_expands_common_mode_interval(self):
        low = self.assess(ground_offset_min_mv=-500, ground_offset_max_mv=500)
        high = self.assess(ground_offset_min_mv=-1500, ground_offset_max_mv=1500)
        self.assertLess(high.receiver_common_mode_min_mv, low.receiver_common_mode_min_mv)
        self.assertGreater(high.receiver_common_mode_max_mv, low.receiver_common_mode_max_mv)

    def test_receiver_threshold_must_be_positive(self):
        self.assertEqual(self.assess(receiver_max_abs_threshold_mv=0).status,
                         "INDETERMINATE")

    def test_receiver_differential_limit_must_be_positive(self):
        self.assertEqual(self.assess(receiver_max_abs_differential_mv=0).status,
                         "INDETERMINATE")

    def test_receiver_pin_limits_are_asymmetric(self):
        r = self.assess(receiver_pin_min_mv=-900, receiver_pin_max_mv=6800)
        self.assertEqual(r.status, "INCOMPATIBLE")

    def test_output_bounds_are_checked_at_declared_actual_load(self):
        # The model has no load conversion: the caller supplies guaranteed VOD
        # at the actual termination/receiver/cable load.
        self.assertEqual(self.assess(driver_min_vod_mv=1800).status, "COMPATIBLE")


if __name__ == "__main__":
    unittest.main()
