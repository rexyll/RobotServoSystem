from __future__ import annotations

import csv
import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

from audit_robot_ot_host_csi_correlation import (
    REQUIRED_MAPPING_FIELDS,
    correlate_reports,
    read_mapping_csv,
    validate_input_reports,
    write_report,
)


def iso(offset_hours=0):
    return (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=offset_hours)).isoformat()


def host_fixture():
    return {
        "schema_version": "1.0",
        "task_id": "56.175",
        "profile_id": "host-profile-01",
        "environment": "STAGING",
        "evidence_class": "READ_ONLY_HOST_OBSERVATION",
        "collected_at_utc": iso(),
        "host": {"system": "Linux"},
        "process_context": {"collector_service_identity_verified": False},
        "target": {
            "resolved_path": "/var/lib/otelcol",
            "device_major_minor": "8:17",
            "mount": {"mount_point": "/var/lib", "filesystem_type": "ext4"},
        },
    }


def csi_fixture():
    return {
        "schema_version": "1.0",
        "task_id": "56.176",
        "cluster_id": "robot-staging-a",
        "collected_at_utc": iso(),
        "data_origin": "KUBERNETES_API_EXPORT",
        "decision": "INVENTORY_ONLY_NO_READINESS_VERDICT",
        "production_release_authorized": False,
        "csi_nodes": [{"node_name": "worker-a", "driver_names": ["storage.example.csi"]}],
        "pvcs": [{
            "namespace": "monitoring",
            "pvc_name": "otel-data",
            "volume_name": "pv-otel-01",
            "csi": {"driver": "storage.example.csi"},
            "pod_mounts": [{
                "pod_name": "otel-collector-0",
                "namespace": "monitoring",
                "node_name": "worker-a",
                "volume_mounts": [{
                    "container_name": "collector",
                    "volume_name": "data",
                    "mount_path": "/var/lib/otel",
                    "read_only": False,
                }],
            }],
        }],
    }


def mapping_fixture(**changes):
    row = {
        "mapping_id": "MAP-001",
        "cluster_id": "robot-staging-a",
        "namespace": "monitoring",
        "pvc_name": "otel-data",
        "pv_name": "pv-otel-01",
        "pod_name": "otel-collector-0",
        "node_name": "worker-a",
        "container_name": "collector",
        "volume_name": "data",
        "container_mount_path": "/var/lib/otel",
        "host_profile_id": "host-profile-01",
        "host_node_identity": "worker-a",
        "host_target_path": "/var/lib/otelcol",
        "host_device_major_minor": "8:17",
        "host_mount_point": "/var/lib",
        "host_filesystem_type": "ext4",
        "csi_driver": "storage.example.csi",
        "node_identity_method": "KUBELET_NODE_NAME_ATTESTATION",
        "node_identity_evidence_ref": "change-record://NODE-42",
        "mount_mapping_method": "CRI_RUNTIME_MOUNT_INSPECTION",
        "mount_mapping_evidence_ref": "evidence://CRI-MOUNT-77",
        "observed_at_utc": iso(),
        "reviewed_by": "storage-operator",
    }
    row.update(changes)
    return row


