#!/usr/bin/env python3
"""Audit safety-interface contracts and fault-validation evidence.

Record consistency only. This tool does not communicate with safety devices,
perform fault injection, calculate PL/SIL/PFH, or approve a safety function.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Iterable, Mapping

CONTRACT_COLUMNS = {
    "interface_id", "producer", "consumer", "producer_model_hw_fw",
    "consumer_model_hw_fw", "signal_or_connection", "safety_role",
    "interface_layer", "channels_or_connection_id", "normal_state",
    "safe_or_fault_state", "signal_or_protocol_semantics",
    "test_pulse_or_watchdog_ref", "diagnostic_method",
    "diagnostic_reaction_ref", "response_budget_ref", "configuration_id",
    "configuration_sha256", "evidence_ref", "review_status", "notes",
}
FAULT_COLUMNS = {
    "scenario_id", "fault_class", "affected_interface", "precondition",
    "fault_observation", "expected_diagnostic", "expected_safe_reaction",
    "expected_latch", "reset_requalification_required", "test_status",
    "configuration_sha256", "response_evidence_ref", "observed_diagnostic",
    "observed_safe_reaction", "reviewer", "notes",
}
TRACE_COLUMNS = {
    "event_id", "fault_id", "safety_function_id", "timestamp", "clock_id",
    "clock_quality", "producer_node", "consumer_node",
    "channel_or_connection_id", "device_model_hw_fw", "software_project_crc",
    "parameter_mapping_checksum", "configuration_sha256", "raw_diagnostic_code",
    "raw_diagnostic_text", "expected_safe_state", "observed_safe_state",
    "detection_latency_ms", "response_latency_ms",
    "drive_or_standstill_evidence_ref", "latched", "root_cause", "cleared_at",
    "error_ack_by", "reset_by", "restart_authorized_by", "evidence_uri",
    "evidence_sha256", "review_status", "notes",
}
REQUIRED_FAULTS = {
    "ossd_channel_open",
    "ossd_short_to_24v",
    "ossd_short_to_0v",
    "ossd_cross_circuit",
    "ossd_test_pulse_incompatibility",
    "reset_or_edm_feedback_mismatch",
    "fsoe_crc_error",
    "fsoe_watchdog_timeout",
    "fsoe_connection_identity_mismatch",
    "safety_logic_group_error",
    "safety_project_checksum_mismatch",
    "drive_channel_discrepancy",
    "drive_safety_feedback_mismatch",
    "multi_axis_one_axis_not_safe",
}
NOT_SET = {"", "tbd", "unknown", "pending", "n/a", "none"}
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def _s(value: object) -> str:
    return "" if value is None else str(value).strip()


def _unset(value: object) -> bool:
    text = _s(value).lower()
    return text in NOT_SET or text.startswith("tbd")


def _check_columns(rows: list[Mapping[str, str]], required: set[str], label: str):
    if not rows:
        return [{"code": f"EMPTY_{label}", "message": "No data rows"}]
    missing = sorted(required - set(rows[0].keys()))
    if missing:
        return [{"code": "MISSING_COLUMNS", "message": f"{label}: {missing}"}]
    return []


def audit_contract_rows(rows: Iterable[Mapping[str, str]]) -> dict[str, object]:
    records = list(rows)
    errors = _check_columns(records, CONTRACT_COLUMNS, "CONTRACT")
    warnings: list[dict[str, str]] = []
    if errors:
        return {"ok": False, "row_count": len(records), "errors": errors, "warnings": warnings}
    seen: set[str] = set()
    for index, row in enumerate(records, start=2):
        iid = _s(row.get("interface_id"))
        if _unset(iid) or iid in seen:
            errors.append({"code": "MISSING_OR_DUPLICATE_INTERFACE_ID", "row": str(index), "message": iid})
        seen.add(iid)
        role = _s(row.get("safety_role")).lower()
        if role not in {"safety_related", "standard_information_only"}:
            errors.append({"code": "INVALID_SAFETY_ROLE", "row": str(index), "message": role})
        if role == "standard_information_only":
            if _s(row.get("interface_layer")).lower() not in {"status_telemetry", "diagnostic_telemetry"}:
                errors.append({"code": "STANDARD_SIGNAL_MISCLASSIFIED_LAYER", "row": str(index), "message": "Ordinary signals must remain telemetry/diagnostics"})
            if not _s(row.get("signal_or_protocol_semantics")).lower().startswith(("read_only", "informational", "ordinary_status")):
                warnings.append({"code": "STANDARD_SIGNAL_SEMANTICS_REVIEW", "row": str(index), "message": "Explicitly mark standard status as read-only/informational"})
            if not _s(row.get("diagnostic_reaction_ref")).lower() in {"none", "n/a", "not_applicable"}:
                warnings.append({"code": "STANDARD_SIGNAL_NOT_SAFETY_PATH", "row": str(index), "message": "Confirm ordinary telemetry is not used as the sole safety decision or stop path"})
        else:
            required = (
                "producer", "consumer", "producer_model_hw_fw",
                "consumer_model_hw_fw", "signal_or_connection", "safe_or_fault_state",
                "diagnostic_method", "diagnostic_reaction_ref", "response_budget_ref",
                "configuration_id", "evidence_ref",
            )
            missing = [name for name in required if _unset(row.get(name))]
            if missing:
                warnings.append({"code": "SAFETY_INTERFACE_INCOMPLETE", "row": str(index), "message": ",".join(missing)})
        sha = _s(row.get("configuration_sha256"))
        if not _unset(sha) and not SHA256_RE.fullmatch(sha):
            errors.append({"code": "INVALID_CONFIGURATION_SHA256", "row": str(index), "message": "Expected 64 hexadecimal characters"})
        if _s(row.get("review_status")).lower() not in {"approved", "validated", "released"}:
            warnings.append({"code": "INTERFACE_NOT_RELEASED", "row": str(index), "message": "Interface contract has not been approved/validated/released"})
    return {"ok": not errors, "row_count": len(records), "errors": errors, "warnings": warnings}


def audit_fault_rows(rows: Iterable[Mapping[str, str]]) -> dict[str, object]:
    records = list(rows)
    errors = _check_columns(records, FAULT_COLUMNS, "FAULT_MATRIX")
    warnings: list[dict[str, str]] = []
    if errors:
        return {"ok": False, "row_count": len(records), "errors": errors, "warnings": warnings}
    seen: set[str] = set()
    classes: set[str] = set()
    for index, row in enumerate(records, start=2):
        sid = _s(row.get("scenario_id"))
        fault = _s(row.get("fault_class")).lower()
        if _unset(sid) or sid in seen:
            errors.append({"code": "MISSING_OR_DUPLICATE_SCENARIO_ID", "row": str(index), "message": sid})
        seen.add(sid)
        classes.add(fault)
        status = _s(row.get("test_status")).lower()
        if status not in {"pass", "fail", "not_run", "not_applicable", "blocked"}:
            errors.append({"code": "INVALID_TEST_STATUS", "row": str(index), "message": status})
            continue
        if _unset(row.get("expected_safe_reaction")):
            errors.append({"code": "MISSING_EXPECTED_SAFE_REACTION", "row": str(index), "message": fault})
        if status == "fail":
            errors.append({"code": "FAULT_TEST_FAILED", "row": str(index), "message": f"{sid}/{fault}"})
        elif status in {"not_run", "blocked"}:
            warnings.append({"code": "FAULT_TEST_NOT_CLOSED", "row": str(index), "message": f"{sid} status={status}"})
        elif status == "not_applicable" and _unset(row.get("notes")):
            errors.append({"code": "NOT_APPLICABLE_WITHOUT_RATIONALE", "row": str(index), "message": sid})
        elif status == "pass":
            required = (
                "affected_interface", "precondition", "fault_observation",
                "expected_diagnostic", "configuration_sha256",
                "response_evidence_ref", "observed_diagnostic",
                "observed_safe_reaction", "reviewer",
            )
            missing = [name for name in required if _unset(row.get(name))]
            if missing:
                errors.append({"code": "PASS_WITHOUT_EVIDENCE", "row": str(index), "message": ",".join(missing)})
            if _s(row.get("expected_diagnostic")).lower() != _s(row.get("observed_diagnostic")).lower():
                errors.append({"code": "DIAGNOSTIC_MISMATCH", "row": str(index), "message": sid})
            if _s(row.get("expected_safe_reaction")).lower() != _s(row.get("observed_safe_reaction")).lower():
                errors.append({"code": "SAFE_REACTION_MISMATCH", "row": str(index), "message": sid})
            sha = _s(row.get("configuration_sha256"))
            if not _unset(sha) and not SHA256_RE.fullmatch(sha):
                errors.append({"code": "INVALID_CONFIGURATION_SHA256", "row": str(index), "message": sid})
        if _s(row.get("expected_latch")).lower() not in {"yes", "no"}:
            warnings.append({"code": "LATCH_POLICY_TBD", "row": str(index), "message": sid})
        if _s(row.get("reset_requalification_required")).lower() not in {"yes", "no"}:
            warnings.append({"code": "RESET_POLICY_TBD", "row": str(index), "message": sid})
    missing_faults = sorted(REQUIRED_FAULTS - classes)
    if missing_faults:
        errors.append({"code": "REQUIRED_FAULT_CLASSES_MISSING", "row": "", "message": ",".join(missing_faults)})
    return {"ok": not errors, "row_count": len(records), "fault_classes": len(classes), "errors": errors, "warnings": warnings}


def audit_trace_rows(rows: Iterable[Mapping[str, str]]) -> dict[str, object]:
    records = list(rows)
    errors = _check_columns(records, TRACE_COLUMNS, "DIAGNOSTIC_TRACE")
    warnings: list[dict[str, str]] = []
    if errors:
        return {"ok": False, "row_count": len(records), "errors": errors, "warnings": warnings}
    seen: set[str] = set()
    for index, row in enumerate(records, start=2):
        eid = _s(row.get("event_id"))
        if _unset(eid) or eid in seen:
            errors.append({"code": "MISSING_OR_DUPLICATE_EVENT_ID", "row": str(index), "message": eid})
        seen.add(eid)
        if _unset(row.get("timestamp")) or _unset(row.get("clock_id")) or _unset(row.get("clock_quality")):
            warnings.append({"code": "TIME_TRACEABILITY_INCOMPLETE", "row": str(index), "message": "Timestamp or clock quality is missing"})
        for field in ("detection_latency_ms", "response_latency_ms"):
            value = _s(row.get(field))
            if not _unset(value):
                try:
                    number = float(value)
                    if number < 0:
                        raise ValueError
                except ValueError:
                    errors.append({"code": "INVALID_LATENCY", "row": str(index), "message": field})
        if _s(row.get("latched")).lower() not in {"yes", "no"}:
            warnings.append({"code": "LATCH_STATUS_TBD", "row": str(index), "message": eid})
        if _s(row.get("review_status")).lower() not in {"approved", "validated", "released"}:
            warnings.append({"code": "TRACE_NOT_REVIEWED", "row": str(index), "message": eid})
        if not _unset(row.get("configuration_sha256")) and not SHA256_RE.fullmatch(_s(row.get("configuration_sha256"))):
            errors.append({"code": "INVALID_CONFIGURATION_SHA256", "row": str(index), "message": eid})
        if not _unset(row.get("evidence_sha256")) and not SHA256_RE.fullmatch(_s(row.get("evidence_sha256"))):
            errors.append({"code": "INVALID_EVIDENCE_SHA256", "row": str(index), "message": eid})
    return {"ok": not errors, "row_count": len(records), "errors": errors, "warnings": warnings}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def audit_files(contracts: Path, faults: Path, trace: Path) -> dict[str, object]:
    reports = {
        "contracts": audit_contract_rows(read_csv(contracts)),
        "fault_matrix": audit_fault_rows(read_csv(faults)),
        "diagnostic_trace": audit_trace_rows(read_csv(trace)),
    }
    errors = [{"area": name, **item} for name, report in reports.items() for item in report["errors"]]
    warnings = [{"area": name, **item} for name, report in reports.items() for item in report["warnings"]]
    return {"ok": not errors, **reports, "errors": errors, "warnings": warnings}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contracts", required=True, type=Path)
    parser.add_argument("--faults", required=True, type=Path)
    parser.add_argument("--trace", required=True, type=Path)
    args = parser.parse_args()
    try:
        report = audit_files(args.contracts, args.faults, args.trace)
    except (OSError, csv.Error) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
