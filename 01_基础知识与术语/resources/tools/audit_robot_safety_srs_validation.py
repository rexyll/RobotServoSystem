#!/usr/bin/env python3
"""Audit SRS-to-validation traceability and evidence completeness.

This tool validates CSV structure, IDs, cross-references and evidence gates.
It does not determine PLr/SIL, calculate PFH, validate certificates, operate
safety equipment, inject faults, or establish machine/robot safety compliance.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Iterable

SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
UNSET = {"", "TBD", "TBA", "N/A", "NA", "NONE", "-", "—"}
PASS = {"pass", "passed", "verified", "accepted"}
VALID_TEST_STATES = {"not_run", "pass", "fail", "blocked", "not_applicable"}
VALID_LEVELS = {"component", "subsystem", "network", "drive", "multiaxis", "system", "cell", "change"}
VALID_METHODS = {"iso_13849_1", "iec_62061", "tbd", "other_approved"}


def _s(value: object) -> str:
    return str(value if value is not None else "").strip()


def _unset(value: object) -> bool:
    return _s(value).upper() in UNSET


def _ids(value: object) -> list[str]:
    return [part.strip() for part in re.split(r"[;,]", _s(value)) if part.strip() and not _unset(part)]


def _error(code: str, row: int, message: str) -> dict[str, str]:
    return {"code": code, "row": str(row), "message": message}


def _warning(code: str, row: int, message: str) -> dict[str, str]:
    return {"code": code, "row": str(row), "message": message}


SRS_REQUIRED = {
    "requirement_id", "hazard_id", "risk_assessment_ref",
    "risk_assessment_approval_status", "applicability_review_ref",
    "safety_function_id", "operating_modes", "initiating_event",
    "demand_trigger", "required_safe_state", "affected_axes",
    "required_performance_method", "required_pl", "required_sil",
    "implementation_ref", "configuration_id", "configuration_sha256",
    "validation_case_ids", "requirement_status", "verification_status",
    "validation_status", "evidence_id_refs", "reviewer", "approval_ref",
}
VALIDATION_REQUIRED = {
    "case_id", "requirement_ids", "validation_level", "operating_mode",
    "fault_or_demand_scenario", "affected_axes", "expected_safe_reaction",
    "expected_safe_terminal_state", "test_plan_ref",
    "test_environment_approval_ref", "configuration_id",
    "configuration_sha256", "raw_result_uri", "result_status",
    "measured_reaction_time_ms", "response_time_limit_ms",
    "evidence_id", "evidence_sha256", "tester", "reviewer",
    "execution_date", "approval_ref",
}
EVIDENCE_REQUIRED = {
    "evidence_id", "evidence_type", "requirement_ids", "case_ids",
    "file_or_uri", "sha256", "evidence_status", "configuration_id",
    "configuration_sha256", "hardware_firmware_scope",
    "safety_program_checksum", "drive_parameter_checksum",
    "test_environment_id", "instrument_calibration_refs",
    "clock_sync_ref", "measurement_uncertainty_ref",
    "captured_at_utc", "reviewer", "approval_reference",
}


def _check_headers(rows: list[dict[str, str]], required: set[str], label: str) -> list[dict[str, str]]:
    present = set(rows[0].keys()) if rows else set()
    missing = sorted(required - present)
    return [_error("REQUIRED_COLUMNS_MISSING", 0, f"{label}: {', '.join(missing)}")] if missing else []


def _index_unique(rows: list[dict[str, str]], key: str, label: str) -> tuple[dict[str, dict[str, str]], list[dict[str, str]]]:
    index: dict[str, dict[str, str]] = {}
    errors: list[dict[str, str]] = []
    for number, row in enumerate(rows, 2):
        value = _s(row.get(key))
        if _unset(value):
            errors.append(_error("MISSING_ID", number, f"{label}.{key} is required"))
        elif value in index:
            errors.append(_error("DUPLICATE_ID", number, f"{label}.{key}={value}"))
        else:
            index[value] = row
    return index, errors


def audit_srs_rows(rows: list[dict[str, str]], case_ids: set[str] | None = None,
                   evidence_ids: set[str] | None = None) -> dict[str, object]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    index, id_errors = _index_unique(rows, "requirement_id", "SRS")
    errors.extend(id_errors)
    for number, row in enumerate(rows, 2):
        rid = _s(row.get("requirement_id")) or f"row-{number}"
        approval = _s(row.get("risk_assessment_approval_status")).lower()
        method = _s(row.get("required_performance_method")).lower()
        pl, sil = row.get("required_pl"), row.get("required_sil")
        pl_set, sil_set = not _unset(pl), not _unset(sil)
        if method not in VALID_METHODS:
            errors.append(_error("INVALID_PERFORMANCE_METHOD", number, f"{rid}: {method}"))
        if pl_set and sil_set:
            errors.append(_error("PL_SIL_MIXED_WITHOUT_SEPARATE_JUSTIFICATION", number, rid))
        if pl_set and method != "iso_13849_1":
            errors.append(_error("PL_METHOD_MISMATCH", number, f"{rid}: PL requires iso_13849_1"))
        if sil_set and method != "iec_62061":
            errors.append(_error("SIL_METHOD_MISMATCH", number, f"{rid}: SIL requires iec_62061"))
        if (pl_set or sil_set) and approval != "approved":
            errors.append(_error("UNAPPROVED_RISK_LEVEL", number, f"{rid}: PLr/SIL present without approved risk assessment"))
        if approval == "approved" and _unset(row.get("risk_assessment_ref")):
            errors.append(_error("APPROVED_RISK_ASSESSMENT_REF_MISSING", number, rid))
        if _unset(row.get("applicability_review_ref")):
            warnings.append(_warning("STANDARD_APPLICABILITY_TBD", number, rid))
        if _unset(row.get("operating_modes")) or _unset(row.get("demand_trigger")):
            warnings.append(_warning("SAFETY_DEMAND_CONTEXT_INCOMPLETE", number, rid))
        refs = _ids(row.get("validation_case_ids"))
        if not refs:
            warnings.append(_warning("VALIDATION_CASES_TBD", number, rid))
        elif case_ids is not None:
            for case_id in refs:
                if case_id not in case_ids:
                    errors.append(_error("UNKNOWN_VALIDATION_CASE", number, f"{rid}: {case_id}"))
        for evidence_id in _ids(row.get("evidence_id_refs")):
            if evidence_ids is not None and evidence_id not in evidence_ids:
                errors.append(_error("UNKNOWN_EVIDENCE_ID", number, f"{rid}: {evidence_id}"))
        status = _s(row.get("validation_status")).lower()
        if status in PASS:
            required = {
                "implementation_ref": row.get("implementation_ref"),
                "configuration_id": row.get("configuration_id"),
                "configuration_sha256": row.get("configuration_sha256"),
                "evidence_id_refs": row.get("evidence_id_refs"),
                "reviewer": row.get("reviewer"),
                "approval_ref": row.get("approval_ref"),
                "validation_case_ids": row.get("validation_case_ids"),
            }
            missing = [key for key, value in required.items() if _unset(value)]
            if missing:
                errors.append(_error("VALIDATED_REQUIREMENT_WITHOUT_EVIDENCE", number, f"{rid}: {', '.join(missing)}"))
            if not SHA256_RE.fullmatch(_s(row.get("configuration_sha256"))):
                errors.append(_error("INVALID_CONFIGURATION_SHA256", number, rid))
            if _s(row.get("requirement_status")).lower() != "approved":
                errors.append(_error("VALIDATED_REQUIREMENT_NOT_APPROVED", number, rid))
        elif status in {"not_run", "tbd", "draft", ""}:
            warnings.append(_warning("REQUIREMENT_VALIDATION_NOT_COMPLETE", number, f"{rid}: {status or 'blank'}"))
    return {"ok": not errors, "row_count": len(rows), "errors": errors, "warnings": warnings, "index": index}


def audit_validation_rows(rows: list[dict[str, str]], requirement_ids: set[str],
                          evidence_index: dict[str, dict[str, str]] | None = None) -> dict[str, object]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    index, id_errors = _index_unique(rows, "case_id", "validation")
    errors.extend(id_errors)
    for number, row in enumerate(rows, 2):
        cid = _s(row.get("case_id")) or f"row-{number}"
        status = _s(row.get("result_status")).lower()
        level = _s(row.get("validation_level")).lower()
        if status not in VALID_TEST_STATES:
            errors.append(_error("INVALID_TEST_STATUS", number, f"{cid}: {status}"))
        if level not in VALID_LEVELS:
            errors.append(_error("INVALID_VALIDATION_LEVEL", number, f"{cid}: {level}"))
        linked = _ids(row.get("requirement_ids"))
        if not linked:
            warnings.append(_warning("CASE_REQUIREMENT_LINK_TBD", number, cid))
        for rid in linked:
            if rid not in requirement_ids:
                errors.append(_error("UNKNOWN_REQUIREMENT_ID", number, f"{cid}: {rid}"))
        evidence_id = _s(row.get("evidence_id"))
        if not _unset(evidence_id) and evidence_index is not None and evidence_id not in evidence_index:
            errors.append(_error("UNKNOWN_EVIDENCE_ID", number, f"{cid}: {evidence_id}"))
        if status == "pass":
            must = [
                "test_plan_ref", "test_environment_approval_ref", "configuration_id",
                "raw_result_uri", "evidence_id", "tester", "reviewer",
                "execution_date", "approval_ref",
            ]
            missing = [key for key in must if _unset(row.get(key))]
            if missing:
                errors.append(_error("PASS_WITHOUT_REQUIRED_EVIDENCE", number, f"{cid}: {', '.join(missing)}"))
            for key in ("configuration_sha256", "evidence_sha256"):
                if not SHA256_RE.fullmatch(_s(row.get(key))):
                    errors.append(_error("INVALID_EVIDENCE_SHA256", number, f"{cid}: {key}"))
            measured = _s(row.get("measured_reaction_time_ms"))
            limit = _s(row.get("response_time_limit_ms"))
            if not _unset(measured) and not _unset(limit):
                try:
                    if float(measured) < 0 or float(limit) <= 0 or float(measured) > float(limit):
                        errors.append(_error("REACTION_TIME_LIMIT_EXCEEDED_OR_INVALID", number, cid))
                except ValueError:
                    errors.append(_error("INVALID_REACTION_TIME_VALUE", number, cid))
            if evidence_index is not None and evidence_id in evidence_index:
                evidence_row = evidence_index[evidence_id]
                if _s(evidence_row.get("evidence_status")).lower() != "accepted":
                    errors.append(_error("PASS_REFERENCES_UNACCEPTED_EVIDENCE", number, f"{cid}: {evidence_id}"))
                if _s(evidence_row.get("sha256")).lower() != _s(row.get("evidence_sha256")).lower():
                    errors.append(_error("EVIDENCE_HASH_MISMATCH", number, cid))
        elif status == "fail":
            warnings.append(_warning("FAILED_CASE_BLOCKS_RELEASE", number, cid))
        elif status in {"not_run", "blocked"}:
            warnings.append(_warning("VALIDATION_NOT_COMPLETE", number, f"{cid}: {status}"))
        elif status == "not_applicable" and _unset(row.get("approval_ref")):
            warnings.append(_warning("NA_CASE_REQUIRES_APPROVED_JUSTIFICATION", number, cid))
    return {"ok": not errors, "row_count": len(rows), "errors": errors, "warnings": warnings, "index": index}


def audit_evidence_rows(rows: list[dict[str, str]], requirement_ids: set[str],
                        case_ids: set[str]) -> dict[str, object]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    index, id_errors = _index_unique(rows, "evidence_id", "evidence")
    errors.extend(id_errors)
    for number, row in enumerate(rows, 2):
        eid = _s(row.get("evidence_id")) or f"row-{number}"
        for rid in _ids(row.get("requirement_ids")):
            if rid not in requirement_ids:
                errors.append(_error("EVIDENCE_UNKNOWN_REQUIREMENT", number, f"{eid}: {rid}"))
        for cid in _ids(row.get("case_ids")):
            if cid not in case_ids:
                errors.append(_error("EVIDENCE_UNKNOWN_CASE", number, f"{eid}: {cid}"))
        digest = _s(row.get("sha256"))
        if not _unset(digest) and not SHA256_RE.fullmatch(digest):
            errors.append(_error("INVALID_EVIDENCE_SHA256", number, eid))
        config_digest = _s(row.get("configuration_sha256"))
        if not _unset(config_digest) and not SHA256_RE.fullmatch(config_digest):
            errors.append(_error("INVALID_CONFIGURATION_SHA256", number, eid))
        status = _s(row.get("evidence_status")).lower()
        if status == "accepted":
            must = [
                "file_or_uri", "sha256", "configuration_id", "configuration_sha256",
                "hardware_firmware_scope", "test_environment_id",
                "instrument_calibration_refs", "clock_sync_ref",
                "captured_at_utc", "reviewer", "approval_reference",
            ]
            missing = [key for key in must if _unset(row.get(key))]
            if missing:
                errors.append(_error("ACCEPTED_EVIDENCE_INCOMPLETE", number, f"{eid}: {', '.join(missing)}"))
            if not SHA256_RE.fullmatch(digest):
                errors.append(_error("ACCEPTED_EVIDENCE_HASH_INVALID", number, eid))
        elif status in {"planned", "tbd", "not_reviewed", ""}:
            warnings.append(_warning("EVIDENCE_NOT_ACCEPTED", number, f"{eid}: {status or 'blank'}"))
    return {"ok": not errors, "row_count": len(rows), "errors": errors, "warnings": warnings, "index": index}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def audit_files(srs_path: Path, validation_path: Path, evidence_path: Path) -> dict[str, object]:
    srs_rows = read_csv(srs_path)
    validation_rows = read_csv(validation_path)
    evidence_rows = read_csv(evidence_path)
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    errors.extend(_check_headers(srs_rows, SRS_REQUIRED, "SRS"))
    errors.extend(_check_headers(validation_rows, VALIDATION_REQUIRED, "validation"))
    errors.extend(_check_headers(evidence_rows, EVIDENCE_REQUIRED, "evidence"))
    srs_ids = {_s(row.get("requirement_id")) for row in srs_rows if not _unset(row.get("requirement_id"))}
    case_ids = {_s(row.get("case_id")) for row in validation_rows if not _unset(row.get("case_id"))}
    evidence_ids = {_s(row.get("evidence_id")) for row in evidence_rows if not _unset(row.get("evidence_id"))}
    evidence_index, _ = _index_unique(evidence_rows, "evidence_id", "evidence")
    reports = {
        "srs": audit_srs_rows(srs_rows, case_ids=case_ids, evidence_ids=evidence_ids),
        "validation": audit_validation_rows(validation_rows, srs_ids, evidence_index=evidence_index),
        "evidence": audit_evidence_rows(evidence_rows, srs_ids, case_ids),
    }
    for area, report in reports.items():
        errors.extend({"area": area, **item} for item in report["errors"])
        warnings.extend({"area": area, **item} for item in report["warnings"])
    return {
        "ok": not errors,
        "srs_rows": len(srs_rows),
        "validation_rows": len(validation_rows),
        "evidence_rows": len(evidence_rows),
        "srs": {k: v for k, v in reports["srs"].items() if k != "index"},
        "validation": {k: v for k, v in reports["validation"].items() if k != "index"},
        "evidence": {k: v for k, v in reports["evidence"].items() if k != "index"},
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--srs", required=True, type=Path)
    parser.add_argument("--validation", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    args = parser.parse_args()
    try:
        report = audit_files(args.srs, args.validation, args.evidence)
    except (OSError, csv.Error) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
