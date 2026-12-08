import unittest
from robot_ot_production_readiness import REQUIRED_GATES,build_demo,evaluate_gate_set,measure_recovery

class ProductionReadinessTests(unittest.TestCase):
    def scenario(self):
        return {"outage_started_at":"2026-12-08T10:00:00Z","latest_recoverable_event_at":"2026-12-08T09:59:45Z",
         "service_restored_at":"2026-12-08T10:08:00Z","steady_state_at":"2026-12-08T10:28:00Z",
         "target_rpo_seconds":60,"target_rto_seconds":900,"target_backlog_drain_seconds":1800,
         "recovery_service_eps":240,"continuing_ingress_eps":140}
    def test_rpo_rto_and_backlog_drain_are_distinct(self):
        r=measure_recovery(self.scenario())
        self.assertEqual(r["actual_rpo_seconds"],15);self.assertEqual(r["actual_rto_seconds"],480)
        self.assertEqual(r["actual_backlog_drain_seconds"],1200)
        self.assertTrue(r["recovery_objectives_met"])
    def test_no_timezone_is_rejected(self):
        x=self.scenario();x["outage_started_at"]="2026-12-08T10:00:00"
        with self.assertRaises(ValueError):measure_recovery(x)
    def test_recoverable_event_after_outage_is_rejected(self):
        x=self.scenario();x["latest_recoverable_event_at"]="2026-12-08T10:00:05Z"
        with self.assertRaises(ValueError):measure_recovery(x)
    def test_zero_or_negative_net_drain_is_rejected_from_convergence(self):
        x=self.scenario();x["recovery_service_eps"]=100;x["continuing_ingress_eps"]=100
        self.assertFalse(measure_recovery(x)["backlog_drain_feasible"])
        self.assertFalse(measure_recovery(x)["recovery_objectives_met"])
    def test_integrity_gaps_break_recovery_objective(self):
        x=self.scenario();x["sequence_gap_count"]=1
        r=measure_recovery(x)
        self.assertFalse(r["data_integrity_checks_clean"]);self.assertFalse(r["recovery_objectives_met"])
    def test_missing_required_gate_is_no_go(self):
        d=build_demo()["gate_examples"]
        self.assertEqual(d["missing_gate"]["decision"],"NO_GO")
    def test_critical_gate_cannot_be_waived(self):
        d=build_demo()["gate_examples"]
        self.assertEqual(d["critical_waiver"]["decision"],"NO_GO")
    def test_noncritical_waiver_produces_conditional_go(self):
        d=build_demo()["gate_examples"]
        self.assertEqual(d["noncritical_waiver"]["decision"],"CONDITIONAL_GO")
    def test_all_pass_gate_set_is_only_predicate_not_release_authority(self):
        d=build_demo()
        self.assertEqual(d["gate_examples"]["all_pass"]["decision"],"GO")
        self.assertFalse(d["production_release_authorized"])
    def test_gate_pass_requires_evidence_owner_and_approver(self):
        d=build_demo();g=d["gate_examples"]["all_pass"]["passed_gate_ids"]
        gates=[]
        for gid,title in REQUIRED_GATES.items():
            gates.append({"gate_id":gid,"status":"PASS","evidence_reference":"evidence","owner_role":"owner","approver":"approver"})
        gates[0].pop("evidence_reference")
        self.assertEqual(evaluate_gate_set(gates)["decision"],"NO_GO")
    def test_optional_waiver_requires_expiry_and_approver(self):
        gates=[]
        for gid in REQUIRED_GATES:
            gates.append({"gate_id":gid,"status":"PASS","evidence_reference":"evidence","owner_role":"owner","approver":"approver"})
        gates.append({"gate_id":"G17","status":"WAIVED","risk_reference":"RISK-1","risk_expiry_date":"2026-12-31","approver":"approver"})
        self.assertEqual(evaluate_gate_set(gates)["decision"],"CONDITIONAL_GO")
        gates[-1].pop("risk_expiry_date")
        self.assertEqual(evaluate_gate_set(gates)["decision"],"NO_GO")
    def test_duplicate_side_effects_fail_data_integrity_gate(self):
        x=self.scenario();x["duplicate_side_effect_count"]=1
        r=measure_recovery(x)
        self.assertFalse(r["data_integrity_checks_clean"])
        self.assertFalse(r["recovery_objectives_met"])

if __name__=="__main__":unittest.main()
