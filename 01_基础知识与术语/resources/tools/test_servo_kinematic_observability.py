import math
import unittest
from servo_serial_kinematic_error import DHJoint,make_model
from servo_kinematic_observability import analyze_pose_set,select_pose_indices,_eigenvalues_symmetric

class Tests(unittest.TestCase):
    def setUp(self):
        self.model=make_model((DHJoint(120,math.pi/2,0,0),DHJoint(90,-math.pi/2,0,0)))
        self.poses=((0.1,0.2),(0.4,-0.3),(-0.5,0.7),(0.8,0.1),(-0.2,-0.8))
        self.scales=(0.01,1.0,0.01,1.0)*2
        self.sigmas=(0.1,0.1,0.1,0.001,0.001,0.001)
    def test_symmetric_eigenvalues_known(self):
        v=_eigenvalues_symmetric(((2.0,0.0),(0.0,8.0)))
        self.assertAlmostEqual(v[0],8.0); self.assertAlmostEqual(v[1],2.0)
    def test_symmetric_eigenvalues_coupled(self):
        v=_eigenvalues_symmetric(((2.0,1.0),(1.0,2.0)))
        self.assertAlmostEqual(v[0],3.0,places=8); self.assertAlmostEqual(v[1],1.0,places=8)
    def test_empty_pose_set_rejected(self):
        r=analyze_pose_set(self.model,(),self.scales,self.sigmas)
        self.assertFalse(r.accepted); self.assertEqual(r.reason,"missing_pose_set")
    def test_parameter_scale_length_rejected(self):
        r=analyze_pose_set(self.model,self.poses[:2],(1.0,),self.sigmas)
        self.assertEqual(r.reason,"invalid_parameter_scales")
    def test_nonpositive_parameter_scale_rejected(self):
        s=list(self.scales); s[0]=0.0
        self.assertEqual(analyze_pose_set(self.model,self.poses[:2],tuple(s),self.sigmas).reason,"invalid_parameter_scales")
    def test_bool_parameter_scale_rejected(self):
        s=list(self.scales); s[0]=True
        self.assertEqual(analyze_pose_set(self.model,self.poses[:2],tuple(s),self.sigmas).reason,"invalid_parameter_scales")
    def test_measurement_sigma_length_rejected(self):
        self.assertEqual(analyze_pose_set(self.model,self.poses[:2],self.scales,(1.0,)).reason,"invalid_measurement_sigmas")
    def test_nonpositive_measurement_sigma_rejected(self):
        s=list(self.sigmas); s[2]=0
        self.assertEqual(analyze_pose_set(self.model,self.poses[:2],self.scales,tuple(s)).reason,"invalid_measurement_sigmas")
    def test_bool_measurement_sigma_rejected(self):
        s=list(self.sigmas); s[2]=True
        self.assertEqual(analyze_pose_set(self.model,self.poses[:2],self.scales,tuple(s)).reason,"invalid_measurement_sigmas")
    def test_invalid_joint_pose_rejected(self):
        self.assertEqual(analyze_pose_set(self.model,((0.1,),),self.scales,self.sigmas).reason,"invalid_joint_pose")
    def test_nonfinite_joint_pose_rejected(self):
        self.assertEqual(analyze_pose_set(self.model,((float("nan"),0.0),),self.scales,self.sigmas).reason,"invalid_joint_pose")
    def test_rank_tolerance_validation(self):
        self.assertEqual(analyze_pose_set(self.model,self.poses[:2],self.scales,self.sigmas,0).reason,"invalid_rank_tolerance")
    def test_rank_tolerance_upper_bound(self):
        self.assertEqual(analyze_pose_set(self.model,self.poses[:2],self.scales,self.sigmas,1).reason,"invalid_rank_tolerance")
    def test_result_has_expected_dimensions(self):
        r=analyze_pose_set(self.model,self.poses,self.scales,self.sigmas)
        self.assertTrue(r.accepted); self.assertEqual(r.parameter_count,8); self.assertEqual(r.pose_count,5); self.assertEqual(len(r.singular_values),8)
    def test_rank_is_bounded(self):
        r=analyze_pose_set(self.model,self.poses,self.scales,self.sigmas)
        self.assertGreaterEqual(r.rank,0); self.assertLessEqual(r.rank,8)
    def test_condition_only_when_full_rank(self):
        r=analyze_pose_set(self.model,self.poses,self.scales,self.sigmas)
        if r.rank<r.parameter_count:
            self.assertIsNone(r.condition_number); self.assertIsNone(r.log_determinant_information)
        else:
            self.assertGreaterEqual(r.condition_number,1.0); self.assertIsNotNone(r.log_determinant_information)
    def test_duplicate_poses_do_not_increase_rank(self):
        one=analyze_pose_set(self.model,(self.poses[0],),self.scales,self.sigmas)
        repeated=analyze_pose_set(self.model,(self.poses[0],)*4,self.scales,self.sigmas)
        self.assertEqual(one.rank,repeated.rank)
    def test_more_pose_data_not_reduce_rank(self):
        a=analyze_pose_set(self.model,self.poses[:2],self.scales,self.sigmas)
        b=analyze_pose_set(self.model,self.poses,self.scales,self.sigmas)
        self.assertGreaterEqual(b.rank,a.rank)
    def test_noise_scaling_changes_sensitivity(self):
        a=analyze_pose_set(self.model,self.poses,self.scales,self.sigmas)
        sig=tuple(x*10 for x in self.sigmas)
        b=analyze_pose_set(self.model,self.poses,self.scales,sig)
        self.assertAlmostEqual(a.singular_values[0]/10,b.singular_values[0],places=6)
    def test_parameter_scale_changes_sensitivity(self):
        a=analyze_pose_set(self.model,self.poses,self.scales,self.sigmas)
        s=tuple(x*2 for x in self.scales)
        b=analyze_pose_set(self.model,self.poses,s,self.sigmas)
        self.assertGreater(b.singular_values[0],a.singular_values[0])
    def test_state_advances_to_last_pose(self):
        r=analyze_pose_set(self.model,self.poses,self.scales,self.sigmas)
        self.assertEqual(r.next_state.last_sequence,len(self.poses))
        self.assertEqual(r.next_state.last_sample_window_id,"observability-"+str(len(self.poses)))
    def test_selection_count_validation(self):
        r=select_pose_indices(self.model,self.poses,0,self.scales,self.sigmas)
        self.assertFalse(r.accepted); self.assertEqual(r.reason,"invalid_selection_count")
    def test_selection_count_too_large(self):
        r=select_pose_indices(self.model,self.poses,99,self.scales,self.sigmas)
        self.assertFalse(r.accepted)
    def test_selection_returns_unique_indices(self):
        r=select_pose_indices(self.model,self.poses,3,self.scales,self.sigmas)
        self.assertTrue(r.accepted); self.assertEqual(len(r.selected_indices),3); self.assertEqual(len(set(r.selected_indices)),3)
    def test_selection_indices_in_range(self):
        r=select_pose_indices(self.model,self.poses,3,self.scales,self.sigmas)
        self.assertTrue(all(0<=i<len(self.poses) for i in r.selected_indices))
    def test_selection_is_deterministic(self):
        a=select_pose_indices(self.model,self.poses,3,self.scales,self.sigmas)
        b=select_pose_indices(self.model,self.poses,3,self.scales,self.sigmas)
        self.assertEqual(a.selected_indices,b.selected_indices); self.assertAlmostEqual(a.score,b.score)
    def test_selection_reports_heuristic_not_global_optimum(self):
        r=select_pose_indices(self.model,self.poses,2,self.scales,self.sigmas)
        self.assertIn("not_a_global_optimum",r.reason)
    def test_selection_missing_candidates(self):
        r=select_pose_indices(self.model,(),1,self.scales,self.sigmas)
        self.assertEqual(r.reason,"missing_candidate_poses")

if __name__=="__main__": unittest.main()
