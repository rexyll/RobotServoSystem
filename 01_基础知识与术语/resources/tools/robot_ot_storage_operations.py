#!/usr/bin/env python3
"""Capacity, retention, pressure and recovery-drain model for synthetic OT queues."""
from __future__ import annotations
import json, math, time
from pathlib import Path

EVENT_CLASSES=("telemetry","diagnostic","fault","audit")
PRIORITY_CLASSES={"fault","audit"}

def _number(config,key,minimum=None,maximum=None,integer=False):
    value=config.get(key)
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
        raise ValueError(f"{key} must be a finite number")
    if minimum is not None and value<minimum: raise ValueError(f"{key} must be >= {minimum}")
    if maximum is not None and value>maximum: raise ValueError(f"{key} must be <= {maximum}")
    if integer and int(value)!=value: raise ValueError(f"{key} must be an integer")
    return int(value) if integer else float(value)

def plan_capacity(config):
    """Conservative estimate; values are user-supplied design inputs, not defaults for production."""
    avg_eps=_number(config,"average_eps",0.000001)
    peak_eps=_number(config,"peak_eps",avg_eps)
    if peak_eps<avg_eps: raise ValueError("peak_eps must be >= average_eps")
    event_bytes=_number(config,"average_event_bytes",1,maximum=10**9)
    amplification=_number(config,"storage_amplification",1,maximum=100)
    retention_days=_number(config,"retention_days",0.000001,maximum=36500)
    outage_seconds=_number(config,"maximum_outage_seconds",0,maximum=365*86400)
    backlog_margin=_number(config,"backlog_margin",1,maximum=100)
    wal_reserve=_number(config,"wal_reserve_bytes",0,maximum=10**15,integer=True)
    backup_copies=_number(config,"backup_staging_copies",0,maximum=10,integer=True)
    vacuum_temp_factor=_number(config,"maintenance_temp_factor",0,maximum=5)
    os_reserve=_number(config,"operating_reserve_bytes",0,maximum=10**15,integer=True)
    utilization=_number(config,"target_volume_utilization",0.05,0.95)
    daily_events=avg_eps*86400
    retained_events=daily_events*retention_days
    retained_bytes=retained_events*event_bytes*amplification
    backlog_events=peak_eps*outage_seconds*backlog_margin
    backlog_bytes=backlog_events*event_bytes*amplification
    # Conservative assumption: retention and outage backlog coexist; callers must remove overlap explicitly if proven.
    estimated_db_bytes=retained_bytes+backlog_bytes
    backup_bytes=estimated_db_bytes*backup_copies
    maintenance_bytes=estimated_db_bytes*vacuum_temp_factor
    protected_bytes=estimated_db_bytes+wal_reserve+backup_bytes+maintenance_bytes+os_reserve
    volume_bytes=math.ceil(protected_bytes/utilization) if protected_bytes else 0
    return {
      "inputs":dict(config),"daily_events":daily_events,"retained_events":retained_events,
      "retained_payload_storage_bytes":math.ceil(retained_bytes),
      "outage_backlog_events":math.ceil(backlog_events),
      "outage_backlog_storage_bytes":math.ceil(backlog_bytes),
      "estimated_live_database_bytes":math.ceil(estimated_db_bytes),
      "wal_reserve_bytes":wal_reserve,"backup_staging_bytes":math.ceil(backup_bytes),
      "maintenance_temporary_bytes":math.ceil(maintenance_bytes),
      "operating_reserve_bytes":os_reserve,"protected_storage_bytes":math.ceil(protected_bytes),
      "target_volume_utilization":utilization,"recommended_volume_capacity_bytes":volume_bytes,
      "assumption":"retained corpus and max-outage backlog are additive; avoid double-counting only with a documented data lifecycle model",
      "production_sizing_claim":False
    }

def recovery_drain(backlog_events, continuing_ingress_eps, recovery_service_eps):
    for name,value in (("backlog_events",backlog_events),("continuing_ingress_eps",continuing_ingress_eps),("recovery_service_eps",recovery_service_eps)):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<0:
            raise ValueError(f"{name} must be finite and >= 0")
    net=float(recovery_service_eps)-float(continuing_ingress_eps)
    feasible=net>0
    return {"backlog_events":float(backlog_events),"continuing_ingress_eps":float(continuing_ingress_eps),
      "recovery_service_eps":float(recovery_service_eps),"net_drain_eps":net,
      "drain_feasible":feasible,"estimated_drain_seconds":float(backlog_events)/net if feasible else None,
      "reason":None if feasible else "recovery service rate must exceed continuing ingress rate"}

