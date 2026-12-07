import csv,tempfile,unittest
from pathlib import Path
from argparse import Namespace
from audit_robot_ot_security_validation import audit
HEADERS={
"plan":"test_plan_id,environment,scope_asset_ids,test_type,authorization_id,ot_owner,safety_observer,test_lead,rollback_owner,abort_criteria,rollback_plan,status,approval_status,maintenance_window_start,maintenance_window_end",
"firewall":"test_case_id,rule_id,source_zone,destination_zone,protocol,expected_result,actual_result,test_method,environment,result,status,authorization_id,change_ticket,window_id,reviewer,traffic_capture_ref,firewall_log_ref,control_impact_observed,rollback_required",
"faults":"fault_test_id,fault_scenario,environment,method_class,production_authorized,expected_degraded_behavior,expected_safe_state,abort_criteria,rollback_plan,status,result,authorization_id,safety_analysis_ref,maintenance_window,backup_reference,baseline_reference,evidence_ref,reviewer",
"criteria":"acceptance_id,failure_condition,requirement_source,expected_control_behavior,safe_state_definition,measurement_method,pass_fail_rule,status,servo_cycle_limit_source,latency_jitter_limit_source,packet_loss_limit_source,wkc_limit_source,dc_limit_source,watchdog_limit_source,fsoe_limit_source,recovery_time_limit_source,independent_reviewer",
"recovery":"release_id,test_plan_id,rollback_executed,rollback_result,safety_function_check,independent_review,safety_approval,ot_owner_approval,release_decision,status,asset_integrity_check,firmware_program_parameter_check,network_path_check,servo_function_check,operator_visibility_check,alarm_log_check,evidence_manifest_ref"}
def make_row(header,**kw):
    d={k:"TBD" for k in header.split(",")}; d.update(kw); return d
class AuditTests(unittest.TestCase):
    def run_audit(self,overrides=None):
        overrides=overrides or {}; td=tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup); paths={}
        for name,header in HEADERS.items():
            p=Path(td.name)/(name+".csv"); paths[name]=str(p)
            with p.open("w",newline="",encoding="utf-8") as f:
                w=csv.DictWriter(f,fieldnames=header.split(",")); w.writeheader(); w.writerows(overrides.get(name,[make_row(header)]))
        return audit(Namespace(**paths))
    def test_placeholder_templates_are_warnings_not_errors(self):
        r=self.run_audit(); self.assertTrue(r["ok"]); self.assertTrue(r["warnings"])
    def test_approved_plan_requires_safety_observer(self):
        p=make_row(HEADERS["plan"],status="approved",approval_status="approved",authorization_id="AUTH",ot_owner="OT",test_lead="TL",rollback_owner="RB",maintenance_window_start="1",maintenance_window_end="2",abort_criteria="C",rollback_plan="R")
        self.assertTrue(any("AUTHORIZATION_GATE_MISSING:safety_observer" in e for e in self.run_audit({"plan":[p]})["errors"]))
    def test_live_active_fault_requires_authorization(self):
        f=make_row(HEADERS["faults"],environment="production",method_class="active",production_authorized="false")
        self.assertTrue(any("LIVE_ACTIVE_FAULT_INJECTION_NOT_AUTHORIZED" in e for e in self.run_audit({"faults":[f]})["errors"]))
    def test_authorized_live_fault_requires_safety_analysis(self):
        f=make_row(HEADERS["faults"],environment="field",method_class="network_disruption",production_authorized="yes",authorization_id="A",maintenance_window="W",abort_criteria="C",rollback_plan="R")
        self.assertTrue(any("LIVE_FAULT_GATE_MISSING:safety_analysis_ref" in e for e in self.run_audit({"faults":[f]})["errors"]))
    def test_executed_firewall_case_requires_evidence(self):
        f=make_row(HEADERS["firewall"],result="pass",authorization_id="A",change_ticket="C",window_id="W",reviewer="R",traffic_capture_ref="P")
        self.assertTrue(any("EXECUTED_TEST_EVIDENCE_MISSING:firewall_log_ref" in e for e in self.run_audit({"firewall":[f]})["errors"]))
    def test_unexpected_allow_on_deny_rule_fails(self):
        f=make_row(HEADERS["firewall"],expected_result="deny",actual_result="allow")
        self.assertTrue(any("UNAUTHORIZED_FLOW_ALLOWED" in e for e in self.run_audit({"firewall":[f]})["errors"]))
    def test_control_impact_requires_rollback_flag(self):
        f=make_row(HEADERS["firewall"],result="pass",control_impact_observed="yes",rollback_required="no")
        self.assertTrue(any("CONTROL_IMPACT_WITHOUT_ROLLBACK_FLAG" in e for e in self.run_audit({"firewall":[f]})["errors"]))
    def test_accepted_criteria_requires_threshold_sources(self):
        c=make_row(HEADERS["criteria"],status="accepted",independent_reviewer="R")
        self.assertTrue(any("ACCEPTED_WITHOUT_DERIVED_LIMIT_SOURCES" in e for e in self.run_audit({"criteria":[c]})["errors"]))
    def test_release_requires_safety_approval(self):
        q=make_row(HEADERS["recovery"],release_decision="release",rollback_result="pass",asset_integrity_check="pass",firmware_program_parameter_check="pass",network_path_check="pass",servo_function_check="pass",safety_function_check="pass",operator_visibility_check="pass",alarm_log_check="pass",independent_review="R",safety_approval="pending",ot_owner_approval="approved",evidence_manifest_ref="E")
        self.assertTrue(any("SAFETY_APPROVAL_NOT_GRANTED" in e for e in self.run_audit({"recovery":[q]})["errors"]))
    def test_rollback_failure_blocks_release(self):
        q=make_row(HEADERS["recovery"],release_decision="release",rollback_executed="yes",rollback_result="fail",asset_integrity_check="pass",firmware_program_parameter_check="pass",network_path_check="pass",servo_function_check="pass",safety_function_check="pass",operator_visibility_check="pass",alarm_log_check="pass",independent_review="R",safety_approval="approved",ot_owner_approval="approved",evidence_manifest_ref="E")
        self.assertTrue(any("ROLLBACK_NOT_PASSED" in e for e in self.run_audit({"recovery":[q]})["errors"]))
    def test_planned_acceptance_is_not_auto_pass(self):
        c=make_row(HEADERS["criteria"],status="planned"); self.assertTrue(self.run_audit({"criteria":[c]})["ok"])
if __name__=="__main__": unittest.main()
