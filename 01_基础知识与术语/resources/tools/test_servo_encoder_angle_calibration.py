import math
import unittest
from servo_encoder_angle_calibration import (
    EncoderSpec, EncoderObservation, fit_encoder_calibration, corrected_joint_angle
)

class EncoderCalibrationTests(unittest.TestCase):
    def observations(self, spec, n=160, offset=0.012, scale=35e-6, h1=(0.0012,-0.0007), h2=(0.0003,0.0002)):
        out=[]
        for i in range(n):
            count=i*137
            q0=spec.direction*2*math.pi*count/(spec.counts_per_revolution*spec.gear_ratio)
            phase=2*math.pi*(count%spec.counts_per_revolution)/spec.counts_per_revolution
            ref=q0+offset+scale*q0+h1[0]*math.sin(phase)+h1[1]*math.cos(phase)+h2[0]*math.sin(2*phase)+h2[1]*math.cos(2*phase)
            out.append(EncoderObservation(count,ref,i+1,"window-"+str(i+1)))
        return tuple(out)
    def setUp(self):
        self.spec=EncoderSpec(65536,gear_ratio=100.0,direction=1,location="MOTOR_SHAFT",harmonic_orders=(1,2))
        self.data=self.observations(self.spec)
    def test_fit_recovers_zero_offset(self):
        r=fit_encoder_calibration(self.spec,self.data)
        self.assertTrue(r.accepted); self.assertAlmostEqual(r.zero_offset_rad,0.012,places=8)
    def test_fit_recovers_scale_error(self):
        r=fit_encoder_calibration(self.spec,self.data)
        self.assertAlmostEqual(r.scale_error_fraction,35e-6,places=8)
    def test_fit_recovers_harmonics(self):
        r=fit_encoder_calibration(self.spec,self.data)
        self.assertAlmostEqual(r.harmonic_coefficients_rad[0][1],0.0012,places=8)
        self.assertAlmostEqual(r.harmonic_coefficients_rad[0][2],-0.0007,places=8)
        self.assertAlmostEqual(r.harmonic_coefficients_rad[1][1],0.0003,places=8)
    def test_corrected_angle_matches_reference(self):
        r=fit_encoder_calibration(self.spec,self.data)
        for obs in self.data[::13]:
            self.assertAlmostEqual(corrected_joint_angle(self.spec,r,obs.raw_count_unwrapped),obs.reference_joint_angle_rad,places=8)
    def test_motor_encoder_uses_gear_ratio(self):
        self.assertAlmostEqual(fit_encoder_calibration(self.spec,self.data).nominal_joint_rad_per_count,2*math.pi/(65536*100))
    def test_reverse_direction(self):
        spec=EncoderSpec(4096,gear_ratio=50.0,direction=-1,location="MOTOR_SHAFT",harmonic_orders=(1,))
        data=self.observations(spec,n=120,h2=(0.,0.))
        r=fit_encoder_calibration(spec,data)
        self.assertTrue(r.accepted); self.assertLess(r.nominal_joint_rad_per_count,0)
    def test_joint_side_requires_unit_ratio(self):
        spec=EncoderSpec(16384,gear_ratio=10.0,location="JOINT_OUTPUT")
        self.assertEqual(fit_encoder_calibration(spec,self.data).reason,"joint_output_encoder_requires_unit_gear_ratio")
    def test_joint_output_encoder(self):
        spec=EncoderSpec(16384,location="JOINT_OUTPUT",harmonic_orders=(1,))
        data=self.observations(spec,n=120,h2=(0.,0.))
        r=fit_encoder_calibration(spec,data)
        self.assertTrue(r.accepted)
        self.assertAlmostEqual(r.nominal_joint_rad_per_count,2*math.pi/16384)
    def test_missing_observations(self):
        self.assertEqual(fit_encoder_calibration(self.spec,()).reason,"missing_observations")
    def test_insufficient_observations(self):
        self.assertEqual(fit_encoder_calibration(self.spec,self.data[:5]).reason,"insufficient_observations")
    def test_bad_resolution(self):
        spec=EncoderSpec(1,location="JOINT_OUTPUT")
        self.assertEqual(fit_encoder_calibration(spec,self.data).reason,"invalid_counts_per_revolution")
    def test_bad_gear_ratio(self):
        spec=EncoderSpec(4096,gear_ratio=0,location="MOTOR_SHAFT")
        self.assertEqual(fit_encoder_calibration(spec,self.data).reason,"invalid_gear_ratio")
    def test_bad_direction(self):
        spec=EncoderSpec(4096,direction=0,location="JOINT_OUTPUT")
        self.assertEqual(fit_encoder_calibration(spec,self.data).reason,"invalid_encoder_direction")
    def test_bad_location(self):
        spec=EncoderSpec(4096,location="MOTOR")
        self.assertEqual(fit_encoder_calibration(spec,self.data).reason,"invalid_encoder_location")
    def test_duplicate_harmonic(self):
        spec=EncoderSpec(4096,location="JOINT_OUTPUT",harmonic_orders=(1,1))
        self.assertEqual(fit_encoder_calibration(spec,self.data).reason,"duplicate_harmonic_order")
    def test_bad_rank_tolerance(self):
        self.assertEqual(fit_encoder_calibration(self.spec,self.data,0).reason,"invalid_rank_tolerance")
    def test_sequence_gap(self):
        d=list(self.data); d[2]=EncoderObservation(d[2].raw_count_unwrapped,d[2].reference_joint_angle_rad,9,d[2].sample_window_id)
        self.assertEqual(fit_encoder_calibration(self.spec,tuple(d)).reason,"sequence_gap_or_regression")
    def test_duplicate_window(self):
        d=list(self.data); d[1]=EncoderObservation(d[1].raw_count_unwrapped,d[1].reference_joint_angle_rad,2,d[0].sample_window_id)
        self.assertEqual(fit_encoder_calibration(self.spec,tuple(d)).reason,"missing_or_duplicate_sample_window")
    def test_boolean_raw_count(self):
        d=list(self.data); d[0]=EncoderObservation(True,d[0].reference_joint_angle_rad,1,d[0].sample_window_id)
        self.assertEqual(fit_encoder_calibration(self.spec,tuple(d)).reason,"invalid_raw_count")
    def test_nan_reference_rejected(self):
        d=list(self.data); d[0]=EncoderObservation(0,float("nan"),1,"window-1")
        self.assertEqual(fit_encoder_calibration(self.spec,tuple(d)).reason,"invalid_reference_angle")
    def test_quantization_half_step_reported(self):
        r=fit_encoder_calibration(self.spec,self.data)
        self.assertAlmostEqual(r.quantization_half_step_rad,math.pi/(65536*100))
    def test_parameter_count(self):
        self.assertEqual(fit_encoder_calibration(self.spec,self.data).parameter_count,6)
    def test_zero_offset_and_harmonics_are_distinct(self):
        r=fit_encoder_calibration(self.spec,self.data)
        self.assertGreater(r.zero_offset_rad,0)
        self.assertNotAlmostEqual(r.zero_offset_rad,r.harmonic_coefficients_rad[0][2],places=4)
    def test_constant_phase_is_rank_deficient(self):
        data=tuple(EncoderObservation(i*65536,0.01,i+1,"w"+str(i)) for i in range(20))
        r=fit_encoder_calibration(self.spec,data)
        self.assertFalse(r.accepted)
        self.assertEqual(r.status,"RANK_DEFICIENT")
    def test_residuals_small_for_exact_synthetic_model(self):
        r=fit_encoder_calibration(self.spec,self.data)
        self.assertLess(r.residual_rms_rad,1e-8)
        self.assertLess(r.residual_max_abs_rad,1e-8)
    def test_invalid_calibration_rejected_by_evaluator(self):
        r=fit_encoder_calibration(self.spec,())
        with self.assertRaises(ValueError):
            corrected_joint_angle(self.spec,r,0)

if __name__ == "__main__":
    unittest.main()
