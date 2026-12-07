#!/usr/bin/env python3
"""Offline governance audit for robot OT hardening and configuration drift records.

Validates CSV structure and declared evidence gates. It never scans, configures,
authenticates to, or verifies any real OT device.
"""
import argparse
import csv
import json
import re
from pathlib import Path

SCHEMAS = {
    "services": ("ot-asset-service-port-baseline-template.csv", [
        "record_id", "asset_id", "zone_id", "service_name", "protocol",
        "transport", "port_or_endpoint", "direction", "source_zone",
        "destination_zone", "service_state", "exposure_scope", "business_purpose",
        "safety_dependency_assessment", "owner", "approval_id", "baseline_status"
    ]),
    "accounts": ("ot-account-identity-access-review-template.csv", [
        "account_record_id", "asset_id", "account_reference", "is_default_account",
        "is_shared_account", "active", "privilege_level", "owner_identity_reference",
        "business_purpose", "authentication_method", "mfa_status", "access_scope",
        "disable_supported", "exception_id", "compensating_control", "risk_owner",
        "approval_id", "lifecycle_status"
    ]),
    "acl": ("ot-network-zone-conduit-rule-baseline-template.csv", [
        "rule_id", "asset_id", "source_zone", "destination_zone", "source_endpoint",
        "destination_endpoint", "protocol", "port_or_service", "direction", "action",
        "purpose", "owner", "safety_dependency_assessment", "rule_status",
        "approval_id", "expiry_utc", "review_due_utc"
    ]),
    "protocols": ("ot-protocol-security-configuration-template.csv", [
        "config_id", "asset_id", "protocol", "protocol_role", "security_feature",
        "security_policy", "authentication_mode", "message_signing", "encryption",
        "application_authorization", "access_control", "functional_safety_protocol",
        "claimed_as_cybersecurity_control", "vendor_manual_reference",
        "compensating_control", "exception_id", "risk_owner", "review_status"
    ]),
    "drift": ("ot-configuration-baseline-and-drift-register-template.csv", [
        "baseline_record_id", "asset_id", "component_scope", "baseline_version",
        "reference_file", "configuration_hash", "hash_algorithm", "collection_method",
        "baseline_status", "approved_by", "approval_id", "drift_detected",
        "drift_severity", "functional_safety_impact_assessment",
        "verification_evidence_reference", "remediation_owner", "disposition",
        "corrective_change_ticket", "detection_time_utc", "resolution_time_utc",
        "revalidation_status", "exception_id", "risk_owner", "review_due_utc"
    ])
}
PLACEHOLDERS = {"", "tbd", "planned", "not_run", "not_assessed", "unknown", "n/a"}
ACTIVE = {"yes", "true", "active", "enabled"}
WEAK_AUTH = {"none", "anonymous", "no_authentication", "not_assessed", "unknown"}
WEAK_CRYPTO = {"no", "none", "disabled", "not_supported", "not_assessed", "unknown"}


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        return reader.fieldnames or [], list(reader)


def value(row, key):
    return (row.get(key) or "").strip()


def complete(row, keys):
    return all(value(row, key).lower() not in PLACEHOLDERS for key in keys)


