import unittest

from audit_robot_ot_cyber_safety import (
    audit_asset_rows,
    audit_session_rows,
    audit_vulnerability_rows,
    audit_safety_impact_rows,
)

HASH = "b" * 64


def asset(**overrides):
    row = {
        "asset_id": "ASSET-1", "asset_category": "safety_controller",
        "manufacturer": "Vendor", "model": "Model-1", "hardware_revision": "A",
        "firmware_software_version": "1.0", "asset_owner": "OT owner",
        "zone_id": "ZONE-1", "zone_name": "Safety zone", "zone_purpose": "safety logic",
        "zone_risk_assessment_ref": "RA-1", "security_level_target": "SL-T2",
        "security_level_capability_ref": "CERT-REF", "conduit_ids": "COND-1",
        "allowed_sources": "ENG-ZONE", "allowed_destinations": "PLC-1",
        "allowed_protocols": "protocol", "allowed_ports": "port-ref",
        "network_connection_ref": "NET-1", "remote_access_capability": "no",
        "remote_access_policy_ref": "POL-1", "authentication_method": "unique-account",
        "unique_account_status": "yes", "logging_status": "yes", "unsupported_status": "no",
        "known_vulnerability_refs": "", "safety_role": "safety_related",
        "safety_requirement_ids": "SRS-1", "safety_interface_ref": "IF-1",
        "baseline_id": "BASE-1", "review_status": "approved", "reviewer": "reviewer",
        "approval_ref": "APP-1", "last_inventory_date": "2026-12-07",
        "persistent_remote_access": "no", "notes": "",
    }
    row.update(overrides)
    return row


def session(**overrides):
    row = {
        "session_id": "SESSION-1", "requestor_id": "named-user",
        "requestor_organization": "Supplier", "service_provider_id": "SUP-1",
        "asset_ids": "ASSET-1", "source_zone_id": "DMZ", "target_zone_id": "ZONE-1",
        "access_method": "jump_host", "access_scope": "single asset", "privilege_level": "maintenance",
        "access_purpose": "approved maintenance", "work_order_ref": "WO-1",
        "operator_approval_ref": "OP-1", "security_approval_ref": "CY-1",
        "access_status": "closed", "mfa_status": "yes", "mfa_compensating_control_ref": "",
        "unique_named_account_status": "yes", "jump_host_or_gateway_ref": "JH-1",
        "ot_initiated_connection": "yes", "window_start_utc": "2026-12-07T10:00:00Z",
        "window_end_utc": "2026-12-07T11:00:00Z", "actual_start_utc": "2026-12-07T10:05:00Z",
        "actual_end_utc": "2026-12-07T10:45:00Z", "operator_aware_status": "yes",
        "operator_supervisor_ref": "OPS-1", "session_recording_ref": "REC-1",
        "command_audit_ref": "CMD-1", "file_transfer_manifest_ref": "FILE-1",
        "write_operation_status": "no", "change_record_id": "", "safety_impact_assessment_id": "",
        "pre_change_baseline_id": "BASE-1", "post_change_baseline_id": "BASE-1",
        "post_change_validation_ref": "", "access_revoked_status": "yes",
        "access_revocation_evidence_ref": "REVOKE-1", "reviewer": "reviewer",
        "approval_ref": "APP-1", "notes": "",
    }
    row.update(overrides)
    return row


def vulnerability(**overrides):
    row = {
        "vulnerability_record_id": "VULN-1", "source_advisory_ref": "ADV-1",
        "cve_id": "CVE-2026-1234", "vendor_advisory_ref": "VENDOR-ADV-1",
        "asset_ids": "ASSET-1", "affected_product_versions": "1.0",
        "affected_status": "confirmed", "exposure_status": "isolated",
        "known_exploitation_status": "no", "cvss_version": "4.0",
        "cvss_base_score": "8.0", "safety_metric_context": "safety consequence reviewed",
        "exploitability_notes": "notes", "operational_impact": "availability",
        "safety_impact_status": "possible", "safety_impact_assessment_id": "SAFETY-IMPACT-1",
        "affected_safety_requirement_ids": "SRS-1", "control_function_effect": "potential denial of control",
        "safety_revalidation_scope": "scope", "patch_status": "available",
        "vendor_fix_ref": "FIX-1", "workaround_or_compensating_control_ref": "MIT-1",
        "patch_decision": "patch", "decision_rationale": "approved patch decision",
        "risk_owner": "risk-owner", "residual_risk_review_due_utc": "2026-12-31T00:00:00Z",
        "patch_test_plan_ref": "TEST-PLAN-1", "offline_test_evidence_ref": "OFFLINE-1",
        "package_uri": "package://patch", "package_sha256": HASH,
        "signature_verification_status": "verified", "change_record_id": "CHG-1",
        "response_status": "deployed", "closure_evidence_ref": "",
        "independent_reviewer": "reviewer", "approval_ref": "APP-1",
        "received_at_utc": "2026-12-07T00:00:00Z", "notes": "",
    }
    row.update(overrides)
    return row


