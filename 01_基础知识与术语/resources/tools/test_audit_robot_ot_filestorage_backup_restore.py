from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from audit_robot_ot_filestorage_backup_restore import TEMPLATE_SCHEMA, audit_report, audit_template


class FileStorageBackupRestoreAuditTests(unittest.TestCase):
    def write_template(self, path: Path) -> None:
        header = ",".join(TEMPLATE_SCHEMA)
        row = ",".join(["TBD"] * len(TEMPLATE_SCHEMA))
        path.write_text(header + "\n" + row + "\n", encoding="utf-8")

    def sample_report(self) -> dict:
        return {
            "success": True,
            "data_classification": "SYNTHETIC",
            "evidence_class": "ACTUAL_COLLECTOR_SOFTWARE_BACKUP_RESTORE_SMOKE",
            "expected_collector_version": "0.166.0",
            "collector_version": "0.166.0",
            "source_shutdown_signal": "SIGTERM",
            "source_exit_code": 0,
            "quiesced_shutdown": True,
            "backup_created_after_quiesce": True,
            "source_storage_path": "/tmp/source",
            "backup_storage_path": "/tmp/backup",
            "restore_storage_path": "/tmp/restore",
            "restored_storage_is_distinct": True,
            "source_manifest_sha256": "a" * 64,
            "backup_manifest_sha256": "a" * 64,
            "restore_manifest_sha256_before_start": "a" * 64,
            "source_backup_manifest_match": True,
            "backup_restore_manifest_match": True,
            "source_unchanged_after_restore": True,
            "backup_unchanged_after_restore": True,
            "restored_from_backup": True,
            "backup_method": "quiesced_directory_copy_same_host",
            "expected_event_count": 8,
            "accepted_event_count": 8,
            "delivered_request_count": 8,
            "unique_payload_count": 8,
            "duplicate_request_count": 0,
            "missing_event_count": 0,
            "independent_failure_domain": False,
            "production_release_authorized": False,
        }

    def test_template_schema_and_evidence_row_pass(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "template.csv"
            self.write_template(path)
            result = audit_template(path)
        self.assertTrue(result["ok"], result["errors"])
        self.assertEqual(result["column_count"], len(TEMPLATE_SCHEMA))
        self.assertEqual(result["row_count"], 1)

    def test_template_rejects_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            result = audit_template(Path(temp) / "missing.csv")
        self.assertFalse(result["ok"])
        self.assertTrue(any("missing template" in item for item in result["errors"]))

    def test_template_rejects_schema_drift(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "template.csv"
            path.write_text("wrong,header\n1,2\n", encoding="utf-8")
            result = audit_template(path)
        self.assertFalse(result["ok"])
        self.assertTrue(any("header mismatch" in item for item in result["errors"]))

    def test_complete_backup_restore_report_passes(self) -> None:
        result = audit_report(self.sample_report())
        self.assertTrue(result["ok"], result["errors"])

    def test_report_rejects_backup_before_quiesce(self) -> None:
        report = self.sample_report()
        report["quiesced_shutdown"] = False
        result = audit_report(report)
        self.assertFalse(result["ok"])
        self.assertIn("quiesced_shutdown_before_backup", result["errors"])

    def test_report_rejects_manifest_mismatch(self) -> None:
        report = self.sample_report()
        report["backup_manifest_sha256"] = "b" * 64
        result = audit_report(report)
        self.assertFalse(result["ok"])
        self.assertIn("manifest_matches_before_restore", result["errors"])

    def test_report_rejects_source_or_backup_mutation(self) -> None:
        report = self.sample_report()
        report["backup_unchanged_after_restore"] = False
        result = audit_report(report)
        self.assertFalse(result["ok"])
        self.assertIn("source_and_backup_unchanged_after_restore", result["errors"])

    def test_report_rejects_incomplete_or_duplicate_delivery(self) -> None:
        report = self.sample_report()
        report["delivered_request_count"] = 7
        report["duplicate_request_count"] = 1
        report["missing_event_count"] = 1
        result = audit_report(report)
        self.assertFalse(result["ok"])
        self.assertIn("delivered_expected_unique_payloads", result["errors"])
        self.assertIn("no_duplicate_or_missing_delivery", result["errors"])

    def test_report_rejects_independent_failure_domain_claim(self) -> None:
        report = self.sample_report()
        report["independent_failure_domain"] = True
        result = audit_report(report)
        self.assertFalse(result["ok"])
        self.assertIn("no_independent_failure_domain_claim", result["errors"])

    def test_report_rejects_production_release_authorization(self) -> None:
        report = self.sample_report()
        report["production_release_authorized"] = True
        result = audit_report(report)
        self.assertFalse(result["ok"])
        self.assertIn("no_production_release_authority", result["errors"])


if __name__ == "__main__":
    unittest.main()
