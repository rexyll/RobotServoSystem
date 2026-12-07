#!/usr/bin/env python3
"""Offline governance audit for robot OT logging, time integrity and detections.

This tool validates declared CSV evidence and data quality gates only. It does
not install sensors, read device logs, set clocks, inspect packets or operate OT.
"""
import argparse
import csv
import json
from pathlib import Path

SCHEMAS = {
    "sources": ("ot-security-event-source-register-template.csv", [
        "source_record_id", "asset_id", "asset_class", "zone_id", "source_system",
        "event_domain", "event_category", "source_capability", "collection_mode",
        "priority", "safety_criticality", "sample_policy", "event_schema_reference",
        "clock_domain", "time_source_id", "time_quality_status", "forwarding_transport",
        "collector_id", "buffer_policy_reference", "retention_policy_reference",
        "owner", "safety_impact_assessment", "exception_id", "compensating_control", "risk_owner", "status"
    ]),
    "pipeline": ("ot-central-log-pipeline-health-template.csv", [
        "pipeline_record_id", "source_record_id", "collector_id", "destination_id",
        "transport_protocol", "tls_profile_reference", "peer_authentication_status",
        "transport_integrity_status", "at_rest_integrity_status", "access_control_reference",
        "retention_policy_reference", "expected_event_rate", "observed_event_rate",
        "dropped_event_count", "drop_rate_percent", "allowed_drop_rate_percent",
        "queue_depth", "ingest_delay_ms", "parse_error_percent",
        "clock_normalization_status", "health_status", "health_alert_rule_id", "owner", "exception_id", "compensating_control", "risk_owner", "status"
    ]),
    "time": ("ot-time-source-integrity-register-template.csv", [
        "time_source_record_id", "asset_id", "clock_domain", "time_protocol", "time_role",
        "primary_source_reference", "secondary_source_reference", "configured_source_count",
        "authentication_enabled", "secure_profile_reference", "time_scale", "timezone_policy",
        "measured_offset_us", "allowed_offset_us", "measured_jitter_us", "sync_state",
        "holdover_state", "source_health", "time_quality_log_source", "failover_test_status",
        "safety_timing_impact_assessment", "owner", "exception_id", "compensating_control", "risk_owner", "status"
    ]),
    "detections": ("ot-detection-use-case-catalog-template.csv", [
        "detection_record_id", "detection_name", "asset_scope", "attack_technique_reference",
        "attack_version", "required_event_sources", "event_fields_required", "baseline_reference",
        "analytic_logic_reference", "threshold_value", "threshold_unit", "window_seconds",
        "severity", "false_positive_conditions", "known_visibility_gaps", "response_mode",
        "functional_safety_impact_assessment", "functional_safety_approval_reference",
        "change_approval_reference", "test_plan_reference", "test_evidence_reference",
        "owner", "playbook_reference", "last_tested_utc", "review_due_utc", "detection_status"
    ]),
    "alerts": ("ot-security-alert-correlation-register-template.csv", [
        "alert_record_id", "detection_record_id", "incident_reference", "asset_id", "zone_id",
        "correlation_case_id", "event_record_ids", "first_event_utc", "last_event_utc",
        "source_time_quality", "clock_uncertainty_ms", "correlation_window_ms",
        "correlation_confidence", "severity", "alert_status", "triage_owner",
        "triage_timestamp_utc", "disposition", "incident_response_action",
        "evidence_preservation_reference", "safety_impact_assessment",
        "change_ticket_reference", "closure_reason", "verification_evidence_reference",
        "closed_utc", "reviewer"
    ]),
    "sensors": ("ot-monitoring-sensor-safety-impact-validation-template.csv", [
        "sensor_record_id", "sensor_type", "sensor_location", "monitoring_mode",
        "passive_or_inline", "asset_scope", "vendor_supported", "cpu_load_before_percent",
        "cpu_load_after_percent", "memory_before_mb", "memory_after_mb",
        "latency_before_us", "latency_after_us", "jitter_before_us", "jitter_after_us",
        "packet_loss_before_percent", "packet_loss_after_percent",
        "control_cycle_before_us", "control_cycle_after_us", "monitoring_rate_policy",
        "functional_safety_impact_assessment", "vendor_approval_reference",
        "test_window_reference", "rollback_plan_reference", "test_evidence_reference",
        "approval_id", "owner", "status"
    ])
}
PLACEHOLDERS = {"", "tbd", "planned", "not_run", "not_assessed", "unknown", "n/a"}
ACTIVE = {"enabled", "approved", "active"}
OPEN_ALERTS = {"new", "open", "triage", "acknowledged"}
CLOSED_ALERTS = {"closed", "resolved", "false_positive"}
AUTOMATED_RESPONSE = {"auto_isolate", "automated_containment", "automatic_block", "inline_block"}


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        return reader.fieldnames or [], list(reader)


def value(row, field):
    return (row.get(field) or "").strip()


