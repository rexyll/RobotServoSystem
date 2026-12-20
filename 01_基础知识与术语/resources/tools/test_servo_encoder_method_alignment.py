import math
import unittest
from servo_encoder_method_alignment import compare_method_estimates


def compare(**overrides):
    args = dict(
        method_a="M", interval_start_a_ns=0, interval_end_a_ns=10_000_000,
        velocity_lower_a_rad_s=9.9, velocity_upper_a_rad_s=10.1,
        method_b="T", interval_start_b_ns=10_000_000, interval_end_b_ns=20_000_000,
        velocity_lower_b_rad_s=9.9, velocity_upper_b_rad_s=10.1,
        common_reference_time_ns=10_000_000, max_abs_acceleration_rad_s2=4.0,
        reference_clock_id_a="clock-v1", reference_clock_id_b="clock-v1",
        alignment_revision_a="align-7", alignment_revision_b="align-7",
        positive_direction_convention_a="positive-cw", positive_direction_convention_b="positive-cw",
    )
    args.update(overrides)
    return compare_method_estimates(**args)


class Tests(unittest.TestCase):
    def test_compatible_same_value(self):
        r=compare(); self.assertTrue(r.accepted); self.assertEqual(r.status,"COMPATIBLE_WITHIN_DECLARED_BOUNDS")
    def test_disjoint_without_allowance(self):
        r=compare(velocity_lower_b_rad_s=12.0,velocity_upper_b_rad_s=12.1,max_abs_acceleration_rad_s2=0.0)
        self.assertEqual(r.status,"DISJOINT_AFTER_DECLARED_ALIGNMENT_BOUNDS")
    def test_acceleration_allowance_closes_gap(self):
        r=compare(velocity_lower_b_rad_s=10.5,velocity_upper_b_rad_s=10.6,max_abs_acceleration_rad_s2=100.0)
        self.assertEqual(r.status,"COMPATIBLE_WITHIN_DECLARED_BOUNDS")
    def test_midpoint_allowance(self):
        r=compare(common_reference_time_ns=5_000_000)
        self.assertAlmostEqual(r.mean_time_distance_a_s,0.0025)
        self.assertAlmostEqual(r.dynamic_allowance_a_rad_s,0.01)
    def test_reference_before_interval(self):
        r=compare(common_reference_time_ns=-10_000_000)
        self.assertAlmostEqual(r.mean_time_distance_a_s,0.015)
    def test_reference_after_interval(self):
        r=compare(common_reference_time_ns=30_000_000)
        self.assertAlmostEqual(r.mean_time_distance_b_s,0.015)
    def test_reference_at_start(self):
        r=compare(common_reference_time_ns=0)
        self.assertAlmostEqual(r.mean_time_distance_a_s,0.005)
    def test_reference_at_end(self):
        r=compare(common_reference_time_ns=20_000_000)
        self.assertAlmostEqual(r.mean_time_distance_b_s,0.005)
    def test_zero_acceleration(self):
        r=compare(max_abs_acceleration_rad_s2=0.0)
        self.assertEqual(r.dynamic_allowance_a_rad_s,0.0)
    def test_common_clock_required(self):
        self.assertEqual(compare(reference_clock_id_b="other").reason,"reference_clock_mismatch")
    def test_alignment_revision_required(self):
        self.assertEqual(compare(alignment_revision_b="align-8").reason,"alignment_revision_mismatch")
    def test_direction_convention_required(self):
        self.assertEqual(compare(positive_direction_convention_b="positive-ccw").reason,"positive_direction_convention_mismatch")
    def test_bad_method_a(self):
        self.assertEqual(compare(method_a="MT").reason,"method_a_invalid_estimator_method")
    def test_bad_method_b(self):
        self.assertEqual(compare(method_b="").reason,"method_b_invalid_estimator_method")
    def test_bad_interval(self):
        self.assertEqual(compare(interval_end_a_ns=0).reason,"method_a_invalid_measurement_interval")
    def test_float_timestamp(self):
        self.assertEqual(compare(interval_start_a_ns=0.0).reason,"method_a_invalid_measurement_interval")
    def test_bool_timestamp(self):
        self.assertEqual(compare(common_reference_time_ns=True).reason,"invalid_common_reference_time")
    def test_reversed_velocity_bounds(self):
        self.assertEqual(compare(velocity_lower_a_rad_s=11.0,velocity_upper_a_rad_s=10.0).reason,"method_a_invalid_velocity_interval")
    def test_nan_velocity(self):
        self.assertEqual(compare(velocity_lower_b_rad_s=math.nan).reason,"method_b_invalid_velocity_interval")
    def test_negative_acceleration_bound(self):
        self.assertEqual(compare(max_abs_acceleration_rad_s2=-1.0).reason,"invalid_acceleration_bound")
    def test_nan_acceleration_bound(self):
        self.assertEqual(compare(max_abs_acceleration_rad_s2=math.nan).reason,"invalid_acceleration_bound")
    def test_bool_acceleration_bound(self):
        self.assertEqual(compare(max_abs_acceleration_rad_s2=True).reason,"invalid_acceleration_bound")
    def test_missing_clock_label(self):
        self.assertEqual(compare(reference_clock_id_a="").reason,"invalid_time_or_direction_metadata")
    def test_touching_intervals_are_compatible(self):
        r=compare(velocity_lower_b_rad_s=10.1,velocity_upper_b_rad_s=10.2,max_abs_acceleration_rad_s2=0.0)
        self.assertEqual(r.status,"COMPATIBLE_WITHIN_DECLARED_BOUNDS")
    def test_gap_reported(self):
        r=compare(velocity_lower_b_rad_s=11.0,velocity_upper_b_rad_s=11.5,max_abs_acceleration_rad_s2=0.0)
        self.assertAlmostEqual(r.separation_gap_rad_s,0.86)
    def test_interval_order_symmetry(self):
        r1=compare()
        r2=compare(method_a="T",interval_start_a_ns=10_000_000,interval_end_a_ns=20_000_000,
            velocity_lower_a_rad_s=9.9,velocity_upper_a_rad_s=10.1,
            method_b="M",interval_start_b_ns=0,interval_end_b_ns=10_000_000,
            velocity_lower_b_rad_s=9.9,velocity_upper_b_rad_s=10.1)
        self.assertAlmostEqual(r1.dynamic_allowance_a_rad_s,r2.dynamic_allowance_b_rad_s)
    def test_negative_velocity(self):
        r=compare(velocity_lower_a_rad_s=-10.1,velocity_upper_a_rad_s=-9.9,
            velocity_lower_b_rad_s=-10.1,velocity_upper_b_rad_s=-9.9)
        self.assertEqual(r.status,"COMPATIBLE_WITHIN_DECLARED_BOUNDS")
    def test_time_distances_are_nonnegative(self):
        r=compare(common_reference_time_ns=5_000_000)
        self.assertGreaterEqual(r.mean_time_distance_a_s,0.0)
        self.assertGreaterEqual(r.mean_time_distance_b_s,0.0)
    def test_same_method_also_comparable(self):
        self.assertTrue(compare(method_b="M").accepted)
    def test_common_reference_range_expansion(self):
        r=compare(common_reference_time_ns=5_000_000)
        self.assertAlmostEqual(r.aligned_lower_a_rad_s,9.89)
        self.assertAlmostEqual(r.aligned_upper_a_rad_s,10.11)
    def test_alignment_overflow(self):
        r=compare(common_reference_time_ns=2**53, max_abs_acceleration_rad_s2=1e308)
        self.assertEqual(r.reason,"alignment_bound_arithmetic_overflow")

if __name__ == "__main__": unittest.main()
