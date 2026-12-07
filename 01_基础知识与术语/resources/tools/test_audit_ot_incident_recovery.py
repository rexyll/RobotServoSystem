import csv, tempfile, unittest
from pathlib import Path
from audit_ot_incident_recovery import audit, FILES

def write(path, headers, rows):
 with path.open("w",newline="",encoding="utf-8") as f:
  w=csv.DictWriter(f,fieldnames=headers); w.writeheader(); w.writerows(rows)
class AuditTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name); self.paths={}
  for k,(name,_) in FILES.items(): self.paths[k]=self.root/name
  for k,(name,_) in FILES.items():
   write(self.paths[k], ["id"], [{"id":"TBD"}])
 def tearDown(self): self.tmp.cleanup()
 def test_missing_headers_rejected(self):
  r=audit(self.paths); self.assertFalse(r["ok"]); self.assertTrue(r["errors"])
 def test_collected_evidence_requires_custody(self):
  h=["evidence_id","incident_id","collected_by","collection_start_utc","original_sha256","original_storage_reference","evidence_status"]
  write(self.paths["evidence"],h,[dict(evidence_id="E1",incident_id="I1",evidence_status="collected")])
  r=audit(self.paths); self.assertIn("COLLECTED_EVIDENCE_MISSING_CUSTODY_FIELDS",{e["code"] for e in r["errors"]})
 def test_restored_backup_requires_functional_test(self):
  h=["backup_id","asset_id","content_sha256","backup_location_reference","restore_test_id","restore_integrity_result","functional_integrity_test_result","backup_status"]
  write(self.paths["backups"],h,[dict(backup_id="B1",asset_id="A",content_sha256="abc",backup_location_reference="vault://ref",restore_test_id="T1",restore_integrity_result="pass",functional_integrity_test_result="not_run",backup_status="restored")])
  r=audit(self.paths); self.assertIn("RESTORED_BACKUP_MISSING_FUNCTIONAL_RESTORE_TEST",{e["code"] for e in r["errors"]})
 def test_release_requires_independent_safety_gates(self):
  h=["recovery_id","incident_id","affected_srs_ids","program_hash_or_signature_verified","parameter_mapping_verified","functional_safety_approved_by","independent_reviewer","release_status","validation_status","hardware_identity_verified","firmware_verified","safety_communication_verified","network_policy_verified","identity_access_verified"]
  row={k:"yes" for k in h}; row.update(recovery_id="R1",incident_id="I1",release_status="released",validation_status="pass",functional_safety_approved_by="FS",independent_reviewer="IR")
  write(self.paths["requalification"],h,[row])
  r=audit(self.paths); self.assertNotIn("RELEASE_GATE_INCOMPLETE",{e["code"] for e in r["errors"]})
  row["program_hash_or_signature_verified"]="no"; write(self.paths["requalification"],h,[row])
  r=audit(self.paths); self.assertIn("RELEASE_GATE_INCOMPLETE",{e["code"] for e in r["errors"]})
 def test_placeholder_records_are_warnings_not_pass(self):
  r=audit(self.paths); self.assertTrue(r["warnings"])
if __name__=="__main__": unittest.main(verbosity=2)
