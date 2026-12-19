import unittest
from servo_encoder_time_alignment import (
 ClockSyncPair,TimedEncoderSample,fit_clock_mapping,assess_sample_timing,
 interpolate_joint_position,estimate_velocity)

def pairs(scale=1.0001,offset=500000,n=5,residuals=None):
 residuals=residuals or [0]*n; out=[]
 for i in range(n):
  x=i*1_000_000_000; y=round(offset+scale*x+residuals[i])
  out.append(ClockSyncPair(x,y,i+1,"sync-"+str(i+1),"local","reference","epoch-a"))
 return tuple(out)
def mapping(**kw):
 d=dict(max_abs_drift_ppm=500,max_residual_ns=100); d.update(kw)
 return fit_clock_mapping(pairs(),**d)
def samples(times=(0,1_000_000,2_000_000),positions=(0.,.1,.2),uncertainties=None):
 uncertainties=uncertainties or [10]*len(times)
 return tuple(TimedEncoderSample(t,q,i+1,"s-"+str(i+1),"local","epoch-a",True,True,uncertainties[i])
              for i,(t,q) in enumerate(zip(times,positions)))

class ClockTests(unittest.TestCase):
 def test_fit_scale(self):
  r=mapping(); self.assertTrue(r.accepted); self.assertAlmostEqual(r.scale,1.0001,places=8)
 def test_fit_offset(self): self.assertAlmostEqual(mapping().to_reference_ns(0),500000,delta=1)
 def test_drift(self): self.assertAlmostEqual(mapping().drift_ppm,100.,places=4)
 def test_drift_budget(self): self.assertEqual(fit_clock_mapping(pairs(scale=1.002),100,100).status,"CLOCK_DRIFT_BUDGET_EXCEEDED")
 def test_residual_budget(self): self.assertEqual(fit_clock_mapping(pairs(residuals=[0,0,1000,-1000,0]),500,100).status,"CLOCK_RESIDUAL_BUDGET_EXCEEDED")
 def test_too_few(self): self.assertEqual(fit_clock_mapping(pairs(n=2),500,100).reason,"at_least_three_sync_pairs_required")
 def test_sequence_gap(self):
  p=list(pairs()); x=p[2]; p[2]=ClockSyncPair(x.local_timestamp_ns,x.reference_timestamp_ns,5,x.sample_window_id,x.local_clock_id,x.reference_clock_id,x.operation_epoch)
  self.assertEqual(fit_clock_mapping(tuple(p),500,100).reason,"sync_sequence_gap_or_regression")
 def test_duplicate_window(self):
  p=list(pairs()); x=p[2]; p[2]=ClockSyncPair(x.local_timestamp_ns,x.reference_timestamp_ns,x.sequence,p[1].sample_window_id,x.local_clock_id,x.reference_clock_id,x.operation_epoch)
  self.assertEqual(fit_clock_mapping(tuple(p),500,100).reason,"missing_or_duplicate_sync_window")
 def test_nonmonotonic_time(self):
  p=list(pairs()); x=p[2]; p[2]=ClockSyncPair(p[1].local_timestamp_ns,x.reference_timestamp_ns,x.sequence,x.sample_window_id,x.local_clock_id,x.reference_clock_id,x.operation_epoch)
  self.assertEqual(fit_clock_mapping(tuple(p),500,100).reason,"sync_timestamps_not_strictly_increasing")
 def test_identity_mismatch(self):
  p=list(pairs()); x=p[2]; p[2]=ClockSyncPair(x.local_timestamp_ns,x.reference_timestamp_ns,x.sequence,x.sample_window_id,"other",x.reference_clock_id,x.operation_epoch)
  self.assertEqual(fit_clock_mapping(tuple(p),500,100).reason,"clock_identity_or_epoch_mismatch")
 def test_invalid_bound(self): self.assertEqual(fit_clock_mapping(pairs(),0,100).reason,"invalid_max_drift_bound")
 def test_failed_map_cannot_convert(self):
  r=fit_clock_mapping((),500,100)
  with self.assertRaises(ValueError): r.to_reference_ns(1)

