#!/usr/bin/env python3
"""Offline governance audit for robot OT monitoring platform architecture and deployment."""
import argparse
import csv
import json
from pathlib import Path

SCHEMAS={
 "selection":["selection_id","capability_domain","requirement_id","criterion_name","weight_percent","priority_class","option_id","option_name","score_0_to_5","must_pass","pass_status","evidence_reference","assessor","status"],
 "flows":["flow_id","source_zone","source_component","destination_zone","destination_component","initiator","direction","protocol","port_or_service","data_classification","purpose","auth_method","encryption","allowed_source_scope","allowed_destination_scope","read_only","one_way_or_outbound_only","rate_limit_reference","safety_realtime_assessment","firewall_rule_reference","approval_reference","expiry_utc","status"],
 "endpoints":["endpoint_id","component","system_name","asset_scope","protocol","endpoint_reference","adapter","access_mode","operation_whitelist","identity_reference","certificate_trust_reference","tls_or_secure_channel","credential_vault_reference","vendor_support_reference","sampling_or_subscription_policy","timeout_retry_policy","buffer_policy","health_check","owner","change_approval","safety_impact_assessment","status"],
 "sizing":["sizing_id","component","site_scope","average_eps","peak_eps","average_payload_bytes","protocol_overhead_factor","retention_days","storage_overhead_factor","replication_factor","storage_utilization_target_percent","outage_tolerance_hours","buffer_headroom_factor","measured_raw_ingest_gb_per_day","required_storage_gb","required_buffer_gb","peak_bandwidth_mbps","source_of_measurements","benchmark_environment","owner","status"],
 "deployment":["deployment_id","site_scope","environment","component","version","replica_or_ha_design","zone_and_firewall_approval","identity_and_secret_management","tls_and_cert_rotation","least_privilege_review","backup_policy","restore_test_evidence","rto_target","rpo_target","buffer_and_replay_test","duplicate_dedup_test","time_sync_validation","capacity_load_test","vulnerability_review","logging_and_audit","retention_policy","rollback_plan","safety_realtime_approval","owner","approver","go_live_decision","status"],
 "tests":["test_id","deployment_id","test_category","scope","preconditions","procedure_reference","expected_result","actual_result","test_result","evidence_reference","owner","witness","approval_reference","defect_or_exception_id","retest_reference","run_date_utc","critical_gate","status"],
 "adrs":["adr_id","title","decision_date","site_scope","decision_status","drivers","option_considered","selected_option","decision_rationale","consequences","security_implications","availability_implications","safety_realtime_implications","data_governance_implications","capacity_basis","validation_plan","approver","review_due","status"]
}
PLACEHOLDERS={"","TBD","planned","not_run","not_assessed","unknown","N/A","n/a"}
ACTIVE={"approved","active","selected","go_live"}
def read(path,kind):
 with Path(path).open(encoding="utf-8-sig",newline="") as f:
  rd=csv.DictReader(f); headers=rd.fieldnames or []; rows=list(rd)
 return rows,["MISSING_COLUMN:"+x for x in SCHEMAS[kind] if x not in headers]
def v(r,k):return (r.get(k) or "").strip()
def num(r,k):
 try:return float(v(r,k))
 except (TypeError,ValueError):return None
def audit_selection(path):
 rows,errors=read(path,"selection"); warnings=[]; keys=set(); groups={}
 for n,r in enumerate(rows,2):
  key=(v(r,"selection_id"),v(r,"option_id"),v(r,"requirement_id"))
  if all(x not in PLACEHOLDERS for x in key):
   if key in keys:errors.append(f"ROW_{n}_DUPLICATE_SELECTION_KEY")
   keys.add(key)
  weight=num(r,"weight_percent");score=num(r,"score_0_to_5")
  if weight is not None and weight<0:errors.append(f"ROW_{n}_NEGATIVE_WEIGHT")
  if score is not None and not 0<=score<=5:errors.append(f"ROW_{n}_SCORE_OUT_OF_RANGE")
  if v(r,"status") in {"selected","approved"}:
   if any(v(r,k) in PLACEHOLDERS for k in ("requirement_id","criterion_name","option_id","evidence_reference","assessor")):
    errors.append(f"ROW_{n}_SELECTED_OPTION_MISSING_EVIDENCE")
   if v(r,"must_pass")=="yes" and v(r,"pass_status")!="pass":
    errors.append(f"ROW_{n}_SELECTED_OPTION_FAILED_MANDATORY_GATE")
   if score is None or weight is None:errors.append(f"ROW_{n}_SELECTED_OPTION_MISSING_SCORE_OR_WEIGHT")
 return {"file":str(path),"kind":"selection","rows":len(rows),"ok":not errors,"errors":errors,"warnings":warnings}
