#!/usr/bin/env python3
"""Audit SPE device qualification, protective-field coverage and revalidation records.

This is a document/record consistency checker only. It does not communicate with
sensors, control safety outputs, calculate PL/SIL/PFH, or validate a real field.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
from pathlib import Path
from typing import Iterable, Mapping

DEVICE_COLUMNS = {
    "device_id", "manufacturer", "model", "hardware_revision", "firmware_version",
    "serial_number", "sensing_technology", "standard_part", "device_type",
    "certificate_id", "certificate_scope", "declared_detection_capability",
    "response_time_upper_ms", "response_time_basis", "environment_envelope_ref",
    "mounting_drawing_ref", "field_config_id", "field_config_sha256",
    "safety_output_interface", "commissioning_evidence_ref", "change_control_ref",
    "review_status", "notes",
}
COVERAGE_COLUMNS = {
    "zone_id", "scenario_id", "scenario_class", "test_approach", "test_object_ref",
    "test_position_ref", "expected_detection_state", "observed_detection_state",
    "expected_safety_output", "observed_safety_output", "configuration_sha256",
    "test_status", "evidence_ref", "reviewer", "notes",
}
REVALIDATION_COLUMNS = {
    "check_id", "trigger_type", "review_required", "field_reverification_required",
    "risk_assessment_ref", "configuration_before_sha256", "configuration_after_sha256",
    "verification_evidence_ref", "approved_by", "status", "notes",
}
REQUIRED_SCENARIOS = {
    "boundary_coverage",
    "blind_spot_occlusion",
    "undercut_overreach",
    "reach_around_through",
    "body_part_resolution",
    "environmental_interference",
    "multi_person_crossing",
    "field_switching",
    "fault_response",
    "restart_interlock",
}
REQUIRED_TRIGGERS = {
    "initial_commissioning",
    "configuration_change",
    "mounting_change",
    "firmware_or_device_replacement",
    "logic_or_communication_change",
    "cell_layout_or_tool_workpiece_change",
    "periodic_inspection",
    "post_cleaning_or_impact",
}
UNSET = {"", "tbd", "unknown", "pending", "n/a", "none", "not_run", "not_applicable"}
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def _s(value: object) -> str:
    return "" if value is None else str(value).strip()


def _unset(value: object) -> bool:
    return _s(value).lower() in UNSET or _s(value).lower().startswith("tbd")


def _number(value: object, field: str) -> float:
    try:
        x = float(_s(value))
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be numeric or TBD") from None
    if not math.isfinite(x) or x <= 0:
        raise ValueError(f"{field} must be finite and > 0")
    return x


def _check_columns(rows: list[Mapping[str, str]], required: set[str], label: str):
    if not rows:
        return [{"code": f"EMPTY_{label}", "message": "No data rows"}]
    missing = sorted(required - set(rows[0].keys()))
    if missing:
        return [{"code": "MISSING_COLUMNS", "message": f"{label}: {missing}"}]
    return []


def audit_device_rows(rows: Iterable[Mapping[str, str]]) -> dict[str, object]:
    records = list(rows)
    errors: list[dict[str, str]] = _check_columns(records, DEVICE_COLUMNS, "DEVICE")
    warnings: list[dict[str, str]] = []
    if errors:
        return {"ok": False, "row_count": len(records), "errors": errors, "warnings": warnings}
    seen: set[str] = set()
    for index, row in enumerate(records, start=2):
        device_id = _s(row.get("device_id"))
        if _unset(device_id):
            errors.append({"code": "MISSING_DEVICE_ID", "row": str(index), "message": "device_id is required"})
        elif device_id in seen:
            errors.append({"code": "DUPLICATE_DEVICE_ID", "row": str(index), "message": device_id})
        seen.add(device_id)
        response = _s(row.get("response_time_upper_ms"))
        if not _unset(response):
            try:
                _number(response, "response_time_upper_ms")
            except ValueError as exc:
                errors.append({"code": "INVALID_RESPONSE_TIME", "row": str(index), "message": str(exc)})
        critical = (
            "manufacturer", "model", "hardware_revision", "firmware_version",
            "sensing_technology", "standard_part", "device_type", "certificate_id",
            "certificate_scope", "response_time_basis", "environment_envelope_ref",
            "field_config_id", "field_config_sha256", "safety_output_interface",
            "commissioning_evidence_ref",
        )
        missing = [field for field in critical if _unset(row.get(field))]
        if missing:
            warnings.append({"code": "DEVICE_QUALIFICATION_INCOMPLETE", "row": str(index), "message": f"Missing/TBD: {','.join(missing)}"})
        sha = _s(row.get("field_config_sha256"))
        if not _unset(sha) and not SHA256_RE.fullmatch(sha):
            errors.append({"code": "INVALID_CONFIG_SHA256", "row": str(index), "message": "field_config_sha256 must contain 64 hexadecimal characters"})
        status = _s(row.get("review_status")).lower()
        if status not in {"approved", "validated", "released"}:
            warnings.append({"code": "DEVICE_NOT_RELEASED", "row": str(index), "message": "Device qualification is not approved/validated/released"})
        if _unset(row.get("response_time_upper_ms")):
            warnings.append({"code": "RESPONSE_TIME_TBD", "row": str(index), "message": "No product-specific maximum response time recorded"})
    return {"ok": not errors, "row_count": len(records), "errors": errors, "warnings": warnings}


def audit_coverage_rows(rows: Iterable[Mapping[str, str]]) -> dict[str, object]:
    records = list(rows)
    errors: list[dict[str, str]] = _check_columns(records, COVERAGE_COLUMNS, "COVERAGE")
    warnings: list[dict[str, str]] = []
    if errors:
        return {"ok": False, "row_count": len(records), "errors": errors, "warnings": warnings}
    by_zone: dict[str, set[str]] = {}
    seen: set[tuple[str, str]] = set()
    for index, row in enumerate(records, start=2):
        zone = _s(row.get("zone_id"))
        scenario_id = _s(row.get("scenario_id"))
        scenario_class = _s(row.get("scenario_class"))
        key = (zone, scenario_id)
        if _unset(zone) or _unset(scenario_id):
            errors.append({"code": "MISSING_COVERAGE_IDENTITY", "row": str(index), "message": "zone_id and scenario_id are required"})
        elif key in seen:
            errors.append({"code": "DUPLICATE_COVERAGE_SCENARIO", "row": str(index), "message": f"{zone}/{scenario_id}"})
        seen.add(key)
        by_zone.setdefault(zone, set()).add(scenario_class)
        status = _s(row.get("test_status")).lower()
        if status not in {"pass", "fail", "not_run", "not_applicable"}:
            errors.append({"code": "INVALID_TEST_STATUS", "row": str(index), "message": f"Unsupported test_status: {status}"})
            continue
        if status == "fail":
            errors.append({"code": "COVERAGE_TEST_FAILED", "row": str(index), "message": f"{zone}/{scenario_id} failed"})
        elif status == "not_run":
            warnings.append({"code": "COVERAGE_TEST_NOT_RUN", "row": str(index), "message": f"{zone}/{scenario_id} has not been tested"})
        elif status == "not_applicable":
            if _unset(row.get("notes")):
                errors.append({"code": "NOT_APPLICABLE_WITHOUT_RATIONALE", "row": str(index), "message": "not_applicable requires a rationale"})
        elif status == "pass":
            missing = [
                field for field in (
                    "test_approach", "test_object_ref", "test_position_ref",
                    "expected_detection_state", "observed_detection_state",
                    "expected_safety_output", "observed_safety_output",
                    "configuration_sha256", "evidence_ref", "reviewer",
                ) if _unset(row.get(field))
            ]
            if missing:
                errors.append({"code": "PASS_WITHOUT_EVIDENCE", "row": str(index), "message": f"Missing/TBD: {','.join(missing)}"})
            sha = _s(row.get("configuration_sha256"))
            if not _unset(sha) and not SHA256_RE.fullmatch(sha):
                errors.append({"code": "INVALID_CONFIG_SHA256", "row": str(index), "message": "configuration_sha256 must contain 64 hexadecimal characters"})
            if _s(row.get("expected_detection_state")).lower() != _s(row.get("observed_detection_state")).lower():
                errors.append({"code": "DETECTION_RESULT_MISMATCH", "row": str(index), "message": "Expected and observed detection state differ"})
            if _s(row.get("expected_safety_output")).lower() != _s(row.get("observed_safety_output")).lower():
                errors.append({"code": "SAFETY_OUTPUT_MISMATCH", "row": str(index), "message": "Expected and observed safety output differ"})
    for zone, classes in by_zone.items():
        if _unset(zone):
            continue
        missing = sorted(REQUIRED_SCENARIOS - classes)
        if missing:
            errors.append({"code": "REQUIRED_SCENARIOS_MISSING", "row": zone, "message": ",".join(missing)})
    return {"ok": not errors, "row_count": len(records), "zones": len(by_zone), "errors": errors, "warnings": warnings}


def audit_revalidation_rows(rows: Iterable[Mapping[str, str]]) -> dict[str, object]:
    records = list(rows)
    errors: list[dict[str, str]] = _check_columns(records, REVALIDATION_COLUMNS, "REVALIDATION")
    warnings: list[dict[str, str]] = []
    if errors:
        return {"ok": False, "row_count": len(records), "errors": errors, "warnings": warnings}
    triggers: set[str] = set()
    seen: set[str] = set()
    for index, row in enumerate(records, start=2):
        check_id = _s(row.get("check_id"))
        trigger = _s(row.get("trigger_type"))
        if _unset(check_id) or check_id in seen:
            errors.append({"code": "MISSING_OR_DUPLICATE_CHECK_ID", "row": str(index), "message": check_id})
        seen.add(check_id)
        triggers.add(trigger)
        status = _s(row.get("status")).lower()
        if status not in {"completed", "not_run", "not_applicable", "blocked"}:
            errors.append({"code": "INVALID_REVALIDATION_STATUS", "row": str(index), "message": status})
            continue
        if status == "completed":
            required = (
                "risk_assessment_ref", "configuration_after_sha256",
                "verification_evidence_ref", "approved_by",
            )
            missing = [field for field in required if _unset(row.get(field))]
            if missing:
                errors.append({"code": "COMPLETED_WITHOUT_EVIDENCE", "row": str(index), "message": f"Missing/TBD: {','.join(missing)}"})
            sha = _s(row.get("configuration_after_sha256"))
            if not _unset(sha) and not SHA256_RE.fullmatch(sha):
                errors.append({"code": "INVALID_CONFIG_SHA256", "row": str(index), "message": "configuration_after_sha256 must contain 64 hexadecimal characters"})
        else:
            warnings.append({"code": "REVALIDATION_NOT_CLOSED", "row": str(index), "message": f"{trigger} status={status}"})
        for flag in ("review_required", "field_reverification_required"):
            if _s(row.get(flag)).lower() not in {"yes", "no"}:
                warnings.append({"code": "REVALIDATION_DECISION_TBD", "row": str(index), "message": f"{trigger}: {flag} is not decided"})
    missing_triggers = sorted(REQUIRED_TRIGGERS - triggers)
    if missing_triggers:
        errors.append({"code": "REVALIDATION_TRIGGERS_MISSING", "row": "", "message": ",".join(missing_triggers)})
    return {"ok": not errors, "row_count": len(records), "errors": errors, "warnings": warnings}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def audit_files(devices: Path, coverage: Path, changes: Path) -> dict[str, object]:
    device_report = audit_device_rows(read_csv(devices))
    coverage_report = audit_coverage_rows(read_csv(coverage))
    change_report = audit_revalidation_rows(read_csv(changes))
    errors = [
        {"area": area, **item}
        for area, report in (
            ("devices", device_report), ("coverage", coverage_report),
            ("revalidation", change_report),
        )
        for item in report["errors"]
    ]
    warnings = [
        {"area": area, **item}
        for area, report in (
            ("devices", device_report), ("coverage", coverage_report),
            ("revalidation", change_report),
        )
        for item in report["warnings"]
    ]
    return {
        "ok": not errors,
        "devices": device_report,
        "coverage": coverage_report,
        "revalidation": change_report,
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--devices", required=True, type=Path)
    parser.add_argument("--coverage", required=True, type=Path)
    parser.add_argument("--changes", required=True, type=Path)
    args = parser.parse_args()
    try:
        report = audit_files(args.devices, args.coverage, args.changes)
    except (OSError, csv.Error) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
