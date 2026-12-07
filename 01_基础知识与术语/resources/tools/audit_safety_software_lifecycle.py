#!/usr/bin/env python3
"""Audit safety software lifecycle, change control, baselines and periodic tests.

This tool checks CSV completeness and governance gates only. It does not verify
vendor package signatures, communicate with safety devices, upgrade firmware,
perform proof tests, or establish PL/SIL or regulatory compliance.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

UNSET = {"", "TBD", "TBA", "NONE", "N/A", "NA", "-", "—"}
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
CHANGE_TYPES = {
    "firmware_upgrade", "firmware_downgrade", "safety_program",
    "hardware_replacement", "safety_parameter", "communication_mapping",
    "toolchain_upgrade", "library_update", "mechanical_or_tool_change",
    "security_patch", "periodic_test", "fault_repair", "other",
}
IMPACT_STATES = {"not_assessed", "affected", "no_impact", "tbd"}
CHANGE_STATES = {"draft", "impact_assessed", "validation_pending", "validated", "released", "blocked"}
VALIDATION_STATES = {"not_run", "pending", "accepted", "not_required", "failed"}
YES_NO = {"yes", "no", "tbd"}
BASELINE_STATES = {"candidate", "accepted", "retired"}
PERIODIC_STATES = {"planned", "not_run", "pass", "fail", "blocked", "not_applicable"}


def _s(value: object) -> str:
    return str(value if value is not None else "").strip()


def _unset(value: object) -> bool:
    return _s(value).upper() in UNSET


def _err(code: str, row: int, message: str) -> dict[str, str]:
    return {"code": code, "row": str(row), "message": message}


def _warn(code: str, row: int, message: str) -> dict[str, str]:
    return {"code": code, "row": str(row), "message": message}


def _unique(rows: list[dict[str, str]], key: str, label: str):
    index: dict[str, dict[str, str]] = {}
    errors = []
    for number, row in enumerate(rows, 2):
        value = _s(row.get(key))
        if _unset(value):
            errors.append(_err("MISSING_ID", number, f"{label}.{key}"))
        elif value in index:
            errors.append(_err("DUPLICATE_ID", number, value))
        else:
            index[value] = row
    return index, errors


def _headers(rows: list[dict[str, str]], required: set[str], label: str):
    present = set(rows[0].keys()) if rows else set()
    missing = sorted(required - present)
    return [_err("REQUIRED_COLUMNS_MISSING", 0, f"{label}: {','.join(missing)}")] if missing else []


CHANGE_REQUIRED = {
    "change_id", "change_type", "affected_assets", "from_version", "to_version",
    "safety_impact_status", "impact_analysis_ref", "no_impact_rationale",
    "affected_requirement_ids", "affected_test_case_ids", "supplier_release_note_ref",
    "firmware_package_sha256", "firmware_package_signature_status",
    "compatibility_review_status", "certificate_scope_review_status",
    "pre_change_baseline_id", "restore_plan_ref", "validation_status",
    "validation_evidence_ref", "validation_evidence_sha256", "independent_reviewer",
    "release_approval_ref", "change_status", "effective_date", "notes",
}
BASELINE_REQUIRED = {
    "baseline_id", "asset_group_id", "safety_controller_model_hw", "safety_controller_firmware",
    "drive_models_hw_fw", "robot_controller_software", "safety_module_versions",
    "engineering_toolchain_version", "safety_project_id", "safety_project_sha256",
    "configuration_sha256", "safety_program_signature_online",
    "safety_program_signature_offline", "safety_hardware_signature",
    "communication_signature_or_revision", "parameter_mapping_checksum",
    "online_offline_match", "certificate_scope_ref", "release_evidence_ref",
    "baseline_status", "reviewer", "approval_ref", "approved_at",
}
PERIODIC_REQUIRED = {
    "test_record_id", "safety_function_id", "requirement_ids", "test_type",
    "test_interval_value", "test_interval_unit", "interval_source_ref",
    "approved_interval_ref", "last_test_date", "next_due_date", "due_status",
    "test_scope", "acceptance_criteria_ref", "configuration_baseline_id",
    "test_plan_ref", "test_status", "raw_evidence_uri", "evidence_sha256",
    "tester", "independent_reviewer", "approval_ref", "execution_date", "deviation_ref",
}


def audit_change_rows(rows: list[dict[str, str]]) -> dict[str, object]:
    errors, warnings = [], []
    _, dup = _unique(rows, "change_id", "change")
    errors.extend(dup)
    for n, row in enumerate(rows, 2):
        cid = _s(row.get("change_id")) or f"row-{n}"
        ctype = _s(row.get("change_type")).lower()
        impact = _s(row.get("safety_impact_status")).lower()
        status = _s(row.get("change_status")).lower()
        validation = _s(row.get("validation_status")).lower()
        if ctype not in CHANGE_TYPES:
            errors.append(_err("INVALID_CHANGE_TYPE", n, f"{cid}: {ctype}"))
        if impact not in IMPACT_STATES:
            errors.append(_err("INVALID_IMPACT_STATUS", n, f"{cid}: {impact}"))
        if status not in CHANGE_STATES:
            errors.append(_err("INVALID_CHANGE_STATUS", n, f"{cid}: {status}"))
        if validation not in VALIDATION_STATES:
            errors.append(_err("INVALID_VALIDATION_STATUS", n, f"{cid}: {validation}"))
        if status in {"impact_assessed", "validation_pending", "validated", "released"} and _unset(row.get("impact_analysis_ref")):
            errors.append(_err("IMPACT_ANALYSIS_REQUIRED", n, cid))
        if impact == "no_impact":
            must = ["no_impact_rationale", "independent_reviewer", "release_approval_ref"]
            missing = [k for k in must if _unset(row.get(k))]
            if missing:
                errors.append(_err("NO_IMPACT_NOT_JUSTIFIED", n, f"{cid}: {','.join(missing)}"))
            if validation != "not_required":
                errors.append(_err("NO_IMPACT_VALIDATION_STATE_MISMATCH", n, cid))
        if impact == "affected" and status in {"validated", "released"}:
            must = ["affected_requirement_ids", "affected_test_case_ids", "validation_evidence_ref",
                    "independent_reviewer", "release_approval_ref"]
            missing = [k for k in must if _unset(row.get(k))]
            if missing:
                errors.append(_err("AFFECTED_CHANGE_EVIDENCE_MISSING", n, f"{cid}: {','.join(missing)}"))
            if validation != "accepted":
                errors.append(_err("AFFECTED_CHANGE_NOT_VALIDATED", n, cid))
            digest = _s(row.get("validation_evidence_sha256"))
            if not SHA256_RE.fullmatch(digest):
                errors.append(_err("INVALID_VALIDATION_EVIDENCE_SHA256", n, cid))
        if ctype in {"firmware_upgrade", "firmware_downgrade"}:
            must = ["supplier_release_note_ref", "pre_change_baseline_id", "restore_plan_ref"]
            missing = [k for k in must if _unset(row.get(k))]
            if missing:
                if status == "released":
                    errors.append(_err("FIRMWARE_CHANGE_METADATA_MISSING", n, f"{cid}: {','.join(missing)}"))
                else:
                    warnings.append(_warn("FIRMWARE_CHANGE_METADATA_PENDING", n, f"{cid}: {','.join(missing)}"))
            digest = _s(row.get("firmware_package_sha256"))
            if not SHA256_RE.fullmatch(digest):
                if status == "released":
                    errors.append(_err("INVALID_FIRMWARE_PACKAGE_SHA256", n, cid))
                else:
                    warnings.append(_warn("FIRMWARE_PACKAGE_IDENTITY_PENDING", n, cid))
            for key, accepted in (
                ("firmware_package_signature_status", "verified"),
                ("compatibility_review_status", "approved"),
                ("certificate_scope_review_status", "approved"),
            ):
                value = _s(row.get(key)).lower()
                if value != accepted:
                    if status == "released":
                        errors.append(_err("FIRMWARE_RELEASE_GATE_FAILED", n, f"{cid}: {key}={value}"))
                    else:
                        warnings.append(_warn("FIRMWARE_RELEASE_GATE_PENDING", n, f"{cid}: {key}={value or 'blank'}"))
        if status == "released":
            if impact not in {"affected", "no_impact"}:
                errors.append(_err("RELEASE_WITHOUT_IMPACT_DECISION", n, cid))
            if validation not in {"accepted", "not_required"}:
                errors.append(_err("RELEASE_WITHOUT_VALIDATION_DECISION", n, cid))
            if _unset(row.get("release_approval_ref")) or _unset(row.get("independent_reviewer")):
                errors.append(_err("RELEASE_APPROVAL_MISSING", n, cid))
            if _unset(row.get("pre_change_baseline_id")):
                warnings.append(_warn("PRE_CHANGE_BASELINE_NOT_LINKED", n, cid))
        elif status in {"draft", "blocked", "validation_pending"}:
            warnings.append(_warn("CHANGE_NOT_RELEASED", n, f"{cid}: {status}"))
    return {"ok": not errors, "row_count": len(rows), "errors": errors, "warnings": warnings}


def audit_baseline_rows(rows: list[dict[str, str]]) -> dict[str, object]:
    errors, warnings = [], []
    _, dup = _unique(rows, "baseline_id", "baseline")
    errors.extend(dup)
    for n, row in enumerate(rows, 2):
        bid = _s(row.get("baseline_id")) or f"row-{n}"
        status = _s(row.get("baseline_status")).lower()
        if status not in BASELINE_STATES:
            errors.append(_err("INVALID_BASELINE_STATUS", n, f"{bid}: {status}"))
        for key in ("safety_project_sha256", "configuration_sha256"):
            value = _s(row.get(key))
            if not _unset(value) and not SHA256_RE.fullmatch(value):
                errors.append(_err("INVALID_BASELINE_SHA256", n, f"{bid}: {key}"))
        match = _s(row.get("online_offline_match")).lower()
        if match not in YES_NO:
            errors.append(_err("INVALID_ONLINE_OFFLINE_MATCH", n, f"{bid}: {match}"))
        if status == "accepted":
            required = [
                "safety_controller_model_hw", "safety_controller_firmware", "drive_models_hw_fw",
                "robot_controller_software", "engineering_toolchain_version", "safety_project_id",
                "safety_program_signature_online", "safety_program_signature_offline",
                "safety_hardware_signature", "communication_signature_or_revision",
                "parameter_mapping_checksum", "certificate_scope_ref",
                "release_evidence_ref", "reviewer", "approval_ref", "approved_at",
            ]
            missing = [key for key in required if _unset(row.get(key))]
            if missing:
                errors.append(_err("ACCEPTED_BASELINE_INCOMPLETE", n, f"{bid}: {','.join(missing)}"))
            if match != "yes":
                errors.append(_err("ACCEPTED_BASELINE_IDENTITY_MISMATCH", n, bid))
            if _s(row.get("safety_program_signature_online")) != _s(row.get("safety_program_signature_offline")):
                errors.append(_err("ONLINE_OFFLINE_SIGNATURE_MISMATCH", n, bid))
            for key in ("safety_project_sha256", "configuration_sha256"):
                if not SHA256_RE.fullmatch(_s(row.get(key))):
                    errors.append(_err("ACCEPTED_BASELINE_HASH_MISSING", n, f"{bid}: {key}"))
        elif status == "candidate":
            warnings.append(_warn("BASELINE_NOT_ACCEPTED", n, bid))
    return {"ok": not errors, "row_count": len(rows), "errors": errors, "warnings": warnings}


def audit_periodic_rows(rows: list[dict[str, str]]) -> dict[str, object]:
    errors, warnings = [], []
    _, dup = _unique(rows, "test_record_id", "periodic_test")
    errors.extend(dup)
    for n, row in enumerate(rows, 2):
        tid = _s(row.get("test_record_id")) or f"row-{n}"
        status = _s(row.get("test_status")).lower()
        due = _s(row.get("due_status")).lower()
        if status not in PERIODIC_STATES:
            errors.append(_err("INVALID_PERIODIC_TEST_STATUS", n, f"{tid}: {status}"))
        if due not in {"not_due", "due", "overdue", "blocked", "tbd"}:
            errors.append(_err("INVALID_DUE_STATUS", n, f"{tid}: {due}"))
        if _unset(row.get("interval_source_ref")) or _unset(row.get("approved_interval_ref")):
            warnings.append(_warn("TEST_INTERVAL_NOT_APPROVED", n, tid))
        if _unset(row.get("configuration_baseline_id")):
            warnings.append(_warn("TEST_BASELINE_TBD", n, tid))
        if due == "overdue" and status not in {"pass", "not_applicable"}:
            warnings.append(_warn("PERIODIC_TEST_OVERDUE", n, tid))
        if status == "pass":
            must = ["test_interval_value", "test_interval_unit", "interval_source_ref",
                    "approved_interval_ref", "last_test_date", "next_due_date",
                    "configuration_baseline_id", "test_plan_ref", "raw_evidence_uri",
                    "tester", "independent_reviewer", "approval_ref", "execution_date"]
            missing = [key for key in must if _unset(row.get(key))]
            if missing:
                errors.append(_err("PERIODIC_PASS_EVIDENCE_MISSING", n, f"{tid}: {','.join(missing)}"))
            if not SHA256_RE.fullmatch(_s(row.get("evidence_sha256"))):
                errors.append(_err("PERIODIC_PASS_HASH_INVALID", n, tid))
        elif status in {"planned", "not_run", "blocked"}:
            warnings.append(_warn("PERIODIC_TEST_NOT_COMPLETED", n, f"{tid}: {status}"))
        elif status == "fail":
            warnings.append(_warn("PERIODIC_TEST_FAILED_BLOCKS_RELEASE", n, tid))
    return {"ok": not errors, "row_count": len(rows), "errors": errors, "warnings": warnings}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def audit_files(changes: Path, baselines: Path, periodic: Path) -> dict[str, object]:
    change_rows, baseline_rows, periodic_rows = read_csv(changes), read_csv(baselines), read_csv(periodic)
    reports = {
        "changes": audit_change_rows(change_rows),
        "baselines": audit_baseline_rows(baseline_rows),
        "periodic_tests": audit_periodic_rows(periodic_rows),
    }
    header_errors = (
        _headers(change_rows, CHANGE_REQUIRED, "changes")
        + _headers(baseline_rows, BASELINE_REQUIRED, "baselines")
        + _headers(periodic_rows, PERIODIC_REQUIRED, "periodic_tests")
    )
    errors = [{"area": "headers", **e} for e in header_errors]
    errors.extend({"area": area, **e} for area, report in reports.items() for e in report["errors"])
    warnings = [{"area": area, **w} for area, report in reports.items() for w in report["warnings"]]
    return {
        "ok": not errors,
        "changes": {k:v for k,v in reports["changes"].items()},
        "baselines": {k:v for k,v in reports["baselines"].items()},
        "periodic_tests": {k:v for k,v in reports["periodic_tests"].items()},
        "errors": errors, "warnings": warnings,
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--changes", required=True, type=Path)
    p.add_argument("--baselines", required=True, type=Path)
    p.add_argument("--periodic", required=True, type=Path)
    args = p.parse_args()
    try:
        report = audit_files(args.changes, args.baselines, args.periodic)
    except (OSError, csv.Error) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