def audit(paths):
    errors, warnings, summary = [], [], {}
    for area, (filename, required) in SCHEMAS.items():
        headers, rows = read_csv(paths[area])
        missing = [key for key in required if key not in headers]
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

            if area == "services":
                approved = value(row, "baseline_status").lower() == "approved"
                enabled = value(row, "service_state").lower() in ACTIVE
                if approved and not complete(row, [
                    "service_name", "protocol", "transport", "port_or_endpoint",
                    "direction", "source_zone", "destination_zone", "business_purpose",
                    "owner", "approval_id", "safety_dependency_assessment"
                ]):
                    errors.append({"area": area, "row": row_number, "code": "APPROVED_SERVICE_MISSING_JUSTIFICATION"})
                if enabled and value(row, "exposure_scope").lower() in {"internet", "public"}:
                    if not complete(row, ["approval_id", "exception_id", "compensating_control", "risk_owner"]):
                        errors.append({"area": area, "row": row_number, "code": "PUBLICLY_EXPOSED_OT_SERVICE_WITHOUT_EXCEPTION"})
                if approved and value(row, "vendor_supported").lower() == "no":
                    if not complete(row, ["exception_id", "compensating_control", "risk_owner"]):
                        errors.append({"area": area, "row": row_number, "code": "UNSUPPORTED_SERVICE_WITHOUT_RISK_TREATMENT"})

            elif area == "accounts":
                active = value(row, "active").lower() in ACTIVE
                default = value(row, "is_default_account").lower() == "yes"
                shared = value(row, "is_shared_account").lower() == "yes"
                disable_supported = value(row, "disable_supported").lower() == "yes"
                if active and default and disable_supported:
                    errors.append({"area": area, "row": row_number, "code": "ACTIVE_DEFAULT_ACCOUNT_SHOULD_BE_DISABLED"})
                if active and (default or shared):
                    if not complete(row, ["exception_id", "compensating_control", "risk_owner", "approval_id"]):
                        errors.append({"area": area, "row": row_number, "code": "ACTIVE_DEFAULT_OR_SHARED_ACCOUNT_WITHOUT_EXCEPTION"})
                remote_or_privileged = (
                    value(row, "privilege_level").lower() in {"admin", "administrator", "root", "privileged"}
                    or "remote" in value(row, "access_scope").lower()
                )
                if active and remote_or_privileged and value(row, "mfa_status").lower() in {"no", "not_supported"}:
                    if not complete(row, ["exception_id", "compensating_control", "risk_owner"]):
                        errors.append({"area": area, "row": row_number, "code": "PRIVILEGED_OR_REMOTE_ACCOUNT_WITHOUT_MFA_COMPENSATION"})
                if value(row, "lifecycle_status").lower() == "approved" and not complete(
                    row, ["owner_identity_reference", "business_purpose", "approval_id"]
                ):
                    errors.append({"area": area, "row": row_number, "code": "APPROVED_ACCOUNT_MISSING_OWNER_OR_PURPOSE"})

            elif area == "acl":
                approved_allow = value(row, "rule_status").lower() == "approved" and value(row, "action").lower() == "allow"
                if approved_allow and not complete(row, [
                    "source_zone", "destination_zone", "source_endpoint", "destination_endpoint",
                    "protocol", "port_or_service", "direction", "purpose", "owner",
                    "approval_id", "expiry_utc", "review_due_utc", "safety_dependency_assessment"
                ]):
                    errors.append({"area": area, "row": row_number, "code": "APPROVED_ALLOW_RULE_MISSING_SCOPE_OR_OWNER"})
                broad = (
                    value(row, "source_endpoint").lower() in {"any", "*", "0.0.0.0/0"}
                    and value(row, "destination_endpoint").lower() in {"any", "*", "0.0.0.0/0"}
                    and value(row, "port_or_service").lower() in {"any", "*", "all"}
                )
                if approved_allow and broad:
                    errors.append({"area": area, "row": row_number, "code": "BROAD_ANY_ANY_ALLOW_RULE_PROHIBITED"})

            elif area == "protocols":
                if value(row, "functional_safety_protocol").upper() == "FSOE" and value(
                    row, "claimed_as_cybersecurity_control"
                ).lower() == "yes":
                    errors.append({"area": area, "row": row_number, "code": "FSOE_MISREPRESENTED_AS_CYBER_AUTHENTICATION"})
                approved = value(row, "review_status").lower() == "approved"
                weak = (
                    value(row, "authentication_mode").lower() in WEAK_AUTH
                    or value(row, "message_signing").lower() in WEAK_CRYPTO
                    or value(row, "encryption").lower() in WEAK_CRYPTO
                )
                if approved and weak and not complete(row, [
                    "compensating_control", "exception_id", "risk_owner", "vendor_manual_reference"
                ]):
                    errors.append({"area": area, "row": row_number, "code": "APPROVED_WEAK_PROTOCOL_WITHOUT_COMPENSATING_CONTROL"})
                if approved and not complete(row, [
                    "protocol", "security_feature", "application_authorization", "access_control"
                ]):
                    errors.append({"area": area, "row": row_number, "code": "APPROVED_PROTOCOL_CONFIG_MISSING_SCOPE"})

            elif area == "drift":
                approved = value(row, "baseline_status").lower() == "approved"
                if approved:
                    digest = value(row, "configuration_hash")
                    algorithm = value(row, "hash_algorithm").lower().replace("-", "")
                    if not complete(row, ["reference_file", "collection_method", "approved_by", "approval_id"]):
                        errors.append({"area": area, "row": row_number, "code": "APPROVED_BASELINE_MISSING_PROVENANCE"})
                    if algorithm == "sha256" and not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
                        errors.append({"area": area, "row": row_number, "code": "APPROVED_BASELINE_INVALID_SHA256"})
                drifted = value(row, "drift_detected").lower() in {"yes", "true"}
                severity = value(row, "drift_severity").lower()
                if drifted and severity in {"critical", "high"}:
                    if not complete(row, ["remediation_owner", "risk_owner", "detection_time_utc"]):
                        errors.append({"area": area, "row": row_number, "code": "HIGH_IMPACT_DRIFT_MISSING_OWNER_OR_TIME"})
                    if value(row, "disposition").lower() == "accepted_exception" and not complete(
                        row, ["exception_id", "review_due_utc", "compensating_control"]
                    ):
                        errors.append({"area": area, "row": row_number, "code": "DRIFT_EXCEPTION_MISSING_EXPIRY_OR_CONTROL"})
                    if value(row, "disposition").lower() == "remediated":
                        if not complete(row, ["corrective_change_ticket", "verification_evidence_reference", "resolution_time_utc"]):
                            errors.append({"area": area, "row": row_number, "code": "REMEDIATED_DRIFT_MISSING_VERIFICATION"})
                        if value(row, "functional_safety_impact_assessment").lower() == "yes" and value(
                            row, "revalidation_status"
                        ).lower() != "pass":
                            errors.append({"area": area, "row": row_number, "code": "SAFETY_RELATED_DRIFT_REQUIRES_REVALIDATION"})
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
