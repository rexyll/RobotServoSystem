import math
import unittest
from servo_dual_encoder_mechanical_compliance import assess

def run(**kw):
    p=dict(residual=0.02,residual_error=0.001,torque_min=1,torque_max=1,
      stiffness_min=100,stiffness_max=100,backlash_min=0.005,backlash_max=0.01,
      engaged_direction=1,max_residual_error=0.01)
    p.update(kw)
    return assess(**p)

class Tests(unittest.TestCase):
    def test_positive_flank(self):
        r=run(); self.assertTrue(r.accepted); self.assertAlmostEqual(r.elastic_min,0.01)
    def test_negative_flank(self):
        r=run(engaged_direction=-1,residual=-0.02,torque_min=-1,torque_max=-1); self.assertTrue(r.accepted); self.assertLess(r.backlash_max,0)
    def test_unknown_flank(self):
        r=run(engaged_direction=0); self.assertEqual((r.backlash_min,r.backlash_max),(-0.01,0.01))
    def test_torque_crosses_zero(self):
        r=run(torque_min=-1,torque_max=1,engaged_direction=0); self.assertLess(r.elastic_min,0); self.assertGreater(r.elastic_max,0)
    def test_variable_stiffness(self):
        r=run(stiffness_min=50,stiffness_max=200); self.assertAlmostEqual(r.elastic_min,0.005); self.assertAlmostEqual(r.elastic_max,0.02)
    def test_disjoint(self):
        self.assertEqual(run(residual=0.5).status,"OUTSIDE_DECLARED_MECHANICAL_MODEL")
    def test_uncertainty_budget(self):
        self.assertEqual(run(residual_error=0.02).status,"INDETERMINATE")
    def test_no_source_switch(self):
        r=run(); self.assertFalse(r.source_selection_performed); self.assertFalse(r.feedback_switch_recommended)
    def test_reversed_torque(self):
        self.assertEqual(run(torque_min=2,torque_max=1).reason,"reversed_torque_interval")
    def test_zero_stiffness(self):
        self.assertEqual(run(stiffness_min=0).reason,"invalid_stiffness_interval")
    def test_reversed_stiffness(self):
        self.assertEqual(run(stiffness_min=200,stiffness_max=100).reason,"invalid_stiffness_interval")
    def test_reversed_backlash(self):
        self.assertEqual(run(backlash_min=0.02,backlash_max=0.01).reason,"invalid_backlash_interval")
    def test_negative_backlash(self):
        self.assertEqual(run(backlash_min=-0.1).reason,"invalid_backlash_interval")
    def test_invalid_direction(self):
        self.assertEqual(run(engaged_direction=2).reason,"invalid_engaged_direction")
    def test_boolean_direction(self):
        self.assertEqual(run(engaged_direction=True).reason,"invalid_engaged_direction")
    def test_nan(self):
        self.assertEqual(run(residual=math.nan).reason,"invalid_residual")
    def test_infinite_torque(self):
        self.assertEqual(run(torque_max=math.inf).reason,"invalid_torque_max")
    def test_boolean_numeric(self):
        self.assertEqual(run(residual=True).reason,"invalid_residual")
    def test_negative_residual_error(self):
        self.assertEqual(run(residual_error=-0.1).reason,"negative_uncertainty")
    def test_negative_budget(self):
        self.assertEqual(run(max_residual_error=-0.1).reason,"negative_uncertainty")
    def test_zero_torque(self):
        r=run(torque_min=0,torque_max=0,engaged_direction=0,residual=0); self.assertEqual(r.elastic_max,0); self.assertTrue(r.accepted)
    def test_minkowski_sum(self):
        r=run(torque_min=1,torque_max=2,backlash_min=0.01,backlash_max=0.02); self.assertAlmostEqual(r.expected_min,0.02); self.assertAlmostEqual(r.expected_max,0.04)
    def test_touching_intervals(self):
        self.assertTrue(run(residual=0.014,residual_error=0.001).accepted)
    def test_negative_torque(self):
        r=run(torque_min=-2,torque_max=-1); self.assertLess(r.elastic_max,0)
    def test_uncertainty_boundary_inclusive(self):
        self.assertNotEqual(run(residual_error=0.01).status,"INDETERMINATE")
    def test_nan_budget(self):
        self.assertEqual(run(max_residual_error=math.nan).reason,"invalid_max_residual_error")

if __name__ == "__main__":
    unittest.main()
