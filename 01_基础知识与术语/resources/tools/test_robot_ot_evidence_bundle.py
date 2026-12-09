from __future__ import annotations

import csv
import hashlib
import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

from robot_ot_evidence_bundle import BundleError, build_bundle, verify_bundle


def write_json(path: Path, value: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True), encoding="utf-8")
    return path


class EvidenceBundleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.host = write_json(self.source / "host.json", {
            "schema_version": "1.0", "task_id": "56.175",
            "evidence_class": "READ_ONLY_HOST_OBSERVATION",
            "collected_at_utc": "2026-12-09T00:00:00Z",
            "profile_id": "host-A", "scope": {"network_calls": 0},
        })
        self.csi = write_json(self.source / "csi.json", {
            "schema_version": "1.0", "task_id": "56.176",
            "evidence_class": "OFFLINE_READ_ONLY_INVENTORY",
            "decision": "INVENTORY_ONLY_NO_READINESS_VERDICT",
            "production_release_authorized": False,
            "collected_at_utc": "2026-12-09T00:01:00Z", "cluster_id": "cluster-A",
        })
        self.node = write_json(self.source / "node.json", {
            "schema_version": "1.0", "task_id": "56.178",
            "evidence_class": "READ_ONLY_NODE_AND_PROCESS_MOUNT_OBSERVATION",
            "decision": "NODE_VIEW_CAPTURE_ONLY_NO_READINESS_VERDICT",
            "production_release_authorized": False,
            "collected_at_utc": "2026-12-09T00:02:00Z",
        })
        self.mapping = self.source / "mapping.csv"
        self.mapping.write_text("mapping_id,pod_uid\nmap-1,pod-uid-1\n", encoding="utf-8")
        self.hashes = {
            "host_report": hashlib.sha256(self.host.read_bytes()).hexdigest(),
            "csi_report": hashlib.sha256(self.csi.read_bytes()).hexdigest(),
            "node_report": hashlib.sha256(self.node.read_bytes()).hexdigest(),
            "mapping_csv": hashlib.sha256(self.mapping.read_bytes()).hexdigest(),
        }
        self.correlation = write_json(self.source / "correlation.json", {
            "schema_version": "1.0", "task_id": "56.179",
            "evidence_class": "OFFLINE_FOUR_LAYER_CROSS_LAYER_CORRELATION",
            "decision": "CORRELATION_ONLY_NO_READINESS_VERDICT",
            "production_release_authorized": False,
            "generated_at_utc": "2026-12-09T00:03:00Z",
            "source_reports": {
                "host_task_id": "56.175", "host_evidence_class": "READ_ONLY_HOST_OBSERVATION",
                "host_collected_at_utc": "2026-12-09T00:00:00Z",
                "csi_task_id": "56.176", "csi_collected_at_utc": "2026-12-09T00:01:00Z",
                "node_task_id": "56.178", "node_collected_at_utc": "2026-12-09T00:02:00Z",
                "node_report_sha256": self.hashes["node_report"],
            },
            "input_files": {key: {"sha256": value} for key, value in self.hashes.items()},
            "correlation_policy": {"container_mount_path_is_host_path": False},
        })
        self.output = self.root / "bundle"

    def tearDown(self) -> None:
        self.temp.cleanup()

    def args(self, **overrides) -> Namespace:
        values = {
            "bundle_id": "bundle-001", "case_id": "case-001",
            "host_report": self.host, "csi_report": self.csi,
            "node_report": self.node, "mapping_csv": self.mapping,
            "correlation_report": self.correlation,
            "attachment_index": None, "output_dir": self.output,
            "max_file_bytes": 1024 * 1024, "max_total_bytes": 2 * 1024 * 1024,
        }
        values.update(overrides)
        return Namespace(**values)

    def test_build_and_verify(self) -> None:
        built = build_bundle(self.args())
        self.assertTrue(built["ok"])
        self.assertEqual(built["artifact_count"], 6)
        verified = verify_bundle(self.output)
        self.assertTrue(verified["ok"])
        self.assertEqual(verified["signature_status"], "UNSIGNED")
        self.assertFalse(verified["production_release_authorized"])

    def test_rejects_correlation_node_hash_mismatch(self) -> None:
        data = json.loads(self.correlation.read_text(encoding="utf-8"))
        data["source_reports"]["node_report_sha256"] = "0" * 64
        write_json(self.correlation, data)
        with self.assertRaisesRegex(BundleError, "node SHA-256"):
            build_bundle(self.args())
        self.assertFalse(self.output.exists())

    def test_rejects_mapping_hash_mismatch(self) -> None:
        self.mapping.write_text("changed\n", encoding="utf-8")
        with self.assertRaisesRegex(BundleError, "mapping_csv SHA-256"):
            build_bundle(self.args())

    def test_refuses_existing_output_directory(self) -> None:
        self.output.mkdir()
        with self.assertRaisesRegex(BundleError, "must not already exist"):
            build_bundle(self.args())

    def test_rejects_symlink_source(self) -> None:
        link = self.source / "host-link.json"
        link.symlink_to(self.host)
        with self.assertRaisesRegex(BundleError, "must not be a symlink"):
            build_bundle(self.args(host_report=link))

    def test_rejects_report_decision_that_claims_readiness(self) -> None:
        data = json.loads(self.csi.read_text(encoding="utf-8"))
        data["decision"] = "READY"
        write_json(self.csi, data)
        self.hashes["csi_report"] = hashlib.sha256(self.csi.read_bytes()).hexdigest()
        corr = json.loads(self.correlation.read_text(encoding="utf-8"))
        corr["input_files"]["csi_report"]["sha256"] = self.hashes["csi_report"]
        write_json(self.correlation, corr)
        with self.assertRaisesRegex(BundleError, "decision"):
            build_bundle(self.args())

    def test_rejects_bundle_path_traversal(self) -> None:
        index = self.source / "attachments.csv"
        with index.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=[
                "evidence_id", "role", "source_path", "bundle_path", "classification",
                "collected_at_utc", "owner", "reviewer", "description",
            ])
            writer.writeheader()
            writer.writerow({"evidence_id": "att-1", "role": "trace", "source_path": "extra.txt",
                             "bundle_path": "../escape.txt", "classification": "INTERNAL"})
        (self.source / "extra.txt").write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(BundleError, "unsafe bundle_path"):
            build_bundle(self.args(attachment_index=index))

    def test_includes_attachment_index_metadata(self) -> None:
        extra = self.source / "packet.log"
        extra.write_text("evidence-data\n", encoding="utf-8")
        index = self.source / "attachments.csv"
        with index.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=[
                "evidence_id", "role", "source_path", "bundle_path", "classification",
                "collected_at_utc", "owner", "reviewer", "description",
            ])
            writer.writeheader()
            writer.writerow({"evidence_id": "att-1", "role": "system-log", "source_path": "packet.log",
                             "bundle_path": "attachments/packet.log", "classification": "CONFIDENTIAL",
                             "collected_at_utc": "2026-12-09T00:00:00Z", "owner": "ops",
                             "reviewer": "qa", "description": "Example log"})
        built = build_bundle(self.args(attachment_index=index))
        self.assertEqual(built["artifact_count"], 7)
        result = verify_bundle(self.output)
        self.assertEqual(result["artifact_count"], 7)

    def test_detects_artifact_tampering(self) -> None:
        build_bundle(self.args())
        target = self.output / "reports" / "host-inventory.json"
        target.write_text("tampered", encoding="utf-8")
        with self.assertRaisesRegex(BundleError, "integrity mismatch"):
            verify_bundle(self.output)

    def test_detects_unlisted_file(self) -> None:
        build_bundle(self.args())
        (self.output / "unlisted.txt").write_text("extra", encoding="utf-8")
        with self.assertRaisesRegex(BundleError, "inventory mismatch"):
            verify_bundle(self.output)

    def test_detects_manifest_or_sidecar_tampering(self) -> None:
        build_bundle(self.args())
        with (self.output / "manifest.json").open("ab") as stream:
            stream.write(b" ")
        with self.assertRaisesRegex(BundleError, "does not match"):
            verify_bundle(self.output)

    def test_enforces_per_file_size_limit(self) -> None:
        with self.assertRaisesRegex(BundleError, "max_file_bytes"):
            build_bundle(self.args(max_file_bytes=8))
        self.assertFalse(self.output.exists())

    def test_enforces_total_size_limit(self) -> None:
        with self.assertRaisesRegex(BundleError, "max_total_bytes"):
            build_bundle(self.args(max_total_bytes=32))
        self.assertFalse(self.output.exists())

    def test_rejects_invalid_attachment_classification(self) -> None:
        index = self.source / "attachments.csv"
        with index.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=[
                "evidence_id", "role", "source_path", "bundle_path", "classification",
                "collected_at_utc", "owner", "reviewer", "description",
            ])
            writer.writeheader()
            writer.writerow({"evidence_id": "att-1", "role": "trace", "source_path": "extra.txt",
                             "bundle_path": "attachments/extra.txt", "classification": "SECRET"})
        (self.source / "extra.txt").write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(BundleError, "unsupported classification"):
            build_bundle(self.args(attachment_index=index))

    def test_verifier_rejects_symlinked_bundle_root(self) -> None:
        build_bundle(self.args())
        link = self.root / "bundle-link"
        link.symlink_to(self.output, target_is_directory=True)
        with self.assertRaisesRegex(BundleError, "must not be a symlink"):
            verify_bundle(link)

    def test_rejects_duplicate_json_keys_in_input_report(self) -> None:
        self.host.write_text('{"schema_version":"1.0","task_id":"56.175","task_id":"56.176"}', encoding="utf-8")
        with self.assertRaisesRegex(BundleError, "duplicate JSON"):
            build_bundle(self.args())


if __name__ == "__main__":
    unittest.main(verbosity=2)
