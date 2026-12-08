import json, tempfile, unittest
from pathlib import Path
from audit_robot_ot_storage_resilience import EVIDENCE_COLUMNS, FAULT_COLUMNS, audit
from robot_ot_storage_resilience import run_demo

class StorageResilienceAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name)
        self.e=self.root/"e.csv"; self.f=self.root/"f.csv"
        self.e.write_text(",".join(EVIDENCE_COLUMNS)+"\n",encoding="utf-8")
        self.f.write_text(",".join(FAULT_COLUMNS)+"\n",encoding="utf-8")
        self.report=run_demo(self.root/"report.json")
    def test_valid_report_and_templates_pass(self):
        r=audit(self.report,self.e,self.f); self.assertTrue(r["ok"]); self.assertEqual(r["errors"],[])
    def test_production_provenance_is_rejected(self):
        x=dict(self.report); x["data_origin"]="PRODUCTION"
        self.assertIn("synthetic_provenance",audit(x,self.e,self.f)["errors"])
    def test_host_disk_fill_flag_is_rejected(self):
        x=dict(self.report); x["host_disk_fill_attempted"]=True
        self.assertIn("no_host_disk_fill",audit(x,self.e,self.f)["errors"])
    def test_invalid_restore_is_rejected(self):
        x=json.loads(json.dumps(self.report)); x["backup_corruption_restore"]["restore_matches_backup"]=False
        self.assertIn("backup_unchanged_and_restore_valid",audit(x,self.e,self.f)["errors"])
    def test_missing_template_column_is_rejected(self):
        self.e.write_text("run_id,task_id\n",encoding="utf-8")
        self.assertIn("evidence_template_schema",audit(self.report,self.e,self.f)["errors"])

if __name__=="__main__": unittest.main()
