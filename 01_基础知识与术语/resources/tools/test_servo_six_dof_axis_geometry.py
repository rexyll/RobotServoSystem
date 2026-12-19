import math
import unittest
from servo_six_dof_axis_geometry import (
    AxisErrorMotion, AxisPairSquareness, assess_geometry, make_axis,
    make_config, make_sample, make_state, validate_config
)

X=((1.,0.,0.),(0.,1.,0.),(0.,0.,1.))
Y=((0.,1.,0.),(0.,0.,1.),(1.,0.,0.))
Z=((0.,0.,1.),(1.,0.,0.),(0.,1.,0.))

class SixDofTests(unittest.TestCase):
    def test_default_config_valid(self):
        self.assertTrue(validate_config(make_config())[0])
    def test_missing_identity_rejected(self):
        self.assertEqual(validate_config(make_config(geometry_id=""))[1],"missing_geometry_identity")
    def test_negative_budget_rejected(self):
        self.assertEqual(validate_config(make_config(max_position_error_mm=-1))[1],"invalid_position_error_budget")
    def test_all_six_components_are_kept_distinct(self):
        c=make_config()
        e=AxisErrorMotion(0.1,0.2,-0.3,0.001,0.002,-0.003)
        a=make_axis("X",*X,commanded_travel_mm=10,error_motion=e,functional_point_lever_arm_mm=(10,20,30))
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(a,)))
        self.assertTrue(r.accepted)
        self.assertEqual(len(r.axis_results),1)
        self.assertAlmostEqual(r.axis_results[0].positioning_vector_mm[0],0.1)
        self.assertEqual(r.axis_results[0].straightness_vector_mm,(0.0,0.2,-0.3))
    def test_position_error_projects_along_axis(self):
        c=make_config()
        a=make_axis("X",*X,commanded_travel_mm=5,error_motion=AxisErrorMotion(0.25,0,0,0,0,0))
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(a,)))
        self.assertEqual(r.total_error_vector_mm,(0.25,0,0))
    def test_two_straightness_components_project_to_transverse_basis(self):
        c=make_config()
        a=make_axis("X",*X,error_motion=AxisErrorMotion(0,2,3,0,0,0))
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(a,)))
        self.assertEqual(r.total_error_vector_mm,(0,2,3))
    def test_roll_pitch_yaw_lever_arm_cross_product(self):
        c=make_config()
        a=make_axis("X",*X,error_motion=AxisErrorMotion(0,0,0,0.01,0,0),functional_point_lever_arm_mm=(0,0,100))
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(a,)))
        self.assertAlmostEqual(r.total_error_vector_mm[0],0)
        self.assertAlmostEqual(r.total_error_vector_mm[1],-1.0)
    def test_frame_orientation_error_couples_to_axis_travel(self):
        c=make_config()
        a=make_axis("X",*X,commanded_travel_mm=100,frame_orientation_error_rad=(0,0,0.001))
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(a,)))
        self.assertAlmostEqual(r.total_error_vector_mm[1],0.1)
    def test_multiple_axis_errors_superpose(self):
        c=make_config()
        ax=make_axis("X",*X,commanded_travel_mm=10,error_motion=AxisErrorMotion(0.1,0,0,0,0,0))
        ay=make_axis("Y",*Y,commanded_travel_mm=20,error_motion=AxisErrorMotion(0.2,0,0,0,0,0))
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(ax,ay)))
        self.assertEqual(r.nominal_position_mm,(10,20,0))
        self.assertAlmostEqual(r.total_error_vector_mm[0],0.1)
        self.assertAlmostEqual(r.total_error_vector_mm[1],0.2)
    def test_squareness_of_orthogonal_axes_is_zero(self):
        c=make_config()
        ax=make_axis("X",*X)
        ay=make_axis("Y",*Y)
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(ax,ay),squareness_pairs=(AxisPairSquareness("X","Y"),)))
        self.assertAlmostEqual(r.squareness_results[0].error_rad,0)
    def test_non_square_axes_report_angle_error(self):
        c=make_config()
        angle=math.radians(89.9)
        ay=make_axis("Y",(math.cos(angle),math.sin(angle),0),(-math.sin(angle),math.cos(angle),0),(0,0,1))
        ax=make_axis("X",*X)
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(ax,ay),squareness_pairs=(AxisPairSquareness("X","Y"),)))
        self.assertAlmostEqual(r.squareness_results[0].error_rad,math.radians(-0.1))
        self.assertEqual(r.status,"GEOMETRY_BUDGET_EXCEEDED")
    def test_missing_pair_axis_rejected(self):
        c=make_config()
        ax=make_axis("X",*X)
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(ax,),squareness_pairs=(AxisPairSquareness("X","Z"),)))
        self.assertEqual(r.reason,"squareness_pair_axis_reference_invalid")
    def test_nonunit_basis_rejected(self):
        c=make_config()
        a=make_axis("X",(2,0,0),(0,1,0),(0,0,1))
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(a,)))
        self.assertEqual(r.reason,"axis_basis_vectors_must_be_unit")
    def test_nonorthogonal_basis_rejected(self):
        c=make_config()
        a=make_axis("X",(1,0,0),(math.sqrt(0.5),math.sqrt(0.5),0),(0,0,1))
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(a,)))
        self.assertEqual(r.reason,"axis_basis_vectors_must_be_orthogonal")
    def test_duplicate_axis_ids_rejected(self):
        c=make_config()
        a=make_axis("X",*X)
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(a,a)))
        self.assertEqual(r.reason,"duplicate_axis_id")
    def test_invalid_angle_domain_rejected(self):
        c=make_config()
        a=make_axis("X",*X,error_motion=AxisErrorMotion(0,0,0,math.pi/2,0,0))
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(a,)))
        self.assertEqual(r.reason,"angular_error_outside_model_domain")
    def test_nan_error_rejected(self):
        c=make_config()
        a=make_axis("X",*X,error_motion=AxisErrorMotion(float("nan"),0,0,0,0,0))
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(a,)))
        self.assertEqual(r.reason,"invalid_six_dof_error_motion")
    def test_bool_travel_rejected(self):
        c=make_config()
        a=make_axis("X",*X,commanded_travel_mm=True)
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(a,)))
        self.assertEqual(r.reason,"invalid_axis_travel")
    def test_no_budget_does_not_claim_pass(self):
        c=make_config(max_position_error_mm=None,max_squareness_error_rad=None)
        a=make_axis("X",*X)
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(a,)))
        self.assertEqual(r.status,"BUDGET_NOT_CONFIGURED")
    def test_translation_budget_uses_absolute_component_sum(self):
        c=make_config(max_position_error_mm=0.01)
        a=make_axis("X",*X,error_motion=AxisErrorMotion(0.02,0,0,0,0,0))
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(a,)))
        self.assertEqual(r.status,"GEOMETRY_BUDGET_EXCEEDED")
    def test_sequence_gap_rejected(self):
        c=make_config()
        a=make_axis("X",*X)
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(a,),sequence=2))
        self.assertEqual(r.reason,"sequence_gap_or_regression")
    def test_epoch_mismatch_rejected(self):
        c=make_config()
        a=make_axis("X",*X)
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(a,),operation_epoch="old"))
        self.assertEqual(r.reason,"operation_epoch_mismatch")
    def test_state_advances_only_after_valid_assessment(self):
        c=make_config()
        a=make_axis("X",*X)
        r=assess_geometry(c,make_state(c),make_sample(c,axes=(a,)))
        self.assertEqual(r.next_state.last_sequence,1)
        bad=assess_geometry(c,make_state(c),make_sample(c,axes=(a,),sequence=9))
        self.assertIsNone(bad.next_state)

if __name__=="__main__":
    unittest.main()