class TimingTests(unittest.TestCase):
 def setUp(self): self.m=mapping()
 def test_even_period(self):
  r=assess_sample_timing(samples(),self.m,1_000_100,100,1000)
  self.assertEqual(r.status,"TIMING_WITHIN_BUDGET")
 def test_jitter(self):
  r=assess_sample_timing(samples((0,1_000_000,2_000_300)),self.m,1_000_100,100,1000)
  self.assertEqual(r.status,"JITTER_BUDGET_EXCEEDED")
 def test_sequence_gap(self):
  s=list(samples()); x=s[1]; s[1]=TimedEncoderSample(x.local_timestamp_ns,x.joint_position_rad_unwrapped,3,x.sample_window_id,x.local_clock_id,x.operation_epoch)
  self.assertEqual(assess_sample_timing(tuple(s),self.m,1_000_100,1000,1000).reason,"sample_sequence_gap_or_regression")
 def test_duplicate_window(self):
  s=list(samples()); x=s[1]; s[1]=TimedEncoderSample(x.local_timestamp_ns,x.joint_position_rad_unwrapped,x.sequence,s[0].sample_window_id,x.local_clock_id,x.operation_epoch)
  self.assertEqual(assess_sample_timing(tuple(s),self.m,1_000_100,1000,1000).reason,"duplicate_sample_window")
 def test_invalid_measurement(self):
  s=list(samples()); x=s[0]; s[0]=TimedEncoderSample(x.local_timestamp_ns,x.joint_position_rad_unwrapped,x.sequence,x.sample_window_id,x.local_clock_id,x.operation_epoch,False)
  self.assertEqual(assess_sample_timing(tuple(s),self.m,1_000_100,1000,1000).reason,"measurement_not_valid")
 def test_uncertainty_budget(self):
  r=assess_sample_timing(samples(uncertainties=[1000,1000,1000]),self.m,1_000_100,100,500)
  self.assertEqual(r.status,"TIME_UNCERTAINTY_BUDGET_EXCEEDED")
 def test_wrong_clock(self):
  s=list(samples()); x=s[0]; s[0]=TimedEncoderSample(x.local_timestamp_ns,x.joint_position_rad_unwrapped,x.sequence,x.sample_window_id,"wrong",x.operation_epoch)
  self.assertEqual(assess_sample_timing(tuple(s),self.m,1_000_100,1000,1000).reason,"sample_clock_or_epoch_mismatch")
 def test_nonincreasing_samples(self):
  self.assertEqual(assess_sample_timing(samples((1_000_000,1_000_000,2_000_000)),self.m,1_000_100,1000,1000).reason,"mapped_sample_timestamps_not_increasing")

class AlignmentTests(unittest.TestCase):
 def setUp(self): self.m=mapping()
 def test_midpoint_interpolation(self):
  s=samples((0,1_000_000_000,2_000_000_000),(0,2,4))
  r=interpolate_joint_position(s,self.m,500_550_000,1_001_000_000,1000,.5)
  self.assertTrue(r.accepted); self.assertAlmostEqual(r.joint_position_rad,1.,places=5)
 def test_acceleration_bound(self):
  s=samples((0,1_000_000_000),(0,0))
  r=interpolate_joint_position(s,self.m,500_550_000,1_001_000_000,1000,2.)
  self.assertAlmostEqual(r.interpolation_error_bound_rad,.25005,places=5)
 def test_no_extrap_before(self):
  r=interpolate_joint_position(samples((1_000_000,2_000_000),(1,2)),self.m,0,2_000_000,1000,0)
  self.assertEqual(r.reason,"target_outside_sample_bracket_no_extrapolation")
 def test_no_extrap_after(self):
  self.assertEqual(interpolate_joint_position(samples(),self.m,4_000_000,2_000_000,1000,0).reason,"target_outside_sample_bracket_no_extrapolation")
 def test_gap_limit(self):
  r=interpolate_joint_position(samples((0,10_000_000),(0,1)),self.m,5_000_500,5_000_000,1000,0)
  self.assertEqual(r.reason,"interpolation_gap_exceeds_declared_bound")
 def test_sequence_gap_bracket(self):
  s=samples((0,1_000_000),(0,1)); x=s[1]
  s=(s[0],TimedEncoderSample(x.local_timestamp_ns,x.joint_position_rad_unwrapped,3,x.sample_window_id,x.local_clock_id,x.operation_epoch))
  self.assertEqual(interpolate_joint_position(s,self.m,500_500,2_000_000,1000,0).reason,"sample_sequence_gap_in_interpolation_bracket")
 def test_exact_sample(self):
  r=interpolate_joint_position(samples(),self.m,500000,2_000_000,1000,0)
  self.assertTrue(r.accepted); self.assertEqual(r.status,"EXACT_SAMPLE")
 def test_velocity_actual_dt(self):
  s=samples((0,2_000_000),(0,1)); r=estimate_velocity(s[0],s[1],self.m,1000)
  self.assertTrue(r.accepted); self.assertAlmostEqual(r.velocity_rad_s,499.95,places=2)
 def test_velocity_sequence_gap(self):
  s=samples((0,2_000_000),(0,1)); x=s[1]
  x=TimedEncoderSample(x.local_timestamp_ns,x.joint_position_rad_unwrapped,3,x.sample_window_id,x.local_clock_id,x.operation_epoch)
  self.assertEqual(estimate_velocity(s[0],x,self.m,1000).reason,"sample_sequence_gap_or_regression")
 def test_velocity_uncertainty(self):
  s=samples((0,2_000_000),(0,1),[500,500])
  self.assertEqual(estimate_velocity(s[0],s[1],self.m,100).status,"TIME_UNCERTAINTY_BUDGET_EXCEEDED")
 def test_exact_sample_uncertainty(self):
  s=samples(uncertainties=[1000,10,10])
  self.assertEqual(interpolate_joint_position(s,self.m,500000,2_000_000,100,0).reason,"time_uncertainty_budget_exceeded")

if __name__=="__main__": unittest.main()
