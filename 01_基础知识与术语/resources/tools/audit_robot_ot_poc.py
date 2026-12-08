#!/usr/bin/env python3
"""Offline audit for robot OT monitoring PoC plans, synthetic evidence and safety gates."""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

SCHEMAS = {
    "environment": ["environment_id", "site_scope", "lab_isolation", "real_device_present", "network_egress", "runtime_version", "time_source", "dataset_classification", "owner", "approval_reference", "status"],
    "sources": ["source_id", "asset_id", "asset_type", "interface_profile", "scenario", "seed", "rate_eps", "data_origin", "evidence_class", "retention_policy", "status"],
    "schema": ["schema_id", "schema_version", "required_fields", "timestamp_fields", "identity_fields", "compatibility_policy", "validator_reference", "owner", "status"],
    "adapters": ["test_id", "adapter_type", "access_mode", "allowed_operations", "forbidden_operations", "authentication_profile", "timeout_ms", "retry_policy", "idempotency_key", "expected_result", "evidence_reference", "owner", "status"],
    "e2e": ["test_id", "flow_stage", "scenario", "precondition", "expected_result", "actual_result", "test_result", "evidence_reference", "data_origin", "evidence_class", "critical_gate", "status"],
    "faults": ["fault_id", "layer", "injection_method", "affected_component", "expected_behavior", "queue_limit", "backpressure_policy", "recovery_condition", "safety_gate", "approval_reference", "status"],
    "evidence": ["evidence_id", "test_id", "artifact_path", "evidence_class", "data_origin", "capture_time_utc", "integrity_sha256", "reviewer", "decision", "status"],
    "summary": ["run_id", "started_at_utc", "ended_at_utc", "scenario", "seed", "generated_count", "accepted_count", "partial_count", "rejected_count", "duplicate_count", "loss_count", "queue_high_watermark", "result", "data_origin", "evidence_class", "owner"],
}
PLACEHOLDERS = {"", "TBD", "planned", "not_run", "not_assessed", "unknown", "N/A", "n/a"}
ACTIVE = {"active", "approved", "executed", "passed", "accepted"}
READ_ONLY = {"read_only", "passive", "export_only"}
WRITE_WORDS = {"write", "write_value", "write_node", "method_call", "control", "move", "motion", "setpoint", "command"}


def read_csv(path, kind):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = reader.fieldnames or []
        rows = list(reader)
    errors = ["MISSING_COLUMN:" + column for column in SCHEMAS[kind] if column not in headers]
    return rows, errors


def value(row, key):
    return (row.get(key) or "").strip()


def tokens(raw):
    return {item.strip().lower().replace("-", "_") for item in re.split(r"[;,| ]+", raw or "") if item.strip()}


