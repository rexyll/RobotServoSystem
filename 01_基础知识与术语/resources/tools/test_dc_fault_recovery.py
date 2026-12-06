import unittest
from dc_fault_recovery import Snapshot, Signals, State, advance

GOOD=Signals(safe_response_confirmed=True,link_stable=True,slaves_expected=True,
 topology_stable=True,pdo_fresh=True,wkc_ok=True,dc_monitor_valid=True,
 dc_within_limit=True,reference_clock_valid=True,host_deadline_ok=True,
 drives_ready=True,safety_chain_ok=True)

class Tests(unittest.TestCase):
 def test_hard_fault_latches(self):
  self.assertEqual(advance(Snapshot(),Signals(hard_fault=True)).state,State.FAULT_LATCHED)
 def test_soft_fault_inhibits(self):
  self.assertEqual(advance(Snapshot(),Signals(soft_fault=True)).state,State.MOTION_INHIBITED)
 def test_no_auto_rearm(self):
  s=advance(Snapshot(State.MOTION_INHIBITED),GOOD)
  s=advance(s,GOOD)
  for _ in range(4): s=advance(s,GOOD,5)
  self.assertEqual(s.state,State.READY_TO_REARM)
  self.assertEqual(advance(s,GOOD).state,State.READY_TO_REARM)
 def test_explicit_rearm(self):
  s=Snapshot(State.READY_TO_REARM,5)
  auth=Signals(**{**GOOD.__dict__,"operator_authorized":True,"command_reinitialized":True})
  self.assertEqual(advance(s,auth).state,State.RUNNING)
 def test_clock_change_invalidates_mapping(self):
  s=advance(Snapshot(),Signals(reference_clock_changed=True))
  self.assertFalse(s.mapping_valid)
  self.assertEqual(s.state,State.MOTION_INHIBITED)
 def test_mapping_must_be_rebuilt_after_clock_change(self):
  s=advance(Snapshot(mapping_valid=False),GOOD)
  self.assertFalse(s.mapping_valid)
  rebuilt=Signals(**{**GOOD.__dict__,"clock_mapping_rebuilt":True})
  s=advance(s,rebuilt)
  self.assertTrue(s.mapping_valid)
 def test_invalid_monitor_blocks_recovery(self):
  bad=Signals(**{**GOOD.__dict__,"dc_monitor_valid":False})
  self.assertEqual(advance(Snapshot(State.RECOVERY_WAIT),bad).state,State.RECOVERY_WAIT)
 def test_requalify_interrupted(self):
  bad=Signals(**{**GOOD.__dict__,"pdo_fresh":False})
  s=advance(Snapshot(State.REQUALIFY,3),bad)
  self.assertEqual((s.state,s.stable_count),(State.RECOVERY_WAIT,0))
 def test_latched_requires_authorized_reset(self):
  s=Snapshot(State.FAULT_LATCHED)
  self.assertEqual(advance(s,GOOD).state,State.FAULT_LATCHED)
  auth=Signals(**{**GOOD.__dict__,"operator_authorized":True})
  self.assertEqual(advance(s,auth).state,State.REQUALIFY)
 def test_bad_window_rejected(self):
  with self.assertRaises(ValueError): advance(Snapshot(),GOOD,0)

if __name__=="__main__": unittest.main()
