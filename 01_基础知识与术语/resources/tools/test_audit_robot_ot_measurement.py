import tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from audit_robot_ot_measurement import audit

HEADERS={
"measures":"metric_id,metric_name,decision_question,formula,unit,scope,owner,source_system,frequency,data_quality_rule,threshold_basis,action_trigger,definition_version,status\n",
"coverage":"metric_id,period_start,period_end,scope_id,population_count,covered_count,coverage_percent,data_quality_status,evidence_ref,owner,status\n",
"controls":"control_id,implementation_status,test_status,test_scope,expected_result,observed_result,evidence_ref,owner,status\n",
"findings":"finding_id,severity,risk_basis,detected_at,remediation_owner,due_date,overdue_status,retest_result,status,retest_evidence\n",
"servo":"record_id,asset_or_axis,configuration_id,measurement_window,baseline_ref,security_change_ref,servo_cycle_requirement,servo_cycle_observed,safety_impact_assessment,threshold_source,measurement_tool,evidence_ref,status,independent_reviewer\n"}

class MeasurementAuditTests(unittest.TestCase):
 def run_audit(self, overrides=None):
  td=tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup); paths={}
  values={"measures":"M1,coverage,decision,covered/total,percent,critical assets,owner,CMDB,monthly,complete,approved requirement,open finding,1.0,active\n",
  "coverage":"C1,2026-01-01,2026-01-31,zone-A,10,8,80,valid,evidence://1,owner,measured\n",
  "controls":"C-1,implemented,passed,SIL,deny,deny,evidence://2,owner,reviewed\n",
  "findings":"F1,high,risk-model,2026-01-01,owner,2026-02-01,on_time,passed,closed,evidence://3\n",
  "servo":"S1,axis-1,cfg-1,window-1,baseline-1,change-1,req,observed,reviewed,srs-1,tool-1,evidence://4,measured,independent\n"}
  if overrides: values.update(overrides)
  for k,h in HEADERS.items():
   p=Path(td.name)/(k+".csv"); p.write_text(h+values[k],encoding="utf-8"); paths[k]=str(p)
  return audit(SimpleNamespace(**paths))
 def test_valid_records_pass(self): self.assertTrue(self.run_audit()["ok"])
 def test_missing_measure_owner_fails(self): self.assertFalse(self.run_audit({"measures":"M1,name,q,f,u,s,o,src,freq,quality,basis,action,1,active\n"})["ok"])
 def test_coverage_mismatch_fails(self): self.assertFalse(self.run_audit({"coverage":"C1,a,b,z,10,8,70,valid,ev,owner,measured\n"})["ok"])
 def test_coverage_over_population_fails(self): self.assertFalse(self.run_audit({"coverage":"C1,a,b,z,10,11,110,valid,ev,owner,measured\n"})["ok"])
 def test_zero_denominator_not_zero_percent(self): self.assertFalse(self.run_audit({"coverage":"C1,a,b,z,0,0,0,valid,ev,owner,measured\n"})["ok"])
 def test_passed_control_requires_evidence(self): self.assertFalse(self.run_audit({"controls":"C,implemented,passed,scope,expected,observed,,owner,reviewed\n"})["ok"])
 def test_passed_retest_requires_evidence(self): self.assertFalse(self.run_audit({"findings":"F,high,basis,date,owner,due,on_time,passed,closed,\n"})["ok"])
 def test_servo_accepted_requires_threshold_and_independent_review(self): self.assertFalse(self.run_audit({"servo":"S,axis,cfg,w,b,c,req,obs,reviewed,,tool,ev,accepted,\n"})["ok"])
 def test_placeholders_warn_but_do_not_claim_effective(self):
  r=self.run_audit({"measures":"M,TBD,q,f,u,s,o,src,freq,q,basis,action,1,planned\n"})
  self.assertTrue(r["ok"]); self.assertTrue(r["warnings"])
if __name__=="__main__": unittest.main()
