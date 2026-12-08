import csv
import tempfile
import unittest
from pathlib import Path
from audit_robot_ot_continuous_monitoring import SCHEMAS,audit_sources,audit_runs,audit_quality,audit_trends,audit_anomalies,audit_actions
class ContinuousMonitoringAuditTests(unittest.TestCase):
 def make(self,k,records):
  f=tempfile.NamedTemporaryFile("w",encoding="utf-8",newline="",suffix=".csv",delete=False)
  self.addCleanup(lambda:Path(f.name).unlink(missing_ok=True))
  w=csv.DictWriter(f,fieldnames=SCHEMAS[k]);w.writeheader();w.writerows(records);f.close();return Path(f.name)
 def base(self,k):return {x:"TBD" for x in SCHEMAS[k]}
 def test_active_source_requires_safety_and_authorization(self):
  r=self.base("sources");r.update(source_id="S1",status="active",no_secret_material="yes")
  e=audit_sources(self.make("sources",[r]))["result"]["errors"]
  self.assertTrue(any("ACTIVE_SOURCE_SAFETY_IMPACT_NOT_APPROVED" in x for x in e))
  self.assertTrue(any("ACTIVE_SOURCE_MISSING_GOVERNANCE" in x for x in e))
 def test_active_source_rejects_secret_material(self):
  r=self.base("sources");r.update(source_id="S1",status="active",metric_id="M1",asset_scope="cell-A",data_owner="owner",source_type="api",source_endpoint_reference="vaulted-endpoint",collection_method="read-only API",collection_mode="passive",collection_frequency="daily",authorization_reference="AUTH-1",credential_reference="token=plaintext",no_secret_material="no",failure_behavior="mark_unknown",retention_policy_reference="RET-1",safety_realtime_impact_assessment="pass",vendor_supported="yes")
  e=audit_sources(self.make("sources",[r]))["result"]["errors"]
  self.assertTrue(any("PLAINTEXT_SECRET_PATTERN" in x for x in e))
  self.assertTrue(any("MAY_CONTAIN_SECRET_MATERIAL" in x for x in e))
 def test_complete_run_requires_integrity_and_checksum(self):
  r=self.base("runs");r.update(collection_run_id="R1",source_id="S1",metric_id="M1",scheduled_start_utc="2026-12-08T01:00:00Z",started_utc="2026-12-08T01:01:00Z",completed_utc="2026-12-08T01:02:00Z",source_integrity_status="unknown",run_status="complete",checksum_reference="TBD")
  self.assertTrue(any("MISSING_INTEGRITY_EVIDENCE" in x for x in audit_runs(self.make("runs",[r]),{"S1"})["result"]["errors"]))
 def test_run_completion_cannot_precede_start(self):
  r=self.base("runs");r.update(collection_run_id="R1",source_id="S1",run_status="complete",scheduled_start_utc="2026-12-08T01:00:00Z",started_utc="2026-12-08T02:00:00Z",completed_utc="2026-12-08T01:30:00Z",source_integrity_status="pass",checksum_reference="sha256:abc")
  self.assertIn("ROW_2_COMPLETION_BEFORE_START",audit_runs(self.make("runs",[r]),{"S1"})["result"]["errors"])
 def test_unknown_source_reference_rejected(self):
  r=self.base("runs");r.update(collection_run_id="R1",source_id="MISSING",run_status="partial",scheduled_start_utc="2026-12-08T01:00:00Z",started_utc="2026-12-08T01:01:00Z")
  self.assertIn("ROW_2_UNKNOWN_SOURCE_REFERENCE",audit_runs(self.make("runs",[r]),set())["result"]["errors"])
 def test_accepted_quality_requires_all_gates(self):
  r=self.base("quality");r.update(quality_assessment_id="Q1",collection_run_id="R1",quality_result="accepted",observation_window_start_utc="2026-12-08T00:00:00Z",observation_window_end_utc="2026-12-08T01:00:00Z")
  self.assertTrue(any("ACCEPTED_QUALITY_FAILED" in x for x in audit_quality(self.make("quality",[r]),{"R1"})["result"]["errors"]))
 def test_accepted_quality_rejects_stale_data(self):
  r=self.base("quality");r.update(quality_assessment_id="Q1",collection_run_id="R1",quality_result="accepted",observation_window_start_utc="2026-12-08T00:00:00Z",observation_window_end_utc="2026-12-08T01:00:00Z",completeness_percent="100",minimum_completeness_percent="95",freshness_age_s="900",maximum_freshness_age_s="300",schema_validity_percent="100",minimum_schema_validity_percent="99",reconciliation_percent="100",minimum_reconciliation_percent="99",timestamp_uncertainty_ms="1",maximum_timestamp_uncertainty_ms="10",reviewer="reviewer",evidence_reference="E1")
  self.assertTrue(any("FRESHNESS_AGE_S" in x for x in audit_quality(self.make("quality",[r]),{"R1"})["result"]["errors"]))
 def test_valid_quality_accepted(self):
  r=self.base("quality");r.update(quality_assessment_id="Q1",collection_run_id="R1",quality_result="accepted",observation_window_start_utc="2026-12-08T00:00:00Z",observation_window_end_utc="2026-12-08T01:00:00Z",completeness_percent="99",minimum_completeness_percent="95",freshness_age_s="10",maximum_freshness_age_s="300",schema_validity_percent="100",minimum_schema_validity_percent="99",reconciliation_percent="100",minimum_reconciliation_percent="99",timestamp_uncertainty_ms="1",maximum_timestamp_uncertainty_ms="10",reviewer="reviewer",evidence_reference="E1")
  self.assertTrue(audit_quality(self.make("quality",[r]),{"R1"})["result"]["ok"])
 def test_validated_trend_requires_threshold_provenance(self):
  r=self.base("trends");r.update(status="validated",trend_id="T1",metric_id="M1",scope_id="cell-A",baseline_start_utc="2026-11-01T00:00:00Z",baseline_end_utc="2026-11-07T00:00:00Z",current_start_utc="2026-12-01T00:00:00Z",current_end_utc="2026-12-07T00:00:00Z",trend_method="EWMA",threshold_source="TBD",sample_count="10",model_or_query_version="v1",analyst="analyst")
  self.assertIn("ROW_2_VALIDATED_TREND_MISSING_CONTEXT",audit_trends(self.make("trends",[r]))["errors"])
 def test_material_trend_change_needs_action_reference(self):
  r=self.base("trends");r.update(status="validated",trend_id="T1",metric_id="M1",scope_id="cell-A",baseline_start_utc="2026-11-01T00:00:00Z",baseline_end_utc="2026-11-07T00:00:00Z",current_start_utc="2026-12-01T00:00:00Z",current_end_utc="2026-12-07T00:00:00Z",trend_method="EWMA",expected_direction="stable",materiality_threshold="5",threshold_source="RISK-1",change_detected="yes",confidence="medium",sample_count="10",model_or_query_version="v1",analyst="analyst",action_reference="TBD")
  self.assertIn("ROW_2_MATERIAL_TREND_CHANGE_WITHOUT_ACTION_REFERENCE",audit_trends(self.make("trends",[r]))["errors"])
 def test_high_anomaly_requires_triage_and_evidence(self):
  r=self.base("anomalies");r.update(anomaly_id="A1",severity="high",status="open")
  self.assertTrue(any("HIGH_ANOMALY_MISSING_TRIAGE_OWNER" in x for x in audit_anomalies(self.make("anomalies",[r]))["result"]["errors"]))
 def test_auto_action_requires_safety_approval_and_rollback(self):
  r=self.base("anomalies");r.update(anomaly_id="A1",response_mode="automated_action",safety_realtime_impact="not_assessed")
  e=audit_anomalies(self.make("anomalies",[r]))["result"]["errors"]
  self.assertIn("ROW_2_AUTOMATED_ACTION_WITHOUT_SAFETY_APPROVAL_OR_ROLLBACK",e)
  self.assertIn("ROW_2_AUTOMATED_ACTION_SAFETY_IMPACT_NOT_PASSED",e)
 def test_production_change_requires_safety_review(self):
  r=self.base("actions");r.update(action_id="ACT1",anomaly_id="A1",status="approved",action_type="production_change",approval_reference="APP-1",change_window="MW-1",rollback_plan_reference="RB-1",safety_realtime_review="not_assessed")
  self.assertIn("ROW_2_PRODUCTION_CHANGE_MISSING_APPROVAL_SAFETY_OR_ROLLBACK",audit_actions(self.make("actions",[r]),{"A1"})["result"]["errors"])
 def test_closed_action_requires_independent_retest(self):
  r=self.base("actions");r.update(action_id="ACT1",anomaly_id="A1",status="closed",closure_status="closed")
  self.assertTrue(any("CLOSED_ACTION_MISSING_RETEST_EVIDENCE" in x for x in audit_actions(self.make("actions",[r]),{"A1"})["result"]["errors"]))
 def test_closed_action_with_complete_evidence_passes(self):
  r=self.base("actions");r.update(action_id="ACT1",anomaly_id="A1",status="closed",closure_status="closed",action_owner="owner",risk_owner="risk",acceptance_criteria="pass conditions",execution_evidence="E1",retest_method="independent retest",retest_evidence="E2",independent_reviewer="reviewer",residual_risk_approval="approved",closed_utc="2026-12-08T02:00:00Z")
  self.assertTrue(audit_actions(self.make("actions",[r]),{"A1"})["result"]["ok"])
if __name__=="__main__":unittest.main()
