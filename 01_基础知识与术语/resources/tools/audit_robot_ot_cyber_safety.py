#!/usr/bin/env python3
"""Audit OT cybersecurity assets, remote sessions, vulnerabilities and safety impact.

This validates CSV structure and governance gates. It does not scan networks,
verify CVEs/vendor packages, calculate security levels, log in to remote hosts,
operate OT equipment, or determine functional-safety compliance.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import datetime
from pathlib import Path

UNSET = {"", "TBD", "TBA", "NONE", "N/A", "NA", "-", "—"}
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
SL_T_RE = re.compile(r"^SL-T[0-4]$", re.IGNORECASE)

ASSET_REVIEW_STATES = {"draft", "candidate", "approved", "blocked"}
SAFETY_ROLES = {"safety_related", "ordinary_control", "engineering", "business", "support", "none", "tbd"}
YES_NO_TBD = {"yes", "no", "tbd"}
SESSION_STATES = {"requested", "approved", "active", "closed", "denied", "expired"}
MFA_STATES = {"yes", "no", "not_supported", "tbd"}
ACCESS_METHODS = {"vpn", "jump_host", "remote_gateway", "screen_share", "other", "tbd"}
PRIVILEGES = {"read_only", "diagnostic", "maintenance", "admin", "least_privilege", "tbd"}
VULN_AFFECTED_STATES = {"confirmed", "not_affected", "unknown"}
EXPOSURE_STATES = {"external", "reachable", "isolated", "unknown"}
EXPLOIT_STATES = {"yes", "no", "unknown"}
SAFETY_IMPACT_STATES = {"not_assessed", "no", "possible", "confirmed"}
PATCH_STATES = {"available", "not_available", "unknown", "not_applicable"}
PATCH_DECISIONS = {"patch", "mitigate", "defer", "accept", "monitor", "undecided"}
VULN_RESPONSE_STATES = {"intake", "triaged", "mitigation_active", "test_pending", "validated", "deployed", "closed", "risk_accepted", "blocked"}
IMPACT_STATES = {"not_assessed", "no_impact", "possible", "confirmed"}
CHANGE_STATES = {"draft", "assessed", "validation_pending", "validated", "released", "blocked"}
VALIDATION_STATES = {"not_run", "pending", "accepted", "not_required", "failed"}


def _s(value: object) -> str:
    return str(value if value is not None else "").strip()


def _unset(value: object) -> bool:
    return _s(value).upper() in UNSET


def _split_ids(value: object) -> list[str]:
    return [x.strip() for x in re.split(r"[;,]", _s(value)) if x.strip() and not _unset(x)]


def _err(code: str, row: int, message: str) -> dict[str, str]:
    return {"code": code, "row": str(row), "message": message}


def _warn(code: str, row: int, message: str) -> dict[str, str]:
    return {"code": code, "row": str(row), "message": message}


def _unique(rows: list[dict[str, str]], key: str, label: str):
    idx: dict[str, dict[str, str]] = {}
    errors = []
    for n, row in enumerate(rows, 2):
        value = _s(row.get(key))
        if _unset(value):
            errors.append(_err("MISSING_ID", n, f"{label}.{key}"))
        elif value in idx:
            errors.append(_err("DUPLICATE_ID", n, value))
        else:
            idx[value] = row
    return idx, errors


def _headers(rows: list[dict[str, str]], required: set[str], label: str):
    present = set(rows[0].keys()) if rows else set()
    missing = sorted(required - present)
    return [_err("REQUIRED_COLUMNS_MISSING", 0, f"{label}: {','.join(missing)}")] if missing else []


def _parse_time(value: object):
    raw = _s(value)
    if _unset(raw):
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return None
        return parsed
    except ValueError:
        return None


ASSET_REQUIRED = {
    "asset_id", "asset_category", "manufacturer", "model", "hardware_revision",
    "firmware_software_version", "asset_owner", "zone_id", "zone_name", "zone_purpose",
    "zone_risk_assessment_ref", "security_level_target", "security_level_capability_ref",
    "conduit_ids", "allowed_sources", "allowed_destinations", "allowed_protocols",
    "allowed_ports", "network_connection_ref", "remote_access_capability",
    "remote_access_policy_ref", "authentication_method", "unique_account_status",
    "logging_status", "unsupported_status", "known_vulnerability_refs", "safety_role",
    "safety_requirement_ids", "safety_interface_ref", "baseline_id", "review_status",
    "reviewer", "approval_ref", "last_inventory_date", "persistent_remote_access", "notes",
}
SESSION_REQUIRED = {
    "session_id", "requestor_id", "requestor_organization", "service_provider_id",
    "asset_ids", "source_zone_id", "target_zone_id", "access_method", "access_scope",
    "privilege_level", "access_purpose", "work_order_ref", "operator_approval_ref",
    "security_approval_ref", "access_status", "mfa_status", "mfa_compensating_control_ref",
    "unique_named_account_status", "jump_host_or_gateway_ref", "ot_initiated_connection",
    "window_start_utc", "window_end_utc", "actual_start_utc", "actual_end_utc",
    "operator_aware_status", "operator_supervisor_ref", "session_recording_ref",
    "command_audit_ref", "file_transfer_manifest_ref", "write_operation_status",
    "change_record_id", "safety_impact_assessment_id", "pre_change_baseline_id",
    "post_change_baseline_id", "post_change_validation_ref", "access_revoked_status",
    "access_revocation_evidence_ref", "reviewer", "approval_ref", "notes",
}
VULN_REQUIRED = {
    "vulnerability_record_id", "source_advisory_ref", "cve_id", "vendor_advisory_ref",
    "asset_ids", "affected_product_versions", "affected_status", "exposure_status",
    "known_exploitation_status", "cvss_version", "cvss_base_score", "safety_metric_context",
    "exploitability_notes", "operational_impact", "safety_impact_status",
    "safety_impact_assessment_id", "affected_safety_requirement_ids", "control_function_effect",
    "safety_revalidation_scope", "patch_status", "vendor_fix_ref",
    "workaround_or_compensating_control_ref", "patch_decision", "decision_rationale",
    "risk_owner", "residual_risk_review_due_utc", "patch_test_plan_ref",
    "offline_test_evidence_ref", "package_uri", "package_sha256",
    "signature_verification_status", "change_record_id", "response_status",
    "closure_evidence_ref", "independent_reviewer", "approval_ref", "received_at_utc", "notes",
}
IMPACT_REQUIRED = {
    "safety_impact_id", "change_id", "change_type", "change_summary", "initiating_source",
    "asset_ids", "zone_ids", "conduit_ids", "affected_safety_requirement_ids",
    "affected_safety_function_ids", "affected_axes_or_robot_cell",
    "security_architecture_change", "remote_write_path_affected", "safety_communication_affected",
    "deterministic_timing_affected", "configuration_or_program_write_affected",
    "cyber_event_path_to_safety_ref", "impact_status", "no_impact_rationale",
    "impact_analysis_ref", "identified_hazards_or_consequences", "required_safe_behavior_review",
    "latency_jitter_loss_test_ref", "dc_time_sync_watchdog_test_ref",
    "safety_comms_compatibility_test_ref", "authorization_command_test_ref",
    "regression_validation_scope", "pre_change_baseline_id", "post_change_baseline_id",
    "backup_restore_plan_ref", "validation_status", "validation_evidence_ref",
    "validation_evidence_sha256", "safety_authority_reviewer", "cybersecurity_reviewer",
    "release_approval_ref", "change_status", "review_due_utc", "linked_vulnerability_ids",
    "related_remote_session_ids", "notes",
}


def audit_asset_rows(rows: list[dict[str, str]]) -> dict[str, object]:
    errors, warnings = [], []
    index, duplicates = _unique(rows, "asset_id", "asset")
    errors.extend(duplicates)
    for n, row in enumerate(rows, 2):
        aid = _s(row.get("asset_id")) or f"row-{n}"
        role = _s(row.get("safety_role")).lower()
        review = _s(row.get("review_status")).lower()
        remote = _s(row.get("remote_access_capability")).lower()
        persistent = _s(row.get("persistent_remote_access")).lower()
        target = _s(row.get("security_level_target"))
        if role not in SAFETY_ROLES:
            errors.append(_err("INVALID_SAFETY_ROLE", n, f"{aid}: {role}"))
        if review not in ASSET_REVIEW_STATES:
            errors.append(_err("INVALID_ASSET_REVIEW_STATUS", n, f"{aid}: {review}"))
        for key, value in (("remote_access_capability", remote), ("persistent_remote_access", persistent),
                           ("unique_account_status", _s(row.get("unique_account_status")).lower()),
                           ("logging_status", _s(row.get("logging_status")).lower()),
                           ("unsupported_status", _s(row.get("unsupported_status")).lower())):
            if value not in YES_NO_TBD:
                errors.append(_err("INVALID_ASSET_BOOLEAN_STATUS", n, f"{aid}: {key}={value}"))
        if not _unset(target) and not SL_T_RE.fullmatch(target.upper().replace(" ", "")):
            errors.append(_err("INVALID_SL_TARGET_FORMAT", n, f"{aid}: use project-approved SL-T0..SL-T4 or TBD"))
        if not _unset(target) and _unset(row.get("zone_risk_assessment_ref")):
            errors.append(_err("SL_TARGET_WITHOUT_ZONE_RISK_ASSESSMENT", n, aid))
        if review == "approved":
            must = ["manufacturer", "model", "firmware_software_version", "asset_owner",
                    "zone_risk_assessment_ref", "security_level_target", "baseline_id",
                    "reviewer", "approval_ref", "last_inventory_date"]
            missing = [k for k in must if _unset(row.get(k))]
            if missing:
                errors.append(_err("APPROVED_ASSET_INCOMPLETE", n, f"{aid}: {','.join(missing)}"))
        elif review in {"draft", "candidate"}:
            warnings.append(_warn("ASSET_INVENTORY_NOT_APPROVED", n, f"{aid}: {review}"))
        if role == "safety_related":
            if _unset(row.get("safety_requirement_ids")) or _unset(row.get("safety_interface_ref")):
                warnings.append(_warn("SAFETY_ASSET_TRACEABILITY_TBD", n, aid))
            if _unset(row.get("zone_risk_assessment_ref")):
                warnings.append(_warn("SAFETY_ZONE_RISK_REVIEW_TBD", n, aid))
        if remote == "yes" and (_unset(row.get("remote_access_policy_ref")) or _unset(row.get("authentication_method"))):
            warnings.append(_warn("REMOTE_ASSET_POLICY_INCOMPLETE", n, aid))
        if persistent == "yes" and review == "approved":
            errors.append(_err("PERSISTENT_REMOTE_ACCESS_APPROVED", n, aid))
        if _s(row.get("unsupported_status")).lower() == "yes":
            warnings.append(_warn("UNSUPPORTED_ASSET_COMPENSATING_CONTROLS_REVIEW", n, aid))
    return {"ok": not errors, "row_count": len(rows), "errors": errors, "warnings": warnings, "index": index}


def audit_session_rows(rows: list[dict[str, str]], asset_index: dict[str, dict[str, str]]) -> dict[str, object]:
    errors, warnings = [], []
    index, duplicates = _unique(rows, "session_id", "session")
    errors.extend(duplicates)
    for n, row in enumerate(rows, 2):
        sid = _s(row.get("session_id")) or f"row-{n}"
        status = _s(row.get("access_status")).lower()
        mfa = _s(row.get("mfa_status")).lower()
        method = _s(row.get("access_method")).lower()
        privilege = _s(row.get("privilege_level")).lower()
        write = _s(row.get("write_operation_status")).lower()
        if status not in SESSION_STATES:
            errors.append(_err("INVALID_SESSION_STATUS", n, f"{sid}: {status}"))
        if mfa not in MFA_STATES:
            errors.append(_err("INVALID_MFA_STATUS", n, f"{sid}: {mfa}"))
        if method not in ACCESS_METHODS:
            errors.append(_err("INVALID_ACCESS_METHOD", n, f"{sid}: {method}"))
        if privilege not in PRIVILEGES:
            errors.append(_err("INVALID_REMOTE_PRIVILEGE", n, f"{sid}: {privilege}"))
        if write not in YES_NO_TBD:
            errors.append(_err("INVALID_WRITE_OPERATION_STATUS", n, f"{sid}: {write}"))
        asset_ids = _split_ids(row.get("asset_ids"))
        safety_assets = []
        for aid in asset_ids:
            if aid not in asset_index:
                errors.append(_err("UNKNOWN_SESSION_ASSET", n, f"{sid}: {aid}"))
            elif _s(asset_index[aid].get("safety_role")).lower() == "safety_related":
                safety_assets.append(aid)
        if status in {"approved", "active", "closed", "expired"}:
            required = ["requestor_id", "asset_ids", "work_order_ref", "operator_approval_ref",
                        "security_approval_ref", "unique_named_account_status", "jump_host_or_gateway_ref",
                        "window_start_utc", "window_end_utc", "operator_aware_status", "operator_supervisor_ref"]
            missing = [k for k in required if _unset(row.get(k))]
            if missing:
                errors.append(_err("APPROVED_SESSION_METADATA_MISSING", n, f"{sid}: {','.join(missing)}"))
            if _s(row.get("unique_named_account_status")).lower() != "yes":
                errors.append(_err("REMOTE_SESSION_NOT_UNIQUE_IDENTITY", n, sid))
            if mfa != "yes" and _unset(row.get("mfa_compensating_control_ref")):
                errors.append(_err("REMOTE_SESSION_MFA_GATE_FAILED", n, sid))
            if _s(row.get("jump_host_or_gateway_ref")).lower() in {"direct", "none", "tbd", ""}:
                warnings.append(_warn("REMOTE_SESSION_GATEWAY_NOT_CONFIRMED", n, sid))
            if _s(row.get("operator_aware_status")).lower() != "yes":
                errors.append(_err("OT_OPERATOR_NOT_AWARE", n, sid))
        start = _parse_time(row.get("actual_start_utc"))
        end = _parse_time(row.get("actual_end_utc"))
        window_start = _parse_time(row.get("window_start_utc"))
        window_end = _parse_time(row.get("window_end_utc"))
        if not _unset(row.get("actual_start_utc")) and start is None:
            errors.append(_err("INVALID_SESSION_START_TIME", n, sid))
        if not _unset(row.get("actual_end_utc")) and end is None:
            errors.append(_err("INVALID_SESSION_END_TIME", n, sid))
        if not _unset(row.get("window_start_utc")) and window_start is None:
            errors.append(_err("INVALID_SESSION_WINDOW_START", n, sid))
        if not _unset(row.get("window_end_utc")) and window_end is None:
            errors.append(_err("INVALID_SESSION_WINDOW_END", n, sid))
        if start and end and end <= start:
            errors.append(_err("SESSION_END_NOT_AFTER_START", n, sid))
        if window_start and window_end and window_end <= window_start:
            errors.append(_err("SESSION_WINDOW_INVALID", n, sid))
        if start and window_start and start < window_start:
            errors.append(_err("SESSION_STARTED_BEFORE_APPROVED_WINDOW", n, sid))
        if end and window_end and end > window_end:
            errors.append(_err("SESSION_ENDED_AFTER_APPROVED_WINDOW", n, sid))
        if status in {"active", "closed", "expired"} and _s(row.get("ot_initiated_connection")).lower() == "tbd":
            warnings.append(_warn("REMOTE_CONNECTION_DIRECTION_TBD", n, sid))
        if status == "closed":
            must = ["actual_start_utc", "actual_end_utc", "session_recording_ref",
                    "access_revoked_status", "access_revocation_evidence_ref", "reviewer", "approval_ref"]
            missing = [k for k in must if _unset(row.get(k))]
            if missing:
                errors.append(_err("CLOSED_SESSION_EVIDENCE_MISSING", n, f"{sid}: {','.join(missing)}"))
            if _s(row.get("access_revoked_status")).lower() != "yes":
                errors.append(_err("REMOTE_ACCESS_NOT_REVOKED", n, sid))
        if write == "yes":
            must = ["change_record_id", "pre_change_baseline_id"]
            missing = [k for k in must if _unset(row.get(k))]
            if missing and status in {"closed", "active"}:
                errors.append(_err("REMOTE_WRITE_WITHOUT_CHANGE_CONTROL", n, f"{sid}: {','.join(missing)}"))
            if safety_assets and _unset(row.get("safety_impact_assessment_id")):
                errors.append(_err("SAFETY_ASSET_REMOTE_WRITE_WITHOUT_IMPACT_ASSESSMENT", n, sid))
            if status == "closed":
                for key in ("post_change_baseline_id", "post_change_validation_ref", "command_audit_ref"):
                    if _unset(row.get(key)):
                        errors.append(_err("REMOTE_WRITE_CLOSURE_EVIDENCE_MISSING", n, f"{sid}: {key}"))
        elif status in {"requested", "approved", "active"} and write == "tbd":
            warnings.append(_warn("REMOTE_WRITE_SCOPE_TBD", n, sid))
    return {"ok": not errors, "row_count": len(rows), "errors": errors, "warnings": warnings, "index": index}


def audit_vulnerability_rows(rows: list[dict[str, str]], asset_index: dict[str, dict[str, str]]) -> dict[str, object]:
    errors, warnings = [], []
    index, duplicates = _unique(rows, "vulnerability_record_id", "vulnerability")
    errors.extend(duplicates)
    for n, row in enumerate(rows, 2):
        vid = _s(row.get("vulnerability_record_id")) or f"row-{n}"
        affected = _s(row.get("affected_status")).lower()
        exposure = _s(row.get("exposure_status")).lower()
        exploited = _s(row.get("known_exploitation_status")).lower()
        safety = _s(row.get("safety_impact_status")).lower()
        patch = _s(row.get("patch_status")).lower()
        decision = _s(row.get("patch_decision")).lower()
        response = _s(row.get("response_status")).lower()
        signature = _s(row.get("signature_verification_status")).lower()
        if affected not in VULN_AFFECTED_STATES:
            errors.append(_err("INVALID_AFFECTED_STATUS", n, f"{vid}: {affected}"))
        if exposure not in EXPOSURE_STATES:
            errors.append(_err("INVALID_EXPOSURE_STATUS", n, f"{vid}: {exposure}"))
        if exploited not in EXPLOIT_STATES:
            errors.append(_err("INVALID_EXPLOIT_STATUS", n, f"{vid}: {exploited}"))
        if safety not in SAFETY_IMPACT_STATES:
            errors.append(_err("INVALID_VULN_SAFETY_IMPACT_STATUS", n, f"{vid}: {safety}"))
        if patch not in PATCH_STATES:
            errors.append(_err("INVALID_PATCH_STATUS", n, f"{vid}: {patch}"))
        if decision not in PATCH_DECISIONS:
            errors.append(_err("INVALID_PATCH_DECISION", n, f"{vid}: {decision}"))
        if response not in VULN_RESPONSE_STATES:
            errors.append(_err("INVALID_VULN_RESPONSE_STATUS", n, f"{vid}: {response}"))
        for aid in _split_ids(row.get("asset_ids")):
            if aid not in asset_index:
                errors.append(_err("UNKNOWN_VULNERABILITY_ASSET", n, f"{vid}: {aid}"))
        score = _s(row.get("cvss_base_score"))
        if not _unset(score):
            try:
                if not 0 <= float(score) <= 10:
                    raise ValueError
            except ValueError:
                errors.append(_err("INVALID_CVSS_BASE_SCORE", n, vid))
        if affected == "unknown":
            warnings.append(_warn("AFFECTED_PRODUCT_SCOPE_UNCONFIRMED", n, vid))
        if safety == "not_assessed":
            warnings.append(_warn("VULNERABILITY_SAFETY_IMPACT_NOT_ASSESSED", n, vid))
        if safety in {"possible", "confirmed"}:
            if _unset(row.get("safety_impact_assessment_id")) or _unset(row.get("affected_safety_requirement_ids")):
                errors.append(_err("VULNERABILITY_SAFETY_TRACEABILITY_MISSING", n, vid))
        if decision in {"defer", "accept", "mitigate"}:
            must = ["decision_rationale", "risk_owner", "workaround_or_compensating_control_ref",
                    "residual_risk_review_due_utc"]
            missing = [k for k in must if _unset(row.get(k))]
            if missing:
                if response in {"risk_accepted", "closed", "mitigation_active"}:
                    errors.append(_err("RISK_DECISION_CONTROL_MISSING", n, f"{vid}: {','.join(missing)}"))
                else:
                    warnings.append(_warn("RISK_DECISION_CONTROL_PENDING", n, f"{vid}: {','.join(missing)}"))
        if decision == "patch" and patch != "available":
            warnings.append(_warn("PATCH_DECISION_WITHOUT_AVAILABLE_FIX", n, vid))
        if response == "deployed":
            must = ["vendor_fix_ref", "patch_test_plan_ref", "offline_test_evidence_ref",
                    "package_uri", "change_record_id", "independent_reviewer", "approval_ref"]
            missing = [k for k in must if _unset(row.get(k))]
            if missing:
                errors.append(_err("DEPLOYED_PATCH_EVIDENCE_MISSING", n, f"{vid}: {','.join(missing)}"))
            if not SHA256_RE.fullmatch(_s(row.get("package_sha256"))):
                errors.append(_err("DEPLOYED_PATCH_HASH_INVALID", n, vid))
            if signature != "verified":
                errors.append(_err("DEPLOYED_PATCH_SIGNATURE_NOT_VERIFIED", n, vid))
            if patch != "available":
                errors.append(_err("DEPLOYED_PATCH_NOT_AVAILABLE", n, vid))
            if safety in {"possible", "confirmed"} and _unset(row.get("safety_revalidation_scope")):
                errors.append(_err("DEPLOYED_PATCH_SAFETY_REVALIDATION_SCOPE_MISSING", n, vid))
        if response in {"closed", "risk_accepted"}:
            must = ["closure_evidence_ref", "independent_reviewer", "approval_ref"]
            missing = [k for k in must if _unset(row.get(k))]
            if missing:
                errors.append(_err("VULNERABILITY_CLOSURE_EVIDENCE_MISSING", n, f"{vid}: {','.join(missing)}"))
        elif response in {"intake", "triaged", "test_pending", "blocked"}:
            warnings.append(_warn("VULNERABILITY_RESPONSE_NOT_CLOSED", n, f"{vid}: {response}"))
    return {"ok": not errors, "row_count": len(rows), "errors": errors, "warnings": warnings, "index": index}


def audit_safety_impact_rows(rows: list[dict[str, str]], asset_index: dict[str, dict[str, str]],
                            vuln_index: dict[str, dict[str, str]], session_index: dict[str, dict[str, str]]) -> dict[str, object]:
    errors, warnings = [], []
    index, duplicates = _unique(rows, "safety_impact_id", "safety_impact")
    errors.extend(duplicates)
    for n, row in enumerate(rows, 2):
        iid = _s(row.get("safety_impact_id")) or f"row-{n}"
        impact = _s(row.get("impact_status")).lower()
        change = _s(row.get("change_status")).lower()
        validation = _s(row.get("validation_status")).lower()
        if impact not in IMPACT_STATES:
            errors.append(_err("INVALID_SAFETY_IMPACT_STATUS", n, f"{iid}: {impact}"))
        if change not in CHANGE_STATES:
            errors.append(_err("INVALID_CYBER_CHANGE_STATUS", n, f"{iid}: {change}"))
        if validation not in VALIDATION_STATES:
            errors.append(_err("INVALID_CYBER_CHANGE_VALIDATION_STATUS", n, f"{iid}: {validation}"))
        for aid in _split_ids(row.get("asset_ids")):
            if aid not in asset_index:
                errors.append(_err("UNKNOWN_IMPACT_ASSET", n, f"{iid}: {aid}"))
        for vid in _split_ids(row.get("linked_vulnerability_ids")):
            if vid not in vuln_index:
                errors.append(_err("UNKNOWN_IMPACT_VULNERABILITY", n, f"{iid}: {vid}"))
        for sid in _split_ids(row.get("related_remote_session_ids")):
            if sid not in session_index:
                errors.append(_err("UNKNOWN_IMPACT_REMOTE_SESSION", n, f"{iid}: {sid}"))
        for key in ("security_architecture_change", "remote_write_path_affected",
                    "safety_communication_affected", "deterministic_timing_affected",
                    "configuration_or_program_write_affected"):
            value = _s(row.get(key)).lower()
            if value not in YES_NO_TBD:
                errors.append(_err("INVALID_IMPACT_FLAG", n, f"{iid}: {key}={value}"))
            elif value == "tbd":
                warnings.append(_warn("IMPACT_FLAG_TBD", n, f"{iid}: {key}"))
        if impact == "not_assessed":
            warnings.append(_warn("CYBER_CHANGE_IMPACT_NOT_ASSESSED", n, iid))
        if change in {"assessed", "validation_pending", "validated", "released"} and _unset(row.get("impact_analysis_ref")):
            errors.append(_err("CYBER_CHANGE_IMPACT_ANALYSIS_MISSING", n, iid))
        if impact == "no_impact":
            if _unset(row.get("no_impact_rationale")):
                errors.append(_err("NO_SAFETY_IMPACT_RATIONALE_MISSING", n, iid))
            if validation != "not_required" and change in {"validated", "released"}:
                errors.append(_err("NO_IMPACT_VALIDATION_STATE_MISMATCH", n, iid))
        for flag, evidence_key in (
            ("safety_communication_affected", "safety_comms_compatibility_test_ref"),
            ("deterministic_timing_affected", "latency_jitter_loss_test_ref"),
            ("remote_write_path_affected", "authorization_command_test_ref"),
            ("configuration_or_program_write_affected", "regression_validation_scope"),
        ):
            if _s(row.get(flag)).lower() == "yes" and _unset(row.get(evidence_key)):
                if change == "released":
                    errors.append(_err("RELEASED_CHANGE_REQUIRED_TEST_MISSING", n, f"{iid}: {evidence_key}"))
                else:
                    warnings.append(_warn("CHANGE_REQUIRED_TEST_PENDING", n, f"{iid}: {evidence_key}"))
        if _s(row.get("deterministic_timing_affected")).lower() == "yes" and _unset(row.get("dc_time_sync_watchdog_test_ref")):
            if change == "released":
                errors.append(_err("RELEASED_CHANGE_TIMING_EVIDENCE_MISSING", n, iid))
            else:
                warnings.append(_warn("CHANGE_TIMING_EVIDENCE_PENDING", n, iid))
        if change == "released":
            must = ["change_id", "impact_analysis_ref", "pre_change_baseline_id", "post_change_baseline_id",
                    "backup_restore_plan_ref", "validation_evidence_ref", "safety_authority_reviewer",
                    "cybersecurity_reviewer", "release_approval_ref"]
            missing = [k for k in must if _unset(row.get(k))]
            if missing:
                errors.append(_err("RELEASED_CYBER_CHANGE_EVIDENCE_MISSING", n, f"{iid}: {','.join(missing)}"))
            if impact not in {"no_impact", "possible", "confirmed"}:
                errors.append(_err("RELEASED_CHANGE_IMPACT_UNRESOLVED", n, iid))
            if impact in {"possible", "confirmed"} and validation != "accepted":
                errors.append(_err("RELEASED_CHANGE_NOT_VALIDATED", n, iid))
            if impact == "no_impact" and validation != "not_required":
                errors.append(_err("RELEASED_NO_IMPACT_STATE_INVALID", n, iid))
            if not SHA256_RE.fullmatch(_s(row.get("validation_evidence_sha256"))):
                errors.append(_err("RELEASED_CHANGE_EVIDENCE_HASH_INVALID", n, iid))
        elif change in {"draft", "blocked", "validation_pending"}:
            warnings.append(_warn("CYBER_CHANGE_NOT_RELEASED", n, f"{iid}: {change}"))
    return {"ok": not errors, "row_count": len(rows), "errors": errors, "warnings": warnings, "index": index}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def audit_files(assets_path: Path, sessions_path: Path, vulnerabilities_path: Path,
                impact_path: Path) -> dict[str, object]:
    assets = read_csv(assets_path)
    sessions = read_csv(sessions_path)
    vulnerabilities = read_csv(vulnerabilities_path)
    impacts = read_csv(impact_path)
    header_errors = (
        _headers(assets, ASSET_REQUIRED, "assets")
        + _headers(sessions, SESSION_REQUIRED, "sessions")
        + _headers(vulnerabilities, VULN_REQUIRED, "vulnerabilities")
        + _headers(impacts, IMPACT_REQUIRED, "safety_impact")
    )
    asset_idx, _ = _unique(assets, "asset_id", "asset")
    session_idx, _ = _unique(sessions, "session_id", "session")
    vuln_idx, _ = _unique(vulnerabilities, "vulnerability_record_id", "vulnerability")
    reports = {
        "assets": audit_asset_rows(assets),
        "sessions": audit_session_rows(sessions, asset_idx),
        "vulnerabilities": audit_vulnerability_rows(vulnerabilities, asset_idx),
        "safety_impact": audit_safety_impact_rows(impacts, asset_idx, vuln_idx, session_idx),
    }
    errors = [{"area": "headers", **e} for e in header_errors]
    errors.extend({"area": area, **e} for area, report in reports.items() for e in report["errors"])
    warnings = [{"area": area, **w} for area, report in reports.items() for w in report["warnings"]]
    return {
        "ok": not errors,
        "assets_rows": len(assets),
        "session_rows": len(sessions),
        "vulnerability_rows": len(vulnerabilities),
        "safety_impact_rows": len(impacts),
        **{area: {k: v for k, v in report.items() if k != "index"} for area, report in reports.items()},
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--assets", required=True, type=Path)
    p.add_argument("--sessions", required=True, type=Path)
    p.add_argument("--vulnerabilities", required=True, type=Path)
    p.add_argument("--safety-impact", required=True, type=Path)
    args = p.parse_args()
    try:
        report = audit_files(args.assets, args.sessions, args.vulnerabilities, args.safety_impact)
    except (OSError, csv.Error) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
