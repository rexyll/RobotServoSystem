import unittest

from audit_robot_safety_srs_validation import (
    audit_evidence_rows,
    audit_srs_rows,
    audit_validation_rows,
    SHA256_RE,
)

DIGEST = "a" * 64


def srs_row(**overrides):
    row = {
        "requirement_id": "REQ-1", "hazard_id": "HAZ-1",
        "risk_assessment_ref": "RA-1", "risk_assessment_approval_status": "approved",
        "applicability_review_ref": "APP-1", "safety_function_id": "SF-1",
        "operating_modes": "automatic", "initiating_event": "protective demand",
        "demand_trigger": "approved trigger", "required_safe_state": "SRS-defined state",
        "affected_axes": "A1;A2", "required_performance_method": "iso_13849_1",
        "required_pl": "d", "required_sil": "", "implementation_ref": "IMPL-1",
        "configuration_id": "CFG-1", "configuration_sha256": DIGEST,
        "validation_case_ids": "CASE-1", "requirement_status": "approved",
        "verification_status": "verified", "validation_status": "pass",
        "evidence_id_refs": "EVID-1", "reviewer": "reviewer-1",
        "approval_ref": "approval-1",
    }
    row.update(overrides)
    return row


def validation_row(**overrides):
    row = {
        "case_id": "CASE-1", "requirement_ids": "REQ-1",
        "validation_level": "multiaxis", "operating_mode": "automatic",
        "fault_or_demand_scenario": "scenario", "affected_axes": "A1;A2",
        "expected_safe_reaction": "SRS-defined", "expected_safe_terminal_state": "SRS-defined",
        "test_plan_ref": "PLAN-1", "test_environment_approval_ref": "ENV-APP-1",
        "configuration_id": "CFG-1", "configuration_sha256": DIGEST,
        "raw_result_uri": "artifact://run-1", "result_status": "pass",
        "measured_reaction_time_ms": "20", "response_time_limit_ms": "30",
        "evidence_id": "EVID-1", "evidence_sha256": DIGEST,
        "tester": "tester-1", "reviewer": "reviewer-2",
        "execution_date": "2026-12-07T10:00:00Z", "approval_ref": "approval-2",
    }
    row.update(overrides)
    return row


def evidence_row(**overrides):
    row = {
        "evidence_id": "EVID-1", "evidence_type": "test-result",
        "requirement_ids": "REQ-1", "case_ids": "CASE-1",
        "file_or_uri": "artifact://run-1", "sha256": DIGEST,
        "evidence_status": "accepted", "configuration_id": "CFG-1",
        "configuration_sha256": DIGEST, "hardware_firmware_scope": "HW/FW-1",
        "safety_program_checksum": "CRC-1", "drive_parameter_checksum": "CRC-2",
        "test_environment_id": "ENV-1", "instrument_calibration_refs": "CAL-1",
        "clock_sync_ref": "CLOCK-1", "measurement_uncertainty_ref": "UNC-1",
        "captured_at_utc": "2026-12-07T10:00:00Z",
        "reviewer": "reviewer-2", "approval_reference": "approval-2",
    }
    row.update(overrides)
    return row