def complete(row, fields):
    return all(value(row, field).lower() not in PLACEHOLDERS for field in fields)


def number(row, field):
    raw = value(row, field)
    if raw.lower() in PLACEHOLDERS:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def audit(paths):
    errors, warnings, summary = [], [], {}
    rows_by_area = {}
    for area, (filename, required) in SCHEMAS.items():
        headers, rows = read_csv(paths[area])
        rows_by_area[area] = rows
        missing = [field for field in required if field not in headers]
        if missing:
            errors.append({"area": area, "code": "MISSING_REQUIRED_HEADERS", "fields": missing})
        if len(headers) != len(set(headers)):
            errors.append({"area": area, "code": "DUPLICATE_HEADERS"})
        ids = [value(row, required[0]) for row in rows]
        ids = [item for item in ids if item]
        if len(ids) != len(set(ids)):
            errors.append({"area": area, "code": "DUPLICATE_RECORD_IDS"})
        if not rows:
            warnings.append({"area": area, "code": "NO_RECORDS"})
        summary[area] = {"rows": len(rows), "columns": len(headers)}
        for row_number, row in enumerate(rows, 2):
            if any((item or "").strip().lower() in PLACEHOLDERS for item in row.values()):
                warnings.append({"area": area, "row": row_number, "code": "INCOMPLETE_OR_PLANNED_RECORD"})

    for row_number, row in enumerate(rows_by_area["sources"], 2):
        approved = value(row, "status").lower() in ACTIVE
        critical = value(row, "safety_criticality").lower() in {"critical", "high"} or value(row, "priority").lower() in {"critical", "high"}
        collection = value(row, "collection_mode").lower()
        if approved and critical and collection in {"none", "not_supported", "not_available"}:
            if not complete(row, ["exception_id", "compensating_control", "risk_owner"]):
                errors.append({"area": "sources", "row": row_number, "code": "CRITICAL_SOURCE_WITHOUT_LOGGING_OR_EXCEPTION"})
        if approved and not complete(row, [
            "asset_id", "source_system", "event_category", "event_schema_reference",
            "clock_domain", "time_source_id", "owner", "collector_id", "buffer_policy_reference"
        ]):
            errors.append({"area": "sources", "row": row_number, "code": "APPROVED_SOURCE_MISSING_IDENTITY_OR_COLLECTION_METADATA"})
        if approved and value(row, "sample_policy").lower() in {"unlimited", "maximum", "all_raw_unbounded"}:
            errors.append({"area": "sources", "row": row_number, "code": "UNBOUNDED_LOGGING_POLICY"})
        if approved and value(row, "safety_impact_assessment").lower() not in {"pass", "not_applicable_with_evidence"}:
            errors.append({"area": "sources", "row": row_number, "code": "APPROVED_SOURCE_MISSING_SAFETY_OVERHEAD_ASSESSMENT"})

    for row_number, row in enumerate(rows_by_area["pipeline"], 2):
        approved = value(row, "status").lower() in ACTIVE
        transport_ok = value(row, "peer_authentication_status").lower() == "pass" and value(row, "transport_integrity_status").lower() == "pass"
        storage_ok = value(row, "at_rest_integrity_status").lower() == "pass"
        if approved and (not transport_ok or not storage_ok):
            if not complete(row, ["exception_id", "compensating_control", "risk_owner"]):
                errors.append({"area": "pipeline", "row": row_number, "code": "APPROVED_PIPELINE_WITHOUT_TRANSPORT_OR_STORAGE_PROTECTION"})
        if approved and not complete(row, [
            "source_record_id", "collector_id", "destination_id", "access_control_reference",
            "retention_policy_reference", "owner", "health_alert_rule_id"
        ]):
            errors.append({"area": "pipeline", "row": row_number, "code": "APPROVED_PIPELINE_MISSING_OPERATIONS_METADATA"})
        measured, allowed = number(row, "drop_rate_percent"), number(row, "allowed_drop_rate_percent")
        if approved and measured is not None and allowed is not None and measured > allowed and value(row, "health_status").lower() == "healthy":
            errors.append({"area": "pipeline", "row": row_number, "code": "LOG_DROP_EXCEEDS_LIMIT_BUT_PIPELINE_MARKED_HEALTHY"})

    for row_number, row in enumerate(rows_by_area["time"], 2):
        approved = value(row, "status").lower() in ACTIVE
        count = number(row, "configured_source_count")
        if approved and count is not None and count < 2:
            if not complete(row, ["exception_id", "compensating_control", "risk_owner"]):
                errors.append({"area": "time", "row": row_number, "code": "SINGLE_TIME_SOURCE_WITHOUT_EXCEPTION"})
        unauth = value(row, "authentication_enabled").lower() in {"no", "false", "disabled"}
        if approved and unauth and value(row, "time_protocol").lower() in {"ntp", "network_time_protocol"}:
            if not complete(row, ["exception_id", "compensating_control", "risk_owner"]):
                errors.append({"area": "time", "row": row_number, "code": "UNAUTHENTICATED_NTP_WITHOUT_COMPENSATING_CONTROL"})
        offset, limit = number(row, "measured_offset_us"), number(row, "allowed_offset_us")
        if approved and offset is not None and limit is not None and abs(offset) > limit and value(row, "sync_state").lower() in {"synchronized", "locked", "in_sync"}:
            errors.append({"area": "time", "row": row_number, "code": "TIME_OFFSET_EXCEEDS_LIMIT_BUT_MARKED_SYNCHRONIZED"})
        if approved and not complete(row, [
            "asset_id", "clock_domain", "time_protocol", "time_role",
            "primary_source_reference", "timezone_policy", "time_quality_log_source",
            "safety_timing_impact_assessment", "owner"
        ]):
            errors.append({"area": "time", "row": row_number, "code": "APPROVED_TIME_CONFIG_MISSING_CONTEXT"})

    for row_number, row in enumerate(rows_by_area["detections"], 2):
        enabled = value(row, "detection_status").lower() in ACTIVE
        if enabled and not complete(row, [
            "detection_name", "asset_scope", "required_event_sources", "event_fields_required",
            "baseline_reference", "analytic_logic_reference", "false_positive_conditions",
            "known_visibility_gaps", "test_plan_reference", "test_evidence_reference",
            "owner", "review_due_utc"
        ]):
            errors.append({"area": "detections", "row": row_number, "code": "ENABLED_DETECTION_MISSING_SOURCES_OR_VALIDATION"})
        if enabled and value(row, "response_mode").lower() in AUTOMATED_RESPONSE:
            if value(row, "functional_safety_impact_assessment").lower() != "pass" or not complete(
                row, ["functional_safety_approval_reference", "change_approval_reference", "test_evidence_reference"]
            ):
                errors.append({"area": "detections", "row": row_number, "code": "AUTOMATED_RESPONSE_WITHOUT_SAFETY_APPROVAL_AND_TESTS"})

    for row_number, row in enumerate(rows_by_area["alerts"], 2):
        status = value(row, "alert_status").lower()
        severity = value(row, "severity").lower()
        if status in OPEN_ALERTS and severity in {"critical", "high"} and not complete(
            row, ["triage_owner", "incident_reference", "triage_timestamp_utc", "evidence_preservation_reference"]
        ):
            errors.append({"area": "alerts", "row": row_number, "code": "HIGH_ALERT_MISSING_TRIAGE_OR_EVIDENCE_OWNER"})
        if status in CLOSED_ALERTS and not complete(
            row, ["disposition", "closure_reason", "verification_evidence_reference", "closed_utc", "reviewer"]
        ):
            errors.append({"area": "alerts", "row": row_number, "code": "CLOSED_ALERT_MISSING_DISPOSITION_OR_EVIDENCE"})
        uncertainty = number(row, "clock_uncertainty_ms")
        window = number(row, "correlation_window_ms")
        poor_time = value(row, "source_time_quality").lower() in {"poor", "unsynchronized", "unknown", "not_assessed"}
        if severity in {"critical", "high"} and value(row, "correlation_confidence").lower() == "high" and poor_time and uncertainty is not None and window is not None and uncertainty > window:
            errors.append({"area": "alerts", "row": row_number, "code": "HIGH_CONFIDENCE_CORRELATION_EXCEEDS_CLOCK_UNCERTAINTY"})

    for row_number, row in enumerate(rows_by_area["sensors"], 2):
        approved = value(row, "status").lower() in ACTIVE
        inline = value(row, "passive_or_inline").lower() == "inline" or value(row, "monitoring_mode").lower() in {"inline_ips", "inline_block"}
        if approved and inline:
            if value(row, "vendor_supported").lower() != "yes" or value(row, "functional_safety_impact_assessment").lower() != "pass":
                errors.append({"area": "sensors", "row": row_number, "code": "INLINE_SENSOR_WITHOUT_VENDOR_OR_SAFETY_APPROVAL"})
            if not complete(row, ["test_window_reference", "rollback_plan_reference", "test_evidence_reference", "approval_id"]):
                errors.append({"area": "sensors", "row": row_number, "code": "INLINE_SENSOR_MISSING_TEST_OR_ROLLBACK_EVIDENCE"})
        if approved and not inline and value(row, "monitoring_mode").lower() == "host_agent":
            if value(row, "functional_safety_impact_assessment").lower() != "pass" or not complete(
                row, ["test_window_reference", "test_evidence_reference", "approval_id"]
            ):
                errors.append({"area": "sensors", "row": row_number, "code": "HOST_AGENT_MISSING_RESOURCE_OR_SAFETY_VALIDATION"})
    return {"ok": not errors, "summary": summary, "errors": errors, "warnings": warnings}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for area in SCHEMAS:
        parser.add_argument("--" + area, required=True, type=Path)
    args = parser.parse_args()
    try:
        result = audit({area: getattr(args, area) for area in SCHEMAS})
    except (OSError, csv.Error) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