def evaluate_pressure(observation, thresholds=None):
    """Classify sampled metrics. Missing required observations fail closed to UNKNOWN."""
    t={"disk_warning_used":0.70,"disk_critical_used":0.85,"disk_emergency_used":0.95,
       "queue_warning_used":0.70,"queue_critical_used":0.85,"queue_emergency_used":0.95,
       "inode_critical_free":0.05}
    if thresholds:t.update(thresholds)
    for k in t: _number(t,k,0,1)
    required=("filesystem_total_bytes","filesystem_free_bytes","filesystem_total_inodes","filesystem_free_inodes",
              "queue_bytes","queue_capacity_bytes","storage_write_error_delta")
    missing=[k for k in required if observation.get(k) is None]
    if missing:
        return {"mode":"OBSERVABILITY_DEGRADED","quality":"INSUFFICIENT","missing_metrics":missing,
                "disk_used_ratio":None,"queue_used_ratio":None,"reasons":["required capacity metric missing"],
                "producer_blocking":False}
    vals={}
    for k in required:
        v=observation[k]
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<0:
            raise ValueError(f"{k} must be finite and >= 0")
        vals[k]=float(v)
    if vals["filesystem_total_bytes"]<=0 or vals["filesystem_total_inodes"]<=0 or vals["queue_capacity_bytes"]<=0:
        raise ValueError("total bytes, total inodes and queue capacity must be > 0")
    disk_used=1-vals["filesystem_free_bytes"]/vals["filesystem_total_bytes"]
    inode_free=vals["filesystem_free_inodes"]/vals["filesystem_total_inodes"]
    queue_used=vals["queue_bytes"]/vals["queue_capacity_bytes"]
    if vals["filesystem_free_bytes"]>vals["filesystem_total_bytes"] or vals["filesystem_free_inodes"]>vals["filesystem_total_inodes"]:
        raise ValueError("free filesystem capacity cannot exceed total")
    reasons=[]
    if vals["storage_write_error_delta"]>0: reasons.append("storage_write_errors")
    if disk_used>=t["disk_emergency_used"] or queue_used>=t["queue_emergency_used"] or vals["storage_write_error_delta"]>0:
        mode="REJECT_NONCRITICAL"
    elif disk_used>=t["disk_critical_used"] or queue_used>=t["queue_critical_used"] or inode_free<=t["inode_critical_free"]:
        mode="PAUSE_OPTIONAL_EXPORT"
    elif disk_used>=t["disk_warning_used"] or queue_used>=t["queue_warning_used"]:
        mode="THROTTLE_BULK"
    else: mode="NORMAL"
    if disk_used>=t["disk_warning_used"]: reasons.append("filesystem_used_high")
    if queue_used>=t["queue_warning_used"]: reasons.append("queue_used_high")
    if inode_free<=t["inode_critical_free"]: reasons.append("filesystem_inode_free_low")
    if observation.get("checkpoint_pending_frames",0)>0: reasons.append("wal_checkpoint_backlog_observed")
    if observation.get("backup_last_success_age_seconds") is None: reasons.append("backup_success_age_unknown")
    if observation.get("oldest_pending_age_seconds") is None: reasons.append("oldest_pending_age_unknown")
    return {"mode":mode,"quality":"COMPLETE","missing_metrics":[],"disk_used_ratio":disk_used,
      "filesystem_free_inode_ratio":inode_free,"queue_used_ratio":queue_used,
      "disk_used_pct":disk_used*100,"queue_used_pct":queue_used*100,
      "reasons":reasons,"producer_blocking":False,
      "observed_wal_bytes":observation.get("wal_bytes"),
      "checkpoint_pending_frames":observation.get("checkpoint_pending_frames"),
      "backup_last_success_age_seconds":observation.get("backup_last_success_age_seconds"),
      "oldest_pending_age_seconds":observation.get("oldest_pending_age_seconds")}