def impact(**overrides):
    row = {
        "safety_impact_id": "SAFETY-IMPACT-1", "change_id": "CHG-1",
        "change_type": "network_segmentation", "change_summary": "change",
        "initiating_source": "change control", "asset_ids": "ASSET-1",
        "zone_ids": "ZONE-1;DMZ", "conduit_ids": "COND-1",
        "affected_safety_requirement_ids": "SRS-1", "affected_safety_function_ids": "SF-1",
        "affected_axes_or_robot_cell": "CELL-1", "security_architecture_change": "yes",
        "remote_write_path_affected": "no", "safety_communication_affected": "yes",
        "deterministic_timing_affected": "yes", "configuration_or_program_write_affected": "no",
        "cyber_event_path_to_safety_ref": "THREAT-1", "impact_status": "possible",
        "no_impact_rationale": "", "impact_analysis_ref": "IA-1",
        "identified_hazards_or_consequences": "hazard", "required_safe_behavior_review": "safe behavior review",
        "latency_jitter_loss_test_ref": "LAT-1", "dc_time_sync_watchdog_test_ref": "DC-1",
        "safety_comms_compatibility_test_ref": "COMM-1", "authorization_command_test_ref": "",
        "regression_validation_scope": "scope", "pre_change_baseline_id": "BASE-1",
        "post_change_baseline_id": "BASE-2", "backup_restore_plan_ref": "RESTORE-1",
        "validation_status": "accepted", "validation_evidence_ref": "EVID-1",
        "validation_evidence_sha256": HASH, "safety_authority_reviewer": "safety-reviewer",
        "cybersecurity_reviewer": "cyber-reviewer", "release_approval_ref": "REL-1",
        "change_status": "released", "review_due_utc": "2027-01-01T00:00:00Z",
        "linked_vulnerability_ids": "VULN-1", "related_remote_session_ids": "SESSION-1",
        "notes": "",
    }
    row.update(overrides)
    return row


class AssetAuditTests(unittest.TestCase):
    def test_approved_asset_with_zone_and_safety_trace_passes(self):
        self.assertTrue(audit_asset_rows([asset()])["ok"])

    def test_sl_target_without_risk_assessment_fails(self):
        report = audit_asset_rows([asset(zone_risk_assessment_ref="TBD")])
        self.assertIn("SL_TARGET_WITHOUT_ZONE_RISK_ASSESSMENT", {e["code"] for e in report["errors"]})

    def test_sl_c_is_not_valid_sl_t(self):
        report = audit_asset_rows([asset(security_level_target="SL-C2")])
        self.assertIn("INVALID_SL_TARGET_FORMAT", {e["code"] for e in report["errors"]})

    def test_persistent_remote_access_cannot_be_approved(self):
        report = audit_asset_rows([asset(persistent_remote_access="yes")])
        self.assertIn("PERSISTENT_REMOTE_ACCESS_APPROVED", {e["code"] for e in report["errors"]})

    def test_draft_asset_is_warning(self):
        report = audit_asset_rows([asset(review_status="draft", security_level_target="TBD")])
        self.assertTrue(report["ok"])
        self.assertTrue(report["warnings"])


class RemoteSessionAuditTests(unittest.TestCase):
    def test_closed_session_with_revocation_evidence_passes(self):
        idx = {"ASSET-1": asset()}
        self.assertTrue(audit_session_rows([session()], idx)["ok"])

    def test_closed_session_without_revocation_fails(self):
        report = audit_session_rows([session(access_revoked_status="no")], {"ASSET-1": asset()})
        self.assertIn("REMOTE_ACCESS_NOT_REVOKED", {e["code"] for e in report["errors"]})

    def test_active_session_without_mfa_or_compensation_fails(self):
        report = audit_session_rows([session(access_status="active", mfa_status="no",
            actual_end_utc="", access_revoked_status="no", access_revocation_evidence_ref="")],
            {"ASSET-1": asset()})
        self.assertIn("REMOTE_SESSION_MFA_GATE_FAILED", {e["code"] for e in report["errors"]})

    def test_write_to_safety_asset_requires_impact_assessment(self):
        report = audit_session_rows([session(write_operation_status="yes",
            safety_impact_assessment_id="TBD")], {"ASSET-1": asset()})
        self.assertIn("SAFETY_ASSET_REMOTE_WRITE_WITHOUT_IMPACT_ASSESSMENT", {e["code"] for e in report["errors"]})

    def test_session_outside_approved_window_fails(self):
        report = audit_session_rows([session(actual_start_utc="2026-12-07T09:00:00Z")],
            {"ASSET-1": asset()})
        self.assertIn("SESSION_STARTED_BEFORE_APPROVED_WINDOW", {e["code"] for e in report["errors"]})