class HostCsiCorrelationTests(unittest.TestCase):
    def evaluate(self, row=None, host=None, csi=None, mappings=None, **kwargs):
        return correlate_reports(
            host or host_fixture(),
            csi or csi_fixture(),
            mappings if mappings is not None else [row or mapping_fixture()],
            **kwargs,
        )

    def test_explicit_mapping_matches_all_layers(self):
        report = self.evaluate()
        self.assertEqual(report["summary"]["matched_recorded_evidence_count"], 1)
        self.assertEqual(report["correlations"][0]["status"], "MATCHED_RECORDED_EVIDENCE")
        self.assertFalse(report["production_release_authorized"])

    def test_container_mount_path_is_not_assumed_to_equal_host_target_path(self):
        row = mapping_fixture(container_mount_path="/var/lib/otel", host_target_path="/var/lib/otelcol")
        report = self.evaluate(row=row)
        self.assertEqual(report["correlations"][0]["status"], "MATCHED_RECORDED_EVIDENCE")
        self.assertFalse(report["correlations"][0]["container_mount_path_is_host_path"])

    def test_cluster_mismatch_is_rejected(self):
        report = self.evaluate(row=mapping_fixture(cluster_id="wrong"))
        self.assertIn("CLUSTER_ID_MISMATCH", report["correlations"][0]["finding_codes"])

    def test_missing_pvc_is_rejected(self):
        report = self.evaluate(row=mapping_fixture(pvc_name="missing"))
        self.assertIn("PVC_NOT_FOUND_OR_AMBIGUOUS", report["correlations"][0]["finding_codes"])

    def test_pv_binding_mismatch_is_rejected(self):
        report = self.evaluate(row=mapping_fixture(pv_name="other-pv"))
        self.assertIn("PV_BINDING_MISMATCH", report["correlations"][0]["finding_codes"])

    def test_csi_driver_mismatch_is_rejected(self):
        report = self.evaluate(row=mapping_fixture(csi_driver="other.csi"))
        self.assertIn("CSI_DRIVER_MISMATCH", report["correlations"][0]["finding_codes"])

    def test_pod_missing_is_rejected(self):
        report = self.evaluate(row=mapping_fixture(pod_name="missing-pod"))
        self.assertIn("POD_NODE_OR_NAMESPACE_MISMATCH", report["correlations"][0]["finding_codes"])

    def test_scheduled_node_mismatch_is_rejected(self):
        report = self.evaluate(row=mapping_fixture(node_name="worker-b", host_node_identity="worker-b"))
        self.assertIn("POD_NODE_OR_NAMESPACE_MISMATCH", report["correlations"][0]["finding_codes"])

    def test_csi_driver_must_be_registered_on_node(self):
        csi = csi_fixture()
        csi["csi_nodes"][0]["driver_names"] = []
        report = self.evaluate(csi=csi)
        self.assertIn("CSI_DRIVER_NOT_REGISTERED_ON_NODE_EXPORT", report["correlations"][0]["finding_codes"])

    def test_host_profile_mismatch_is_rejected(self):
        report = self.evaluate(row=mapping_fixture(host_profile_id="other-profile"))
        self.assertIn("HOST_PROFILE_MISMATCH", report["correlations"][0]["finding_codes"])

    def test_host_target_path_mismatch_is_rejected(self):
        report = self.evaluate(row=mapping_fixture(host_target_path="/different"))
        self.assertIn("HOST_TARGET_PATH_MISMATCH", report["correlations"][0]["finding_codes"])

    def test_host_device_mismatch_is_rejected(self):
        report = self.evaluate(row=mapping_fixture(host_device_major_minor="8:99"))
        self.assertIn("HOST_DEVICE_MISMATCH", report["correlations"][0]["finding_codes"])

    def test_host_mount_point_mismatch_is_rejected(self):
        report = self.evaluate(row=mapping_fixture(host_mount_point="/other"))
        self.assertIn("HOST_MOUNT_POINT_MISMATCH", report["correlations"][0]["finding_codes"])

    def test_host_filesystem_mismatch_is_rejected(self):
        report = self.evaluate(row=mapping_fixture(host_filesystem_type="xfs"))
        self.assertIn("HOST_FILESYSTEM_MISMATCH", report["correlations"][0]["finding_codes"])

    def test_host_identity_must_be_explicitly_mapped_to_node_name(self):
        report = self.evaluate(row=mapping_fixture(host_node_identity="different-host"))
        self.assertIn("HOST_NODE_IDENTITY_MISMATCH", report["correlations"][0]["finding_codes"])

    def test_node_identity_reference_is_required(self):
        report = self.evaluate(row=mapping_fixture(node_identity_evidence_ref=""))
        self.assertIn("NODE_IDENTITY_EVIDENCE_INCOMPLETE", report["correlations"][0]["finding_codes"])

    def test_node_identity_method_must_be_supported(self):
        report = self.evaluate(row=mapping_fixture(node_identity_method="GUESS"))
        self.assertIn("NODE_IDENTITY_EVIDENCE_INCOMPLETE", report["correlations"][0]["finding_codes"])

    def test_mount_mapping_reference_is_required(self):
        report = self.evaluate(row=mapping_fixture(mount_mapping_evidence_ref=""))
        self.assertIn("HOST_MOUNT_MAPPING_EVIDENCE_INCOMPLETE", report["correlations"][0]["finding_codes"])

    def test_mount_mapping_method_must_be_supported(self):
        report = self.evaluate(row=mapping_fixture(mount_mapping_method="STRING_PATH_COMPARISON"))
        self.assertIn("HOST_MOUNT_MAPPING_EVIDENCE_INCOMPLETE", report["correlations"][0]["finding_codes"])

    def test_report_time_skew_is_flagged(self):
        host = host_fixture()
        host["collected_at_utc"] = iso(80)
        report = self.evaluate(host=host, max_evidence_skew_hours=24)
        self.assertFalse(report["correlation_policy"]["report_time_within_window"])
        self.assertIn("REPORT_TIME_SKEW_EXCEEDED", [item["code"] for item in report["findings"]])

    def test_mapping_time_skew_is_flagged(self):
        report = self.evaluate(row=mapping_fixture(observed_at_utc=iso(80)), max_evidence_skew_hours=24)
        self.assertIn("MAPPING_TIME_SKEW_EXCEEDED", report["correlations"][0]["finding_codes"])

    def test_naive_timestamp_is_not_accepted(self):
        report = self.evaluate(row=mapping_fixture(observed_at_utc="2026-12-09T10:00:00"))
        self.assertIn("MAPPING_TIMESTAMP_UNASSESSABLE", report["correlations"][0]["finding_codes"])

    def test_duplicate_mapping_ids_are_rejected(self):
        row = mapping_fixture()
        report = self.evaluate(mappings=[row, dict(row)])
        self.assertEqual(report["summary"]["matched_recorded_evidence_count"], 0)
        self.assertIn("MAPPING_ID_DUPLICATE", report["correlations"][0]["finding_codes"])

    def test_input_report_contract_is_enforced(self):
        host = host_fixture()
        host["task_id"] = "other"
        with self.assertRaises(ValueError):
            validate_input_reports(host, csi_fixture())

    def test_production_authorization_is_never_granted(self):
        csi = csi_fixture()
        csi["production_release_authorized"] = True
        with self.assertRaises(ValueError):
            validate_input_reports(host_fixture(), csi)

    def test_csv_template_header_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mapping.csv"
            with path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=REQUIRED_MAPPING_FIELDS)
                writer.writeheader()
                writer.writerow(mapping_fixture())
            self.assertEqual(read_mapping_csv(path)[0]["mapping_id"], "MAP-001")

    def test_csv_missing_column_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mapping.csv"
            path.write_text("mapping_id,cluster_id\nMAP-1,cluster-a\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing required columns"):
                read_mapping_csv(path)

    def test_output_report_is_exclusive_and_json_serializable(self):
        report = self.evaluate()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            write_report(report, path)
            self.assertEqual(json.loads(path.read_text())["decision"],
                             "CORRELATION_ONLY_NO_READINESS_VERDICT")
            with self.assertRaises(FileExistsError):
                write_report(report, path)


if __name__ == "__main__":
    unittest.main()