def ingest_decision(event_class, pressure_mode, event_bytes, event_ordinal=0,
                    priority_reserve_remaining_bytes=0, sample_every_n=4):
    """Non-blocking admission policy simulation; fault/audit events use explicit reserve."""
    if event_class not in EVENT_CLASSES: raise ValueError("unknown event class")
    if isinstance(event_bytes,bool) or not isinstance(event_bytes,int) or event_bytes<=0: raise ValueError("event_bytes must be a positive integer")
    if not isinstance(sample_every_n,int) or sample_every_n<1: raise ValueError("sample_every_n must be >= 1")
    if event_class in PRIORITY_CLASSES:
        if priority_reserve_remaining_bytes>=event_bytes:
            return {"action":"ACCEPT_PRIORITY_RESERVE","persisted":True,"producer_blocking":False}
        return {"action":"UNPERSISTED_PRIORITY_ESCALATION","persisted":False,"producer_blocking":False,
                "reason":"priority reserve unavailable; emit independent out-of-band storage alarm and invoke approved incident procedure"}
    if pressure_mode in ("OBSERVABILITY_DEGRADED","REJECT_NONCRITICAL"):
        return {"action":"REJECT_NONCRITICAL","persisted":False,"producer_blocking":False}
    if pressure_mode=="PAUSE_OPTIONAL_EXPORT":
        return {"action":"PAUSE_OPTIONAL_EXPORT","persisted":False,"producer_blocking":False}
    if pressure_mode=="THROTTLE_BULK" and event_class=="telemetry" and event_ordinal%sample_every_n!=0:
        return {"action":"SAMPLED_OUT","persisted":False,"producer_blocking":False}
    if pressure_mode not in ("NORMAL","THROTTLE_BULK"): raise ValueError("unknown pressure mode")
    return {"action":"ACCEPT","persisted":True,"producer_blocking":False}

def apply_retention(records, now_epoch, retention_days_by_class, max_live_bytes=None,
                    eviction_order=("telemetry","diagnostic")):
    """Expire/trim ACKed records only; unacked, leased and legal-hold records are retained."""
    for name,value in (("now_epoch",now_epoch),):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value): raise ValueError(f"{name} invalid")
    for k,v in retention_days_by_class.items():
        if k not in EVENT_CLASSES or isinstance(v,bool) or not isinstance(v,(int,float)) or v<0 or not math.isfinite(v):
            raise ValueError("invalid class retention policy")
    if max_live_bytes is not None and (isinstance(max_live_bytes,bool) or not isinstance(max_live_bytes,int) or max_live_bytes<0):
        raise ValueError("max_live_bytes must be a non-negative integer")
    live=[dict(x) for x in records]
    for item in live:
        if item.get("class") not in EVENT_CLASSES: raise ValueError("unknown event class in retention record")
        if not isinstance(item.get("bytes"),int) or item["bytes"]<0: raise ValueError("record bytes invalid")
        if item.get("state") not in ("pending","leased","acked"): raise ValueError("record state invalid")
        if not isinstance(item.get("created_at"),(int,float)): raise ValueError("created_at invalid")
    def delete_eligible(item):
        return (item["state"]=="acked" and not item.get("legal_hold",False)
                and (not item.get("archive_required",False) or item.get("archive_verified",False)))
    removed=[]
    for item in list(live):
        ttl=retention_days_by_class.get(item["class"])
        expired=ttl is not None and (float(now_epoch)-float(item["created_at"]))>ttl*86400
        if expired and delete_eligible(item):
            removed.append({"id":item.get("id"),"reason":"retention_expired"});live.remove(item)
    if max_live_bytes is not None:
        def used(): return sum(x["bytes"] for x in live)
        for cls in eviction_order:
            candidates=sorted((x for x in live if x["class"]==cls and delete_eligible(x)),
                              key=lambda x:(x["created_at"],str(x.get("id",""))))
            for item in candidates:
                if used()<=max_live_bytes: break
                live.remove(item);removed.append({"id":item.get("id"),"reason":"capacity_eviction"})
            if used()<=max_live_bytes: break
    return {"kept_records":live,"removed_records":removed,"live_bytes":sum(x["bytes"] for x in live),
      "max_live_bytes":max_live_bytes,"over_budget":max_live_bytes is not None and sum(x["bytes"] for x in live)>max_live_bytes,
      "preserved_unacked_count":sum(x["state"]!="acked" for x in live),
      "preserved_legal_hold_count":sum(bool(x.get("legal_hold")) for x in live)}

