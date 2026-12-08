import tempfile,unittest
from pathlib import Path
from robot_ot_production_readiness import build_demo
from audit_robot_ot_production_readiness import audit,GATES,DRILLS,HANDOVER,METRICS,RISKS

class ProductionReadinessAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.paths=[]
        for name,columns in (("g",GATES),("d",DRILLS),("h",HANDOVER),("m",METRICS),("r",RISKS)):
            p=self.root/(name+".csv");p.write_text(",".join(columns)+"\n",encoding="utf-8");self.paths.append(p)
        self.report=build_demo()
    def check(self,report=None):return audit(report or self.report,*self.paths)
    def test_demo_audit_passes(self):
        r=self.check();self.assertTrue(r["ok"]);self.assertEqual(r["errors"],[])
    def test_production_claim_from_synthetic_evidence_rejected(self):
        x=dict(self.report);x["production_release_authorized"]=True
        self.assertIn("no_production_release_authority",self.check(x)["errors"])
    def test_nonzero_loss_breaks_recovery_metric_gate(self):
        x=dict(self.report);x["recovery_metrics"]=dict(x["recovery_metrics"],recovery_objectives_met=False)
        self.assertIn("synthetic_recovery_targets_met",self.check(x)["errors"])
    def test_missing_template_field_rejected(self):
        self.paths[0].write_text("gate_id,status\n",encoding="utf-8")
        self.assertIn("template_schemas",self.check()["errors"])
    def test_critical_waiver_cannot_be_misrepresented_as_conditional(self):
        x=dict(self.report);x["gate_examples"]=dict(x["gate_examples"],critical_waiver=dict(x["gate_examples"]["critical_waiver"],decision="CONDITIONAL_GO"))
        self.assertIn("critical_waiver_blocks_release",self.check(x)["errors"])

if __name__=="__main__":unittest.main()
