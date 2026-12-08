#!/usr/bin/env python3
"""Audit Robot OT OpenTelemetry file_storage evidence templates and smoke reports."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


TEMPLATE_SCHEMAS: dict[str, tuple[str, ...]] = {
    "robot-ot-collector-version-compatibility-template.csv": (
        "component_id", "distribution", "collector_version", "release_date",
        "component_stability", "component_present", "os_arch", "config_schema_valid",
        "config_sha256", "binary_sha256", "sbom_review", "owner", "review_date",
        "decision", "evidence_ref",
    ),
    "robot-ot-file-storage-integration-evidence-template.csv": (
        "run_id", "run_date_utc", "collector_distribution", "collector_version",
        "binary_sha256", "config_sha256", "os_kernel", "storage_filesystem",
        "mount_options", "storage_dir", "fsync", "max_size_per_db_bytes",
        "queue_size", "sizer", "retry_max_elapsed_time", "accepted_event_count",
        "db_files_nonempty", "exit_mode", "restarted_same_storage",
        "delivered_request_count", "unique_payload_count", "duplicate_request_count",
        "missing_event_count", "elapsed_recovery_seconds", "evidence_class",
        "production_release_authorized", "reviewer", "evidence_uri",
    ),
    "robot-ot-file-storage-recovery-drill-template.csv": (
        "scenario_id", "scenario", "environment", "authorization_id", "preconditions",
        "fault_method", "expected_behavior", "observed_behavior", "storage_integrity",
        "accepted_count", "delivered_count", "missing_count", "duplicate_deliveries",
        "duplicate_side_effects", "rpo_seconds", "rto_seconds", "backlog_drain_seconds",
        "stop_trigger", "rollback_action", "approval", "evidence_ref",
    ),
    "robot-ot-file-storage-backup-restore-evidence-template.csv": (
        "backup_id", "source_collector_version", "source_config_sha256", "source_volume_id",
        "source_storage_path", "quiesced", "backup_method", "backup_started_utc",
        "backup_completed_utc", "source_hash", "backup_hash", "independent_failure_domain",
        "encryption", "key_owner", "retention_policy", "restore_environment",
        "restored_collector_version", "restored_config_sha256", "restore_completed_utc",
        "integrity_check", "event_id_reconciliation", "sequence_gap_count",
        "duplicate_delivery_count", "approval", "evidence_ref",
    ),
    "robot-ot-collector-operations-acceptance-template.csv": (
        "control_id", "control", "metric_or_log_source", "metric_name", "expected_behavior",
        "warning_threshold", "critical_threshold", "for_duration", "owner", "runbook_id",
        "alert_route", "validation_method", "last_test_utc", "result", "exception_id",
        "evidence_ref",
    ),
}


def audit_templates(directory: Path) -> dict[str, Any]:
    checks = []
    errors = []
    for filename, expected in TEMPLATE_SCHEMAS.items():
        path = directory / filename
        if not path.is_file():
            errors.append(f"missing template: {filename}")
            checks.append({"template": filename, "ok": False, "reason": "missing"})
            continue
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle)
                actual = tuple(reader.fieldnames or ())
                rows = list(reader)
            local_errors = []
            if actual != expected:
                local_errors.append(f"header mismatch: expected {len(expected)} fields, got {len(actual)}")
            if not rows:
                local_errors.append("template has no planned/evidence rows")
            if len(set(actual)) != len(actual):
                local_errors.append("duplicate header names")
            check = {"template": filename, "ok": not local_errors, "row_count": len(rows), "column_count": len(actual)}
            if local_errors:
                check["errors"] = local_errors
                errors.extend(f"{filename}: {item}" for item in local_errors)
            checks.append(check)
        except (OSError, csv.Error) as exc:
            errors.append(f"{filename}: {type(exc).__name__}: {exc}")
            checks.append({"template": filename, "ok": False, "reason": str(exc)})
    return {"ok": not errors, "checks": checks, "errors": errors}


def audit_smoke_report(report: dict[str, Any]) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    def check(name: str, condition: bool, observed: Any) -> None:
        checks.append({"name": name, "ok": bool(condition), "observed": observed})

    expected = int(report.get("expected_event_count", 0) or 0)
    accepted = int(report.get("accepted_event_count", 0) or 0)
    delivered = int(report.get("delivered_request_count", 0) or 0)
    unique = int(report.get("unique_payload_count", 0) or 0)
    check("smoke_success", report.get("success") is True, report.get("success"))
    check("synthetic_data_classification", report.get("data_classification") == "SYNTHETIC", report.get("data_classification"))
    check("actual_collector_software_smoke", report.get("evidence_class") == "ACTUAL_COLLECTOR_SOFTWARE_SMOKE", report.get("evidence_class"))
    check("pinned_version", report.get("expected_collector_version") == "0.166.0", report.get("expected_collector_version"))
    check("storage_file_nonempty", report.get("db_files_nonempty") is True, report.get("db_files_nonempty"))
    check("sigkill_restart_same_storage", report.get("exit_mode") == "SIGKILL" and report.get("restarted_same_storage") is True, {
        "exit_mode": report.get("exit_mode"), "restarted_same_storage": report.get("restarted_same_storage")
    })
    check("accepted_expected_events", expected > 0 and accepted == expected, {"expected": expected, "accepted": accepted})
    check("delivered_expected_unique_payloads", delivered == expected and unique == expected, {
        "expected": expected, "delivered": delivered, "unique": unique
    })
    check("no_duplicate_or_missing_delivery", report.get("duplicate_request_count") == 0 and report.get("missing_event_count") == 0, {
        "duplicates": report.get("duplicate_request_count"), "missing": report.get("missing_event_count")
    })
    check("no_production_release_authority", report.get("production_release_authorized") is False, report.get("production_release_authorized"))

    errors = [item["name"] for item in checks if not item["ok"]]
    return {"ok": not errors, "checks": checks, "errors": errors}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--templates-dir", required=True, type=Path)
    parser.add_argument("--report", type=Path, help="Optional actual Collector smoke JSON report")
    parser.add_argument("--output", type=Path, help="Optional JSON audit output")
    args = parser.parse_args()

    result: dict[str, Any] = {"template_audit": audit_templates(args.templates_dir)}
    if args.report:
        try:
            report = json.loads(args.report.read_text(encoding="utf-8"))
            result["smoke_report_audit"] = audit_smoke_report(report)
        except (OSError, json.JSONDecodeError) as exc:
            result["smoke_report_audit"] = {"ok": False, "errors": [f"{type(exc).__name__}: {exc}"]}
    result["ok"] = result["template_audit"]["ok"] and result.get("smoke_report_audit", {}).get("ok", True)
    result["errors"] = result["template_audit"]["errors"] + result.get("smoke_report_audit", {}).get("errors", [])
    encoded = json.dumps(result, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded + "\n", encoding="utf-8")
    print(encoded)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
