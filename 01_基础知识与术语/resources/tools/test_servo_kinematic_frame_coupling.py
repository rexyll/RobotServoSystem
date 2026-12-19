import math
import unittest
from servo_serial_kinematic_error import DHJoint,make_model
from servo_kinematic_frame_coupling import analyze_frame_parameter_coupling

class Tests(unittest.TestCase):
    def setUp(self):
        self.model=make_model((DHJoint(120,math.pi/2,0,0),DHJoint(90,-math.pi/2,0,0)))
        self.poses=((0.1,0.2),(0.4,-0.3),(-0.5,0.7),(0.8,0.1),(-0.2,-0.8),(1.0,0.6),(-1.1,0.3),(0.2,1.2))
        self.scales=(1.0,1.0,1.0,0.01,0.01,0.01)+(0.01,1.0,0.01,1.0)*2+(1.0,1.0,1.0,0.01,0.01,0.01)
        self.sigmas=(0.1,0.1,0.1,0.001,0.001,0.001)
    def analyze(self,poses=None,**kw):
        return analyze_frame_parameter_coupling(self.model,self.poses if poses is None else poses,self.scales,self.sigmas,**kw)
    def test_augmented_parameter_count(self):
        r=self.analyze()
        self.assertTrue(r.accepted); self.assertEqual(r.parameter_count,20); self.assertEqual(len(r.parameter_names),20)
    def test_singular_values_count(self):
        r=self.analyze()
        self.assertEqual(len(r.singular_values),20)
    def test_rank_bounded(self):
        r=self.analyze()
        self.assertGreaterEqual(r.rank,0); self.assertLessEqual(r.rank,r.parameter_count)
    def test_status_matches_rank(self):
        r=self.analyze()
        self.assertEqual(r.status,"FULL_COLUMN_RANK" if r.rank==r.parameter_count else "RANK_DEFICIENT")
    def test_empty_pose_set_rejected(self):
        self.assertEqual(self.analyze(()).reason,"missing_pose_set")
    def test_bad_parameter_scale_count_rejected(self):
        r=analyze_frame_parameter_coupling(self.model,self.poses,(1.0,),self.sigmas)
        self.assertEqual(r.reason,"invalid_parameter_scales")
    def test_nonpositive_scale_rejected(self):
        s=list(self.scales); s[0]=0
        r=analyze_frame_parameter_coupling(self.model,self.poses,tuple(s),self.sigmas)
        self.assertEqual(r.reason,"invalid_parameter_scales")
    def test_boolean_scale_rejected(self):
        s=list(self.scales); s[0]=True
        r=analyze_frame_parameter_coupling(self.model,self.poses,tuple(s),self.sigmas)
        self.assertEqual(r.reason,"invalid_parameter_scales")
    def test_bad_sigma_count_rejected(self):
        self.assertEqual(analyze_frame_parameter_coupling(self.model,self.poses,self.scales,(1.0,)).reason,"invalid_measurement_sigmas")
    def test_nonpositive_sigma_rejected(self):
        s=list(self.sigmas); s[0]=0
        self.assertEqual(analyze_frame_parameter_coupling(self.model,self.poses,self.scales,tuple(s)).reason,"invalid_measurement_sigmas")
    def test_boolean_sigma_rejected(self):
        s=list(self.sigmas); s[0]=True
        self.assertEqual(analyze_frame_parameter_coupling(self.model,self.poses,self.scales,tuple(s)).reason,"invalid_measurement_sigmas")
    def test_invalid_pose_dimension_rejected(self):
        self.assertEqual(self.analyze(((0.1,),)).reason,"invalid_joint_pose")
    def test_nonfinite_pose_rejected(self):
        self.assertEqual(self.analyze(((float("nan"),0.0),)).reason,"invalid_joint_pose")
    def test_correlation_threshold_zero_rejected(self):
        self.assertEqual(self.analyze(correlation_threshold=0).reason,"invalid_correlation_threshold")
    def test_correlation_threshold_above_one_rejected(self):
        self.assertEqual(self.analyze(correlation_threshold=1.1).reason,"invalid_correlation_threshold")
    def test_rank_tolerance_zero_rejected(self):
        self.assertEqual(self.analyze(rank_tolerance=0).reason,"invalid_rank_tolerance")
    def test_rank_tolerance_one_rejected(self):
        self.assertEqual(self.analyze(rank_tolerance=1).reason,"invalid_rank_tolerance")
    def test_parameter_names_are_ordered(self):
        r=self.analyze()
        self.assertEqual(r.parameter_names[:6],("base.tx","base.ty","base.tz","base.rx","base.ry","base.rz"))
        self.assertEqual(r.parameter_names[6:10],("joint1.zero","joint1.a","joint1.alpha","joint1.d"))
        self.assertEqual(r.parameter_names[-6:],("tool.tx","tool.ty","tool.tz","tool.rx","tool.ry","tool.rz"))
    def test_coupling_pair_cosine_is_bounded(self):
        r=self.analyze(correlation_threshold=0.5)
        self.assertTrue(all(0.5<=p.absolute_cosine<=1.0 for p in r.highly_coupled_pairs))
    def test_coupling_pairs_only_cross_frame_and_dh(self):
        r=self.analyze(correlation_threshold=0.5)
        for p in r.highly_coupled_pairs:
            self.assertTrue((p.first_parameter.startswith(("base.","tool.")) and p.second_parameter.startswith("joint")) or (p.first_parameter.startswith("joint") and p.second_parameter.startswith("tool.")))
    def test_pairs_sorted_descending(self):
        r=self.analyze(correlation_threshold=0.5)
        values=[p.absolute_cosine for p in r.highly_coupled_pairs]
        self.assertEqual(values,sorted(values,reverse=True))
    def test_duplicate_pose_does_not_increase_rank(self):
        a=self.analyze((self.poses[0],))
        b=self.analyze((self.poses[0],)*4)
        self.assertEqual(a.rank,b.rank)
    def test_more_poses_do_not_reduce_rank(self):
        a=self.analyze(self.poses[:3]); b=self.analyze(self.poses)
        self.assertGreaterEqual(b.rank,a.rank)
    def test_state_advances(self):
        r=self.analyze()
        self.assertEqual(r.next_state.last_sequence,len(self.poses))
        self.assertEqual(r.next_state.last_sample_window_id,"frame-coupling-"+str(len(self.poses)))
    def test_noise_scale_affects_singular_values(self):
        a=self.analyze()
        sig=tuple(x*10 for x in self.sigmas)
        b=analyze_frame_parameter_coupling(self.model,self.poses,self.scales,sig)
        self.assertAlmostEqual(a.singular_values[0]/10,b.singular_values[0],places=5)
    def test_parameter_scale_affects_singular_values(self):
        a=self.analyze()
        s=tuple(x*2 for x in self.scales)
        b=analyze_frame_parameter_coupling(self.model,self.poses,s,self.sigmas)
        self.assertGreater(b.singular_values[0],a.singular_values[0])
    def test_nonidentity_base_transform_supported(self):
        base=((1.,0.,0.,20.),(0.,1.,0.,-10.),(0.,0.,1.,5.),(0.,0.,0.,1.))
        m=make_model(self.model.joints,base_transform=base)
        r=analyze_frame_parameter_coupling(m,self.poses,self.scales,self.sigmas)
        self.assertTrue(r.accepted)
    def test_nonidentity_tool_transform_supported(self):
        tool=((1.,0.,0.,0.),(0.,1.,0.,0.),(0.,0.,1.,80.),(0.,0.,0.,1.))
        m=make_model(self.model.joints,tool_transform=tool)
        r=analyze_frame_parameter_coupling(m,self.poses,self.scales,self.sigmas)
        self.assertTrue(r.accepted)

if __name__=="__main__": unittest.main()
