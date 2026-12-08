import csv
import json
import tempfile
import unittest
from pathlib import Path

from audit_robot_ot_durable_queue import (
    REQUIRED_SCENARIOS,
    TEMPLATE_COLUMNS,
    audit_report,
    audit_template,
)


class DurableQueueAuditTests(unittest.TestCase):
    def write_json(self, data):
        handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False)
        self.addCleanup(lambda: Path(handle.name).unlink(missing_ok=True))
        with handle:
            json.dump(data, handle)
        return Path(handle.name)

    def test_header_only_evidence_template_is_valid(self):
        handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", suffix=".csv", delete=False)
        self.addCleanup(lambda: Path(handle.name).unlink(missing_ok=True))
        with handle:
            csv.writer(handle).writerow(TEMPLATE_COLUMNS)
        self.assertTrue(audit_template(Path(handle.name))["ok"])

    def test_active_evidence_requires_synthetic_scope_and_sha256(self):
        row = {key: "TBD" for key in TEMPLATE_COLUMNS}
        row.update(status="executed", data_origin="production", evidence_class="field",
                   measurement_scope="production", report_sha256="bad")
        handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", suffix=".csv", delete=False)
        self.addCleanup(lambda: Path(handle.name).unlink(missing_ok=True))
        with handle:
            writer = csv.DictWriter(handle, fieldnames=TEMPLATE_COLUMNS)
            writer.writeheader()
            writer.writerow(row)
        errors = audit_template(Path(handle.name))["errors"]
        self.assertIn("ROW_2_SYNTHETIC_DATA_REQUIRED", errors)
        self.assertIn("ROW_2_SCOPE_INVALID", errors)
        self.assertIn("ROW_2_REPORT_SHA256_INVALID", errors)

    def test_report_requires_wal_full_and_all_recovery_scenarios(self):
        report = {
            "classification": "SYNTHETIC", "evidence_class": "synthetic", "data_origin": "synthetic",
            "measurement_scope": "local_sqlite_durable_queue_failure_injection",
            "production_performance_claim": False, "network_calls": 0, "control_write_count": 0,
            "storage": {"journal_mode": "delete", "synchronous": 1},
            "scenarios": {}, "assertions": {"x": True}, "all_expected_behaviors_observed": True,
            "limitations": ["not a power-loss test"],
        }
        errors = audit_report(self.write_json(report))["errors"]
        self.assertIn("REPORT_WAL_MODE_REQUIRED", errors)
        self.assertIn("REPORT_SYNCHRONOUS_FULL_REQUIRED", errors)
        self.assertTrue(any(item.startswith("REPORT_SCENARIOS_MISSING") for item in errors))

    def test_report_rejects_auto_pass_and_missing_integrity_check(self):
        scenarios = {name: {"integrity_check": {"ok": False}} for name in REQUIRED_SCENARIOS}
        report = {
            "classification": "SYNTHETIC", "evidence_class": "synthetic", "data_origin": "synthetic",
            "measurement_scope": "local_sqlite_durable_queue_failure_injection",
            "production_performance_claim": False, "network_calls": 0, "control_write_count": 0,
            "storage": {"journal_mode": "wal", "synchronous": 2},
            "scenarios": scenarios, "assertions": {"expected": False},
            "all_expected_behaviors_observed": False,
            "limitations": ["not a power-loss test"],
        }
        errors = audit_report(self.write_json(report))["errors"]
        self.assertIn("REPORT_EXPECTED_BEHAVIORS_NOT_ALL_OBSERVED", errors)
        self.assertIn("REPORT_OVERALL_RESULT_NOT_OK", errors)
        self.assertEqual(sum(item.startswith("SCENARIO_INTEGRITY_CHECK_FAILED") for item in errors), 4)

    def test_valid_synthetic_report_passes_audit(self):
        scenarios = {name: {"integrity_check": {"ok": True}} for name in REQUIRED_SCENARIOS}
        report = {
            "classification": "SYNTHETIC", "evidence_class": "synthetic", "data_origin": "synthetic",
            "measurement_scope": "local_sqlite_durable_queue_failure_injection",
            "production_performance_claim": False, "network_calls": 0, "control_write_count": 0,
            "storage": {"journal_mode": "wal", "synchronous": 2},
            "scenarios": scenarios, "assertions": {"expected": True},
            "all_expected_behaviors_observed": True,
            "limitations": ["not a power-loss test"],
        }
        self.assertTrue(audit_report(self.write_json(report))["ok"])


if __name__ == "__main__":
    unittest.main()
