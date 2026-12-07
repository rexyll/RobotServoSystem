import tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from audit_robot_ot_governance import audit

HEAD={
"mapping":"mapping_id,system_scope,risk_scenario,standard_id,edition,control_domain,applicability,implementation_status,effectiveness_status,owner_role,status,evidence_ids,gap_id\n",
"raci":"activity_id,activity,accountable_role,responsible_role,system_scope,status\n",
"evidence":"evidence_id,control_mapping_id,evidence_type,system_scope,source_system,collector,collection_timestamp,timezone,integrity_method,evidence_status,integrity_result,validated_by,validation_date,storage_reference,version_or_configuration\n",
"deviations":"deviation_id,mapping_id,applicability_decision,scope_rationale,risk_analysis,status,approval_role,approver,approval_reference,expiry_date,review_trigger\n",
"findings":"finding_id,mapping_id,severity,risk_basis,finding_description,remediation_owner,status,retest_evidence,independent_reviewer,closure_approval,closure_date\n"}
class AuditTests(unittest.TestCase):
 def run_audit(self,override=None):
  td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup)
  vals={
  "mapping":"M1,robot-cell,risk,IEC62443-2-1,2024,security-program,applicable,implemented,not_assessed,AO,active,E1,\n",
  "raci":"R1,review security,AO,CY,robot-cell,active\n",
  "evidence":"E1,M1,policy,robot-cell,repo,CY,2026-12-08T10:00:00Z,UTC,sha256,validated,pass,IA,2026-12-08,repo://e1,v1\n",
  "deviations":"D1,M1,not_applicable,reason,risk,approved,AO,owner,approval-1,2027-01-01,annual\n",
  "findings":"F1,M1,high,risk,issue,CY,closed,ev://retest,IA,approval-2,2026-12-08\n"}
  if override:vals.update(override)
  paths={}
  for k,h in HEAD.items():
   f=Path(td.name)/(k+".csv");f.write_text(h+vals[k],encoding="utf-8");paths[k]=str(f)
  return audit(SimpleNamespace(**paths))
 def test_valid_records_pass(self):self.assertTrue(self.run_audit()["ok"])
 def test_implemented_control_requires_evidence(self):self.assertFalse(self.run_audit({"mapping":"M1,cell,risk,IEC,2024,domain,applicable,implemented,unknown,AO,active,,\n"})["ok"])
 def test_unknown_evidence_reference_fails(self):self.assertFalse(self.run_audit({"mapping":"M1,cell,risk,IEC,2024,domain,applicable,implemented,unknown,AO,active,E404,\n"})["ok"])
 def test_validated_evidence_requires_integrity(self):self.assertFalse(self.run_audit({"evidence":"E1,M1,policy,cell,repo,CY,date,UTC,sha256,validated,unknown,,,repo://x,v1\n"})["ok"])
 def test_not_applicable_requires_approval(self):self.assertFalse(self.run_audit({"deviations":"D1,M1,not_applicable,reason,risk,approved,,,,,\n"})["ok"])
 def test_deviation_requires_known_mapping(self):self.assertFalse(self.run_audit({"deviations":"D1,M404,not_applicable,reason,risk,approved,AO,owner,approval,expiry,trigger\n"})["ok"])
 def test_closed_finding_requires_retest_and_independent_review(self):self.assertFalse(self.run_audit({"findings":"F1,M1,high,risk,issue,CY,closed,,,,\n"})["ok"])
 def test_finding_requires_known_mapping(self):self.assertFalse(self.run_audit({"findings":"F1,M404,high,risk,issue,CY,open,,,,\n"})["ok"])
 def test_placeholders_warn_but_do_not_claim_compliance(self):
  r=self.run_audit({"mapping":"M1,TBD,TBD,IEC,2024,domain,pending,planned,not_assessed,AO,planned,,\n"})
  self.assertTrue(r["ok"]);self.assertTrue(r["warnings"])
if __name__=="__main__":unittest.main()
