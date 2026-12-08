#!/usr/bin/env python3
"""Audit Robot OT Collector file_storage isolated-staging readiness templates.

This module validates plans and evidence records. It deliberately performs no
storage, snapshot, filesystem, Kubernetes, network, or Collector operations.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

PROFILE_SCHEMA = (
    "profile_id", "environment", "site", "cluster", "node", "os_distribution",
    "os_version", "kernel_version", "collector_distribution", "collector_version",
    "storage_extension_version", "csi_driver", "driver_version", "storage_backend",
    "volume_mode", "access_mode", "storage_class", "volume_id", "filesystem",
    "filesystem_version", "mount_options", "mount_path", "capacity_bytes",
    "free_bytes", "total_inodes", "free_inodes", "quota_bytes", "quota_inodes",
    "fsync_setting", "fsync_semantics_reference", "uid", "gid", "mode",
    "read_write_verified", "observed_at_utc", "source_evidence_ref", "reviewer",
    "approval_ref", "status", "notes",
)

SNAPSHOT_PLAN_SCHEMA = (
    "case_id", "scenario", "objective", "preconditions", "procedure",
    "expected_result", "consistency_class", "application_quiesce_required",
    "group_snapshot_required", "risk_level", "authorization_required",
    "execution_state", "evidence_ref", "reviewer", "approval_ref", "notes",
)

FAILURE_DOMAIN_SCHEMA = (
    "assessment_id", "source_site", "source_region", "source_storage_account",
    "source_storage_system", "source_identity_domain", "source_delete_admin_domain",
    "backup_site", "backup_region", "backup_storage_account", "backup_storage_system",
    "backup_identity_domain", "backup_delete_admin_domain", "backup_immutable",
    "immutability_mode", "retention_until_utc", "restore_credential_separate",
    "independent_failure_domain_claim", "evidence_ref", "reviewer", "approval_ref",
    "observed_at_utc", "notes",
)

RESTORE_EVIDENCE_SCHEMA = (
    "run_id", "case_id", "observed_at_utc", "environment", "execution_level",
    "collector_version", "source_volume_count", "source_volume_id", "filesystem",
    "storage_class", "csi_driver_version", "snapshot_id", "snapshot_consistency_class",
    "consistency_semantics_ref", "snapshot_ready_to_use", "application_quiesce_method",
    "quiesce_evidence_ref", "quiesce_window_covers_all_snapshots", "group_snapshot_used",
    "group_snapshot_evidence_ref", "restore_volume_id", "restore_volume_is_distinct",
    "restore_started_at_utc", "restore_completed_at_utc", "collector_reopened_bbolt",
    "expected_event_count", "recovered_event_count", "unrecoverable_event_count",
    "sequence_gap_count", "duplicate_delivery_count", "duplicate_side_effect_count",
    "queue_drain_confirmed", "rpo_target_seconds", "actual_rpo_seconds",
    "rto_target_seconds", "actual_rto_seconds", "independent_failure_domain",
    "failure_domain_assessment_id", "backup_identity_domain",
    "separate_delete_admin_domain", "immutability_verified", "evidence_ref",
    "reviewer", "approval_reference", "execution_result", "notes",
)

EXPECTED_CASES = {
    "CAP-01": "CSI driver and snapshot capability inventory",
    "CAP-02": "Persistent volume identity and mount mapping",
    "CAP-03": "Filesystem permissions, ownership, capacity and quota",
    "CAP-04": "fsync and storage durability semantics",
    "SNAP-01": "Single-volume crash-consistent snapshot semantics",
    "SNAP-02": "Application-quiesced snapshot and quiesce-window proof",
    "SNAP-03": "Multi-volume group or quiesced-set consistency",
    "REST-01": "Restore to a distinct target volume",
    "REST-02": "Restored bbolt reopen and integrity evidence",
    "REST-03": "Event reconciliation, duplicate effects and queue drain",
    "SEC-01": "Identity, deletion-plane and immutable-copy separation",
    "OPS-01": "Approved RPO/RTO, recovery runbook and return-to-service gate",
}

VALID_EXECUTION_LEVELS = {
    "TABLETOP", "SYNTHETIC", "OFFLINE_LAB",
    "ISOLATED_STAGING", "CONTROLLED_LAB", "AUTHORIZED_PRODUCTION_DRILL",
}
VALID_CONSISTENCY_CLASSES = {
    "CRASH_CONSISTENT", "APPLICATION_CONSISTENT", "UNKNOWN",
}
PLACEHOLDERS = {"", "TBD", "N/A", "UNKNOWN", "NOT_EXECUTED"}


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        headers = list(reader.fieldnames or [])
        rows = list(reader)
    return headers, rows


def audit_template(path: Path, required_schema: tuple[str, ...]) -> dict[str, Any]:
    errors: list[str] = []
    if not path.is_file():
        return {"path": str(path), "ok": False, "errors": ["missing template"]}
    try:
        headers, rows = _read_csv(path)
    except (OSError, csv.Error, UnicodeError) as exc:
        return {"path": str(path), "ok": False, "errors": [f"cannot read template: {exc}"]}
    if len(headers) != len(set(headers)):
        errors.append("duplicate header names")
    missing = [item for item in required_schema if item not in headers]
    if missing:
        errors.append("missing required columns: " + ",".join(missing))
    return {
        "path": str(path), "ok": not errors, "errors": errors,
        "column_count": len(headers), "row_count": len(rows),
        "missing_columns": missing,
    }


def audit_snapshot_plan(path: Path) -> dict[str, Any]:
    result = audit_template(path, SNAPSHOT_PLAN_SCHEMA)
    if not result["ok"]:
        return result
    headers, rows = _read_csv(path)
    del headers
    case_ids = [row.get("case_id", "").strip() for row in rows]
    missing = sorted(set(EXPECTED_CASES) - set(case_ids))
    unexpected = sorted(set(case_ids) - set(EXPECTED_CASES))
    duplicate = sorted({case_id for case_id in case_ids if case_ids.count(case_id) > 1})
    errors: list[str] = []
    if missing:
        errors.append("missing planned scenarios: " + ",".join(missing))
    if unexpected:
        errors.append("unexpected scenario IDs: " + ",".join(unexpected))
    if duplicate:
        errors.append("duplicate scenario IDs: " + ",".join(duplicate))
    for row in rows:
        case_id = row.get("case_id", "").strip()
        if row.get("execution_state", "").strip() != "NOT_EXECUTED":
            errors.append(f"{case_id}: plan template must remain NOT_EXECUTED")
        if row.get("evidence_ref", "").strip() not in PLACEHOLDERS:
            errors.append(f"{case_id}: plan template must not carry fabricated evidence")
        if row.get("consistency_class", "").strip() not in VALID_CONSISTENCY_CLASSES:
            errors.append(f"{case_id}: invalid consistency class")
    result.update({
        "ok": not errors, "errors": errors,
        "planned_case_count": len(rows),
        "missing_scenarios": missing,
        "unexpected_scenarios": unexpected,
    })
    return result


def _truth(value: Any) -> bool:
    return str(value).strip().lower() in {"true", "yes", "1"}


def _number(record: dict[str, Any], field: str) -> float | None:
    try:
        return float(record[field])
    except (KeyError, TypeError, ValueError):
        return None


def audit_snapshot_evidence(record: dict[str, Any]) -> dict[str, Any]:
    """Validate one claimed restore result without touching its storage."""
    errors: list[str] = []
    level = str(record.get("execution_level", "")).strip()
    result = str(record.get("execution_result", "")).strip().upper()
    if result not in {"PASS", "FAIL", "NOT_EXECUTED", "BLOCKED", "INCONCLUSIVE"}:
        errors.append("invalid_execution_result")
    if (result != "NOT_EXECUTED" or level) and level not in VALID_EXECUTION_LEVELS:
        errors.append("invalid_execution_level")
    if result == "PASS":
        if level not in {"ISOLATED_STAGING", "CONTROLLED_LAB", "AUTHORIZED_PRODUCTION_DRILL"}:
            errors.append("synthetic_or_tabletop_evidence_cannot_pass_staging_acceptance")
        for field in (
            "evidence_ref", "reviewer", "approval_reference", "collector_version",
            "csi_driver_version", "filesystem", "storage_class", "snapshot_id",
            "observed_at_utc", "restore_started_at_utc", "restore_completed_at_utc",
        ):
            if str(record.get(field, "")).strip().upper() in PLACEHOLDERS:
                errors.append(f"missing_{field}")
        if not _truth(record.get("snapshot_ready_to_use")):
            errors.append("snapshot_not_ready_to_use")
        if not _truth(record.get("restore_volume_is_distinct")):
            errors.append("restore_volume_not_distinct")
        if record.get("source_volume_id") == record.get("restore_volume_id"):
            errors.append("restore_target_is_source_volume")
        if not _truth(record.get("collector_reopened_bbolt")):
            errors.append("restored_bbolt_not_reopened")
        if not _truth(record.get("queue_drain_confirmed")):
            errors.append("queue_drain_not_confirmed")
        consistency = str(record.get("snapshot_consistency_class", "")).strip()
        if consistency not in VALID_CONSISTENCY_CLASSES - {"UNKNOWN"}:
            errors.append("snapshot_consistency_class_unknown")
        if consistency == "CRASH_CONSISTENT" and str(record.get("consistency_semantics_ref", "")).strip().upper() in PLACEHOLDERS:
            errors.append("missing_crash_consistency_semantics_evidence")
        if consistency == "APPLICATION_CONSISTENT":
            if str(record.get("application_quiesce_method", "")).strip().upper() in PLACEHOLDERS:
                errors.append("application_consistency_without_quiesce_method")
            if str(record.get("quiesce_evidence_ref", "")).strip().upper() in PLACEHOLDERS:
                errors.append("application_consistency_without_quiesce_evidence")
        source_count = _number(record, "source_volume_count")
        if source_count is None or source_count < 1:
            errors.append("invalid_source_volume_count")
        elif source_count > 1:
            group_ok = _truth(record.get("group_snapshot_used")) and str(record.get("group_snapshot_evidence_ref", "")).strip().upper() not in PLACEHOLDERS
            quiesced_set_ok = (
                str(record.get("application_quiesce_method", "")).strip().upper() not in PLACEHOLDERS
                and str(record.get("quiesce_evidence_ref", "")).strip().upper() not in PLACEHOLDERS
                and _truth(record.get("quiesce_window_covers_all_snapshots"))
            )
            if not group_ok and not quiesced_set_ok:
                errors.append("multi_volume_snapshot_set_not_consistent")
        expected = _number(record, "expected_event_count")
        recovered = _number(record, "recovered_event_count")
        if expected is None or recovered is None or expected != recovered:
            errors.append("event_reconciliation_mismatch")
        for field in ("unrecoverable_event_count", "sequence_gap_count", "duplicate_side_effect_count"):
            value = _number(record, field)
            if value is None or value != 0:
                errors.append(f"nonzero_or_missing_{field}")
        # Duplicate deliveries are measured separately; at-least-once replay can
        # be legitimate when downstream side effects remain idempotent.
        for target_field, actual_field in (
            ("rpo_target_seconds", "actual_rpo_seconds"),
            ("rto_target_seconds", "actual_rto_seconds"),
        ):
            target, actual = _number(record, target_field), _number(record, actual_field)
            if target is None or actual is None or target < 0 or actual < 0 or actual > target:
                errors.append(f"{actual_field}_outside_approved_target")
        if _truth(record.get("independent_failure_domain")) and str(record.get("failure_domain_assessment_id", "")).strip().upper() in PLACEHOLDERS:
            errors.append("independent_failure_domain_claim_without_assessment")
    return {"ok": not errors, "errors": errors}


def audit_failure_domain_record(record: dict[str, Any]) -> dict[str, Any]:
    """A conservative project screening rule, not a certification standard."""
    errors: list[str] = []
    claim = _truth(record.get("independent_failure_domain_claim"))
    if claim:
        comparisons = (
            ("source_site", "backup_site"),
            ("source_storage_account", "backup_storage_account"),
            ("source_identity_domain", "backup_identity_domain"),
            ("source_delete_admin_domain", "backup_delete_admin_domain"),
        )
        for left, right in comparisons:
            a, b = str(record.get(left, "")).strip(), str(record.get(right, "")).strip()
            if a.upper() in PLACEHOLDERS or b.upper() in PLACEHOLDERS or a == b:
                errors.append(f"not_separated_{left.removeprefix('source_')}")
        if not _truth(record.get("backup_immutable")):
            errors.append("backup_immutability_not_verified")
        for field in ("evidence_ref", "reviewer", "approval_ref"):
            if str(record.get(field, "")).strip().upper() in PLACEHOLDERS:
                errors.append(f"missing_{field}")
    return {"ok": not errors, "errors": errors}


def audit_volume_profile_record(record: dict[str, Any]) -> dict[str, Any]:
    """Validate a profile only when it is marked as verified/accepted."""
    errors: list[str] = []
    status = str(record.get("status", "")).strip().upper()
    if status in {"PASS", "VERIFIED", "ACCEPTED"}:
        required = (
            "os_distribution", "kernel_version", "collector_version", "csi_driver",
            "driver_version", "storage_backend", "volume_mode", "access_mode",
            "volume_id", "filesystem", "filesystem_version", "mount_path",
            "fsync_semantics_reference", "uid", "gid", "mode", "observed_at_utc",
            "source_evidence_ref", "reviewer", "approval_ref",
        )
        for field in required:
            if str(record.get(field, "")).strip().upper() in PLACEHOLDERS:
                errors.append(f"missing_{field}")
        capacity, free = _number(record, "capacity_bytes"), _number(record, "free_bytes")
        total_inodes, free_inodes = _number(record, "total_inodes"), _number(record, "free_inodes")
        if capacity is None or capacity <= 0 or free is None or free < 0 or free > capacity:
            errors.append("invalid_capacity_or_free_bytes")
        if total_inodes is None or total_inodes <= 0 or free_inodes is None or free_inodes < 0 or free_inodes > total_inodes:
            errors.append("invalid_inode_capacity")
        if not _truth(record.get("read_write_verified")):
            errors.append("read_write_not_verified")
    return {"ok": not errors, "errors": errors}


def _audit_rows(path: Path, validator: Any, label: str) -> dict[str, Any]:
    if not path.is_file():
        return {"ok": False, "record_count": 0, "errors": [f"{label}: missing file"]}
    try:
        _, rows = _read_csv(path)
    except (OSError, csv.Error, UnicodeError) as exc:
        return {"ok": False, "record_count": 0, "errors": [f"{label}: cannot read file: {exc}"]}
    errors: list[str] = []
    for row_number, row in enumerate(rows, start=2):
        result = validator(row)
        errors.extend(f"row {row_number}: {item}" for item in result["errors"])
    return {"ok": not errors, "record_count": len(rows), "errors": errors}


def audit_bundle(
    profile_path: Path,
    snapshot_plan_path: Path,
    failure_domain_path: Path,
    restore_evidence_path: Path,
) -> dict[str, Any]:
    templates = {
        "volume_profile": audit_template(profile_path, PROFILE_SCHEMA),
        "snapshot_plan": audit_snapshot_plan(snapshot_plan_path),
        "failure_domain": audit_template(failure_domain_path, FAILURE_DOMAIN_SCHEMA),
        "restore_evidence": audit_template(restore_evidence_path, RESTORE_EVIDENCE_SCHEMA),
    }
    profile_records = _audit_rows(profile_path, audit_volume_profile_record, "volume_profile") if templates["volume_profile"]["ok"] else {"ok": False, "record_count": 0, "errors": ["volume_profile schema invalid"]}
    failure_domain_records = _audit_rows(failure_domain_path, audit_failure_domain_record, "failure_domain") if templates["failure_domain"]["ok"] else {"ok": False, "record_count": 0, "errors": ["failure_domain schema invalid"]}
    restore_records = _audit_rows(restore_evidence_path, audit_snapshot_evidence, "restore_evidence") if templates["restore_evidence"]["ok"] else {"ok": False, "record_count": 0, "errors": ["restore_evidence schema invalid"]}
    checks = {
        "all_template_schemas_valid": all(item["ok"] for item in templates.values()),
        "required_snapshot_and_restore_scenarios_present": templates["snapshot_plan"]["ok"],
        "planned_scenarios_are_not_claimed_as_executed": templates["snapshot_plan"]["ok"],
        "populated_volume_profiles_valid": profile_records["ok"],
        "populated_failure_domain_records_valid": failure_domain_records["ok"],
        "populated_restore_evidence_records_valid": restore_records["ok"],
        "no_production_release_authority": True,
        "no_storage_or_network_operations_performed": True,
    }
    execution_records = restore_records["record_count"]
    staging_runs = 0
    if templates["restore_evidence"]["ok"]:
        _, rows = _read_csv(restore_evidence_path)
        staging_runs = sum(
            row.get("execution_level", "").strip() in {"ISOLATED_STAGING", "CONTROLLED_LAB", "AUTHORIZED_PRODUCTION_DRILL"}
            and row.get("execution_result", "").strip().upper() != "NOT_EXECUTED"
            for row in rows
        )
    any_records = profile_records["record_count"] + failure_domain_records["record_count"] + execution_records
    return {
        "schema_version": "1.1",
        "task_id": "56.174",
        "data_origin": "DESIGN_ONLY" if any_records == 0 else "REVIEW_RECORDS",
        "evidence_class": "staging_readiness_framework",
        "decision": "PREPARATION_ONLY" if execution_records == 0 else "REVIEW_REQUIRED",
        "templates": templates,
        "record_audits": {
            "volume_profile": profile_records,
            "failure_domain": failure_domain_records,
            "restore_evidence": restore_records,
        },
        "planned_scenario_count": len(EXPECTED_CASES),
        "execution_record_count": execution_records,
        "preproduction_execution_count": staging_runs,
        "external_storage_operations_performed": False,
        "network_calls": 0,
        "host_volume_mutation_attempted": False,
        "production_release_authorized": False,
        "checks": checks,
        "ok": all(checks.values()),
        "errors": [name for name, passed in checks.items() if not passed],
        "limitations": [
            "The audit process only reads CSV evidence; it does not contact or mutate target storage.",
            "Template and policy tests do not establish storage or application consistency.",
            "Snapshot consistency semantics must be confirmed for the exact provider, driver, filesystem, and versions.",
            "A snapshot marked ready-to-use is not by itself proof of application consistency or successful restore.",
            "Independent failure-domain status requires site evidence and accountable security/operations review.",
            "A passing row is an evidence review input, not a release decision; production authorization and return-to-service approval remain outside this tool.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, type=Path)
    parser.add_argument("--snapshot-plan", required=True, type=Path)
    parser.add_argument("--failure-domain", required=True, type=Path)
    parser.add_argument("--restore-evidence", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = audit_bundle(args.profile, args.snapshot_plan, args.failure_domain, args.restore_evidence)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
