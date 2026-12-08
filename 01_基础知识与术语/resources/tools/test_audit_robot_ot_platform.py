import csv
import tempfile
import unittest
from pathlib import Path
from audit_robot_ot_platform import (
 SCHEMAS,audit_selection,audit_flows,audit_endpoints,audit_sizing,audit_tests,audit_deployments,audit_adrs,expected_capacity
)
class PlatformAuditTests(unittest.TestCase):
 def make(self,k,rows):
  f=tempfile.NamedTemporaryFile("w",encoding="utf-8",newline="",suffix=".csv",delete=False)
  self.addCleanup(lambda:Path(f.name).unlink(missing_ok=True))
  w=csv.DictWriter(f,fieldnames=SCHEMAS[k]);w.writeheader();w.writerows(rows);f.close();return Path(f.name)
 def base(self,k):return {x:"TBD" for x in SCHEMAS[k]}
 def test_selected_option_requires_mandatory_gate_and_evidence(self):
  r=self.base("selection");r.update(selection_id="S1",option_id="O1",requirement_id="R1",status="selected",must_pass="yes",pass_status="fail",score_0_to_5="4",weight_percent="10")
  e=audit_selection(self.make("selection",[r]))["errors"]
  self.assertIn("ROW_2_SELECTED_OPTION_FAILED_MANDATORY_GATE",e)
  self.assertIn("ROW_2_SELECTED_OPTION_MISSING_EVIDENCE",e)
 def test_score_range_is_bounded(self):
  r=self.base("selection");r.update(score_0_to_5="6")
  self.assertIn("ROW_2_SCORE_OUT_OF_RANGE",audit_selection(self.make("selection",[r]))["errors"])
 def test_direct_enterprise_to_control_flow_rejected(self):
  r=self.base("flows");r.update(flow_id="F1",source_zone="enterprise",destination_zone="control-cell",status="approved",read_only="yes",safety_realtime_assessment="pass")
  self.assertIn("ROW_2_DIRECT_ENTERPRISE_TO_CONTROL_FLOW_PROHIBITED",audit_flows(self.make("flows",[r]))["errors"])
 def test_active_flow_requires_security_and_safety_approval(self):
  r=self.base("flows");r.update(flow_id="F1",status="active",read_only="yes")
  e=audit_flows(self.make("flows",[r]))["errors"]
  self.assertIn("ROW_2_ACTIVE_FLOW_MISSING_BOUNDARY_OR_APPROVAL",e)
  self.assertIn("ROW_2_ACTIVE_FLOW_SAFETY_REVIEW_MISSING",e)
 def test_active_endpoint_needs_read_only_or_exception(self):
  r=self.base("endpoints");r.update(endpoint_id="E1",status="active",access_mode="read_write",credential_vault_reference="vault://x",safety_impact_assessment="pass")
  self.assertIn("ROW_2_NON_READ_ONLY_ENDPOINT_MISSING_EXCEPTION_APPROVAL",audit_endpoints(self.make("endpoints",[r]))["errors"])
 def test_active_endpoint_requires_trust_and_vendor_support(self):
  r=self.base("endpoints");r.update(endpoint_id="E1",status="active",access_mode="read_only")
  self.assertIn("ROW_2_ACTIVE_ENDPOINT_MISSING_INTEGRATION_GOVERNANCE",audit_endpoints(self.make("endpoints",[r]))["errors"])
 def test_capacity_formula(self):
  r=self.base("sizing");r.update(average_eps="100",peak_eps="200",average_payload_bytes="1000",protocol_overhead_factor="1.2",retention_days="30",storage_overhead_factor="1.5",replication_factor="2",storage_utilization_target_percent="70",outage_tolerance_hours="4",buffer_headroom_factor="1.25")
  expected=expected_capacity(r)
  self.assertAlmostEqual(expected[0],8.64)
  self.assertAlmostEqual(expected[1],1110.8571428571)
  self.assertAlmostEqual(expected[2],1.8)
  self.assertAlmostEqual(expected[3],1.92)
 def test_sized_capacity_rejects_invalid_utilization(self):
  r=self.base("sizing");r.update(status="sized",storage_utilization_target_percent="100")
  self.assertIn("ROW_2_SIZING_INPUTS_INVALID_OR_INCOMPLETE",audit_sizing(self.make("sizing",[r]))["errors"])
 def test_sized_capacity_values_must_match_formula(self):
  r=self.base("sizing");r.update(status="sized",average_eps="100",peak_eps="200",average_payload_bytes="1000",protocol_overhead_factor="1.2",retention_days="30",storage_overhead_factor="1.5",replication_factor="2",storage_utilization_target_percent="70",outage_tolerance_hours="4",buffer_headroom_factor="1.25",measured_raw_ingest_gb_per_day="8.64",required_storage_gb="1",required_buffer_gb="1.8",peak_bandwidth_mbps="1.92",source_of_measurements="load test",benchmark_environment="lab",owner="owner")
  self.assertIn("ROW_2_SIZING_VALUE_MISMATCH_REQUIRED_STORAGE_GB",audit_sizing(self.make("sizing",[r]))["errors"])
 def test_passed_test_requires_evidence(self):
  r=self.base("tests");r.update(test_id="T1",test_result="passed")
  self.assertIn("ROW_2_PASSED_TEST_MISSING_EVIDENCE_OR_APPROVAL",audit_tests(self.make("tests",[r]))["errors"])
 def test_approved_go_live_requires_readiness_and_critical_tests(self):
  r=self.base("deployment");r.update(deployment_id="D1",go_live_decision="approved")
  t=audit_tests(self.make("tests",[]))["by_deployment"]
  e=audit_deployments(self.make("deployment",[r]),t)["errors"]
  self.assertIn("ROW_2_GO_LIVE_MISSING_READINESS_EVIDENCE",e)
  self.assertIn("ROW_2_GO_LIVE_WITHOUT_PASSED_CRITICAL_TESTS",e)
 def test_approved_adr_requires_decision_basis(self):
  r=self.base("adrs");r.update(adr_id="ADR1",decision_status="approved")
  self.assertIn("ROW_2_APPROVED_ADR_MISSING_DECISION_BASIS",audit_adrs(self.make("adrs",[r]))["errors"])
 def test_schema_headers_detected(self):
  p=self.make("selection",[self.base("selection")])
  with p.open("w",encoding="utf-8",newline="") as f:f.write("wrong\nx\n")
  self.assertIn("MISSING_COLUMN:selection_id",audit_selection(p)["errors"])
if __name__=="__main__":unittest.main()