def audit_flows(path):
 rows,errors=read(path,"flows");warnings=[]
 for n,r in enumerate(rows,2):
  if v(r,"status") in ACTIVE:
   fields=("source_zone","source_component","destination_zone","destination_component","initiator","direction","protocol","port_or_service","purpose","auth_method","encryption","allowed_source_scope","allowed_destination_scope","firewall_rule_reference","approval_reference")
   if any(v(r,k) in PLACEHOLDERS for k in fields):errors.append(f"ROW_{n}_ACTIVE_FLOW_MISSING_BOUNDARY_OR_APPROVAL")
   if v(r,"safety_realtime_assessment") not in {"pass","approved","not_applicable_approved"}:errors.append(f"ROW_{n}_ACTIVE_FLOW_SAFETY_REVIEW_MISSING")
   src=v(r,"source_zone").lower();dst=v(r,"destination_zone").lower()
   if ("enterprise" in src or "corporate" in src or src=="it") and ("control" in dst or "cell" in dst or "safety" in dst):
    errors.append(f"ROW_{n}_DIRECT_ENTERPRISE_TO_CONTROL_FLOW_PROHIBITED")
   if v(r,"read_only") not in {"yes","true"} and v(r,"status") in ACTIVE:
    errors.append(f"ROW_{n}_MONITORING_FLOW_NOT_READ_ONLY")
 return {"file":str(path),"kind":"flows","rows":len(rows),"ok":not errors,"errors":errors,"warnings":warnings}
def audit_endpoints(path):
 rows,errors=read(path,"endpoints");warnings=[]
 for n,r in enumerate(rows,2):
  if v(r,"status") in ACTIVE:
   fields=("component","system_name","asset_scope","protocol","endpoint_reference","adapter","identity_reference","certificate_trust_reference","tls_or_secure_channel","credential_vault_reference","vendor_support_reference","sampling_or_subscription_policy","timeout_retry_policy","buffer_policy","health_check","owner")
   if any(v(r,k) in PLACEHOLDERS for k in fields):errors.append(f"ROW_{n}_ACTIVE_ENDPOINT_MISSING_INTEGRATION_GOVERNANCE")
   if v(r,"safety_impact_assessment") not in {"pass","approved","not_applicable_approved"}:errors.append(f"ROW_{n}_ACTIVE_ENDPOINT_SAFETY_REVIEW_MISSING")
   if v(r,"access_mode") not in {"read_only","passive","export_only"} and v(r,"change_approval") in PLACEHOLDERS:
    errors.append(f"ROW_{n}_NON_READ_ONLY_ENDPOINT_MISSING_EXCEPTION_APPROVAL")
   if v(r,"credential_vault_reference").lower().startswith(("password=","token=","bearer ","-----begin")):
    errors.append(f"ROW_{n}_PLAINTEXT_SECRET_IN_ENDPOINT_REFERENCE")
 return {"file":str(path),"kind":"endpoints","rows":len(rows),"ok":not errors,"errors":errors,"warnings":warnings}
def expected_capacity(r):
 avg=num(r,"average_eps"); peak=num(r,"peak_eps"); payload=num(r,"average_payload_bytes")
 overhead=num(r,"protocol_overhead_factor"); retention=num(r,"retention_days"); storage_factor=num(r,"storage_overhead_factor")
 replication=num(r,"replication_factor"); utilization=num(r,"storage_utilization_target_percent")
 outage=num(r,"outage_tolerance_hours"); headroom=num(r,"buffer_headroom_factor")
 if any(x is None for x in (avg,peak,payload,overhead,retention,storage_factor,replication,utilization,outage,headroom)):return None
 if avg<0 or peak<avg or payload<=0 or overhead<=0 or retention<=0 or storage_factor<=0 or replication<1 or not 0<utilization<100 or outage<0 or headroom<=0:return None
 daily=avg*payload*86400/1e9
 storage=daily*retention*storage_factor*replication/(utilization/100)
 buffer=avg*payload*outage*3600*headroom/1e9
 bandwidth=peak*payload*8*overhead/1e6
 return daily,storage,buffer,bandwidth
def audit_sizing(path):
 rows,errors=read(path,"sizing");warnings=[]
 for n,r in enumerate(rows,2):
  if v(r,"status") in {"sized","approved"}:
   calc=expected_capacity(r)
   if calc is None:errors.append(f"ROW_{n}_SIZING_INPUTS_INVALID_OR_INCOMPLETE");continue
   fields=("source_of_measurements","benchmark_environment","owner")
   if any(v(r,k) in PLACEHOLDERS for k in fields):errors.append(f"ROW_{n}_SIZING_MISSING_MEASUREMENT_PROVENANCE")
   names=("measured_raw_ingest_gb_per_day","required_storage_gb","required_buffer_gb","peak_bandwidth_mbps")
   for key,expected in zip(names,calc):
    actual=num(r,key)
    if actual is None or abs(actual-expected)>max(0.01,abs(expected)*0.02):
     errors.append(f"ROW_{n}_SIZING_VALUE_MISMATCH_{key.upper()}")
 return {"file":str(path),"kind":"sizing","rows":len(rows),"ok":not errors,"errors":errors,"warnings":warnings}