def audit_table(path, kind):
    rows, errors = read_csv(path, kind)
    warnings = []
    for line, row in enumerate(rows, 2):
        status = value(row, "status").lower()
        if kind == "environment" and status in ACTIVE:
            if value(row, "lab_isolation").lower() != "yes" or value(row, "real_device_present").lower() != "no":
                errors.append(f"ROW_{line}_APPROVED_POC_MUST_BE_ISOLATED_WITHOUT_REAL_DEVICES")
            if value(row, "network_egress").lower() not in {"disabled", "deny_by_default", "allow_listed"}:
                errors.append(f"ROW_{line}_POC_EGRESS_NOT_RESTRICTED")
            if any(value(row, field) in PLACEHOLDERS for field in ("owner", "approval_reference", "dataset_classification")):
                errors.append(f"ROW_{line}_APPROVED_ENVIRONMENT_MISSING_GOVERNANCE")
        elif kind == "sources" and status in ACTIVE:
            if value(row, "data_origin") != "SYNTHETIC" or value(row, "evidence_class") != "synthetic":
                errors.append(f"ROW_{line}_SOURCE_MISSING_SYNTHETIC_LABEL")
            if value(row, "scenario") not in {"normal", "duplicate", "out_of_order", "clock_skew", "drop", "corrupt_schema"}:
                errors.append(f"ROW_{line}_UNKNOWN_SYNTHETIC_SCENARIO")
            try:
                if int(value(row, "seed")) < 0 or float(value(row, "rate_eps")) < 0:
                    raise ValueError("negative")
            except ValueError:
                errors.append(f"ROW_{line}_SOURCE_SEED_OR_RATE_INVALID")
        elif kind == "schema" and status in ACTIVE:
            if value(row, "schema_version") != "1.0":
                errors.append(f"ROW_{line}_UNSUPPORTED_CANONICAL_SCHEMA_VERSION")
            required = tokens(value(row, "required_fields"))
            if not {"event_id", "occurred_at", "observed_at", "asset", "data_origin", "evidence_class"}.issubset(required):
                errors.append(f"ROW_{line}_CANONICAL_SCHEMA_REQUIRED_FIELDS_INCOMPLETE")
        elif kind == "adapters" and status in ACTIVE:
            if value(row, "access_mode").lower() not in READ_ONLY:
                errors.append(f"ROW_{line}_ADAPTER_NOT_READ_ONLY")
            allowed = tokens(value(row, "allowed_operations"))
            forbidden = tokens(value(row, "forbidden_operations"))
            if allowed & WRITE_WORDS:
                errors.append(f"ROW_{line}_ADAPTER_ALLOWS_CONTROL_OR_WRITE_OPERATION")
            if not forbidden & {"write", "control", "move", "command"}:
                errors.append(f"ROW_{line}_ADAPTER_FORBIDDEN_OPERATIONS_NOT_DECLARED")
            if any(value(row, field) in PLACEHOLDERS for field in ("authentication_profile", "timeout_ms", "retry_policy", "owner")):
                errors.append(f"ROW_{line}_ACTIVE_ADAPTER_CONTRACT_INCOMPLETE")
        elif kind == "e2e" and value(row, "test_result").lower() in {"passed", "pass"}:
            if value(row, "evidence_reference") in PLACEHOLDERS:
                errors.append(f"ROW_{line}_PASSED_E2E_WITHOUT_EVIDENCE")
            if value(row, "data_origin") != "SYNTHETIC" or value(row, "evidence_class") != "synthetic":
                errors.append(f"ROW_{line}_PASSED_E2E_MISSING_SYNTHETIC_PROVENANCE")
        elif kind == "faults" and status == "executed":
            if value(row, "safety_gate").lower() not in {"approved", "simulator_only"}:
                errors.append(f"ROW_{line}_FAULT_INJECTION_WITHOUT_SAFETY_GATE")
            if value(row, "approval_reference") in PLACEHOLDERS:
                errors.append(f"ROW_{line}_FAULT_INJECTION_WITHOUT_APPROVAL_REFERENCE")
            if any(term in value(row, "affected_component").lower() for term in ("production", "live-drive", "real-plc", "real-robot")):
                errors.append(f"ROW_{line}_REAL_OT_FAULT_INJECTION_OUT_OF_SCOPE")
        elif kind == "evidence" and value(row, "decision").lower() in {"accepted", "approved"}:
            if value(row, "evidence_class") != "synthetic" or value(row, "data_origin") != "SYNTHETIC":
                errors.append(f"ROW_{line}_ACCEPTED_EVIDENCE_MISSING_SYNTHETIC_PROVENANCE")
            if not re.fullmatch(r"[0-9a-fA-F]{64}", value(row, "integrity_sha256")):
                errors.append(f"ROW_{line}_ACCEPTED_EVIDENCE_MISSING_SHA256")
            if any(value(row, field) in PLACEHOLDERS for field in ("artifact_path", "reviewer", "capture_time_utc")):
                errors.append(f"ROW_{line}_ACCEPTED_EVIDENCE_METADATA_INCOMPLETE")
        elif kind == "summary" and status in ACTIVE:
            if value(row, "data_origin") != "SYNTHETIC" or value(row, "evidence_class") != "synthetic":
                errors.append(f"ROW_{line}_RUN_SUMMARY_MISSING_SYNTHETIC_PROVENANCE")
            for field in ("generated_count", "accepted_count", "rejected_count", "duplicate_count", "loss_count"):
                try:
                    if int(value(row, field)) < 0:
                        raise ValueError("negative")
                except ValueError:
                    errors.append(f"ROW_{line}_INVALID_COUNT_{field.upper()}")
    return {"kind": kind, "file": str(path), "rows": len(rows), "ok": not errors,
            "errors": errors, "warnings": warnings}


def audit_events(path):
    from simulate_robot_ot_poc_pipeline import validate_event
    errors = []
    warnings = []
    count = 0
    seen = set()
    with Path(path).open(encoding="utf-8") as handle:
        for line, raw in enumerate(handle, 1):
            if not raw.strip():
                continue
            count += 1
            try:
                event = json.loads(raw)
            except json.JSONDecodeError:
                errors.append(f"LINE_{line}_INVALID_JSON")
                continue
            event_errors = validate_event(event)
            errors.extend(f"LINE_{line}_{item}" for item in event_errors)
            event_id = event.get("event_id") if isinstance(event, dict) else None
            if event_id and event_id in seen:
                warnings.append(f"LINE_{line}_DUPLICATE_EVENT_ID")
            elif event_id:
                seen.add(event_id)
    return {"kind": "events", "file": str(path), "rows": count, "ok": not errors,
            "errors": errors, "warnings": warnings}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for kind in SCHEMAS:
        parser.add_argument("--" + kind, type=Path, required=True)
    parser.add_argument("--events", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    results = [audit_table(getattr(args, kind), kind) for kind in SCHEMAS]
    results.append(audit_events(args.events))
    report = {"ok": all(item["ok"] for item in results), "audits": results,
              "scope": "offline synthetic PoC only", "control_write_count": 0, "network_calls": 0}
    rendered = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
