#!/usr/bin/env python3
"""Audit quiesced OpenTelemetry file_storage backup/restore smoke evidence."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

TEMPLATE_SCHEMA = (
    "run_id", "run_date_utc", "collector_distribution", "collector_version",
    "binary_sha256", "config_sha256", "os_kernel", "source_storage_path",
    "backup_storage_path", "restore_storage_path", "shutdown_signal", "source_exit_code",
    "quiesced_shutdown", "backup_method", "source_file_count", "backup_file_count",
    "restore_file_count", "source_manifest_sha256", "backup_manifest_sha256",
    "restore_manifest_sha256", "source_backup_match", "backup_restore_match",
    "source_unchanged_after_restore", "backup_unchanged_after_restore",
    "restored_from_backup", "accepted_event_count", "expected_event_count",
    "delivered_request_count", "unique_payload_count", "duplicate_request_count",
    "missing_event_count", "evidence_class", "independent_failure_domain",
    "production_release_authorized", "reviewer", "evidence_uri",
)


def audit_template(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"ok": False, "errors": [f"missing template: {path.name}"]}
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            actual = tuple(reader.fieldnames or ())
            rows = list(reader)
    except (OSError, csv.Error) as exc:
        return {"ok": False, "errors": [f"{type(exc).__name__}: {exc}"]}
    errors = []
    if actual != TEMPLATE_SCHEMA:
        errors.append(f"header mismatch: expected {len(TEMPLATE_SCHEMA)} fields, got {len(actual)}")
    if len(set(actual)) != len(actual):
        errors.append("duplicate header names")
    if not rows:
        errors.append("template must include a planned/evidence row")
    if rows and any(len(row) != len(TEMPLATE_SCHEMA) for row in rows):
        errors.append("template contains a row with a field-count mismatch")
    return {"ok": not errors, "row_count": len(rows), "column_count": len(actual), "errors": errors}


def audit_report(report: dict[str, Any]) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    def check(name: str, condition: bool, observed: Any) -> None:
        checks.append({"name": name, "ok": bool(condition), "observed": observed})

    expected = int(report.get("expected_event_count", 0) or 0)
    accepted = int(report.get("accepted_event_count", 0) or 0)
    delivered = int(report.get("delivered_request_count", 0) or 0)
    unique = int(report.get("unique_payload_count", 0) or 0)
    source_path = str(report.get("source_storage_path", ""))
    backup_path = str(report.get("backup_storage_path", ""))
    restore_path = str(report.get("restore_storage_path", ""))

    check("smoke_success", report.get("success") is True, report.get("success"))
    check("synthetic_data_classification", report.get("data_classification") == "SYNTHETIC",
          report.get("data_classification"))
    check("actual_collector_backup_restore_evidence",
          report.get("evidence_class") == "ACTUAL_COLLECTOR_SOFTWARE_BACKUP_RESTORE_SMOKE",
          report.get("evidence_class"))
    check("pinned_version",
          report.get("expected_collector_version") == "0.166.0"
          and report.get("collector_version") == "0.166.0",
          {"expected": report.get("expected_collector_version"), "observed": report.get("collector_version")})
    check("quiesced_shutdown_before_backup",
          report.get("source_shutdown_signal") == "SIGTERM"
          and report.get("source_exit_code") == 0
          and report.get("quiesced_shutdown") is True
          and report.get("backup_created_after_quiesce") is True,
          {"signal": report.get("source_shutdown_signal"), "exit_code": report.get("source_exit_code"),
           "quiesced": report.get("quiesced_shutdown"),
           "backup_after_quiesce": report.get("backup_created_after_quiesce")})
    check("distinct_source_backup_restore_paths",
          bool(source_path and backup_path and restore_path)
          and len({source_path, backup_path, restore_path}) == 3
          and report.get("restored_storage_is_distinct") is True,
          {"source": source_path, "backup": backup_path, "restore": restore_path})
    check("manifest_matches_before_restore",
          report.get("source_backup_manifest_match") is True
          and report.get("backup_restore_manifest_match") is True
          and bool(report.get("source_manifest_sha256"))
          and report.get("source_manifest_sha256") == report.get("backup_manifest_sha256")
          and report.get("backup_manifest_sha256") == report.get("restore_manifest_sha256_before_start"),
          {"source": report.get("source_manifest_sha256"), "backup": report.get("backup_manifest_sha256"),
           "restore_before_start": report.get("restore_manifest_sha256_before_start")})
    check("source_and_backup_unchanged_after_restore",
          report.get("source_unchanged_after_restore") is True
          and report.get("backup_unchanged_after_restore") is True,
          {"source_unchanged": report.get("source_unchanged_after_restore"),
           "backup_unchanged": report.get("backup_unchanged_after_restore")})
    check("restore_loaded_from_backup",
          report.get("restored_from_backup") is True
          and report.get("backup_method") == "quiesced_directory_copy_same_host",
          {"restored_from_backup": report.get("restored_from_backup"),
           "backup_method": report.get("backup_method")})
    check("accepted_expected_events", expected > 0 and accepted == expected,
          {"expected": expected, "accepted": accepted})
    check("delivered_expected_unique_payloads", delivered == expected and unique == expected,
          {"expected": expected, "delivered": delivered, "unique": unique})
    check("no_duplicate_or_missing_delivery",
          report.get("duplicate_request_count") == 0 and report.get("missing_event_count") == 0,
          {"duplicates": report.get("duplicate_request_count"), "missing": report.get("missing_event_count")})
    check("no_independent_failure_domain_claim", report.get("independent_failure_domain") is False,
          report.get("independent_failure_domain"))
    check("no_production_release_authority", report.get("production_release_authorized") is False,
          report.get("production_release_authorized"))

    errors = [item["name"] for item in checks if not item["ok"]]
    return {"ok": not errors, "checks": checks, "errors": errors}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result: dict[str, Any] = {"template_audit": audit_template(args.template)}
    if args.report:
        try:
            result["report_audit"] = audit_report(json.loads(args.report.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError) as exc:
            result["report_audit"] = {"ok": False, "errors": [f"{type(exc).__name__}: {exc}"]}
    result["ok"] = result["template_audit"]["ok"] and result.get("report_audit", {}).get("ok", True)
    result["errors"] = result["template_audit"]["errors"] + result.get("report_audit", {}).get("errors", [])
    encoded = json.dumps(result, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded + "\n", encoding="utf-8")
    print(encoded)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
