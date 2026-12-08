import csv
import json
import tempfile
import unittest
from pathlib import Path

from audit_robot_ot_poc import SCHEMAS, audit_events, audit_table


class PocAuditTests(unittest.TestCase):
    def make_csv(self, kind, rows):
        handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", suffix=".csv", delete=False)
        self.addCleanup(lambda: Path(handle.name).unlink(missing_ok=True))
        writer = csv.DictWriter(handle, fieldnames=SCHEMAS[kind])
        writer.writeheader()
        writer.writerows(rows)
        handle.close()
        return Path(handle.name)

    def base(self, kind):
        return {key: "TBD" for key in SCHEMAS[kind]}

    def test_header_only_template_is_valid(self):
        path = self.make_csv("adapters", [])
        result = audit_table(path, "adapters")
        self.assertTrue(result["ok"])
        self.assertEqual(result["rows"], 0)

    def test_approved_environment_requires_isolation_and_no_real_devices(self):
        row = self.base("environment")
        row.update(status="approved", lab_isolation="yes", real_device_present="yes",
                   network_egress="disabled", owner="test", approval_reference="APR-1",
                   dataset_classification="synthetic")
        self.assertIn("ROW_2_APPROVED_POC_MUST_BE_ISOLATED_WITHOUT_REAL_DEVICES",
                      audit_table(self.make_csv("environment", [row]), "environment")["errors"])

    def test_active_adapter_must_be_read_only_and_forbid_writes(self):
        row = self.base("adapters")
        row.update(status="active", access_mode="read_write", allowed_operations="read,write",
                   forbidden_operations="move", authentication_profile="mTLS", timeout_ms="100",
                   retry_policy="bounded", owner="test")
        errors = audit_table(self.make_csv("adapters", [row]), "adapters")["errors"]
        self.assertIn("ROW_2_ADAPTER_NOT_READ_ONLY", errors)
        self.assertIn("ROW_2_ADAPTER_ALLOWS_CONTROL_OR_WRITE_OPERATION", errors)

    def test_active_source_requires_synthetic_provenance(self):
        row = self.base("sources")
        row.update(status="active", scenario="normal", seed="1", rate_eps="10",
                   data_origin="production", evidence_class="field")
        self.assertIn("ROW_2_SOURCE_MISSING_SYNTHETIC_LABEL",
                      audit_table(self.make_csv("sources", [row]), "sources")["errors"])

    def test_passed_e2e_requires_evidence_and_synthetic_labels(self):
        row = self.base("e2e")
        row.update(test_result="passed", data_origin="production", evidence_class="field")
        errors = audit_table(self.make_csv("e2e", [row]), "e2e")["errors"]
        self.assertIn("ROW_2_PASSED_E2E_WITHOUT_EVIDENCE", errors)
        self.assertIn("ROW_2_PASSED_E2E_MISSING_SYNTHETIC_PROVENANCE", errors)

    def test_executed_fault_injection_requires_approval_and_gate(self):
        row = self.base("faults")
        row.update(status="executed", affected_component="real-robot", safety_gate="TBD")
        errors = audit_table(self.make_csv("faults", [row]), "faults")["errors"]
        self.assertIn("ROW_2_FAULT_INJECTION_WITHOUT_SAFETY_GATE", errors)
        self.assertIn("ROW_2_FAULT_INJECTION_WITHOUT_APPROVAL_REFERENCE", errors)
        self.assertIn("ROW_2_REAL_OT_FAULT_INJECTION_OUT_OF_SCOPE", errors)

    def test_accepted_evidence_requires_hash_and_provenance(self):
        row = self.base("evidence")
        row.update(decision="accepted", evidence_class="field", data_origin="production")
        errors = audit_table(self.make_csv("evidence", [row]), "evidence")["errors"]
        self.assertIn("ROW_2_ACCEPTED_EVIDENCE_MISSING_SYNTHETIC_PROVENANCE", errors)
        self.assertIn("ROW_2_ACCEPTED_EVIDENCE_MISSING_SHA256", errors)

    def test_schema_header_is_checked(self):
        path = self.make_csv("schema", [])
        path.write_text("wrong\n", encoding="utf-8")
        self.assertIn("MISSING_COLUMN:schema_id", audit_table(path, "schema")["errors"])

    def test_event_audit_requires_synthetic_labels(self):
        handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False)
        self.addCleanup(lambda: Path(handle.name).unlink(missing_ok=True))
        event = {"event_id": "x", "schema_version": "1.0"}
        handle.write(json.dumps(event) + "\n")
        handle.close()
        self.assertFalse(audit_events(Path(handle.name))["ok"])


if __name__ == "__main__":
    unittest.main()
