import csv
import json
import tempfile
import unittest
from pathlib import Path

from audit_robot_ot_soak import COLUMNS, audit_analysis, audit_report, audit_template


class RobotOtSoakAuditTests(unittest.TestCase):
    def write_text(self, text):
        handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False)
        self.addCleanup(lambda: Path(handle.name).unlink(missing_ok=True))
        with handle:
            handle.write(text)
        return Path(handle.name)

    def test_header_only_template_is_valid(self):
        handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", suffix=".csv", delete=False)
        self.addCleanup(lambda: Path(handle.name).unlink(missing_ok=True))
        with handle:
            csv.writer(handle).writerow(COLUMNS)
        self.assertTrue(audit_template(Path(handle.name))["ok"])

    def test_active_template_requires_synthetic_provenance_scope_and_hashes(self):
        row = {field: "TBD" for field in COLUMNS}
        row.update(status="executed", data_origin="production", evidence_class="field",
                   measurement_scope="production", duration_target_seconds="10",
                   duration_actual_seconds="11", cycles="2", minimum_cycles="10",
                   report_sha256="bad", analysis_sha256="bad")
        handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", suffix=".csv", delete=False)
        self.addCleanup(lambda: Path(handle.name).unlink(missing_ok=True))
        with handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerow(row)
        errors = audit_template(Path(handle.name))["errors"]
        self.assertIn("ROW_2_SYNTHETIC_PROVENANCE_REQUIRED", errors)
        self.assertIn("ROW_2_SCOPE_INVALID", errors)
        self.assertIn("ROW_2_REPORT_SHA256_INVALID", errors)

    def test_report_rejects_nonzero_network_and_missing_resource_snapshots(self):
        report = {
            "classification": "SYNTHETIC", "evidence_class": "synthetic", "data_origin": "synthetic",
            "measurement_scope": "local_process_microbenchmark_soak", "production_performance_claim": False,
            "network_calls": 1, "control_write_count": 0, "workload_fingerprint": "a" * 64,
            "environment_fingerprint": "b" * 64, "cycles": [{"cycle_index": 1, "resource_observations": {}}],
            "limitations": ["synthetic only"],
        }
        errors = audit_report(self.write_text(json.dumps(report)))["errors"]
        self.assertIn("REPORT_MUST_PROVE_ZERO_NETWORK_AND_CONTROL_WRITES", errors)
        self.assertIn("REPORT_CYCLE_1_RESOURCE_SNAPSHOT_INCOMPLETE", errors)

    def test_valid_synthetic_report_and_analysis_pass_audit(self):
        report = {
            "classification": "SYNTHETIC", "evidence_class": "synthetic", "data_origin": "synthetic",
            "measurement_scope": "local_process_microbenchmark_soak", "production_performance_claim": False,
            "network_calls": 0, "control_write_count": 0, "workload_fingerprint": "a" * 64,
            "environment_fingerprint": "b" * 64,
            "cycles": [{"cycle_index": 1, "resource_observations": {"before": {}, "after": {}}}],
            "limitations": ["synthetic only"],
        }
        analysis = {"analysis_status": "INSUFFICIENT_SAMPLE", "decision": "REVIEW_REQUIRED",
                    "scope": "synthetic local-process benchmark soak only", "review_flags": []}
        self.assertTrue(audit_report(self.write_text(json.dumps(report)))["ok"])
        self.assertTrue(audit_analysis(self.write_text(json.dumps(analysis)))["ok"])

    def test_analysis_cannot_auto_accept(self):
        analysis = {"analysis_status": "PASS", "decision": "PASS",
                    "scope": "synthetic local-process benchmark soak only", "review_flags": []}
        errors = audit_analysis(self.write_text(json.dumps(analysis)))["errors"]
        self.assertIn("ANALYSIS_STATUS_INVALID", errors)
        self.assertIn("ANALYSIS_MUST_NOT_AUTO_ACCEPT", errors)


if __name__ == "__main__":
    unittest.main()
