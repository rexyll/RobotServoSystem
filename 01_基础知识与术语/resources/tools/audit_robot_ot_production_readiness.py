#!/usr/bin/env python3
"""Audit RPO/RTO, drill, readiness-gate and operational-handover evidence schemas."""
import argparse,csv,json
from pathlib import Path
GATES=["gate_id","gate_title","criticality","acceptance_criteria","required_evidence","status","evidence_reference","owner_role","approver","risk_reference","risk_expiry_date","notes"]
DRILLS=["drill_id","scenario","failure_domain","exercise_type","authorization_id","safety_review_reference","start_condition","stop_condition","expected_rpo_seconds","expected_rto_seconds","expected_drain_seconds","measured_rpo_seconds","measured_rto_seconds","measured_drain_seconds","data_loss_count","sequence_gap_count","duplicate_replay_count","integrity_check","acceptance_result","evidence_reference","facilitator","approver","lessons_learned"]
HANDOVER=["handover_id","service_component","service_owner","primary_operator","backup_operator","on_call_route","vendor_support_route","runbook_reference","backup_location_reference","restore_secret_owner","monitoring_dashboard","alert_route","known_limits","open_risks","training_evidence","acceptance_owner","acceptance_date","status"]
METRICS=["service_class","data_class","target_rpo_seconds","target_rto_seconds","target_backlog_drain_seconds","actual_rpo_seconds","actual_rto_seconds","actual_backlog_drain_seconds","unrecoverable_event_count","sequence_gap_count","duplicate_replay_count","measurement_method","clock_source","approval_reference","evidence_reference"]
RISKS=["risk_id","description","impact","likelihood","severity","owner","mitigation","compensating_control","acceptance_authority","expiry_date","review_date","status","evidence_reference"]

def read_csv(path,required):
    with Path(path).open("r",encoding="utf-8-sig",newline="") as f:
        r=csv.DictReader(f);headers=list(r.fieldnames or []);rows=list(r)
    missing=[x for x in required if x not in headers]
    return {"path":str(path),"headers":headers,"rows":len(rows),"missing_columns":missing,"ok":not missing}

def audit(report,gate_path,drill_path,handover_path,metrics_path,risk_path):
    templates={"gates":read_csv(gate_path,GATES),"drills":read_csv(drill_path,DRILLS),
      "handover":read_csv(handover_path,HANDOVER),"metrics":read_csv(metrics_path,METRICS),
      "risks":read_csv(risk_path,RISKS)}
    recovery=report.get("recovery_metrics",{});examples=report.get("gate_examples",{})
    checks={
      "synthetic_provenance":report.get("data_origin")=="SYNTHETIC" and report.get("evidence_class")=="synthetic",
      "no_live_side_effects":report.get("network_calls")==0 and report.get("control_write_count")==0 and report.get("physical_disruption_injected") is False,
      "no_production_release_authority":report.get("production_release_authorized") is False and report.get("synthetic_gate_pass_is_production_authority") is False,
      "rpo_rto_and_drain_measured_separately":all(k in recovery for k in ("actual_rpo_seconds","actual_rto_seconds","actual_backlog_drain_seconds")),
      "synthetic_recovery_targets_met":recovery.get("recovery_objectives_met") is True and recovery.get("data_integrity_checks_clean") is True,
      "duplicate_replay_count_is_explicit":recovery.get("duplicate_replay_event_count") is not None and recovery.get("duplicate_side_effect_count")==0,
      "missing_gate_blocks_release":examples.get("missing_gate",{}).get("decision")=="NO_GO",
      "critical_waiver_blocks_release":examples.get("critical_waiver",{}).get("decision")=="NO_GO",
      "noncritical_waiver_is_conditional":examples.get("noncritical_waiver",{}).get("decision")=="CONDITIONAL_GO",
      "full_gate_set_decision_is_explicit":examples.get("all_pass",{}).get("decision")=="GO",
      "limitations_documented":len(report.get("limitations",[]))>=7,
      "template_schemas":all(x["ok"] for x in templates.values())}
    return {"schema_version":"1.0","task_id":"56.171","data_origin":"SYNTHETIC","checks":checks,
      "templates":templates,"ok":all(checks.values()),"errors":[k for k,v in checks.items() if not v]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for x in ("gate_template","drill_template","handover_template","metrics_template","risk_template","report","output"):
        p.add_argument("--"+x.replace("_","-"),required=True,type=Path)
    a=p.parse_args()
    report=json.loads(a.report.read_text(encoding="utf-8"))
    result=audit(report,a.gate_template,a.drill_template,a.handover_template,a.metrics_template,a.risk_template)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2,sort_keys=True));return 0 if result["ok"] else 2
if __name__=="__main__":raise SystemExit(main())