def audit_tests(path):
 rows,errors=read(path,"tests");warnings=[]; by_deployment={}
 for n,r in enumerate(rows,2):
  did=v(r,"deployment_id")
  if did:by_deployment.setdefault(did,[]).append(r)
  if v(r,"test_result")=="passed" and any(v(r,k) in PLACEHOLDERS for k in ("evidence_reference","owner","approval_reference","run_date_utc")):
   errors.append(f"ROW_{n}_PASSED_TEST_MISSING_EVIDENCE_OR_APPROVAL")
  if v(r,"critical_gate")=="yes" and v(r,"test_result")=="failed" and v(r,"status") in {"closed","accepted"}:
   errors.append(f"ROW_{n}_FAILED_CRITICAL_TEST_MISMARKED_CLOSED")
 return {"file":str(path),"kind":"tests","rows":len(rows),"ok":not errors,"errors":errors,"warnings":warnings,"by_deployment":by_deployment}
def audit_deployments(path,tests):
 rows,errors=read(path,"deployment");warnings=[]
 passed_tests=set()
 for did,test_rows in tests.items():
  if test_rows and all(v(x,"test_result")=="passed" for x in test_rows if v(x,"critical_gate")=="yes") and any(v(x,"critical_gate")=="yes" for x in test_rows):
   passed_tests.add(did)
 for n,r in enumerate(rows,2):
  did=v(r,"deployment_id")
  if v(r,"go_live_decision")=="approved":
   required=("site_scope","environment","component","version","replica_or_ha_design","zone_and_firewall_approval","identity_and_secret_management","tls_and_cert_rotation","least_privilege_review","backup_policy","restore_test_evidence","rto_target","rpo_target","buffer_and_replay_test","duplicate_dedup_test","time_sync_validation","capacity_load_test","vulnerability_review","logging_and_audit","retention_policy","rollback_plan","owner","approver")
   if any(v(r,k) in PLACEHOLDERS for k in required):errors.append(f"ROW_{n}_GO_LIVE_MISSING_READINESS_EVIDENCE")
   gates=("zone_and_firewall_approval","identity_and_secret_management","tls_and_cert_rotation","least_privilege_review","restore_test_evidence","buffer_and_replay_test","duplicate_dedup_test","time_sync_validation","capacity_load_test","vulnerability_review","logging_and_audit","retention_policy","rollback_plan","safety_realtime_approval")
   if any(v(r,k) not in {"yes","pass","approved","verified"} for k in gates):
    errors.append(f"ROW_{n}_GO_LIVE_GATE_NOT_PASSED")
   if did not in passed_tests:errors.append(f"ROW_{n}_GO_LIVE_WITHOUT_PASSED_CRITICAL_TESTS")
 return {"file":str(path),"kind":"deployment","rows":len(rows),"ok":not errors,"errors":errors,"warnings":warnings}
def audit_adrs(path):
 rows,errors=read(path,"adrs");warnings=[]
 for n,r in enumerate(rows,2):
  if v(r,"decision_status")=="approved":
   fields=("title","site_scope","drivers","option_considered","selected_option","decision_rationale","consequences","security_implications","availability_implications","safety_realtime_implications","data_governance_implications","capacity_basis","validation_plan","approver","review_due")
   if any(v(r,k) in PLACEHOLDERS for k in fields):errors.append(f"ROW_{n}_APPROVED_ADR_MISSING_DECISION_BASIS")
 return {"file":str(path),"kind":"adrs","rows":len(rows),"ok":not errors,"errors":errors,"warnings":warnings}
def main():
 p=argparse.ArgumentParser()
 for k in SCHEMAS:p.add_argument("--"+k,required=True,type=Path)
 a=p.parse_args()
 s=audit_selection(a.selection);f=audit_flows(a.flows);e=audit_endpoints(a.endpoints);z=audit_sizing(a.sizing)
 t=audit_tests(a.tests);d=audit_deployments(a.deployment,t["by_deployment"]);adr=audit_adrs(a.adrs)
 results=[s,f,e,z,t,d,adr]
 print(json.dumps({"ok":all(x["ok"] for x in results),"results":[{k:v for k,v in x.items() if k!="by_deployment"} for x in results]},ensure_ascii=False,indent=2))
 raise SystemExit(0 if all(x["ok"] for x in results) else 1)
if __name__=="__main__":main()
