#!/usr/bin/env python3
"""Lightweight structural validator for Robot Servo FRACAS v1; stdlib only."""
import csv, json, sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schemas/servo-fracas-event-v1.schema.json"
FIXTURE = ROOT / "examples/servo-fracas-synthetic-example-v1.json"
TABLES = {
 "servo-fracas-event-register-v1.csv": ["event_id","revision","status","disposition","asset_id","robot_id","axis_id","component_id","serial_number","manufacturer","model","hardware_revision","firmware_version","configuration_id","occurred_at","occurrence_status","detected_at","reported_at","acknowledged_at","impact_start_at","shutdown_at","verified_at","available_at","production_released_at","closed_at","reported_by_role","symptom_summary","source_system","work_order_id","data_origin","evidence_grade","root_cause_status","closure_summary","created_at","updated_at"],
 "servo-fracas-failure-item-v1.csv": ["failure_item_id","event_id","revision","item_role","component_id","part_number","serial_number","manufacturer","model","hardware_revision","firmware_version","failure_mode_code","failure_mode_label","failure_cause_code","failure_cause_label","failure_mechanism_code","failure_mechanism_label","local_effect","system_effect","severity","detectability","classification_scheme","classification_edition","mapping_status","disposition","notes","symptom_scheme_id","symptom_scheme_version","symptom_code","failure_mode_scheme_id","failure_mode_scheme_version","failure_cause_scheme_id","failure_cause_scheme_version","failure_mechanism_scheme_id","failure_mechanism_scheme_version"],
 "servo-fracas-exposure-measurement-v1.csv": ["exposure_id","event_id","asset_id","window_start","window_end","exposure_type","value","unit","counter_name","counter_value","counter_reset_status","measurement_method","uncertainty_value","uncertainty_unit","evidence_id","source_system","notes"],
 "servo-fracas-maintenance-activity-v1.csv": ["activity_id","event_id","activity_type","start_at","end_at","equipment_state","counts_toward_equipment_downtime","concurrency_group_id","labor_seconds","work_order_id","performed_by_role","activity_result","notes"],
 "servo-fracas-corrective-action-v1.csv": ["action_id","event_id","action_type","title","description","owner_role","opened_at","due_at","implemented_at","verification_start_at","verification_end_at","verification_method","effectiveness_status","configuration_scope","recurrence_check_window","status","evidence_id","notes"],
 "servo-fracas-evidence-register-v1.csv": ["evidence_id","event_id","related_record_type","related_record_id","evidence_type","uri","sha256","media_type","acquired_at","acquired_by_role","source_system","acquisition_method","originality","chain_of_custody_ref","confidentiality","retention_until","notes"],
}
def require(ok, message):
    if not ok: raise ValueError(message)
def main():
    schema=json.loads(SCHEMA.read_text(encoding="utf-8"))
    require(schema.get("$schema","").endswith("2020-12/schema"), "unexpected schema dialect")
    require(schema.get("additionalProperties") is False, "root must reject additional properties")
    fixture=json.loads(FIXTURE.read_text(encoding="utf-8"))
    require(fixture["record_type"]=="failure_event" and fixture["schema_version"]=="1.0.0", "fixture type/version mismatch")
    require(fixture["data_origin"]=="synthetic" and fixture["evidence_grade"]=="SYNTHETIC", "fixture must remain synthetic")
    require(fixture["event_id"].startswith("SYN-"), "fixture event ID must be synthetic")
    for filename, expected in TABLES.items():
        with (ROOT/"templates"/filename).open(newline="",encoding="utf-8") as f:
            actual=next(csv.reader(f))
        require(actual==expected, f"{filename}: header mismatch")
        require(len(actual)==len(set(actual)), f"{filename}: duplicate header")
    relations=fixture["relations"]
    for key in ("failure_item_ids","exposure_ids","activity_ids","corrective_action_ids","evidence_ids"):
        require(isinstance(relations.get(key),list), f"missing relation list {key}")
        require(all(x.startswith("SYN-") for x in relations[key]), f"non-synthetic relation in {key}")
    event_time=fixture["event_time"]
    stamps=[event_time.get(k) for k in ("detected_at","shutdown_at","verified_at","available_at")]
    parsed=[datetime.fromisoformat(x.replace("Z","+00:00")) for x in stamps if x]
    require(parsed==sorted(parsed), "fixture event timestamps are not ordered")
    print("PASS: schema JSON syntax/root guard; synthetic fixture invariants; six CSV headers; relation IDs; timestamp order")
if __name__=="__main__":
    try: main()
    except Exception as exc:
        print(f"FAIL: {exc}",file=sys.stderr); sys.exit(1)
