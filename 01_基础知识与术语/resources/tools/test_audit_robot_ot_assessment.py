import csv,tempfile,unittest
from pathlib import Path
from audit_robot_ot_assessment import audit,REQUIRED
class AssessmentAuditTests(unittest.TestCase):
 def make(self,k,row):
  f=tempfile.NamedTemporaryFile("w",encoding="utf-8",newline="",suffix=".csv",delete=False)
  self.addCleanup(lambda:Path(f.name).unlink(missing_ok=True))
  w=csv.DictWriter(f,fieldnames=REQUIRED[k]);w.writeheader();w.writerow(row);f.close();return Path(f.name)
 def base(self,k):return {x:"TBD" for x in REQUIRED[k]}
 def test_verified_evidence_requires_provenance(self):
  r=self.base("evidence");r.update(status="verified")
  self.assertIn("ROW_2_VERIFIED_EVIDENCE_MISSING_COLLECTOR",audit(self.make("evidence",r),"evidence")["errors"])
 def test_verified_evidence_requires_coverage(self):
  r=self.base("evidence");r.update(status="verified",collector="alice",collection_timestamp_timezone="2026-12-08T10:00+08:00",sample_population="10",sample_method="random",reviewer="bob")
  self.assertIn("ROW_2_VERIFIED_EVIDENCE_MISSING_COVERAGE_LIMIT",audit(self.make("evidence",r),"evidence")["errors"])
 def test_interview_is_not_standalone_proof(self):
  r=self.base("interviews");r.update(status="verified",unverified_assumption="needs check",corroborating_evidence_id="TBD")
  self.assertGreater(len(audit(self.make("interviews",r),"interviews")["warnings"]),0)
 def test_invalid_level_rejected(self):
  r=self.base("cases");r.update(current_level="L6",target_level="L3")
  self.assertIn("ROW_2_INVALID_CURRENT_LEVEL",audit(self.make("cases",r),"cases")["errors"])
 def test_simulation_cannot_be_real_assessment(self):
  r=self.base("cases");r.update(simulation_flag="yes",status="audited")
  self.assertIn("ROW_2_SIMULATION_MISREPRESENTED_AS_REAL",audit(self.make("cases",r),"cases")["errors"])
 def test_approved_case_needs_safety_review(self):
  r=self.base("cases");r.update(simulation_flag="no",status="approved",evidence_ids="E1",acceptance_criteria="pass",verification_evidence="E2",safety_realtime_review="TBD")
  self.assertIn("ROW_2_APPROVED_CASE_MISSING_EVIDENCE_OR_ACCEPTANCE",audit(self.make("cases",r),"cases")["errors"])
 def test_closed_finding_needs_retest(self):
  r=self.base("findings");r.update(closure_status="closed",evidence_ids="E1",verification_method="TBD",residual_risk_approval="approved")
  self.assertIn("ROW_2_CLOSED_FINDING_MISSING_VERIFICATION_METHOD",audit(self.make("findings",r),"findings")["errors"])
 def test_critical_finding_requires_residual_risk_approval(self):
  r=self.base("findings");r.update(critical_gap="yes",closure_status="closed",evidence_ids="E1",verification_method="retest",residual_risk_approval="TBD")
  self.assertIn("ROW_2_CLOSED_FINDING_MISSING_RESIDUAL_RISK_APPROVAL",audit(self.make("findings",r),"findings")["errors"])
if __name__=="__main__":unittest.main()
