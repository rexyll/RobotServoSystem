import csv
import tempfile
import unittest
from pathlib import Path

from audit_robot_ot_monitoring import SCHEMAS, audit


def write(path, headers, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


class RobotOtMonitoringAuditTests(unittest.TestCase):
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

    def codes(self):
        return {item["code"] for item in self.result()["errors"]}

    def test_missing_headers_rejected(self):
        self.assertIn("MISSING_REQUIRED_HEADERS", self.codes())

    def test_critical_source_without_collection_needs_exception(self):
        h = self.headers["sources"]
        row = {key: "ok" for key in h}
        row.update(source_record_id="S1", status="approved", collection_mode="none",
                   priority="critical", safety_criticality="critical", exception_id="",
                   compensating_control="", risk_owner="")
        write(self.paths["sources"], h, [row])
        self.assertIn("CRITICAL_SOURCE_WITHOUT_LOGGING_OR_EXCEPTION", self.codes())

    def test_approved_source_requires_identity_and_collection_metadata(self):
        h = self.headers["sources"]
        row = {key: "ok" for key in h}
        row.update(source_record_id="S1", status="approved", event_schema_reference="",
                   owner="", safety_impact_assessment="pass")
        write(self.paths["sources"], h, [row])
        self.assertIn("APPROVED_SOURCE_MISSING_IDENTITY_OR_COLLECTION_METADATA", self.codes())

    def test_unbounded_logging_rejected(self):
        h = self.headers["sources"]
        row = {key: "ok" for key in h}
        row.update(source_record_id="S1", status="approved", sample_policy="unlimited",
                   safety_impact_assessment="pass")
        write(self.paths["sources"], h, [row])
        self.assertIn("UNBOUNDED_LOGGING_POLICY", self.codes())

    def test_approved_pipeline_requires_secure_transport_and_storage(self):
        h = self.headers["pipeline"]
        row = {key: "ok" for key in h}
        row.update(pipeline_record_id="P1", status="approved",
                   peer_authentication_status="fail", transport_integrity_status="fail",
                   at_rest_integrity_status="fail", exception_id="", compensating_control="")
        write(self.paths["pipeline"], h, [row])
        self.assertIn("APPROVED_PIPELINE_WITHOUT_TRANSPORT_OR_STORAGE_PROTECTION", self.codes())

    def test_pipeline_drop_exceedance_cannot_be_marked_healthy(self):
        h = self.headers["pipeline"]
        row = {key: "ok" for key in h}
        row.update(pipeline_record_id="P1", status="approved", drop_rate_percent="2.5",
                   allowed_drop_rate_percent="0.1", health_status="healthy")
        write(self.paths["pipeline"], h, [row])
        self.assertIn("LOG_DROP_EXCEEDS_LIMIT_BUT_PIPELINE_MARKED_HEALTHY", self.codes())

    def test_single_time_source_requires_exception(self):
        h = self.headers["time"]
        row = {key: "ok" for key in h}
        row.update(time_source_record_id="T1", status="approved", configured_source_count="1",
                   exception_id="", compensating_control="")
        write(self.paths["time"], h, [row])
        self.assertIn("SINGLE_TIME_SOURCE_WITHOUT_EXCEPTION", self.codes())

    def test_unauthenticated_ntp_requires_compensation(self):
        h = self.headers["time"]
        row = {key: "ok" for key in h}
        row.update(time_source_record_id="T1", status="approved", time_protocol="NTP",
                   authentication_enabled="no", exception_id="", compensating_control="")
        write(self.paths["time"], h, [row])
        self.assertIn("UNAUTHENTICATED_NTP_WITHOUT_COMPENSATING_CONTROL", self.codes())

    def test_time_offset_exceedance_cannot_be_marked_synchronized(self):
        h = self.headers["time"]
        row = {key: "ok" for key in h}
        row.update(time_source_record_id="T1", status="approved", measured_offset_us="500",
                   allowed_offset_us="50", sync_state="synchronized")
        write(self.paths["time"], h, [row])
        self.assertIn("TIME_OFFSET_EXCEEDS_LIMIT_BUT_MARKED_SYNCHRONIZED", self.codes())

    def test_enabled_detection_requires_sources_and_test_evidence(self):
        h = self.headers["detections"]
        row = {key: "ok" for key in h}
        row.update(detection_record_id="D1", detection_status="enabled",
                   required_event_sources="", test_evidence_reference="")
        write(self.paths["detections"], h, [row])
        self.assertIn("ENABLED_DETECTION_MISSING_SOURCES_OR_VALIDATION", self.codes())

    def test_automated_containment_requires_functional_safety_approval(self):
        h = self.headers["detections"]
        row = {key: "ok" for key in h}
        row.update(detection_record_id="D1", detection_status="enabled",
                   response_mode="auto_isolate", functional_safety_impact_assessment="not_assessed",
                   functional_safety_approval_reference="", change_approval_reference="")
        write(self.paths["detections"], h, [row])
        self.assertIn("AUTOMATED_RESPONSE_WITHOUT_SAFETY_APPROVAL_AND_TESTS", self.codes())

    def test_critical_alert_requires_owner_and_evidence_preservation(self):
        h = self.headers["alerts"]
        row = {key: "ok" for key in h}
        row.update(alert_record_id="A1", severity="critical", alert_status="open",
                   triage_owner="", incident_reference="", evidence_preservation_reference="")
        write(self.paths["alerts"], h, [row])
        self.assertIn("HIGH_ALERT_MISSING_TRIAGE_OR_EVIDENCE_OWNER", self.codes())

    def test_closed_alert_requires_closure_evidence(self):
        h = self.headers["alerts"]
        row = {key: "ok" for key in h}
        row.update(alert_record_id="A1", severity="high", alert_status="closed",
                   closure_reason="", verification_evidence_reference="", closed_utc="")
        write(self.paths["alerts"], h, [row])
        self.assertIn("CLOSED_ALERT_MISSING_DISPOSITION_OR_EVIDENCE", self.codes())

    def test_bad_time_quality_blocks_high_confidence_time_correlation(self):
        h = self.headers["alerts"]
        row = {key: "ok" for key in h}
        row.update(alert_record_id="A1", severity="critical", alert_status="open",
                   source_time_quality="unsynchronized", correlation_confidence="high",
                   clock_uncertainty_ms="2000", correlation_window_ms="500")
        write(self.paths["alerts"], h, [row])
        self.assertIn("HIGH_CONFIDENCE_CORRELATION_EXCEEDS_CLOCK_UNCERTAINTY", self.codes())

    def test_inline_sensor_requires_vendor_safety_test_and_rollback(self):
        h = self.headers["sensors"]
        row = {key: "ok" for key in h}
        row.update(sensor_record_id="S1", status="approved", passive_or_inline="inline",
                   vendor_supported="no", functional_safety_impact_assessment="not_assessed",
                   test_window_reference="", rollback_plan_reference="", test_evidence_reference="")
        write(self.paths["sensors"], h, [row])
        self.assertIn("INLINE_SENSOR_WITHOUT_VENDOR_OR_SAFETY_APPROVAL", self.codes())
        self.assertIn("INLINE_SENSOR_MISSING_TEST_OR_ROLLBACK_EVIDENCE", self.codes())

    def test_placeholder_template_rows_are_warnings_not_claimed_as_validated(self):
        for area, (filename, required) in SCHEMAS.items():
            row = {key: "TBD" for key in required}
            row[required[0]] = "TBD-001"
            write(self.paths[area], required, [row])
        result = self.result()
        self.assertTrue(result["warnings"])
        self.assertEqual([], result["errors"])

    def test_duplicate_source_ids_rejected(self):
        h = self.headers["sources"]
        row1 = {key: "ok" for key in h}
        row2 = dict(row1)
        row1["source_record_id"] = row2["source_record_id"] = "DUP"
        write(self.paths["sources"], h, [row1, row2])
        self.assertIn("DUPLICATE_RECORD_IDS", self.codes())


if __name__ == "__main__":
    unittest.main(verbosity=2)
