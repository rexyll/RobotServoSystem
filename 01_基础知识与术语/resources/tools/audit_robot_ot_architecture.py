#!/usr/bin/env python3
"""Offline governance audit for robot OT zones, conduits, DMZ and zero-trust policies."""
import argparse
import csv
import json
from pathlib import Path

SCHEMAS = {
    "zones": ["zone_id","zone_name","functional_scope","asset_ids","trust_level","criticality","safety_related","management_authority","physical_boundary_reference","logical_boundary_reference","default_policy","monitoring_requirement","owner","risk_assessment_reference","exception_id","compensating_control","risk_owner","review_due_utc","status"],
    "conduits": ["conduit_rule_id","source_zone","source_asset_or_identity","destination_zone","destination_asset_or_resource","direction","protocol","port_or_service","initiator","access_type","business_purpose","authentication_method","encryption_status","allowed_schedule","change_ticket","owner","approver","approval_reference","expiry_utc","functional_safety_impact_assessment","real_time_impact_assessment","test_evidence_reference","rollback_plan_reference","rule_action","status"],
    "dmz": ["dmz_service_id","service_name","service_function","service_zone","source_zone","destination_zone","listen_interfaces","protocols_and_ports","service_identity","authentication_method","admin_access_path","dual_homed","forwarding_mode","logging_enabled","availability_design","fail_safe_behavior","owner","vendor_support_reference","safety_impact_assessment","change_approval","rollback_reference","review_due_utc","status"],
    "zt": ["policy_id","subject_identity","subject_type","subject_mfa","device_identity","device_posture_reference","resource_id","resource_zone","workflow_or_ticket","permitted_operations","session_window","context_conditions","policy_decision","policy_engine_reference","policy_version","legacy_device","compensating_gateway","session_recording","command_audit","break_glass_policy","owner","approver","approval_reference","expiry_utc","review_due_utc","test_evidence_reference","status"],
    "changes": ["change_id","change_scope","affected_zones","affected_assets","network_device_or_policy","change_reason","baseline_topology_reference","baseline_acl_reference","control_cycle_before_us","control_cycle_after_us","latency_before_us","latency_after_us","jitter_before_us","jitter_after_us","packet_loss_before_percent","packet_loss_after_percent","wkc_or_bus_health_before","wkc_or_bus_health_after","dc_offset_before_us","dc_offset_after_us","safety_diagnostic_before","safety_diagnostic_after","failover_test_result","maintenance_window","vendor_support_reference","functional_safety_impact_assessment","real_time_impact_assessment","rollback_plan_reference","test_evidence_reference","approval_reference","owner","status"]
}
PLACEHOLDERS={"","tbd","planned","not_run","not_assessed","unknown","n/a"}
ACTIVE={"approved","enabled","active"}
def read(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        r=csv.DictReader(f); return r.fieldnames or [],list(r)
def v(row,key): return (row.get(key) or "").strip()
def complete(row,fields): return all(v(row,k).lower() not in PLACEHOLDERS for k in fields)
def audit(paths):
    errors=[]; warnings=[]; data={}
    for area,required in SCHEMAS.items():
        headers,rows=read(paths[area]); data[area]=rows
        missing=[x for x in required if x not in headers]
        if missing: errors.append({"area":area,"code":"MISSING_REQUIRED_HEADERS","fields":missing})
        if len(headers)!=len(set(headers)): errors.append({"area":area,"code":"DUPLICATE_HEADERS"})
        ids=[v(x,required[0]) for x in rows if v(x,required[0])]
        if len(ids)!=len(set(ids)): errors.append({"area":area,"code":"DUPLICATE_IDS"})
        if not rows: warnings.append({"area":area,"code":"NO_RECORDS"})
        for n,row in enumerate(rows,2):
            if any((x or "").strip().lower() in PLACEHOLDERS for x in row.values()):
                warnings.append({"area":area,"row":n,"code":"INCOMPLETE_OR_PLANNED_RECORD"})
    zones={v(x,"zone_id"):x for x in data["zones"] if v(x,"zone_id")}
    for n,row in enumerate(data["zones"],2):
        active=v(row,"status").lower() in ACTIVE
        if active and v(row,"default_policy").lower() not in {"deny_by_default","deny_all_permit_exception"}:
            errors.append({"area":"zones","row":n,"code":"ACTIVE_ZONE_NOT_DEFAULT_DENY"})
        if active and not complete(row,["zone_name","functional_scope","asset_ids","trust_level","criticality","owner","risk_assessment_reference","review_due_utc"]):
            errors.append({"area":"zones","row":n,"code":"ACTIVE_ZONE_MISSING_SCOPE_OR_OWNER"})
        if active and v(row,"safety_related").lower() in {"yes","true"} and not complete(row,["physical_boundary_reference","logical_boundary_reference"]):
            if not complete(row,["exception_id","compensating_control","risk_owner"]):
                errors.append({"area":"zones","row":n,"code":"SAFETY_ZONE_MISSING_BOUNDARY_OR_EXCEPTION"})
    for n,row in enumerate(data["conduits"],2):
        active=v(row,"status").lower() in ACTIVE
        src=v(row,"source_zone"); dst=v(row,"destination_zone")
        if active and (src not in zones or dst not in zones):
            errors.append({"area":"conduits","row":n,"code":"CONDUIT_REFERENCES_UNKNOWN_ZONE"})
        if active and not complete(row,["source_asset_or_identity","destination_asset_or_resource","direction","protocol","port_or_service","business_purpose","owner","approver","approval_reference","expiry_utc"]):
            errors.append({"area":"conduits","row":n,"code":"ACTIVE_CONDUIT_MISSING_PURPOSE_OR_APPROVAL"})
        if active and v(row,"rule_action").lower() not in {"allow","permit"}:
            errors.append({"area":"conduits","row":n,"code":"ACTIVE_CONDUIT_NOT_EXPLICITLY_ALLOWED"})
        if active and src.upper() in {"Z-ENT","ENTERPRISE","IT"} and dst.upper() in {"Z-CELL","Z-DRIVE","Z-SAFETY","CONTROL","ROBOT_CONTROL"}:
            errors.append({"area":"conduits","row":n,"code":"DIRECT_ENTERPRISE_TO_CONTROL_CONDUIT"})
        if active and v(row,"access_type").lower() in {"control","write","engineering","admin","management"}:
            if not complete(row,["authentication_method","change_ticket","functional_safety_impact_assessment","real_time_impact_assessment","test_evidence_reference","rollback_plan_reference"]):
                errors.append({"area":"conduits","row":n,"code":"PRIVILEGED_CONDUIT_MISSING_AUTH_OR_SAFETY_VALIDATION"})
    for n,row in enumerate(data["dmz"],2):
        active=v(row,"status").lower() in ACTIVE
        if active and v(row,"dual_homed").lower() in {"yes","true"} and v(row,"forwarding_mode").lower() in {"bridge","transparent_bridge","ip_forward_unrestricted"}:
            errors.append({"area":"dmz","row":n,"code":"UNCONTROLLED_DUAL_HOMED_BRIDGE"})
        if active and v(row,"service_zone").upper() not in {"Z-DMZ","DMZ"}:
            errors.append({"area":"dmz","row":n,"code":"DMZ_SERVICE_OUTSIDE_DMZ_ZONE"})
        if active and not complete(row,["service_function","source_zone","destination_zone","service_identity","authentication_method","admin_access_path","logging_enabled","owner","review_due_utc"]):
            errors.append({"area":"dmz","row":n,"code":"ACTIVE_DMZ_SERVICE_MISSING_IDENTITY_OR_AUDIT"})
        if active and v(row,"logging_enabled").lower() not in {"yes","true","enabled"}:
            errors.append({"area":"dmz","row":n,"code":"ACTIVE_DMZ_SERVICE_WITHOUT_LOGGING"})
    for n,row in enumerate(data["zt"],2):
        active=v(row,"status").lower() in ACTIVE
        if active and not complete(row,["subject_identity","subject_type","device_identity","resource_id","resource_zone","workflow_or_ticket","permitted_operations","session_window","policy_decision","policy_engine_reference","owner","approver","approval_reference","expiry_utc","test_evidence_reference"]):
            errors.append({"area":"zt","row":n,"code":"ACTIVE_ZT_POLICY_MISSING_SUBJECT_DEVICE_RESOURCE_WORKFLOW"})
        if active and v(row,"policy_decision").lower() not in {"allow","deny","step_up","manual_approval","read_only"}:
            errors.append({"area":"zt","row":n,"code":"INVALID_ZT_POLICY_DECISION"})
        if active and v(row,"legacy_device").lower() in {"yes","true"} and not complete(row,["compensating_gateway","session_recording","command_audit","break_glass_policy"]):
            errors.append({"area":"zt","row":n,"code":"LEGACY_DEVICE_WITHOUT_COMPENSATING_CONTROLS"})
        if active and v(row,"subject_mfa").lower() not in {"yes","true","not_applicable_with_evidence"}:
            if not complete(row,["exception_id","compensating_gateway","approval_reference"]):
                errors.append({"area":"zt","row":n,"code":"PRIVILEGED_ACCESS_WITHOUT_MFA_OR_EXCEPTION"})
    for n,row in enumerate(data["changes"],2):
        active=v(row,"status").lower() in ACTIVE
        if active and not complete(row,["baseline_topology_reference","baseline_acl_reference","maintenance_window","functional_safety_impact_assessment","real_time_impact_assessment","rollback_plan_reference","test_evidence_reference","approval_reference","owner"]):
            errors.append({"area":"changes","row":n,"code":"APPROVED_NETWORK_CHANGE_MISSING_SAFETY_TEST_OR_ROLLBACK"})
        if active and (v(row,"functional_safety_impact_assessment").lower()!="pass" or v(row,"real_time_impact_assessment").lower()!="pass"):
            errors.append({"area":"changes","row":n,"code":"APPROVED_NETWORK_CHANGE_WITHOUT_PASS_IMPACT_ASSESSMENT"})
    return {"ok":not errors,"summary":{k:{"rows":len(vv),"columns":len(read(paths[k])[0])} for k,vv in data.items()},"errors":errors,"warnings":warnings}
def main():
    p=argparse.ArgumentParser()
    for k in SCHEMAS: p.add_argument("--"+k,required=True,type=Path)
    a=p.parse_args()
    try: result=audit({k:getattr(a,k) for k in SCHEMAS})
    except (OSError,csv.Error) as e:
        print(json.dumps({"ok":False,"error":str(e)})); return 2
    print(json.dumps(result,indent=2)); return 0 if result["ok"] else 1
if __name__=="__main__": raise SystemExit(main())
