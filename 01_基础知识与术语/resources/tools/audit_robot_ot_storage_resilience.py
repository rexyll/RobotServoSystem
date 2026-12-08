#!/usr/bin/env python3
"""Audit storage-resilience synthetic evidence and template schemas."""
import argparse, csv, json
from pathlib import Path
EVIDENCE_COLUMNS=["run_id","task_id","scenario","timestamp_utc","data_origin","evidence_class","database_scope","sqlite_version","journal_mode","synchronous","max_page_count","page_count","wal_bytes","checkpoint_busy","checkpoint_log_frames","checkpointed_frames","integrity_check","backup_sha256","restore_result","host_disk_fill_attempted","network_calls","control_write_count","reviewer","notes"]
FAULT_COLUMNS=["scenario_id","failure_domain","injection_method","disposable_scope","expected_observation","recovery_action","integrity_gate","evidence_reference","host_storage_destructive","synthetic_only","status","notes"]

def template(path,required):
    with Path(path).open("r",encoding="utf-8-sig",newline="") as f:
        r=csv.DictReader(f); headers=list(r.fieldnames or []); rows=list(r)
    missing=[x for x in required if x not in headers]
    return {"path":str(path),"headers":headers,"row_count":len(rows),"missing_columns":missing,"ok":not missing}

def audit(report,evidence_path,fault_path):
    e=template(evidence_path,EVIDENCE_COLUMNS); f=template(fault_path,FAULT_COLUMNS)
    cap=report.get("capacity",{}); chk=report.get("checkpoint",{}); b=report.get("backup_corruption_restore",{})
    checks={
      "synthetic_provenance":report.get("data_origin")=="SYNTHETIC" and report.get("evidence_class")=="synthetic",
      "no_network_or_control_writes":report.get("network_calls")==0 and report.get("control_write_count")==0,
      "no_host_disk_fill":report.get("host_disk_fill_attempted") is False,
      "no_production_storage_claim":report.get("production_storage_claim") is False,
      "capacity_sqlite_full_and_integrity":bool(cap.get("sqlite_full_observed")) and bool(cap.get("integrity_check",{}).get("ok")),
      "checkpoint_metrics_and_integrity":len(chk.get("passive_result_busy_log_checkpointed",[]))==3 and bool(chk.get("integrity_check",{}).get("ok")),
      "wal_truncated_after_reader_release":bool(chk.get("wal_file_truncated_to_zero")),
      "verified_backup_and_corruption_detection":bool(b.get("backup_integrity_check",{}).get("ok")) and bool(b.get("corruption_detected")),
      "backup_unchanged_and_restore_valid":bool(b.get("backup_unchanged")) and bool(b.get("restore_matches_backup")),
      "all_demo_assertions_pass":bool(report.get("all_expected_behaviors_observed")) and all(report.get("assertions",{}).values()),
      "limitations_documented":len(report.get("limitations",[]))>=5,
      "evidence_template_schema":e["ok"],"fault_matrix_template_schema":f["ok"]}
    return {"schema_version":"1.0","task_id":"56.169","data_origin":"SYNTHETIC","evidence_class":"synthetic",
      "checks":checks,"templates":{"evidence":e,"fault_matrix":f},"ok":all(checks.values()),
      "errors":[k for k,v in checks.items() if not v]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence-template",required=True,type=Path); p.add_argument("--fault-template",required=True,type=Path)
    p.add_argument("--report",required=True,type=Path); p.add_argument("--output",required=True,type=Path)
    a=p.parse_args(); report=json.loads(a.report.read_text(encoding="utf-8"))
    result=audit(report,a.evidence_template,a.fault_template)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2,sort_keys=True))
    return 0 if result["ok"] else 2

if __name__=="__main__":
    raise SystemExit(main())
