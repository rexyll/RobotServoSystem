import unittest

from audit_safety_software_lifecycle import (
    audit_baseline_rows,
    audit_change_rows,
    audit_periodic_rows,
)

HASH = "a" * 64


def change_row(**overrides):
    row = {
        "change_id": "CHG-1", "change_type": "safety_program",
        "affected_assets": "PLC-1", "from_version": "1.0", "to_version": "1.1",
        "safety_impact_status": "affected", "impact_analysis_ref": "IA-1",
        "no_impact_rationale": "", "affected_requirement_ids": "SRS-1",
        "affected_test_case_ids": "TEST-1", "supplier_release_note_ref": "TBD",
        "firmware_package_sha256": "", "firmware_package_signature_status": "not_applicable",
        "compatibility_review_status": "not_applicable", "certificate_scope_review_status": "not_applicable",
        "pre_change_baseline_id": "BASE-1", "restore_plan_ref": "RESTORE-1",
        "validation_status": "accepted", "validation_evidence_ref": "EVID-1",
        "validation_evidence_sha256": HASH, "independent_reviewer": "reviewer-1",
        "release_approval_ref": "APP-1", "change_status": "released",
        "effective_date": "2026-12-07", "notes": "test",
    }
    row.update(overrides)
    return row


def baseline_row(**overrides):
    row = {
        "baseline_id": "BASE-1", "asset_group_id": "CELL-1",
        "safety_controller_model_hw": "PLC-MODEL/HW1", "safety_controller_firmware": "FW1",
        "drive_models_hw_fw": "DRIVE1/FW1", "robot_controller_software": "RC1",
        "safety_module_versions": "SM1", "engineering_toolchain_version": "TOOL1",
        "safety_project_id": "PROJECT1", "safety_project_sha256": HASH,
        "configuration_sha256": HASH, "safety_program_signature_online": "SIG1",
        "safety_program_signature_offline": "SIG1", "safety_hardware_signature": "HW-SIG",
        "communication_signature_or_revision": "COMM1", "parameter_mapping_checksum": "PM1",
        "online_offline_match": "yes", "certificate_scope_ref": "CERT1",
        "release_evidence_ref": "EVID1", "baseline_status": "accepted",
        "reviewer": "reviewer", "approval_ref": "APP1", "approved_at": "2026-12-07",
    }
    row.update(overrides)
    return row


def periodic_row(**overrides):
    row = {
        "test_record_id": "PT-1", "safety_function_id": "SF1",
        "requirement_ids": "SRS1", "test_type": "proof_test",
        "test_interval_value": "6", "test_interval_unit": "months",
        "interval_source_ref": "SRC1", "approved_interval_ref": "APP-INT1",
        "last_test_date": "2026-12-01", "next_due_date": "2027-06-01",
        "due_status": "not_due", "test_scope": "scope",
        "acceptance_criteria_ref": "AC1", "configuration_baseline_id": "BASE1",
        "test_plan_ref": "PLAN1", "test_status": "pass",
        "raw_evidence_uri": "artifact://pt1", "evidence_sha256": HASH,
        "tester": "tester", "independent_reviewer": "reviewer",
        "approval_ref": "APP1", "execution_date": "2026-12-01", "deviation_ref": "",
    }
    row.update(overrides)
    return row


class ChangeAuditTests(unittest.TestCase):
    def test_released_change_with_impact_validation_passes(self):
        self.assertTrue(audit_change_rows([change_row()])["ok"])

    def test_duplicate_change_id_fails(self):
        report = audit_change_rows([change_row(), change_row()])
        self.assertIn("DUPLICATE_ID", {e["code"] for e in report["errors"]})

    def test_released_change_without_impact_analysis_fails(self):
        report = audit_change_rows([change_row(impact_analysis_ref="TBD")])
        self.assertIn("IMPACT_ANALYSIS_REQUIRED", {e["code"] for e in report["errors"]})

    def test_no_impact_requires_rationale_reviewer_approval(self):
        report = audit_change_rows([change_row(safety_impact_status="no_impact",
            no_impact_rationale="TBD", validation_status="not_required")])
        self.assertIn("NO_IMPACT_NOT_JUSTIFIED", {e["code"] for e in report["errors"]})

    def test_affected_release_requires_evidence(self):
        report = audit_change_rows([change_row(validation_evidence_ref="TBD")])
        self.assertIn("AFFECTED_CHANGE_EVIDENCE_MISSING", {e["code"] for e in report["errors"]})

    def test_firmware_release_requires_compatibility_and_package_identity(self):
        report = audit_change_rows([change_row(change_type="firmware_upgrade",
            supplier_release_note_ref="REL1", firmware_package_sha256="bad",
            firmware_package_signature_status="pending", compatibility_review_status="pending",
            certificate_scope_review_status="pending")])
        codes={e["code"] for e in report["errors"]}
        self.assertIn("INVALID_FIRMWARE_PACKAGE_SHA256", codes)
        self.assertIn("FIRMWARE_RELEASE_GATE_FAILED", codes)

    def test_unreleased_firmware_gates_are_warnings(self):
        report = audit_change_rows([change_row(change_type="firmware_upgrade",
            change_status="blocked", release_approval_ref="TBD",
            supplier_release_note_ref="REL1", firmware_package_sha256="bad")])
        self.assertTrue(report["ok"])
        self.assertTrue(report["warnings"])


class BaselineAuditTests(unittest.TestCase):
    def test_accepted_baseline_with_matching_signatures_passes(self):
        self.assertTrue(audit_baseline_rows([baseline_row()])["ok"])

    def test_accepted_baseline_with_online_offline_mismatch_fails(self):
        report=audit_baseline_rows([baseline_row(online_offline_match="no")])
        self.assertIn("ACCEPTED_BASELINE_IDENTITY_MISMATCH", {e["code"] for e in report["errors"]})

    def test_accepted_baseline_missing_hash_fails(self):
        report=audit_baseline_rows([baseline_row(configuration_sha256="TBD")])
        self.assertIn("ACCEPTED_BASELINE_HASH_MISSING", {e["code"] for e in report["errors"]})

    def test_candidate_baseline_is_warning(self):
        report=audit_baseline_rows([baseline_row(baseline_status="candidate")])
        self.assertTrue(report["ok"])
        self.assertTrue(report["warnings"])


class PeriodicAuditTests(unittest.TestCase):
    def test_approved_periodic_pass_with_evidence_passes(self):
        self.assertTrue(audit_periodic_rows([periodic_row()])["ok"])

    def test_periodic_pass_without_interval_source_fails(self):
        report=audit_periodic_rows([periodic_row(interval_source_ref="TBD")])
        self.assertIn("PERIODIC_PASS_EVIDENCE_MISSING", {e["code"] for e in report["errors"]})

    def test_periodic_pass_without_hash_fails(self):
        report=audit_periodic_rows([periodic_row(evidence_sha256="bad")])
        self.assertIn("PERIODIC_PASS_HASH_INVALID", {e["code"] for e in report["errors"]})

    def test_overdue_not_run_is_warning(self):
        report=audit_periodic_rows([periodic_row(test_status="not_run",due_status="overdue")])
        self.assertTrue(report["ok"])
        codes={w["code"] for w in report["warnings"]}
        self.assertIn("PERIODIC_TEST_OVERDUE",codes)

    def test_test_interval_without_source_is_warning(self):
        report=audit_periodic_rows([periodic_row(interval_source_ref="TBD",test_status="not_run")])
        self.assertTrue(report["ok"])
        self.assertTrue(report["warnings"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
