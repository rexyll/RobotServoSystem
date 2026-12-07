import csv
import tempfile
import unittest
from pathlib import Path

from audit_robot_ot_security_baseline import SCHEMAS, audit


def write(path, headers, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


class RobotOtSecurityBaselineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.paths = {}
        self.headers = {}
        for area, (filename, required) in SCHEMAS.items():
            path = self.root / filename
            write(path, ["id"], [{"id": "TBD"}])
            self.paths[area] = path
            self.headers[area] = required

    def tearDown(self):
        self.temp.cleanup()

    def result(self):
        return audit(self.paths)

    def errors(self):
        return {item["code"] for item in self.result()["errors"]}

    def test_missing_required_headers_rejected(self):
        self.assertIn("MISSING_REQUIRED_HEADERS", self.errors())

    def test_approved_service_requires_justification(self):
        h = self.headers["services"]
        row = {key: "ok" for key in h}
        row.update(record_id="S1", baseline_status="approved", service_state="enabled",
                   business_purpose="", approval_id="")
        write(self.paths["services"], h, [row])
        self.assertIn("APPROVED_SERVICE_MISSING_JUSTIFICATION", self.errors())

    def test_publicly_exposed_ot_service_requires_exception(self):
        h = self.headers["services"]
        row = {key: "ok" for key in h}
        row.update(record_id="S1", service_state="enabled", exposure_scope="internet")
        write(self.paths["services"], h, [row])
        self.assertIn("PUBLICLY_EXPOSED_OT_SERVICE_WITHOUT_EXCEPTION", self.errors())

    def test_active_default_account_must_be_disabled_when_supported(self):
        h = self.headers["accounts"]
        row = {key: "ok" for key in h}
        row.update(account_record_id="A1", active="yes", is_default_account="yes",
                   disable_supported="yes")
        write(self.paths["accounts"], h, [row])
        self.assertIn("ACTIVE_DEFAULT_ACCOUNT_SHOULD_BE_DISABLED", self.errors())

    def test_active_shared_account_needs_explicit_exception_and_controls(self):
        h = self.headers["accounts"]
        row = {key: "ok" for key in h}
        row.update(account_record_id="A1", active="yes", is_default_account="no",
                   is_shared_account="yes", exception_id="TBD", compensating_control="TBD")
        write(self.paths["accounts"], h, [row])
        self.assertIn("ACTIVE_DEFAULT_OR_SHARED_ACCOUNT_WITHOUT_EXCEPTION", self.errors())

    def test_remote_privileged_account_without_mfa_needs_compensation(self):
        h = self.headers["accounts"]
        row = {key: "ok" for key in h}
        row.update(account_record_id="A1", active="yes", privilege_level="admin",
                   mfa_status="not_supported", exception_id="", compensating_control="")
        write(self.paths["accounts"], h, [row])
        self.assertIn("PRIVILEGED_OR_REMOTE_ACCOUNT_WITHOUT_MFA_COMPENSATION", self.errors())

    def test_broad_any_any_allow_rule_rejected(self):
        h = self.headers["acl"]
        row = {key: "ok" for key in h}
        row.update(rule_id="R1", rule_status="approved", action="allow",
                   source_endpoint="any", destination_endpoint="any", port_or_service="any")
        write(self.paths["acl"], h, [row])
        self.assertIn("BROAD_ANY_ANY_ALLOW_RULE_PROHIBITED", self.errors())

    def test_approved_allow_rule_requires_expiry_and_review(self):
        h = self.headers["acl"]
        row = {key: "ok" for key in h}
        row.update(rule_id="R1", rule_status="approved", action="allow",
                   expiry_utc="", review_due_utc="")
        write(self.paths["acl"], h, [row])
        self.assertIn("APPROVED_ALLOW_RULE_MISSING_SCOPE_OR_OWNER", self.errors())

    def test_fsoe_not_accepted_as_cybersecurity_authentication(self):
        h = self.headers["protocols"]
        row = {key: "ok" for key in h}
        row.update(config_id="P1", functional_safety_protocol="FSoE",
                   claimed_as_cybersecurity_control="yes")
        write(self.paths["protocols"], h, [row])
        self.assertIn("FSOE_MISREPRESENTED_AS_CYBER_AUTHENTICATION", self.errors())

    def test_approved_weak_protocol_requires_compensating_controls(self):
        h = self.headers["protocols"]
        row = {key: "ok" for key in h}
        row.update(config_id="P1", review_status="approved", authentication_mode="none",
                   message_signing="no", encryption="no", compensating_control="",
                   exception_id="", risk_owner="")
        write(self.paths["protocols"], h, [row])
        self.assertIn("APPROVED_WEAK_PROTOCOL_WITHOUT_COMPENSATING_CONTROL", self.errors())

    def test_approved_baseline_requires_provenance_and_valid_sha256(self):
        h = self.headers["drift"]
        row = {key: "ok" for key in h}
        row.update(baseline_record_id="B1", baseline_status="approved",
                   configuration_hash="abc", hash_algorithm="SHA-256")
        write(self.paths["drift"], h, [row])
        self.assertIn("APPROVED_BASELINE_INVALID_SHA256", self.errors())

    def test_critical_drift_requires_owner_and_detection_time(self):
        h = self.headers["drift"]
        row = {key: "ok" for key in h}
        row.update(baseline_record_id="B1", drift_detected="yes", drift_severity="critical",
                   remediation_owner="", risk_owner="", detection_time_utc="")
        write(self.paths["drift"], h, [row])
        self.assertIn("HIGH_IMPACT_DRIFT_MISSING_OWNER_OR_TIME", self.errors())

    def test_safety_related_remediation_requires_revalidation(self):
        h = self.headers["drift"]
        row = {key: "ok" for key in h}
        row.update(baseline_record_id="B1", drift_detected="yes", drift_severity="high",
                   disposition="remediated", functional_safety_impact_assessment="yes",
                   revalidation_status="not_run")
        write(self.paths["drift"], h, [row])
        self.assertIn("SAFETY_RELATED_DRIFT_REQUIRES_REVALIDATION", self.errors())

    def test_template_placeholders_warn_without_claiming_implementation(self):
        for area, (filename, required) in SCHEMAS.items():
            row = {key: "TBD" for key in required}
            row[required[0]] = "TBD-001"
            write(self.paths[area], required, [row])
        result = self.result()
        self.assertTrue(result["warnings"])
        self.assertEqual([], result["errors"])

    def test_duplicate_ids_are_rejected(self):
        h = self.headers["services"]
        row1 = {key: "ok" for key in h}
        row2 = dict(row1)
        row1["record_id"] = row2["record_id"] = "DUP"
        write(self.paths["services"], h, [row1, row2])
        self.assertIn("DUPLICATE_RECORD_IDS", self.errors())


if __name__ == "__main__":
    unittest.main(verbosity=2)