class SrsAuditTests(unittest.TestCase):
    def test_approved_pl_requirement_with_complete_trace_passes(self):
        self.assertTrue(audit_srs_rows([srs_row()], {"CASE-1"}, {"EVID-1"})["ok"])

    def test_duplicate_requirement_id_fails(self):
        report = audit_srs_rows([srs_row(), srs_row()])
        self.assertIn("DUPLICATE_ID", {e["code"] for e in report["errors"]})

    def test_pl_and_sil_cannot_be_blended(self):
        report = audit_srs_rows([srs_row(required_sil="2")])
        self.assertIn("PL_SIL_MIXED_WITHOUT_SEPARATE_JUSTIFICATION", {e["code"] for e in report["errors"]})

    def test_pl_requires_iso_method(self):
        report = audit_srs_rows([srs_row(required_performance_method="iec_62061")])
        self.assertIn("PL_METHOD_MISMATCH", {e["code"] for e in report["errors"]})

    def test_unapproved_risk_level_fails(self):
        report = audit_srs_rows([srs_row(risk_assessment_approval_status="draft")])
        self.assertIn("UNAPPROVED_RISK_LEVEL", {e["code"] for e in report["errors"]})

    def test_sil_requires_iec_method(self):
        report = audit_srs_rows([srs_row(required_performance_method="iec_62061", required_pl="", required_sil="2")])
        self.assertTrue(report["ok"])

    def test_missing_validation_case_is_detected(self):
        report = audit_srs_rows([srs_row(validation_case_ids="CASE-X")], {"CASE-1"})
        self.assertIn("UNKNOWN_VALIDATION_CASE", {e["code"] for e in report["errors"]})

    def test_tbd_requirement_is_warning_not_pass(self):
        report = audit_srs_rows([srs_row(validation_status="not_run", required_pl="", risk_assessment_approval_status="not_approved")])
        self.assertTrue(report["ok"])
        self.assertTrue(report["warnings"])


class ValidationAuditTests(unittest.TestCase):
    def test_valid_pass_case_with_accepted_evidence(self):
        evidence = {"EVID-1": evidence_row()}
        self.assertTrue(audit_validation_rows([validation_row()], {"REQ-1"}, evidence)["ok"])

    def test_missing_requirement_reference_fails(self):
        report = audit_validation_rows([validation_row(requirement_ids="REQ-X")], {"REQ-1"})
        self.assertIn("UNKNOWN_REQUIREMENT_ID", {e["code"] for e in report["errors"]})

    def test_pass_without_approval_fails(self):
        report = audit_validation_rows([validation_row(approval_ref="TBD")], {"REQ-1"})
        self.assertIn("PASS_WITHOUT_REQUIRED_EVIDENCE", {e["code"] for e in report["errors"]})

    def test_reaction_time_over_limit_fails(self):
        report = audit_validation_rows([validation_row(measured_reaction_time_ms="31")], {"REQ-1"})
        self.assertIn("REACTION_TIME_LIMIT_EXCEEDED_OR_INVALID", {e["code"] for e in report["errors"]})

    def test_hash_mismatch_fails(self):
        evidence = {"EVID-1": evidence_row(sha256="b" * 64)}
        report = audit_validation_rows([validation_row()], {"REQ-1"}, evidence)
        self.assertIn("EVIDENCE_HASH_MISMATCH", {e["code"] for e in report["errors"]})

    def test_unaccepted_evidence_cannot_support_pass(self):
        evidence = {"EVID-1": evidence_row(evidence_status="planned")}
        report = audit_validation_rows([validation_row()], {"REQ-1"}, evidence)
        self.assertIn("PASS_REFERENCES_UNACCEPTED_EVIDENCE", {e["code"] for e in report["errors"]})

    def test_not_run_is_warning(self):
        report = audit_validation_rows([validation_row(result_status="not_run")], {"REQ-1"})
        self.assertTrue(report["ok"])
        self.assertTrue(report["warnings"])


class EvidenceAuditTests(unittest.TestCase):
    def test_complete_accepted_evidence_passes(self):
        self.assertTrue(audit_evidence_rows([evidence_row()], {"REQ-1"}, {"CASE-1"})["ok"])

    def test_bad_hash_fails(self):
        report = audit_evidence_rows([evidence_row(sha256="bad")], {"REQ-1"}, {"CASE-1"})
        self.assertIn("INVALID_EVIDENCE_SHA256", {e["code"] for e in report["errors"]})

    def test_unknown_case_fails(self):
        report = audit_evidence_rows([evidence_row(case_ids="CASE-X")], {"REQ-1"}, {"CASE-1"})
        self.assertIn("EVIDENCE_UNKNOWN_CASE", {e["code"] for e in report["errors"]})

    def test_planned_evidence_is_warning(self):
        report = audit_evidence_rows([evidence_row(evidence_status="planned")], {"REQ-1"}, {"CASE-1"})
        self.assertTrue(report["ok"])
        self.assertTrue(report["warnings"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
