#!/usr/bin/env python3
"""Offline governance audit for robot OT continuous metric monitoring."""
import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

SCHEMAS = {
 "sources":["source_id","metric_id","asset_scope","data_owner","source_type","source_endpoint_reference","collection_method","collection_mode","collection_frequency","collection_window","expected_latency_s","safety_realtime_impact_assessment","vendor_supported","authorization_reference","credential_reference","no_secret_material","failure_behavior","change_control_reference","retention_policy_reference","status"],
 "runs":["collection_run_id","source_id","metric_id","scheduled_start_utc","started_utc","completed_utc","collector_id","expected_record_count","received_record_count","rejected_record_count","duplicate_record_count","late_record_count","data_watermark_utc","source_integrity_status","checksum_reference","run_status","failure_reason","operator","evidence_reference","status"],
 "quality":["quality_assessment_id","collection_run_id","metric_id","observation_window_start_utc","observation_window_end_utc","completeness_percent","minimum_completeness_percent","freshness_age_s","maximum_freshness_age_s","schema_validity_percent","minimum_schema_validity_percent","reconciliation_percent","minimum_reconciliation_percent","timestamp_uncertainty_ms","maximum_timestamp_uncertainty_ms","quality_result","reviewer","evidence_reference","status"],
 "trends":["trend_id","metric_id","scope_id","baseline_start_utc","baseline_end_utc","current_start_utc","current_end_utc","baseline_value","current_value","unit","trend_method","expected_direction","materiality_threshold","threshold_source","change_detected","confidence","sample_count","model_or_query_version","analyst","action_reference","status"],
 "anomalies":["anomaly_id","metric_id","source_id","detected_utc","severity","observed_value","baseline_reference","threshold_value","threshold_source","affected_assets","risk_statement","safety_realtime_impact","source_time_quality","evidence_preservation_reference","triage_owner","incident_reference","response_mode","functional_safety_approval_reference","change_approval_reference","rollback_plan_reference","due_utc","disposition","status"],
 "actions":["action_id","anomaly_id","action_type","action_owner","risk_owner","action_plan","approval_reference","change_window","safety_realtime_review","acceptance_criteria","rollback_plan_reference","execution_evidence","retest_method","retest_evidence","independent_reviewer","residual_risk_approval","closure_status","closed_utc","status"]
}
PLACEHOLDERS={"","TBD","unknown","not_assessed","not_run","planned","N/A","n/a"}
LEVELS={"critical","high","medium","low"}
def read_csv(path,kind):
 with Path(path).open(encoding="utf-8-sig",newline="") as f:
  rd=csv.DictReader(f); headers=rd.fieldnames or []; data=list(rd)
 return data,["MISSING_COLUMN:"+c for c in SCHEMAS[kind] if c not in headers]
def val(r,k): return (r.get(k) or "").strip()
def num(r,k):
 try: return float(val(r,k))
 except (TypeError,ValueError): return None
def is_utc(v):
 if not v or v in PLACEHOLDERS:return False
 try:
  d=datetime.fromisoformat(v.replace("Z","+00:00"))
  return d.tzinfo is not None and d.utcoffset()==timezone.utc.utcoffset(d)
 except ValueError:return False
def audit_sources(path):
 rows,errors=read_csv(path,"sources"); warnings=[]; ids={}
 for n,r in enumerate(rows,2):
  sid=val(r,"source_id")
  if sid not in PLACEHOLDERS and sid in ids:errors.append(f"ROW_{n}_DUPLICATE_SOURCE_ID")
  elif sid not in PLACEHOLDERS:ids[sid]=r
  if val(r,"status") in {"active","approved"}:
   fields=("metric_id","asset_scope","data_owner","source_type","source_endpoint_reference","collection_method","collection_mode","collection_frequency","authorization_reference","credential_reference","failure_behavior","retention_policy_reference")
   if any(val(r,k) in PLACEHOLDERS for k in fields):errors.append(f"ROW_{n}_ACTIVE_SOURCE_MISSING_GOVERNANCE")
   if val(r,"safety_realtime_impact_assessment") not in {"pass","approved","not_applicable_approved"}:errors.append(f"ROW_{n}_ACTIVE_SOURCE_SAFETY_IMPACT_NOT_APPROVED")
   if val(r,"vendor_supported") not in {"yes","not_applicable_approved"}:errors.append(f"ROW_{n}_ACTIVE_SOURCE_VENDOR_SUPPORT_NOT_CONFIRMED")
   if val(r,"no_secret_material").lower() not in {"yes","true"}:errors.append(f"ROW_{n}_SOURCE_MAY_CONTAIN_SECRET_MATERIAL")
   cred=val(r,"credential_reference").lower()
   if any(x in cred for x in ("password=","token=","bearer ","-----begin","private_key","secret_value")):errors.append(f"ROW_{n}_PLAINTEXT_SECRET_PATTERN_IN_CREDENTIAL_REFERENCE")
   if val(r,"collection_mode").lower() in {"active_probe","inline"} and val(r,"safety_realtime_impact_assessment")!="pass":errors.append(f"ROW_{n}_ACTIVE_OR_INLINE_COLLECTION_WITHOUT_PASS")
 return {"records":rows,"ids":ids,"result":{"file":str(path),"kind":"sources","rows":len(rows),"ok":not errors,"errors":errors,"warnings":warnings}}
