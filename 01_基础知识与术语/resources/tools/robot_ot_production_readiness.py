#!/usr/bin/env python3
"""Production-readiness gate and measurable recovery objective model for robot OT queues."""
from __future__ import annotations
from datetime import datetime
import json, math, time
from pathlib import Path

REQUIRED_GATES={
 "G01":"Approved business impact and service criticality",
 "G02":"Data-class RPO/RTO objectives approved",
 "G03":"Capacity and retention budget verified",
 "G04":"Queue delivery, replay, deduplication and persistence semantics verified",
 "G05":"Independent backup and access protection verified",
 "G06":"Restore procedure exercised with integrity verification",
 "G07":"Measured RPO and RTO meet approved objectives",
 "G08":"Backlog drain, sequence integrity and duplicate handling validated",
 "G09":"Monitoring, alerts, on-call routing and runbooks ready",
 "G10":"Identity, access, secrets and recovery security verified",
 "G11":"OT safety/control-path impact assessment approved",
 "G12":"Incident escalation, rollback and stop conditions approved",
 "G13":"Named recovery roles, coverage and supplier support confirmed",
 "G14":"Retention, legal hold and evidence handling approved",
 "G15":"Operator training and handover accepted",
 "G16":"Periodic exercise and plan review cadence assigned"
}
CRITICAL_GATES={"G01","G02","G04","G05","G06","G07","G08","G10","G11","G12","G13"}
OPTIONAL_GATES={"G17":"Optional management dashboard presentation polish"}

def parse_timestamp(value,field):
    if not isinstance(value,str) or not value.strip(): raise ValueError(f"{field} must be an ISO-8601 timestamp")
    raw=value.strip().replace("Z","+00:00")
    try: dt=datetime.fromisoformat(raw)
    except ValueError as exc: raise ValueError(f"{field} is not valid ISO-8601") from exc
    if dt.tzinfo is None or dt.utcoffset() is None: raise ValueError(f"{field} must include timezone/UTC offset")
    return dt

def _nonnegative(value,field,integer=False):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<0:
        raise ValueError(f"{field} must be finite and >= 0")
    if integer and int(value)!=value: raise ValueError(f"{field} must be integer")
    return int(value) if integer else float(value)

def measure_recovery(scenario):
    """RPO is disruption time minus latest verified recoverable event; RTO is disruption to service restore.
    Backlog clearance is separately measured from service restore to sustainable steady state.
    """
    outage=parse_timestamp(scenario.get("outage_started_at"),"outage_started_at")
    durable=parse_timestamp(scenario.get("latest_recoverable_event_at"),"latest_recoverable_event_at")
    restored=parse_timestamp(scenario.get("service_restored_at"),"service_restored_at")
    steady=parse_timestamp(scenario.get("steady_state_at"),"steady_state_at")
    if durable>outage: raise ValueError("latest_recoverable_event_at cannot be after outage_started_at")
    if restored<outage: raise ValueError("service_restored_at cannot precede outage_started_at")
    if steady<restored: raise ValueError("steady_state_at cannot precede service_restored_at")
    target_rpo=_nonnegative(scenario.get("target_rpo_seconds"),"target_rpo_seconds")
    target_rto=_nonnegative(scenario.get("target_rto_seconds"),"target_rto_seconds")
    target_drain=_nonnegative(scenario.get("target_backlog_drain_seconds"),"target_backlog_drain_seconds")
    rpo=(outage-durable).total_seconds()
    rto=(restored-outage).total_seconds()
    drain=(steady-restored).total_seconds()
    unrecoverable=_nonnegative(scenario.get("unrecoverable_event_count",0),"unrecoverable_event_count",True)
    duplicate=_nonnegative(scenario.get("duplicate_replay_event_count",0),"duplicate_replay_event_count",True)
    sequence_gaps=_nonnegative(scenario.get("sequence_gap_count",0),"sequence_gap_count",True)
    service=_nonnegative(scenario.get("recovery_service_eps"),"recovery_service_eps")
    ingress=_nonnegative(scenario.get("continuing_ingress_eps"),"continuing_ingress_eps")
    drain_feasible=service>ingress
    metrics={
      "actual_rpo_seconds":rpo,"target_rpo_seconds":target_rpo,"rpo_met":rpo<=target_rpo,
      "actual_rto_seconds":rto,"target_rto_seconds":target_rto,"rto_met":rto<=target_rto,
      "actual_backlog_drain_seconds":drain,"target_backlog_drain_seconds":target_drain,
      "backlog_drain_met":drain<=target_drain,
      "recovery_service_eps":service,"continuing_ingress_eps":ingress,
      "net_drain_eps":service-ingress,"backlog_drain_feasible":drain_feasible,
      "unrecoverable_event_count":unrecoverable,"duplicate_replay_event_count":duplicate,
      "duplicate_side_effect_count":_nonnegative(scenario.get("duplicate_side_effect_count",0),"duplicate_side_effect_count",True),
      "sequence_gap_count":sequence_gaps,
      "data_integrity_checks_clean":unrecoverable==0 and sequence_gaps==0 and _nonnegative(scenario.get("duplicate_side_effect_count",0),"duplicate_side_effect_count",True)==0,
      "recovery_objectives_met":rpo<=target_rpo and rto<=target_rto and drain<=target_drain and drain_feasible and unrecoverable==0 and sequence_gaps==0 and _nonnegative(scenario.get("duplicate_side_effect_count",0),"duplicate_side_effect_count",True)==0
    }
    return metrics

