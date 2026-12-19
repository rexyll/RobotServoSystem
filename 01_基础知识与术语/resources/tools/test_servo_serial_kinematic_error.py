import math
import unittest
from servo_serial_kinematic_error import DHJoint,JointParameterError,KinematicSample,assess_pose_error,make_model,make_sample,make_state
class Tests(unittest.TestCase):
    def chain(self,**kw): return make_model((DHJoint(100,0,0,0),DHJoint(80,0,0,0)),**kw)
    def test_nominal_zero_error(self):
        m=self.chain(); r=assess_pose_error(m,make_state(m),make_sample(m,joint_positions_rad=(0,math.pi/2)))
        self.assertTrue(r.accepted); self.assertAlmostEqual(r.exact_position_error_mm[0],0); self.assertAlmostEqual(r.exact_orientation_error_rad[2],0)
    def test_joint_zero_offset_propagates(self):
        m=self.chain(); e=(JointParameterError(delta_zero_offset_rad=.01),JointParameterError())
        r=assess_pose_error(m,make_state(m),make_sample(m,parameter_errors=e))
        self.assertAlmostEqual(r.exact_orientation_error_rad[2],.01,places=7); self.assertAlmostEqual(r.exact_position_error_mm[1],180.0*math.sin(0.01),places=8)
    def test_link_a_error(self):
        m=self.chain(); e=(JointParameterError(delta_link_a_mm=1.5),JointParameterError())
        r=assess_pose_error(m,make_state(m),make_sample(m,parameter_errors=e)); self.assertAlmostEqual(r.exact_position_error_mm[0],1.5)
    def test_link_d_error(self):
        m=make_model((DHJoint(0,0,10,0),)); r=assess_pose_error(m,make_state(m),make_sample(m,parameter_errors=(JointParameterError(delta_link_d_mm=2),)))
        self.assertAlmostEqual(r.exact_position_error_mm[2],2)
    def test_link_alpha_error(self):
        m=make_model((DHJoint(0,0,0,0),)); r=assess_pose_error(m,make_state(m),make_sample(m,parameter_errors=(JointParameterError(delta_link_alpha_rad=.02),)))
        self.assertAlmostEqual(r.exact_orientation_error_rad[0],.02,places=7)
    def test_jacobian_shape(self):
        m=self.chain(); r=assess_pose_error(m,make_state(m),make_sample(m))
        self.assertEqual(len(r.parameter_jacobian),6); self.assertTrue(all(len(x)==8 for x in r.parameter_jacobian))
    def test_small_error_linearization(self):
        m=self.chain(); e=(JointParameterError(1e-5,1e-3,2e-5,2e-3),JointParameterError(-2e-5,-1e-3,1e-5,0))
        r=assess_pose_error(m,make_state(m),make_sample(m,joint_positions_rad=(.3,-.4),parameter_errors=e))
        self.assertLess(math.sqrt(sum(x*x for x in r.position_linearization_residual_mm)),1e-5)
        self.assertLess(math.sqrt(sum(x*x for x in r.orientation_linearization_residual_rad)),1e-6)
    def test_large_error_linearization_residual(self):
        m=make_model((DHJoint(100,0,0,0),)); r=assess_pose_error(m,make_state(m),make_sample(m,parameter_errors=(JointParameterError(delta_zero_offset_rad=.2),)))
        self.assertGreater(math.sqrt(sum(x*x for x in r.position_linearization_residual_mm)),.1)
    def test_base_transform(self):
        b=((1.,0.,0.,10.),(0.,1.,0.,20.),(0.,0.,1.,30.),(0.,0.,0.,1.)); m=make_model((DHJoint(5,0,0,0),),base_transform=b)
        r=assess_pose_error(m,make_state(m),make_sample(m)); self.assertEqual(r.nominal_transform[0][3],15); self.assertEqual(r.nominal_transform[1][3],20)
    def test_tool_transform(self):
        t=((1.,0.,0.,0.),(0.,1.,0.,0.),(0.,0.,1.,25.),(0.,0.,0.,1.)); m=make_model((DHJoint(0,0,0,0),),tool_transform=t)
        r=assess_pose_error(m,make_state(m),make_sample(m)); self.assertEqual(r.nominal_transform[2][3],25)
    def test_nonorthogonal_transform_rejected(self):
        b=((2.,0.,0.,0.),(0.,1.,0.,0.),(0.,0.,1.,0.),(0.,0.,0.,1.)); m=self.chain(base_transform=b)
        self.assertEqual(assess_pose_error(m,make_state(m),make_sample(m)).reason,"invalid_base_or_tool_transform")
    def test_reflection_rejected(self):
        t=((-1.,0.,0.,0.),(0.,1.,0.,0.),(0.,0.,1.,0.),(0.,0.,0.,1.)); m=self.chain(tool_transform=t)
        self.assertEqual(assess_pose_error(m,make_state(m),make_sample(m)).reason,"invalid_base_or_tool_transform")
    def test_missing_robot_id(self):
        m=self.chain(robot_id=""); self.assertEqual(assess_pose_error(m,make_state(m),make_sample(m)).reason,"missing_robot_identity")
    def test_empty_chain(self):
        m=make_model(()); self.assertEqual(assess_pose_error(m,make_state(m),make_sample(m)).reason,"missing_dh_joints")
    def test_nan_dh_rejected(self):
        m=make_model((DHJoint(float("nan"),0,0,0),)); self.assertEqual(assess_pose_error(m,make_state(m),make_sample(m)).reason,"invalid_dh_parameter")
    def test_wrong_joint_vector_length(self):
        m=self.chain(); self.assertEqual(assess_pose_error(m,make_state(m),make_sample(m,joint_positions_rad=(0,))).reason,"invalid_joint_position_vector")
    def test_nonfinite_joint_angle(self):
        m=self.chain(); self.assertEqual(assess_pose_error(m,make_state(m),make_sample(m,joint_positions_rad=(0,float("inf")))).reason,"invalid_joint_position_vector")
    def test_wrong_error_vector_length(self):
        m=self.chain(); self.assertEqual(assess_pose_error(m,make_state(m),make_sample(m,parameter_errors=(JointParameterError(),))).reason,"invalid_joint_parameter_error_vector")
    def test_bool_error_rejected(self):
        m=make_model((DHJoint(0,0,0,0),)); e=(JointParameterError(delta_link_a_mm=True),)
        self.assertEqual(assess_pose_error(m,make_state(m),make_sample(m,parameter_errors=e)).reason,"invalid_joint_parameter_error_vector")
    def test_position_budget(self):
        m=make_model((DHJoint(0,0,0,0),)); e=(JointParameterError(delta_link_a_mm=.2),)
        self.assertEqual(assess_pose_error(m,make_state(m),make_sample(m,parameter_errors=e)).status,"POSE_ERROR_BUDGET_EXCEEDED")
    def test_orientation_budget(self):
        m=make_model((DHJoint(0,0,0,0),),max_orientation_error_rad=.001); e=(JointParameterError(delta_zero_offset_rad=.01),)
        self.assertEqual(assess_pose_error(m,make_state(m),make_sample(m,parameter_errors=e)).status,"POSE_ERROR_BUDGET_EXCEEDED")
    def test_missing_budget_not_pass(self):
        m=make_model((DHJoint(0,0,0,0),),max_position_error_mm=None,max_orientation_error_rad=None)
        self.assertEqual(assess_pose_error(m,make_state(m),make_sample(m)).status,"BUDGET_NOT_CONFIGURED")
    def test_revision_mismatch(self):
        m=self.chain(); s=KinematicSample(m.robot_id,"old","epoch-1","window-1",1,(0.0,0.0),(JointParameterError(),JointParameterError()))
        self.assertEqual(assess_pose_error(m,make_state(m),s).reason,"robot_identity_or_calibration_revision_mismatch")
    def test_epoch_mismatch(self):
        m=self.chain(); self.assertEqual(assess_pose_error(m,make_state(m),make_sample(m,operation_epoch="other")).reason,"operation_epoch_mismatch")
    def test_sequence_gap(self):
        m=self.chain(); self.assertEqual(assess_pose_error(m,make_state(m),make_sample(m,sequence=2)).reason,"sequence_gap_or_regression")
    def test_state_only_advances_on_valid_sample(self):
        m=self.chain(); good=assess_pose_error(m,make_state(m),make_sample(m)); bad=assess_pose_error(m,make_state(m),make_sample(m,sequence=4))
        self.assertEqual(good.next_state.last_sequence,1); self.assertIsNone(bad.next_state)
if __name__=="__main__": unittest.main()