class VulnerabilityAuditTests(unittest.TestCase):
    def test_deployed_patch_with_test_and_signature_evidence_passes(self):
        self.assertTrue(audit_vulnerability_rows([vulnerability()], {"ASSET-1": asset()})["ok"])

    def test_deployed_patch_without_verified_signature_fails(self):
        report = audit_vulnerability_rows([vulnerability(signature_verification_status="pending")],
            {"ASSET-1": asset()})
        self.assertIn("DEPLOYED_PATCH_SIGNATURE_NOT_VERIFIED", {e["code"] for e in report["errors"]})

    def test_deployed_patch_without_hash_fails(self):
        report = audit_vulnerability_rows([vulnerability(package_sha256="bad")], {"ASSET-1": asset()})
        self.assertIn("DEPLOYED_PATCH_HASH_INVALID", {e["code"] for e in report["errors"]})

    def test_possible_safety_impact_requires_srs_trace(self):
        report = audit_vulnerability_rows([vulnerability(affected_safety_requirement_ids="TBD")],
            {"ASSET-1": asset()})
        self.assertIn("VULNERABILITY_SAFETY_TRACEABILITY_MISSING", {e["code"] for e in report["errors"]})

    def test_deferred_vulnerability_requires_compensation(self):
        report = audit_vulnerability_rows([vulnerability(patch_decision="defer",
            response_status="risk_accepted", workaround_or_compensating_control_ref="TBD")],
            {"ASSET-1": asset()})
        self.assertIn("RISK_DECISION_CONTROL_MISSING", {e["code"] for e in report["errors"]})

    def test_cvss_is_not_used_as_decision_gate(self):
        row = vulnerability(response_status="triaged", patch_decision="undecided",
            safety_impact_status="not_assessed", safety_impact_assessment_id="TBD",
            affected_safety_requirement_ids="TBD", package_sha256="TBD",
            signature_verification_status="tbd")
        report = audit_vulnerability_rows([row], {"ASSET-1": asset()})
        self.assertTrue(report["ok"])
        self.assertTrue(report["warnings"])

    def test_unknown_asset_fails(self):
        report = audit_vulnerability_rows([vulnerability(asset_ids="MISSING")], {"ASSET-1": asset()})
        self.assertIn("UNKNOWN_VULNERABILITY_ASSET", {e["code"] for e in report["errors"]})


class SafetyImpactAuditTests(unittest.TestCase):
    def test_released_change_with_all_required_tests_passes(self):
        self.assertTrue(audit_safety_impact_rows([impact()], {"ASSET-1": asset()},
            {"VULN-1": vulnerability()}, {"SESSION-1": session()})["ok"])

    def test_released_change_missing_timing_test_fails(self):
        report = audit_safety_impact_rows([impact(dc_time_sync_watchdog_test_ref="TBD")],
            {"ASSET-1": asset()}, {"VULN-1": vulnerability()}, {"SESSION-1": session()})
        self.assertIn("RELEASED_CHANGE_TIMING_EVIDENCE_MISSING", {e["code"] for e in report["errors"]})

    def test_no_impact_requires_rationale(self):
        report = audit_safety_impact_rows([impact(impact_status="no_impact",
            no_impact_rationale="TBD", validation_status="not_required")],
            {"ASSET-1": asset()}, {"VULN-1": vulnerability()}, {"SESSION-1": session()})
        self.assertIn("NO_SAFETY_IMPACT_RATIONALE_MISSING", {e["code"] for e in report["errors"]})

    def test_draft_impact_assessment_is_warning(self):
        row = impact(impact_status="not_assessed", change_status="draft",
            validation_status="not_run", safety_communication_affected="tbd",
            deterministic_timing_affected="tbd", remote_write_path_affected="tbd",
            configuration_or_program_write_affected="tbd", linked_vulnerability_ids="TBD",
            related_remote_session_ids="TBD")
        report = audit_safety_impact_rows([row], {"ASSET-1": asset()}, {}, {})
        self.assertTrue(report["ok"])
        self.assertTrue(report["warnings"])

    def test_unknown_cross_reference_fails(self):
        report = audit_safety_impact_rows([impact(linked_vulnerability_ids="VULN-X")],
            {"ASSET-1": asset()}, {"VULN-1": vulnerability()}, {"SESSION-1": session()})
        self.assertIn("UNKNOWN_IMPACT_VULNERABILITY", {e["code"] for e in report["errors"]})


if __name__ == "__main__":
    unittest.main(verbosity=2)
