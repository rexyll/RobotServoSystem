import math
import unittest
from servo_encoder_velocity_dynamics import bound_interval_average_to_midpoint

def assess(**kw):
    args = dict(interval_duration_ns=20_000_000, acceleration_bound_rad_s2=4.0)
    args.update(kw)
    return bound_interval_average_to_midpoint(**args)

class Tests(unittest.TestCase):
    def test_acceleration_only(self):
        r=assess(); self.assertTrue(r.accepted); self.assertAlmostEqual(r.acceleration_only_error_bound_rad_s,0.02); self.assertEqual(r.selected_bound_basis,"ACCELERATION_A_T_OVER_4")
    def test_jerk_only(self):
        r=assess(acceleration_bound_rad_s2=None,jerk_bound_rad_s3=12.0); self.assertAlmostEqual(r.jerk_only_error_bound_rad_s,0.0002); self.assertEqual(r.selected_bound_basis,"JERK_J_T2_OVER_24")
    def test_select_tighter_jerk(self): self.assertEqual(assess(jerk_bound_rad_s3=12.0).selected_bound_basis,"JERK_J_T2_OVER_24")
    def test_select_tighter_acceleration(self):
        r=assess(acceleration_bound_rad_s2=0.01,jerk_bound_rad_s3=1000.0); self.assertEqual(r.selected_bound_basis,"ACCELERATION_A_T_OVER_4"); self.assertAlmostEqual(r.selected_error_bound_rad_s,0.00005)
    def test_zero_acceleration(self): self.assertEqual(assess(acceleration_bound_rad_s2=0.0).selected_error_bound_rad_s,0.0)
    def test_zero_jerk(self): self.assertEqual(assess(acceleration_bound_rad_s2=None,jerk_bound_rad_s3=0.0).selected_error_bound_rad_s,0.0)
    def test_both_zero(self): self.assertTrue(assess(acceleration_bound_rad_s2=0.0,jerk_bound_rad_s3=0.0).accepted)
    def test_acceleration_linear_scaling(self):
        a=assess(interval_duration_ns=10_000_000); b=assess(interval_duration_ns=20_000_000); self.assertAlmostEqual(b.acceleration_only_error_bound_rad_s,2*a.acceleration_only_error_bound_rad_s)
    def test_jerk_quadratic_scaling(self):
        a=assess(interval_duration_ns=10_000_000,acceleration_bound_rad_s2=None,jerk_bound_rad_s3=12.0); b=assess(interval_duration_ns=20_000_000,acceleration_bound_rad_s2=None,jerk_bound_rad_s3=12.0); self.assertAlmostEqual(b.jerk_only_error_bound_rad_s,4*a.jerk_only_error_bound_rad_s)
    def test_midpoint(self): self.assertEqual(assess().midpoint_reference,"interval_midpoint")
    def test_no_bound(self): self.assertEqual(assess(acceleration_bound_rad_s2=None).reason,"at_least_one_motion_derivative_bound_required")
    def test_zero_duration(self): self.assertEqual(assess(interval_duration_ns=0).reason,"invalid_interval_duration_ns")
    def test_negative_duration(self): self.assertEqual(assess(interval_duration_ns=-1).reason,"invalid_interval_duration_ns")
    def test_float_duration(self): self.assertEqual(assess(interval_duration_ns=20.0).reason,"invalid_interval_duration_ns")
    def test_bool_duration(self): self.assertEqual(assess(interval_duration_ns=True).reason,"invalid_interval_duration_ns")
    def test_negative_acceleration(self): self.assertEqual(assess(acceleration_bound_rad_s2=-1.0).reason,"invalid_acceleration_bound")
    def test_negative_jerk(self): self.assertEqual(assess(jerk_bound_rad_s3=-1.0).reason,"invalid_jerk_bound")
    def test_nan_acceleration(self): self.assertEqual(assess(acceleration_bound_rad_s2=math.nan).reason,"invalid_acceleration_bound")
    def test_inf_jerk(self): self.assertEqual(assess(jerk_bound_rad_s3=math.inf).reason,"invalid_jerk_bound")
    def test_bool_acceleration(self): self.assertEqual(assess(acceleration_bound_rad_s2=True).reason,"invalid_acceleration_bound")
    def test_bool_jerk(self): self.assertEqual(assess(acceleration_bound_rad_s2=None,jerk_bound_rad_s3=True).reason,"invalid_jerk_bound")
    def test_oversized_duration(self): self.assertEqual(assess(interval_duration_ns=2**54).reason,"invalid_interval_duration_ns")
    def test_bound_overflow(self): self.assertEqual(assess(interval_duration_ns=2**53,acceleration_bound_rad_s2=1e308).reason,"bound_arithmetic_overflow")
    def test_missing_acceleration(self): self.assertIsNone(assess(acceleration_bound_rad_s2=None,jerk_bound_rad_s3=2.0).acceleration_only_error_bound_rad_s)
    def test_missing_jerk(self): self.assertIsNone(assess(jerk_bound_rad_s3=None).jerk_only_error_bound_rad_s)
    def test_one_second(self): self.assertAlmostEqual(assess(interval_duration_ns=1_000_000_000).acceleration_only_error_bound_rad_s,1.0)
    def test_status(self):
        r=assess(); self.assertEqual(r.status,"BOUND_AVAILABLE"); self.assertEqual(r.reason,"bound_valid_for_declared_interval")

if __name__ == "__main__": unittest.main()