def evaluate_gate_set(gates):
    """Critical gaps/failures are NO_GO; only documented non-critical waivers can be conditional."""
    by_id={g.get("gate_id"):dict(g) for g in gates if g.get("gate_id")}
    missing=sorted(set(REQUIRED_GATES)-set(by_id))
    failures=[];waivers=[];passed=[]
    if missing: failures.extend(missing)
    for gate_id,definition in REQUIRED_GATES.items():
        item=by_id.get(gate_id)
        if not item: continue
        status=str(item.get("status","")).upper()
        critical=gate_id in CRITICAL_GATES
        if status=="PASS":
            if not item.get("evidence_reference") or not item.get("owner_role") or not item.get("approver"):
                failures.append(gate_id+":missing_evidence_owner_or_approver")
            else: passed.append(gate_id)
        elif status=="WAIVED":
            expiry=item.get("risk_expiry_date")
            if critical:
                failures.append(gate_id+":critical_gate_cannot_be_waived")
            elif not item.get("risk_reference") or not item.get("approver") or not expiry:
                failures.append(gate_id+":waiver_missing_risk_expiry_or_approver")
            else:
                try: datetime.fromisoformat(expiry)
                except ValueError: failures.append(gate_id+":invalid_risk_expiry_date")
                else: waivers.append(gate_id)
        else:
            failures.append(gate_id+":"+("not_passed" if status!="FAIL" else "failed"))
    for gate_id,title in OPTIONAL_GATES.items():
        item=by_id.get(gate_id)
        if not item: continue
        status=str(item.get("status","")).upper()
        if status=="PASS":
            if not item.get("evidence_reference") or not item.get("owner_role") or not item.get("approver"):
                failures.append(gate_id+":missing_evidence_owner_or_approver")
            else: passed.append(gate_id)
        elif status=="WAIVED":
            expiry=item.get("risk_expiry_date")
            if not item.get("risk_reference") or not item.get("approver") or not expiry:
                failures.append(gate_id+":waiver_missing_risk_expiry_or_approver")
            else:
                try: datetime.fromisoformat(expiry)
                except ValueError: failures.append(gate_id+":invalid_risk_expiry_date")
                else: waivers.append(gate_id)
        else:
            failures.append(gate_id+":not_passed")
    if failures: decision="NO_GO"
    elif waivers: decision="CONDITIONAL_GO"
    else: decision="GO"
    return {"decision":decision,"required_gate_count":len(REQUIRED_GATES),"passed_gate_ids":passed,
      "waived_gate_ids":waivers,"blocking_gaps":failures,"missing_gate_ids":missing,
      "production_release_authorized":False,
      "note":"A generated or synthetic assessment never authorizes production release; formal owner approval and production evidence are required."}

