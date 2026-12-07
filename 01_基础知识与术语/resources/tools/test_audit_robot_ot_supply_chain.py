import csv,tempfile,unittest
from pathlib import Path
from audit_robot_ot_supply_chain import SCHEMAS,audit
def write(p,h,rows):
 with p.open("w",newline="",encoding="utf-8") as f:
  w=csv.DictWriter(f,fieldnames=h);w.writeheader();w.writerows(rows)
class SupplyChainAuditTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.paths={}
  for k,(name,_) in SCHEMAS.items():
   self.paths[k]=self.root/name;write(self.paths[k],["id"],[{"id":"TBD"}])
 def tearDown(self):self.tmp.cleanup()
 def test_missing_headers_rejected(self):
  r=audit(self.paths);self.assertFalse(r["ok"]);self.assertTrue(r["errors"])
 def test_complete_sbom_requires_component_metadata(self):
  h=["sbom_record_id","asset_id","software_version","sbom_file_reference","sbom_tool_name","sbom_generation_context","component_name","component_version","component_hash","license_expression","dependency_relationship","sbom_quality_status"]
  row={k:"x" for k in h};row.update(sbom_record_id="S1",sbom_quality_status="complete",component_hash="")
  write(self.paths["sbom"],h,[row]);r=audit(self.paths)
  self.assertIn("COMPLETE_SBOM_MISSING_MINIMUM_EVIDENCE",{x["code"] for x in r["errors"]})
 def test_verified_firmware_requires_trusted_provenance(self):
  h=["provenance_id","asset_id","firmware_version","authorized_channel","package_sha256","expected_hash_source","signature_present","signature_verification_result","certificate_validity_result","revocation_check_result","certificate_chain_reference","verification_status"]
  row={k:"ok" for k in h};row.update(provenance_id="P1",signature_present="yes",signature_verification_result="fail",verification_status="verified")
  write(self.paths["provenance"],h,[row]);r=audit(self.paths)
  self.assertIn("SIGNATURE_VERIFICATION_INCOMPLETE",{x["code"] for x in r["errors"]})
 def test_supplier_approval_requires_due_diligence(self):
  h=["supplier_assessment_id","supplier_legal_name","secure_development_lifecycle_evidence","psirt_contact_reference","vulnerability_disclosure_policy_reference","sbom_provision_capability","eol_eos_policy","risk_owner","approval_status"]
  row={k:"ok" for k in h};row.update(supplier_assessment_id="SUP1",approval_status="approved",psirt_contact_reference="")
  write(self.paths["suppliers"],h,[row]);r=audit(self.paths)
  self.assertIn("SUPPLIER_APPROVAL_MISSING_DUE_DILIGENCE",{x["code"] for x in r["errors"]})
 def test_closed_finding_requires_validation(self):
  h=["finding_id","asset_id","software_or_firmware_version","cve_id","affected_version_match","sbom_record_id","safety_related","risk_rating","finding_status","validation_plan_id","reviewed_at_utc"]
  row={k:"ok" for k in h};row.update(finding_id="V1",finding_status="closed",affected_version_match="unknown",validation_plan_id="")
  write(self.paths["vulnerabilities"],h,[row]);r=audit(self.paths)
  self.assertIn("CLOSED_FINDING_MISSING_APPLICABILITY_OR_VALIDATION",{x["code"] for x in r["errors"]})
 def test_placeholder_records_warn(self):
  r=audit(self.paths);self.assertTrue(r["warnings"])
if __name__=="__main__":unittest.main(verbosity=2)