def audit_runs(path,source_ids):
 rows,errors=read_csv(path,"runs"); warnings=[]; ids={}
 for n,r in enumerate(rows,2):
  rid=val(r,"collection_run_id")
  if rid not in PLACEHOLDERS and rid in ids:errors.append(f"ROW_{n}_DUPLICATE_RUN_ID")
  elif rid not in PLACEHOLDERS:ids[rid]=r
  status=val(r,"run_status")
  if status in {"complete","partial","failed"}:
   if val(r,"source_id") not in source_ids:errors.append(f"ROW_{n}_UNKNOWN_SOURCE_REFERENCE")
   for k in ("scheduled_start_utc","started_utc"):
    if not is_utc(val(r,k)):errors.append(f"ROW_{n}_INVALID_{k.upper()}")
   if status=="complete" and not is_utc(val(r,"completed_utc")):errors.append(f"ROW_{n}_COMPLETE_RUN_MISSING_COMPLETION_TIME")
   if is_utc(val(r,"started_utc")) and is_utc(val(r,"completed_utc")):
    st=datetime.fromisoformat(val(r,"started_utc").replace("Z","+00:00")); en=datetime.fromisoformat(val(r,"completed_utc").replace("Z","+00:00"))
    if en<st:errors.append(f"ROW_{n}_COMPLETION_BEFORE_START")
   counters=[num(r,k) for k in ("expected_record_count","received_record_count","rejected_record_count","duplicate_record_count","late_record_count")]
   if any(x is None or x<0 for x in counters):errors.append(f"ROW_{n}_INVALID_COLLECTION_COUNTERS")
   if status=="complete" and (val(r,"source_integrity_status")!="pass" or val(r,"checksum_reference") in PLACEHOLDERS):errors.append(f"ROW_{n}_COMPLETE_RUN_MISSING_INTEGRITY_EVIDENCE")
   if status=="failed" and val(r,"failure_reason") in PLACEHOLDERS:errors.append(f"ROW_{n}_FAILED_RUN_MISSING_REASON")
 return {"records":rows,"ids":ids,"result":{"file":str(path),"kind":"runs","rows":len(rows),"ok":not errors,"errors":errors,"warnings":warnings}}
def audit_quality(path,run_ids):
 rows,errors=read_csv(path,"quality"); warnings=[]; ids={}
 for n,r in enumerate(rows,2):
  qid=val(r,"quality_assessment_id")
  if qid not in PLACEHOLDERS and qid in ids:errors.append(f"ROW_{n}_DUPLICATE_QUALITY_ID")
  elif qid not in PLACEHOLDERS:ids[qid]=r
  result=val(r,"quality_result")
  if result in {"accepted","rejected","partial"}:
   if val(r,"collection_run_id") not in run_ids:errors.append(f"ROW_{n}_UNKNOWN_COLLECTION_RUN_REFERENCE")
   if not is_utc(val(r,"observation_window_start_utc")) or not is_utc(val(r,"observation_window_end_utc")):errors.append(f"ROW_{n}_INVALID_QUALITY_WINDOW")
  if result=="accepted":
   tests=[("completeness_percent","minimum_completeness_percent",lambda a,b:a>=b),
          ("freshness_age_s","maximum_freshness_age_s",lambda a,b:a<=b),
          ("schema_validity_percent","minimum_schema_validity_percent",lambda a,b:a>=b),
          ("reconciliation_percent","minimum_reconciliation_percent",lambda a,b:a>=b),
          ("timestamp_uncertainty_ms","maximum_timestamp_uncertainty_ms",lambda a,b:a<=b)]
   for obs,limit,ok in tests:
    a=num(r,obs);b=num(r,limit)
    if a is None or b is None or not ok(a,b):errors.append(f"ROW_{n}_ACCEPTED_QUALITY_FAILED_{obs.upper()}")
   if val(r,"reviewer") in PLACEHOLDERS or val(r,"evidence_reference") in PLACEHOLDERS:errors.append(f"ROW_{n}_ACCEPTED_QUALITY_MISSING_REVIEW_OR_EVIDENCE")
 return {"records":rows,"ids":ids,"result":{"file":str(path),"kind":"quality","rows":len(rows),"ok":not errors,"errors":errors,"warnings":warnings}}
