import unittest

from audit_spe_validation import (
    audit_coverage_rows,
    audit_device_rows,
    audit_revalidation_rows,
    audit_files,
    REQUIRED_SCENARIOS,
    REQUIRED_TRIGGERS,
)


def device_row(**updates):
    row = {
        "device_id": "DEV-1", "manufacturer": "MFG", "model": "MODEL",
        "hardware_revision": "A", "firmware_version": "1.0", "serial_number": "S1",
        "sensing_technology": "AOPDDR", "standard_part": "IEC 61496-3",
        "device_type": "Type 3", "certificate_id": "CERT-1",
        "certificate_scope": "MODEL / HW A / FW 1.0",
        "declared_detection_capability": "per product manual",
        "response_time_upper_ms": "80", "response_time_basis": "manufacturer maximum",
        "environment_envelope_ref": "ENV-1", "mounting_drawing_ref": "DWG-1",
        "field_config_id": "FIELD-1", "field_config_sha256": "a" * 64,
        "safety_output_interface": "OSSD", "commissioning_evidence_ref": "EVID-1",
        "change_control_ref": "CHANGE-1", "review_status": "approved", "notes": "",
    }
    row.update(updates)
    return row


def coverage_rows(zone="ZONE-1"):
    rows = []
    for i, scenario in enumerate(sorted(REQUIRED_SCENARIOS), start=1):
        rows.append({
            "zone_id": zone, "scenario_id": f"SCN-{i}", "scenario_class": scenario,
            "test_approach": "approved method", "test_object_ref": "OBJECT-1",
            "test_position_ref": "POSITION-1", "expected_detection_state": "detected",
            "observed_detection_state": "detected", "expected_safety_output": "safe_stop",
            "observed_safety_output": "safe_stop", "configuration_sha256": "b" * 64,
            "test_status": "pass", "evidence_ref": f"EVID-{i}", "reviewer": "reviewer-1",
            "notes": "",
        })
    return rows


def revalidation_rows():
    return [{
        "check_id": f"CHK-{i}", "trigger_type": trigger,
        "review_required": "yes", "field_reverification_required": "yes",
        "risk_assessment_ref": "RA-1", "configuration_before_sha256": "a" * 64,
        "configuration_after_sha256": "b" * 64, "verification_evidence_ref": f"EVID-{i}",
        "approved_by": "approver-1", "status": "completed", "notes": "",
    } for i, trigger in enumerate(sorted(REQUIRED_TRIGGERS), start=1)]


class DeviceQualificationTests(unittest.TestCase):
    def test_valid_device_record_passes(self):
        report = audit_device_rows([device_row()])
        self.assertTrue(report["ok"])
        self.assertEqual(report["errors"], [])

    def test_duplicate_device_id_fails(self):
        report = audit_device_rows([device_row(), device_row()])
        self.assertIn("DUPLICATE_DEVICE_ID", {e["code"] for e in report["errors"]})

    def test_incomplete_template_device_warns_without_claiming_failure(self):
        row = device_row(
            manufacturer="TBD", model="TBD", certificate_id="TBD",
            response_time_upper_ms="TBD", field_config_sha256="TBD",
            review_status="draft",
        )
        report = audit_device_rows([row])
        self.assertTrue(report["ok"])
        self.assertGreater(len(report["warnings"]), 0)

    def test_invalid_response_time_fails(self):
        report = audit_device_rows([device_row(response_time_upper_ms="-1")])
        self.assertIn("INVALID_RESPONSE_TIME", {e["code"] for e in report["errors"]})


class ProtectiveFieldCoverageTests(unittest.TestCase):
    def test_complete_coverage_matrix_passes(self):
        report = audit_coverage_rows(coverage_rows())
        self.assertTrue(report["ok"])
        self.assertEqual(report["zones"], 1)

    def test_each_zone_requires_every_scenario_class(self):
        rows = coverage_rows()
        rows.pop()
        report = audit_coverage_rows(rows)
        self.assertIn("REQUIRED_SCENARIOS_MISSING", {e["code"] for e in report["errors"]})

    def test_failed_coverage_case_fails(self):
        rows = coverage_rows()
        rows[0]["test_status"] = "fail"
        report = audit_coverage_rows(rows)
        self.assertIn("COVERAGE_TEST_FAILED", {e["code"] for e in report["errors"]})

    def test_pass_requires_config_evidence_and_review(self):
        rows = coverage_rows()
        rows[0]["configuration_sha256"] = "TBD"
        rows[0]["evidence_ref"] = "TBD"
        rows[0]["reviewer"] = "TBD"
        report = audit_coverage_rows(rows)
        self.assertIn("PASS_WITHOUT_EVIDENCE", {e["code"] for e in report["errors"]})

    def test_not_run_is_warning(self):
        rows = coverage_rows()
        rows[0]["test_status"] = "not_run"
        report = audit_coverage_rows(rows)
        self.assertTrue(report["ok"])
        self.assertIn("COVERAGE_TEST_NOT_RUN", {w["code"] for w in report["warnings"]})


class RevalidationTests(unittest.TestCase):
    def test_complete_revalidation_triggers_pass(self):
        report = audit_revalidation_rows(revalidation_rows())
        self.assertTrue(report["ok"])

    def test_completed_change_requires_evidence(self):
        rows = revalidation_rows()
        rows[0]["verification_evidence_ref"] = "TBD"
        report = audit_revalidation_rows(rows)
        self.assertIn("COMPLETED_WITHOUT_EVIDENCE", {e["code"] for e in report["errors"]})

    def test_missing_trigger_fails(self):
        rows = revalidation_rows()[:-1]
        report = audit_revalidation_rows(rows)
        self.assertIn("REVALIDATION_TRIGGERS_MISSING", {e["code"] for e in report["errors"]})


if __name__ == "__main__":
    unittest.main(verbosity=2)
