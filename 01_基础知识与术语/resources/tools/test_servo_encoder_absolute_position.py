import math
import unittest
from servo_encoder_absolute_position import (
    AbsoluteEncoderSpec, AbsoluteEncoderFrame, decode_absolute_frame,
    ModularCounterSpec, seed_modular_counter, unwrap_modular_counter
)

def frame(**kw):
    d=dict(single_turn_count=123, multiturn_count=2, multiturn_valid=True,
           multiturn_integrity_confirmed=True, communication_crc_valid=True,
           position_error=False, position_warning=False, power_cycle_id="boot-1",
           sequence=1, sample_window_id="w-1")
    d.update(kw)
    return AbsoluteEncoderFrame(**d)

class AbsolutePositionTests(unittest.TestCase):
    def setUp(self):
        self.spec=AbsoluteEncoderSpec(16384,65536,1,100.0,"MOTOR_SHAFT")
    def test_multiturn_decode(self):
        r=decode_absolute_frame(self.spec,frame())
        self.assertTrue(r.accepted); self.assertEqual(r.status,"ABSOLUTE_MULTITURN_POSITION_VALID")
        self.assertEqual(r.encoder_position_count,2*16384+123)
        self.assertAlmostEqual(r.joint_position_rad,2*math.pi*(2*16384+123)/(16384*100))
    def test_multiturn_fields_required(self):
        self.assertEqual(decode_absolute_frame(self.spec,frame(multiturn_count=None)).reason,"multiturn_count_out_of_range")
    def test_multiturn_invalid_flag(self):
        self.assertEqual(decode_absolute_frame(self.spec,frame(multiturn_valid=False)).reason,"multiturn_count_not_valid")
    def test_power_cycle_integrity_required(self):
        self.assertEqual(decode_absolute_frame(self.spec,frame(multiturn_integrity_confirmed=False)).reason,"multiturn_integrity_not_confirmed_after_power_cycle")
    def test_multiturn_capacity_boundary(self):
        self.assertEqual(decode_absolute_frame(self.spec,frame(multiturn_count=65536)).reason,"multiturn_count_out_of_range")
    def test_singleturn_not_global(self):
        s=AbsoluteEncoderSpec(4096)
        r=decode_absolute_frame(s,frame(multiturn_count=None))
        self.assertTrue(r.accepted); self.assertEqual(r.status,"SINGLE_TURN_ONLY")
        self.assertIsNone(r.joint_position_rad); self.assertFalse(r.multiturn_position_known)
    def test_singleturn_rejects_turn_count(self):
        self.assertEqual(decode_absolute_frame(AbsoluteEncoderSpec(4096),frame(multiturn_count=1)).reason,"unexpected_multiturn_count_for_singleturn_encoder")
    def test_singleturn_rejects_noninteger_turn_field(self):
        self.assertEqual(decode_absolute_frame(AbsoluteEncoderSpec(4096),frame(multiturn_count=0.0)).reason,"unexpected_multiturn_count_for_singleturn_encoder")
    def test_singleturn_boundary(self):
        r=decode_absolute_frame(AbsoluteEncoderSpec(4096),frame(single_turn_count=4095,multiturn_count=None))
        self.assertTrue(r.accepted); self.assertLess(r.within_turn_joint_rad,2*math.pi)
    def test_crc_invalid(self):
        self.assertEqual(decode_absolute_frame(self.spec,frame(communication_crc_valid=False)).reason,"communication_crc_invalid")
    def test_position_error(self):
        self.assertEqual(decode_absolute_frame(self.spec,frame(position_error=True)).reason,"encoder_reports_position_error")
    def test_warning_default_rejected(self):
        self.assertEqual(decode_absolute_frame(self.spec,frame(position_warning=True)).reason,"encoder_warning_requires_explicit_policy")
    def test_warning_policy_accepts_with_status(self):
        s=AbsoluteEncoderSpec(16384,65536,1,100.0,"MOTOR_SHAFT",True)
        r=decode_absolute_frame(s,frame(position_warning=True))
        self.assertTrue(r.accepted); self.assertEqual(r.status,"ABSOLUTE_MULTITURN_WITH_WARNING")
    def test_singleturn_out_of_range(self):
        self.assertEqual(decode_absolute_frame(self.spec,frame(single_turn_count=16384)).reason,"single_turn_count_out_of_range")
    def test_output_side_gear_ratio(self):
        s=AbsoluteEncoderSpec(4096,1,1,10,"JOINT_OUTPUT")
        self.assertEqual(decode_absolute_frame(s,frame(multiturn_count=None)).reason,"joint_output_encoder_requires_unit_gear_ratio")
    def test_reverse_direction(self):
        s=AbsoluteEncoderSpec(4096,16,-1,2,"MOTOR_SHAFT")
        self.assertLess(decode_absolute_frame(s,frame(single_turn_count=100)).joint_position_rad,0)
    def test_missing_power_cycle_id(self):
        self.assertEqual(decode_absolute_frame(self.spec,frame(power_cycle_id="")).reason,"missing_power_cycle_identity")