def audit_trends(path):
 rows,errors=read_csv(path,"trends");warnings=[]
 for n,r in enumerate(rows,2):
  if val(r,"status")=="validated":
   req=("metric_id","scope_id","baseline_start_utc","baseline_end_utc","current_start_utc","current_end_utc","trend_method","threshold_source","confidence","sample_count","model_or_query_version","analyst")
   if any(val(r,k) in PLACEHOLDERS for k in req):errors.append(f"ROW_{n}_VALIDATED_TREND_MISSING_CONTEXT")
   for k in ("baseline_start_utc","baseline_end_utc","current_start_utc","current_end_utc"):
    if not is_utc(val(r,k)):errors.append(f"ROW_{n}_INVALID_{k.upper()}")
   count=num(r,"sample_count")
   if count is None or count<=0:errors.append(f"ROW_{n}_VALIDATED_TREND_INVALID_SAMPLE_COUNT")
   if val(r,"change_detected")=="yes" and val(r,"action_reference") in PLACEHOLDERS:errors.append(f"ROW_{n}_MATERIAL_TREND_CHANGE_WITHOUT_ACTION_REFERENCE")
   if val(r,"materiality_threshold") in PLACEHOLDERS or val(r,"threshold_source") in PLACEHOLDERS:errors.append(f"ROW_{n}_TREND_MISSING_APPROVED_THRESHOLD_BASIS")
 return {"file":str(path),"kind":"trends","rows":len(rows),"ok":not errors,"errors":errors,"warnings":warnings}
def audit_anomalies(path):
 rows,errors=read_csv(path,"anomalies");warnings=[]
 for n,r in enumerate(rows,2):
  sev=val(r,"severity").lower(); status=val(r,"status")
  if sev not in LEVELS and sev not in PLACEHOLDERS:errors.append(f"ROW_{n}_INVALID_SEVERITY")
  if status in {"open","triaged","escalated"} and sev in {"critical","high"}:
   for k in ("detected_utc","threshold_source","affected_assets","risk_statement","evidence_preservation_reference","triage_owner","due_utc"):
    if val(r,k) in PLACEHOLDERS:errors.append(f"ROW_{n}_HIGH_ANOMALY_MISSING_{k.upper()}")
   if not is_utc(val(r,"detected_utc")) or not is_utc(val(r,"due_utc")):errors.append(f"ROW_{n}_HIGH_ANOMALY_INVALID_TIME")
  if val(r,"response_mode")=="automated_action":
   if any(val(r,k) in PLACEHOLDERS for k in ("functional_safety_approval_reference","change_approval_reference","rollback_plan_reference")):errors.append(f"ROW_{n}_AUTOMATED_ACTION_WITHOUT_SAFETY_APPROVAL_OR_ROLLBACK")
   if val(r,"safety_realtime_impact")!="pass":errors.append(f"ROW_{n}_AUTOMATED_ACTION_SAFETY_IMPACT_NOT_PASSED")
 return {"records":rows,"result":{"file":str(path),"kind":"anomalies","rows":len(rows),"ok":not errors,"errors":errors,"warnings":warnings}}
def audit_actions(path,anomaly_ids):
 rows,errors=read_csv(path,"actions");warnings=[]
 for n,r in enumerate(rows,2):
  if val(r,"status") in {"approved","executed","closed"} and val(r,"anomaly_id") not in anomaly_ids:errors.append(f"ROW_{n}_UNKNOWN_ANOMALY_REFERENCE")
  if val(r,"action_type") in {"production_change","network_change","firmware_change","control_change"}:
   if val(r,"approval_reference") in PLACEHOLDERS or val(r,"rollback_plan_reference") in PLACEHOLDERS or val(r,"safety_realtime_review")!="pass":errors.append(f"ROW_{n}_PRODUCTION_CHANGE_MISSING_APPROVAL_SAFETY_OR_ROLLBACK")
   if val(r,"change_window") in PLACEHOLDERS:errors.append(f"ROW_{n}_PRODUCTION_CHANGE_MISSING_CHANGE_WINDOW")
  if val(r,"closure_status")=="closed":
   for k in ("action_owner","risk_owner","acceptance_criteria","execution_evidence","retest_method","retest_evidence","independent_reviewer","residual_risk_approval","closed_utc"):
    if val(r,k) in PLACEHOLDERS:errors.append(f"ROW_{n}_CLOSED_ACTION_MISSING_{k.upper()}")
   if not is_utc(val(r,"closed_utc")):errors.append(f"ROW_{n}_CLOSED_ACTION_INVALID_CLOSED_UTC")
 return {"file":str(path),"kind":"actions","rows":len(rows),"ok":not errors,"errors":errors,"warnings":warnings}
def main():
 p=argparse.ArgumentParser()
 for k in SCHEMAS:p.add_argument("--"+k,required=True,type=Path)
 a=p.parse_args(); s=audit_sources(a.sources); r=audit_runs(a.runs,set(s["ids"]))
 q=audit_quality(a.quality,set(r["ids"])); t=audit_trends(a.trends); n=audit_anomalies(a.anomalies)
 anomaly_ids={val(x,"anomaly_id") for x in n["records"] if val(x,"anomaly_id") not in PLACEHOLDERS}
 ac=audit_actions(a.actions,anomaly_ids); results=[s["result"],r["result"],q["result"],t,n["result"],ac]
 print(json.dumps({"ok":all(x["ok"] for x in results),"results":results},ensure_ascii=False,indent=2))
 raise SystemExit(0 if all(x["ok"] for x in results) else 1)
if __name__=="__main__":main()
