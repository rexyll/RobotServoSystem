#!/usr/bin/env python3
"""Offline governance audit only; never scans or changes a live OT network."""
from __future__ import annotations
import argparse, csv, json, sys
PLACEHOLDERS={"","TBD","N/A","not_run","not_assessed","planned","pending","unknown"}
def read_csv(path):
    with open(path,newline="",encoding="utf-8-sig") as f: return list(csv.DictReader(f))
def val(row,key): return (row.get(key) or "").strip()
def is_set(row,key): return val(row,key).lower() not in {x.lower() for x in PLACEHOLDERS}
def audit(args):
    errors,warnings,counts=[],[],{}
    specs={
      "plan":(args.plan,["test_plan_id","environment","scope_asset_ids","test_type","authorization_id","ot_owner","safety_observer","test_lead","rollback_owner","abort_criteria","rollback_plan","status","approval_status"]),
      "firewall":(args.firewall,["test_case_id","rule_id","source_zone","destination_zone","protocol","expected_result","test_method","environment","result","status"]),
      "faults":(args.faults,["fault_test_id","fault_scenario","environment","method_class","production_authorized","expected_degraded_behavior","expected_safe_state","abort_criteria","rollback_plan","status"]),
      "criteria":(args.criteria,["acceptance_id","failure_condition","requirement_source","expected_control_behavior","safe_state_definition","measurement_method","pass_fail_rule","status"]),
      "recovery":(args.recovery,["release_id","test_plan_id","rollback_executed","rollback_result","safety_function_check","independent_review","safety_approval","ot_owner_approval","release_decision","status"])}
    data={}
    for name,(path,required) in specs.items():
        rows=read_csv(path); data[name]=rows; counts[name]=len(rows)
        if not rows: errors.append(f"{name}: EMPTY_FILE")
        for i,row in enumerate(rows,2):
            missing=[k for k in required if k not in row]
            if missing: errors.append(f"{name}:{i}: MISSING_COLUMNS:{','.join(missing)}"); continue
            for k in required:
                if not val(row,k): errors.append(f"{name}:{i}: EMPTY_REQUIRED:{k}")
            if any(not is_set(row,k) for k in required): warnings.append(f"{name}:{i}: INCOMPLETE_OR_PLANNED_RECORD")
    for i,r in enumerate(data["plan"],2):
        if val(r,"status").lower() in {"approved","authorized","ready"}:
            for k in ["authorization_id","ot_owner","safety_observer","test_lead","rollback_owner","abort_criteria","rollback_plan","maintenance_window_start","maintenance_window_end"]:
                if not is_set(r,k): errors.append(f"plan:{i}: AUTHORIZATION_GATE_MISSING:{k}")
            if val(r,"approval_status").lower() not in {"approved","signed"}: errors.append(f"plan:{i}: APPROVAL_NOT_GRANTED")
        if val(r,"test_type").lower() in {"penetration_test","active_scan","fault_injection","network_disruption"} and val(r,"environment").lower() in {"production","field","live"} and val(r,"approval_status").lower() not in {"approved","signed"}:
            errors.append(f"plan:{i}: ACTIVE_PRODUCTION_TEST_NOT_AUTHORIZED")
    for i,r in enumerate(data["firewall"],2):
        if val(r,"result").lower() in {"pass","fail"}:
            for k in ["authorization_id","change_ticket","window_id","reviewer","traffic_capture_ref","firewall_log_ref"]:
                if not is_set(r,k): errors.append(f"firewall:{i}: EXECUTED_TEST_EVIDENCE_MISSING:{k}")
            if val(r,"control_impact_observed").lower() in {"yes","unknown"} and val(r,"rollback_required").lower() not in {"yes","true"}:
                errors.append(f"firewall:{i}: CONTROL_IMPACT_WITHOUT_ROLLBACK_FLAG")
        if val(r,"expected_result").lower()=="deny" and val(r,"actual_result").lower()=="allow":
            errors.append(f"firewall:{i}: UNAUTHORIZED_FLOW_ALLOWED")
        if val(r,"expected_result").lower()=="allow" and val(r,"actual_result").lower()=="deny":
            warnings.append(f"firewall:{i}: REQUIRED_FLOW_BLOCKED_REVIEW_OPERATIONAL_IMPACT")
    for i,r in enumerate(data["faults"],2):
        live=val(r,"environment").lower() in {"production","field","live"}
        active=val(r,"method_class").lower() in {"active","physical","network_disruption","fault_injection"}
        if live and active and val(r,"production_authorized").lower() not in {"true","yes"}:
            errors.append(f"faults:{i}: LIVE_ACTIVE_FAULT_INJECTION_NOT_AUTHORIZED")
        if val(r,"result").lower() in {"pass","fail"}:
            for k in ["authorization_id","safety_analysis_ref","backup_reference","baseline_reference","evidence_ref","reviewer"]:
                if not is_set(r,k): errors.append(f"faults:{i}: EXECUTED_FAULT_EVIDENCE_MISSING:{k}")
        if live and active and val(r,"production_authorized").lower() in {"true","yes"}:
            for k in ["authorization_id","safety_analysis_ref","maintenance_window","abort_criteria","rollback_plan"]:
                if not is_set(r,k): errors.append(f"faults:{i}: LIVE_FAULT_GATE_MISSING:{k}")
    for i,r in enumerate(data["criteria"],2):
        limits=[k for k in ["servo_cycle_limit_source","latency_jitter_limit_source","packet_loss_limit_source","wkc_limit_source","dc_limit_source","watchdog_limit_source","fsoe_limit_source","recovery_time_limit_source"] if not is_set(r,k)]
        if val(r,"status").lower() in {"approved","accepted"} and limits: errors.append(f"criteria:{i}: ACCEPTED_WITHOUT_DERIVED_LIMIT_SOURCES:{','.join(limits)}")
        if val(r,"status").lower() in {"approved","accepted"} and not is_set(r,"independent_reviewer"): errors.append(f"criteria:{i}: ACCEPTANCE_WITHOUT_INDEPENDENT_REVIEW")
    for i,r in enumerate(data["recovery"],2):
        if val(r,"release_decision").lower()=="release":
            for k in ["rollback_result","asset_integrity_check","firmware_program_parameter_check","network_path_check","servo_function_check","safety_function_check","operator_visibility_check","alarm_log_check","independent_review","safety_approval","ot_owner_approval","evidence_manifest_ref"]:
                if not is_set(r,k): errors.append(f"recovery:{i}: RELEASE_GATE_MISSING:{k}")
            if val(r,"rollback_executed").lower() in {"yes","true"} and val(r,"rollback_result").lower() not in {"pass","passed"}: errors.append(f"recovery:{i}: ROLLBACK_NOT_PASSED")
            if val(r,"safety_approval").lower() not in {"approved","pass","passed"}: errors.append(f"recovery:{i}: SAFETY_APPROVAL_NOT_GRANTED")
            if val(r,"ot_owner_approval").lower() not in {"approved","pass","passed"}: errors.append(f"recovery:{i}: OT_OWNER_APPROVAL_NOT_GRANTED")
    return {"ok":not errors,"counts":counts,"errors":errors,"warnings":warnings,"scope":"offline governance/data-quality audit only; no live OT activity performed"}
def main():
    p=argparse.ArgumentParser()
    for n in ["plan","firewall","faults","criteria","recovery"]: p.add_argument("--"+n,required=True)
    a=p.parse_args(); result=audit(a); print(json.dumps(result,ensure_ascii=False,indent=2)); return 0 if result["ok"] else 1
if __name__=="__main__": sys.exit(main())