class ModularCounterTests(unittest.TestCase):
    def setUp(self):
        self.spec=ModularCounterSpec(256,100,1,4,"MOTOR_SHAFT")
        self.seed=seed_modular_counter(self.spec,250,"epoch-a","window-1",absolute_anchor_counts=1018)
    def upd(self,raw,seq=2,epoch="epoch-a",window="window-2",spec=None,state=None):
        return unwrap_modular_counter(spec or self.spec,state or self.seed.next_state,raw,epoch,window,seq)
    def test_positive_rollover(self):
        r=self.upd(5); self.assertTrue(r.accepted); self.assertEqual(r.delta_encoder_counts,11)
        self.assertEqual(r.unwrapped_encoder_counts,1029)
    def test_negative_rollover(self):
        st=seed_modular_counter(self.spec,5,"epoch-a","w0",absolute_anchor_counts=5).next_state
        r=unwrap_modular_counter(self.spec,st,250,"epoch-a","w1",2)
        self.assertTrue(r.accepted); self.assertEqual(r.delta_encoder_counts,-11)
    def test_exact_half_modulus_ambiguous(self):
        st=seed_modular_counter(self.spec,0,"e","w0").next_state
        self.assertEqual(unwrap_modular_counter(self.spec,st,128,"e","w1",2).status,"AMBIGUOUS_WRAP")
    def test_motion_bound_exceeded(self):
        self.assertEqual(self.upd(120).status,"MOTION_BOUND_EXCEEDED")
    def test_sequence_gap(self):
        self.assertEqual(self.upd(5,seq=3).reason,"sequence_gap_or_regression")
    def test_epoch_change_requires_reanchor(self):
        self.assertEqual(self.upd(5,epoch="epoch-b").status,"REANCHOR_REQUIRED")
    def test_duplicate_window(self):
        self.assertEqual(self.upd(5,window="window-1").reason,"missing_or_duplicate_sample_window")
    def test_relative_seed(self):
        r=seed_modular_counter(self.spec,10,"e","w")
        self.assertTrue(r.accepted); self.assertFalse(r.absolute_position_valid)
        self.assertEqual(r.status,"TRACKING_RELATIVE_ONLY")
    def test_absolute_seed(self):
        self.assertTrue(self.seed.absolute_position_valid); self.assertEqual(self.seed.unwrapped_encoder_counts,1018)
    def test_relative_update_stays_relative(self):
        st=seed_modular_counter(self.spec,10,"e","w0").next_state
        r=unwrap_modular_counter(self.spec,st,12,"e","w1",2)
        self.assertTrue(r.accepted); self.assertFalse(r.absolute_position_valid); self.assertEqual(r.unwrapped_encoder_counts,2)
    def test_invalid_modulus(self):
        self.assertEqual(seed_modular_counter(ModularCounterSpec(2,1),0,"e","w").reason,"invalid_counter_modulus")
    def test_bound_below_half(self):
        self.assertEqual(seed_modular_counter(ModularCounterSpec(256,128),0,"e","w").reason,"max_delta_bound_must_be_strictly_below_half_modulus")
    def test_joint_output_ratio_one(self):
        s=ModularCounterSpec(256,100,1,2,"JOINT_OUTPUT")
        self.assertEqual(seed_modular_counter(s,0,"e","w").reason,"joint_output_encoder_requires_unit_gear_ratio")
    def test_raw_count_range(self):
        self.assertEqual(seed_modular_counter(self.spec,256,"e","w").reason,"raw_counter_out_of_range")
    def test_reseed_after_power_cycle_relative(self):
        r=seed_modular_counter(self.spec,6,"epoch-b","restart")
        self.assertEqual(r.status,"TRACKING_RELATIVE_ONLY"); self.assertFalse(r.absolute_position_valid)
    def test_reseed_after_power_cycle_absolute(self):
        r=seed_modular_counter(self.spec,6,"epoch-b","restart",absolute_anchor_counts=1030)
        self.assertEqual(r.status,"TRACKING_ABSOLUTE"); self.assertTrue(r.absolute_position_valid)
    def test_reverse_direction(self):
        s=ModularCounterSpec(256,100,-1,1,"JOINT_OUTPUT")
        st=seed_modular_counter(s,20,"e","w0",absolute_anchor_counts=20).next_state
        r=unwrap_modular_counter(s,st,25,"e","w1",2)
        self.assertEqual(r.unwrapped_encoder_counts,25)
        self.assertLess(r.joint_position_rad,0)
    def test_inconsistent_absolute_anchor_rejected(self):
        r=seed_modular_counter(self.spec,250,"e","w",absolute_anchor_counts=1000)
        self.assertEqual(r.reason,"absolute_anchor_inconsistent_with_raw_count")
    def test_invalid_injected_state_rejected(self):
        from servo_encoder_absolute_position import ModularCounterState
        bad=ModularCounterState("e","w",1,999,0,True)
        r=unwrap_modular_counter(self.spec,bad,1,"e","w2",2)
        self.assertEqual(r.reason,"invalid_counter_state")
    def test_absolute_state_must_match_raw_residue(self):
        from servo_encoder_absolute_position import ModularCounterState
        bad=ModularCounterState("e","w",1,250,1000,True)
        r=unwrap_modular_counter(self.spec,bad,251,"e","w2",2)
        self.assertEqual(r.reason,"invalid_counter_state")
    def test_absolute_spec_fractional_direction_rejected(self):
        s=AbsoluteEncoderSpec(4096,1,1.0)
        self.assertEqual(decode_absolute_frame(s,frame(multiturn_count=None)).reason,"invalid_encoder_direction")
    def test_fractional_direction_rejected(self):
        s=ModularCounterSpec(256,100,1.0)
        self.assertEqual(seed_modular_counter(s,0,"e","w").reason,"invalid_encoder_direction")
    def test_fractional_bound_rejected(self):
        self.assertEqual(seed_modular_counter(ModularCounterSpec(256,100.5),0,"e","w").reason,"invalid_max_delta_bound")

if __name__ == "__main__":
    unittest.main()
