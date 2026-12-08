import tempfile,unittest
from pathlib import Path
from robot_ot_storage_operations import build_demo
from audit_robot_ot_storage_operations import audit,CAPACITY,RETENTION,EVIDENCE,CHECKLIST

class StorageOperationsAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.paths=[]
        for name,cols in (("capacity",CAPACITY),("retention",RETENTION),("evidence",EVIDENCE),("checklist",CHECKLIST)):
            p=self.root/(name+".csv");p.write_text(",".join(cols)+"\n",encoding="utf-8");self.paths.append(p)
        self.alerts=self.root/"alerts.yaml";self.alerts.write_text("\n".join([
          "alert: RobotOTStorageFilesystemLow","alert: RobotOTStorageInodesLow","alert: RobotOTQueueUsageHigh",
          "alert: RobotOTQueueEnqueueFailures","alert: RobotOTStorageWriteErrors","alert: RobotOTWALCheckpointBacklog",
          "alert: RobotOTOldestPendingEventTooOld","alert: RobotOTBackupStale","alert: RobotOTQueueDrainInfeasible"]),encoding="utf-8")
        self.report=build_demo()
    def run_audit(self,report=None):return audit(report or self.report,*self.paths,self.alerts)
    def test_demo_audit_passes(self):
        self.assertTrue(self.run_audit()["ok"])
    def test_non_synthetic_report_rejected(self):
        x=dict(self.report);x["data_origin"]="FIELD"
        self.assertIn("synthetic_scope",self.run_audit(x)["errors"])
    def test_blocking_producer_rejected(self):
        x=dict(self.report);x["producer_blocking_count"]=1
        self.assertIn("no_producer_blocking",self.run_audit(x)["errors"])
    def test_retention_must_preserve_holds(self):
        x=dict(self.report);x["retention"]=dict(x["retention"],preserved_legal_hold_count=0)
        self.assertIn("retention_preserves_unacked_and_hold",self.run_audit(x)["errors"])
    def test_alert_rule_missing_is_rejected(self):
        self.alerts.write_text("alert: RobotOTStorageFilesystemLow",encoding="utf-8")
        self.assertIn("all_alert_rule_names_present",self.run_audit()["errors"])

if __name__=="__main__":unittest.main()
