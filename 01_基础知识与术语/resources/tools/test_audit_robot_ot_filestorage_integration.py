from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from audit_robot_ot_filestorage_integration import (
    TEMPLATE_SCHEMAS,
    audit_smoke_report,
    audit_templates,
)


class FileStorageTemplateAuditTests(unittest.TestCase):
    def write_templates(self, root: Path) -> None:
        for filename, headers in TEMPLATE_SCHEMAS.items():
            header = ",".join(headers)
            row = ",".join(["TBD"] * len(headers))
            (root / filename).write_text(header + "\n" + row + "\n", encoding="utf-8")

    def test_all_templates_have_complete_headers_and_rows(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.write_templates(root)
            result = audit_templates(root)
        self.assertTrue(result["ok"], result["errors"])
        self.assertEqual(len(result["checks"]), 5)
        self.assertTrue(all(item["row_count"] == 1 for item in result["checks"]))

    def test_template_audit_rejects_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.write_templates(root)
            (root / next(iter(TEMPLATE_SCHEMAS))).unlink()
            result = audit_templates(root)
        self.assertFalse(result["ok"])
        self.assertTrue(any("missing template" in item for item in result["errors"]))

    def test_template_audit_rejects_header_drift(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.write_templates(root)
            target = root / next(iter(TEMPLATE_SCHEMAS))
            target.write_text("wrong,header\n1,2\n", encoding="utf-8")
            result = audit_templates(root)
        self.assertFalse(result["ok"])
        self.assertTrue(any("header mismatch" in item for item in result["errors"]))

    def sample_report(self) -> dict:
        return {
            "success": True,
            "data_classification": "SYNTHETIC",
            "evidence_class": "ACTUAL_COLLECTOR_SOFTWARE_SMOKE",
            "expected_collector_version": "0.166.0",
            "db_files_nonempty": True,
            "exit_mode": "SIGKILL",
            "restarted_same_storage": True,
            "expected_event_count": 8,
            "accepted_event_count": 8,
            "delivered_request_count": 8,
            "unique_payload_count": 8,
            "duplicate_request_count": 0,
            "missing_event_count": 0,
            "production_release_authorized": False,
        }

    def test_smoke_report_passes_only_with_explicit_software_evidence(self) -> None:
        result = audit_smoke_report(self.sample_report())
        self.assertTrue(result["ok"], result["errors"])

    def test_smoke_report_rejects_production_authorization(self) -> None:
        report = self.sample_report()
        report["production_release_authorized"] = True
        result = audit_smoke_report(report)
        self.assertFalse(result["ok"])
        self.assertIn("no_production_release_authority", result["errors"])

    def test_smoke_report_rejects_missing_delivery(self) -> None:
        report = self.sample_report()
        report["delivered_request_count"] = 7
        report["missing_event_count"] = 1
        result = audit_smoke_report(report)
        self.assertFalse(result["ok"])
        self.assertIn("delivered_expected_unique_payloads", result["errors"])
        self.assertIn("no_duplicate_or_missing_delivery", result["errors"])

    def test_smoke_report_rejects_wrong_version_and_no_restart(self) -> None:
        report = self.sample_report()
        report["expected_collector_version"] = "latest"
        report["restarted_same_storage"] = False
        result = audit_smoke_report(report)
        self.assertFalse(result["ok"])
        self.assertIn("pinned_version", result["errors"])
        self.assertIn("sigkill_restart_same_storage", result["errors"])


if __name__ == "__main__":
    unittest.main()