def build_demo():
    scenario={
      "scenario_id":"DRILL-SIM-001","scenario_type":"SYNTHETIC","data_origin":"SYNTHETIC",
      "outage_started_at":"2026-12-08T10:00:00+00:00",
      "latest_recoverable_event_at":"2026-12-08T09:59:45+00:00",
      "service_restored_at":"2026-12-08T10:08:00+00:00",
      "steady_state_at":"2026-12-08T10:28:00+00:00",
      "target_rpo_seconds":60,"target_rto_seconds":900,"target_backlog_drain_seconds":1800,
      "recovery_service_eps":240,"continuing_ingress_eps":140,
      "unrecoverable_event_count":0,"duplicate_replay_event_count":12,"duplicate_side_effect_count":0,"sequence_gap_count":0,
      "measured_evidence_reference":"synthetic://56.171/recovery-drill-001"}
    recovery=measure_recovery(scenario)
    passed=[]
    for gate_id,title in REQUIRED_GATES.items():
        passed.append({"gate_id":gate_id,"gate_title":title,"critical":gate_id in CRITICAL_GATES,
          "status":"PASS","evidence_reference":f"synthetic://56.171/{gate_id}",
          "owner_role":"SYNTHETIC-ROLE","approver":"SYNTHETIC-APPROVER"})
    go=evaluate_gate_set(passed)
    missing=evaluate_gate_set(passed[:-1])
    critical_waiver=[dict(x) for x in passed]
    for x in critical_waiver:
        if x["gate_id"]=="G11":
            x.update({"status":"WAIVED","risk_reference":"RISK-SYNTHETIC-01","risk_expiry_date":"2026-12-31"})
    critical_waiver_result=evaluate_gate_set(critical_waiver)
    noncritical_waiver=[dict(x) for x in passed]
    noncritical_waiver.append({"gate_id":"G17","gate_title":"Optional dashboard cosmetics","critical":False,"status":"WAIVED",
      "risk_reference":"RISK-SYNTHETIC-02","risk_expiry_date":"2026-12-31","approver":"SYNTHETIC-APPROVER"})
    noncritical_waiver_result=evaluate_gate_set(noncritical_waiver)
    return {"schema_version":"1.0","task_id":"56.171","generated_at_epoch":time.time(),
      "data_origin":"SYNTHETIC","evidence_class":"synthetic",
      "scope":"deterministic recovery objective and production-readiness gate policy simulation",
      "recovery_scenario":scenario,"recovery_metrics":recovery,
      "gate_examples":{"all_pass":go,"missing_gate":missing,"critical_waiver":critical_waiver_result,
                       "noncritical_waiver":noncritical_waiver_result},
      "synthetic_gate_pass_is_production_authority":False,
      "network_calls":0,"control_write_count":0,"physical_disruption_injected":False,
      "production_system_tested":False,"production_release_authorized":False,
      "limitations":[
       "RPO/RTO/drain values are synthetic timestamps and targets; they are not approved customer or plant objectives.",
       "RTO stops at usable service restoration; backlog clearance is measured separately to avoid masking partial-service recovery.",
       "RPO is measured from outage start to latest verified recoverable event timestamp; clock synchronization and durable-commit semantics must be verified in production.",
       "Duplicate replay count is not itself data loss when downstream idempotency/reconciliation proves no duplicate business side-effect; sequence gaps and unrecoverable events are separately reported.",
       "All gate evidence and roles are synthetic placeholders; no production approval or release authority is produced.",
       "No production backup restore, site failover, storage replacement, collector, broker, network, robot, servo controller or functional-safety system is exercised.",
       "Exercise safety, change authorization, stop conditions and restoration acceptance must be approved by the facility before any live OT drill."]}

def write_demo(output_path):
    report=build_demo();p=Path(output_path);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    return report
