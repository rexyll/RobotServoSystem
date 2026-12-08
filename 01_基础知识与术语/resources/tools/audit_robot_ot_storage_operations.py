#!/usr/bin/env python3
"""Audit synthetic robot OT storage operations and governance templates."""
import argparse,csv,json
from pathlib import Path
CAPACITY=["workload_id","average_eps","peak_eps","average_event_bytes","storage_amplification","retention_days","maximum_outage_seconds","backlog_margin","wal_reserve_bytes","backup_staging_copies","maintenance_temp_factor","operating_reserve_bytes","target_volume_utilization","assumption_owner","approved_by","evidence_reference"]
RETENTION=["event_class","retention_days","delete_only_after_ack","legal_hold_supported","archive_required","owner","approval_reference","review_date"]
EVIDENCE=["run_id","task_id","observed_at_utc","data_origin","evidence_class","filesystem_total_bytes","filesystem_free_bytes","filesystem_total_inodes","filesystem_free_inodes","queue_bytes","queue_capacity_bytes","queue_used_ratio","wal_bytes","checkpoint_pending_frames","oldest_pending_age_seconds","enqueue_failed_delta","storage_write_error_delta","backup_last_success_age_seconds","pressure_mode","sampling_ratio","rejected_items_delta","unpersisted_priority_events_delta","recovery_service_eps","continuing_ingress_eps","estimated_drain_seconds","producer_blocking_count","network_calls","control_write_count","reviewer","notes"]
CHECKLIST=["check_id","operational_domain","trigger","action","owner_role","approval_required","control_path_impact_review","rollback_or_stop_condition","evidence_reference","status","notes"]

def read_template(path,columns):
    with Path(path).open("r",encoding="utf-8-sig",newline="") as f:
        r=csv.DictReader(f);headers=list(r.fieldnames or []);rows=list(r)
    missing=[c for c in columns if c not in headers]
    return {"path":str(path),"headers":headers,"rows":len(rows),"missing_columns":missing,"ok":not missing}

def audit(report,capacity_path,retention_path,evidence_path,checklist_path,alerts_path):
    templates={"capacity":read_template(capacity_path,CAPACITY),"retention":read_template(retention_path,RETENTION),
      "evidence":read_template(evidence_path,EVIDENCE),"checklist":read_template(checklist_path,CHECKLIST)}
    text=Path(alerts_path).read_text(encoding="utf-8")
    expected_alerts=["RobotOTStorageFilesystemLow","RobotOTStorageInodesLow","RobotOTQueueUsageHigh",
      "RobotOTQueueEnqueueFailures","RobotOTStorageWriteErrors","RobotOTWALCheckpointBacklog",
      "RobotOTOldestPendingEventTooOld","RobotOTBackupStale","RobotOTQueueDrainInfeasible"]
    cap=report.get("capacity_plan",{});ret=report.get("retention",{});pressure=report.get("pressure_scenarios",{})
    checks={
      "synthetic_scope":report.get("data_origin")=="SYNTHETIC" and report.get("evidence_class")=="synthetic",
      "no_external_side_effects":report.get("network_calls")==0 and report.get("control_write_count")==0 and report.get("host_disk_fill_attempted") is False,
      "no_producer_blocking":report.get("producer_blocking_count")==0 and all(not x.get("producer_blocking",True) for x in report.get("ingest_decisions",{}).values()),
      "capacity_model_has_storage_components":all(cap.get(k,0)>=0 for k in ("retained_payload_storage_bytes","outage_backlog_storage_bytes","wal_reserve_bytes","backup_staging_bytes","maintenance_temporary_bytes","operating_reserve_bytes","recommended_volume_capacity_bytes")),
      "capacity_keeps_sizing_assumption":bool(cap.get("assumption")) and report.get("production_sizing_claim") is False,
      "pressure_modes_present":all(pressure.get(k,{}).get("mode")==v for k,v in {"normal":"NORMAL","warning":"THROTTLE_BULK","critical":"PAUSE_OPTIONAL_EXPORT","emergency":"REJECT_NONCRITICAL"}.items()),
      "missing_metrics_not_zero":report.get("missing_metrics_case",{}).get("mode")=="OBSERVABILITY_DEGRADED",
      "priority_reserve_is_explicit":report.get("ingest_decisions",{}).get("priority_fault_reserved",{}).get("action")=="ACCEPT_PRIORITY_RESERVE" and report.get("ingest_decisions",{}).get("priority_audit_reserve_exhausted",{}).get("action")=="UNPERSISTED_PRIORITY_ESCALATION",
      "retention_preserves_unacked_and_hold":ret.get("preserved_unacked_count",0)>=1 and ret.get("preserved_legal_hold_count",0)>=1,
      "recovery_drain_feasibility":report.get("recovery_drain",{}).get("feasible",{}).get("drain_feasible") is True and report.get("recovery_drain",{}).get("infeasible",{}).get("drain_feasible") is False,
      "all_alert_rule_names_present":all(x in text for x in expected_alerts),
      "limitations_documented":len(report.get("limitations",[]))>=6,
      "template_schemas":all(x["ok"] for x in templates.values())}
    return {"schema_version":"1.0","task_id":"56.170","data_origin":"SYNTHETIC","checks":checks,"templates":templates,
      "alerts_file":str(alerts_path),"expected_alerts":expected_alerts,"ok":all(checks.values()),
      "errors":[k for k,v in checks.items() if not v]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("capacity_template","retention_template","evidence_template","checklist_template","alerts","report","output"):
        p.add_argument("--"+name.replace("_","-"),required=True,type=Path)
    a=p.parse_args();r=audit(json.loads(a.report.read_text(encoding="utf-8")),a.capacity_template,a.retention_template,a.evidence_template,a.checklist_template,a.alerts)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps(r,indent=2,sort_keys=True));return 0 if r["ok"] else 2
if __name__=="__main__":raise SystemExit(main())