def build_demo():
    cfg={"average_eps":120,"peak_eps":300,"average_event_bytes":700,"storage_amplification":2.0,
      "retention_days":5,"maximum_outage_seconds":4*3600,"backlog_margin":1.25,
      "wal_reserve_bytes":2*1024**3,"backup_staging_copies":1,"maintenance_temp_factor":1.0,
      "operating_reserve_bytes":10*1024**3,"target_volume_utilization":0.70}
    plan=plan_capacity(cfg)
    states={}
    for name,obs in {
      "normal":{"filesystem_total_bytes":1000,"filesystem_free_bytes":500,"filesystem_total_inodes":10000,"filesystem_free_inodes":5000,"queue_bytes":100,"queue_capacity_bytes":1000,"storage_write_error_delta":0},
      "warning":{"filesystem_total_bytes":1000,"filesystem_free_bytes":250,"filesystem_total_inodes":10000,"filesystem_free_inodes":5000,"queue_bytes":750,"queue_capacity_bytes":1000,"storage_write_error_delta":0},
      "critical":{"filesystem_total_bytes":1000,"filesystem_free_bytes":100,"filesystem_total_inodes":10000,"filesystem_free_inodes":5000,"queue_bytes":900,"queue_capacity_bytes":1000,"storage_write_error_delta":0},
      "emergency":{"filesystem_total_bytes":1000,"filesystem_free_bytes":30,"filesystem_total_inodes":10000,"filesystem_free_inodes":5000,"queue_bytes":980,"queue_capacity_bytes":1000,"storage_write_error_delta":1}
    }.items(): states[name]=evaluate_pressure(obs)
    retention=apply_retention([
      {"id":"old-telemetry","class":"telemetry","created_at":0,"bytes":100,"state":"acked"},
      {"id":"old-pending","class":"telemetry","created_at":0,"bytes":120,"state":"pending"},
      {"id":"held-audit","class":"audit","created_at":0,"bytes":80,"state":"acked","legal_hold":True},
      {"id":"recent-fault","class":"fault","created_at":99000,"bytes":90,"state":"acked"}],
      now_epoch=100000,retention_days_by_class={"telemetry":0.5,"diagnostic":7,"fault":30,"audit":365},max_live_bytes=1000)
    decisions={
      "throttle_telemetry":ingest_decision("telemetry","THROTTLE_BULK",100,event_ordinal=1),
      "priority_fault_reserved":ingest_decision("fault","REJECT_NONCRITICAL",100,priority_reserve_remaining_bytes=200),
      "priority_audit_reserve_exhausted":ingest_decision("audit","REJECT_NONCRITICAL",100,priority_reserve_remaining_bytes=0)}
    drains={"feasible":recovery_drain(500000,120,200),"infeasible":recovery_drain(500000,200,180)}
    incomplete=evaluate_pressure({"filesystem_total_bytes":1000,"filesystem_free_bytes":1000})
    return {"schema_version":"1.0","task_id":"56.170","generated_at_epoch":time.time(),"data_origin":"SYNTHETIC",
      "evidence_class":"synthetic","scope":"deterministic local policy simulation; no volume writes or protocol clients",
      "capacity_plan":plan,"pressure_scenarios":states,"ingest_decisions":decisions,
      "retention":retention,"recovery_drain":drains,"missing_metrics_case":incomplete,
      "network_calls":0,"control_write_count":0,"producer_blocking_count":0,
      "host_disk_fill_attempted":False,"production_sizing_claim":False,
      "limitations":["capacity output is a formula exercise from explicit inputs, not measured target-device storage amplification",
       "retention deletes only synthetic ACKed records; live SQLite page reuse/VACUUM behavior is not exercised",
       "priority reserve is a logical policy reservation, not a physically isolated filesystem or an ASIL/SIL guarantee",
       "backpressure actions are admission-policy decisions; no control/servo producer is actually blocked or controlled",
       "alert thresholds and durations are editable project placeholders, not industry-standard settings",
       "no real Prometheus/Alertmanager, Collector, file_storage, host volume quota, disk I/O or network is exercised"]}

def main_report(path):
    report=build_demo(); target=Path(path);target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    return report
