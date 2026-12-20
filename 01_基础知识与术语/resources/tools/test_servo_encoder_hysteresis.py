import unittest
from servo_encoder_hysteresis import HysteresisConfig, update_hysteretic_selector
CFG=HysteresisConfig(4,7,3,100)
def step(**kw):
    a=dict(state="M",last_switch_time_ns=None,consecutive_qualifying_samples=0,sample_time_ns=1000,
      m_count_abs=2,t_candidate_eligible=True,current_estimator_eligible=True,config=CFG)
    a.update(kw)
    return update_hysteretic_selector(**a)
class Tests(unittest.TestCase):
    def test_m_to_t_confirmation(self): self.assertEqual(step().consecutive_qualifying_samples,1)
    def test_m_to_t_switch(self): self.assertEqual(step(consecutive_qualifying_samples=2).state,"T")
    def test_m_low_strict_boundary(self): self.assertEqual(step(m_count_abs=4).reason,"m_to_t_threshold_not_crossed")
    def test_m_low_below(self): self.assertEqual(step(m_count_abs=3).status,"CONFIRMING")
    def test_t_to_m_high_boundary(self): self.assertEqual(step(state="T",m_count_abs=7).status,"CONFIRMING")
    def test_t_below_high(self): self.assertEqual(step(state="T",m_count_abs=6).reason,"t_to_m_threshold_not_crossed")
    def test_t_to_m_switch(self): self.assertEqual(step(state="T",m_count_abs=7,consecutive_qualifying_samples=2).state,"M")
    def test_midband_holds_m(self): self.assertEqual(step(m_count_abs=5).state,"M")
    def test_midband_holds_t(self): self.assertEqual(step(state="T",m_count_abs=5).state,"T")
    def test_t_candidate_invalid(self): self.assertEqual(step(t_candidate_eligible=False).status,"INDETERMINATE")
    def test_current_invalid(self): self.assertEqual(step(state="T",current_estimator_eligible=False).state,"T")
    def test_dwell_blocks(self): self.assertEqual(step(last_switch_time_ns=950).reason,"minimum_dwell_active")
    def test_dwell_boundary(self): self.assertEqual(step(last_switch_time_ns=900).status,"CONFIRMING")
    def test_dwell_resets_counter(self): self.assertEqual(step(last_switch_time_ns=950,consecutive_qualifying_samples=2).consecutive_qualifying_samples,0)
    def test_nonqualifying_resets(self): self.assertEqual(step(m_count_abs=4,consecutive_qualifying_samples=2).consecutive_qualifying_samples,0)
    def test_ineligible_resets(self): self.assertEqual(step(t_candidate_eligible=False,consecutive_qualifying_samples=2).consecutive_qualifying_samples,0)
    def test_switch_timestamp(self): self.assertEqual(step(consecutive_qualifying_samples=2,sample_time_ns=1234).last_switch_time_ns,1234)
    def test_no_switch_preserves_timestamp(self): self.assertEqual(step(m_count_abs=5,last_switch_time_ns=100).last_switch_time_ns,100)
    def test_zero_dwell(self): self.assertTrue(step(config=HysteresisConfig(4,7,1,0)).switched)
    def test_one_confirmation(self): self.assertTrue(step(config=HysteresisConfig(4,7,1,100)).switched)
    def test_invalid_state(self):
        with self.assertRaisesRegex(ValueError,"state_must_be_M_or_T"): step(state="MT")
    def test_bad_threshold_order(self):
        with self.assertRaisesRegex(ValueError,"invalid_hysteresis_config"): step(config=HysteresisConfig(7,7,2,0))
    def test_negative_low(self):
        with self.assertRaisesRegex(ValueError,"invalid_hysteresis_config"): step(config=HysteresisConfig(-1,7,2,0))
    def test_bad_confirmation(self):
        with self.assertRaisesRegex(ValueError,"invalid_hysteresis_config"): step(config=HysteresisConfig(4,7,0,0))
    def test_bad_dwell(self):
        with self.assertRaisesRegex(ValueError,"invalid_hysteresis_config"): step(config=HysteresisConfig(4,7,2,-1))
    def test_bool_count(self):
        with self.assertRaisesRegex(ValueError,"invalid_m_count"): step(m_count_abs=True)
    def test_bool_time(self):
        with self.assertRaisesRegex(ValueError,"invalid_sample_time"): step(sample_time_ns=True)
    def test_future_last_switch(self):
        with self.assertRaisesRegex(ValueError,"invalid_last_switch_time"): step(last_switch_time_ns=1001)
    def test_non_bool_eligibility(self):
        with self.assertRaisesRegex(ValueError,"eligibility_flags_must_be_boolean"): step(t_candidate_eligible=1)
    def test_bad_confirmation_counter(self):
        with self.assertRaisesRegex(ValueError,"invalid_consecutive_sample_count"): step(consecutive_qualifying_samples=3)
if __name__=="__main__": unittest.main()
