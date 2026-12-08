from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from audit_robot_ot_csi_inventory import _load_items, build_inventory, write_report


def obj(kind, name, namespace=None, spec=None, status=None):
    meta = {"name": name}
    if namespace:
        meta["namespace"] = namespace
    if kind == "Pod":
        meta["uid"] = f"uid-{name}"
    result = {"apiVersion": "v1", "kind": kind, "metadata": meta}
    if spec is not None:
        result["spec"] = spec
    if status is not None:
        result["status"] = status
    return result


def fixtures():
    pvc = obj("PersistentVolumeClaim", "otel-data", "ot", {
        "volumeName": "pv-otel", "storageClassName": "fast-csi",
        "accessModes": ["ReadWriteOnce"], "resources": {"requests": {"storage": "20Gi"}},
    }, {"phase": "Bound", "capacity": {"storage": "20Gi"}})
    pv = obj("PersistentVolume", "pv-otel", spec={
        "storageClassName": "fast-csi", "persistentVolumeReclaimPolicy": "Retain",
        "accessModes": ["ReadWriteOnce"], "capacity": {"storage": "20Gi"},
        "csi": {
            "driver": "storage.example.csi", "volumeHandle": "backend-secret-id-123",
            "fsType": "ext4", "volumeAttributes": {"pool": "robot", "tier": "gold"},
            "nodeStageSecretRef": {"name": "csi-secret", "namespace": "system"},
        },
        "claimRef": {"namespace": "ot", "name": "otel-data"},
    }, status={"phase": "Bound"})
    # StorageClass fields are top-level in the Kubernetes API, not nested in spec.
    sc = obj("StorageClass", "fast-csi")
    sc.update({
        "provisioner": "storage.example.csi", "reclaimPolicy": "Retain",
        "volumeBindingMode": "WaitForFirstConsumer", "allowVolumeExpansion": True,
        "mountOptions": ["noatime", "password=do-not-leak"],
        "parameters": {"pool": "robot", "secretKey": "abc"},
    })
    driver = obj("CSIDriver", "storage.example.csi", spec={
        "attachRequired": True, "podInfoOnMount": False, "fsGroupPolicy": "File",
        "volumeLifecycleModes": ["Persistent"], "storageCapacity": True,
    })
    node = obj("CSINode", "worker-a", spec={
        "drivers": [{"name": "storage.example.csi", "nodeID": "sensitive-node-id",
                     "topologyKeys": ["topology.kubernetes.io/zone"]}]
    })
    pod = obj("Pod", "collector-0", "ot", {
        "nodeName": "worker-a",
        "volumes": [{"name": "data", "persistentVolumeClaim": {"claimName": "otel-data"}}],
        "containers": [{
            "name": "collector", "image": "registry.example/otel-collector:v0.166.0",
            "volumeMounts": [{"name": "data", "mountPath": "/var/lib/otelcol", "readOnly": False}],
            "env": [{"name": "SENSITIVE", "value": "not-exported"}],
        }],
    }, {"phase": "Running"})
    # VolumeSnapshotClass fields are top-level in the Kubernetes API.
    snapshot_class = obj("VolumeSnapshotClass", "fast-csi-snap")
    snapshot_class.update({
        "driver": "storage.example.csi", "deletionPolicy": "Retain",
        "parameters": {"snapshotType": "crash", "secret": "never-export"},
    })
    snapshot = obj("VolumeSnapshot", "snap-01", "ot", {
        "volumeSnapshotClassName": "fast-csi-snap",
        "source": {"persistentVolumeClaimName": "otel-data"},
    }, {"readyToUse": True, "boundVolumeSnapshotContentName": "snapcontent-01",
        "restoreSize": "20Gi"})
    content = obj("VolumeSnapshotContent", "snapcontent-01", spec={
        "driver": "storage.example.csi", "deletionPolicy": "Retain",
        "source": {"volumeHandle": "backend-secret-id-123"},
        "sourceVolumeMode": "Filesystem", "volumeSnapshotClassName": "fast-csi-snap",
        "volumeSnapshotRef": {"name": "snap-01", "namespace": "ot"},
    }, status={"snapshotHandle": "snapshot-secret-id-456", "readyToUse": True})
    crds = [
        obj("CustomResourceDefinition", "volumesnapshots.snapshot.storage.k8s.io", spec={
            "group": "snapshot.storage.k8s.io",
            "names": {"kind": "VolumeSnapshot", "plural": "volumesnapshots"},
            "versions": [{"name": "v1", "served": True, "storage": True}],
        }),
        obj("CustomResourceDefinition", "volumegroupsnapshots.groupsnapshot.storage.k8s.io", spec={
            "group": "groupsnapshot.storage.k8s.io",
            "names": {"kind": "VolumeGroupSnapshot", "plural": "volumegroupsnapshots"},
            "versions": [{"name": "v1beta1", "served": True, "storage": True}],
        }),
    ]
    return {
        "pvcs": [pvc], "pvs": [pv], "storage_classes": [sc], "csi_drivers": [driver],
        "csi_nodes": [node], "pods": [pod], "volume_snapshots": [snapshot],
        "volume_snapshot_contents": [content], "volume_snapshot_classes": [snapshot_class],
        "crds": crds, "volume_group_snapshots": [],
        "volume_group_snapshot_contents": [], "volume_group_snapshot_classes": [],
    }


class CSIInventoryTests(unittest.TestCase):
    def test_maps_pvc_pv_storageclass_driver_and_pod_mount(self):
        report = build_inventory(**fixtures(), cluster_id="staging-a")
        self.assertEqual(report["decision"], "INVENTORY_ONLY_NO_READINESS_VERDICT")
        self.assertFalse(report["production_release_authorized"])
        record = report["pvcs"][0]
        self.assertEqual(record["volume_name"], "pv-otel")
        self.assertEqual(record["storage_class"]["provisioner"], "storage.example.csi")
        self.assertEqual(record["csi"]["driver"], "storage.example.csi")
        self.assertEqual(record["storage_class"]["reclaim_policy"], "Retain")
        self.assertEqual(record["pod_mounts"][0]["volume_mounts"][0]["mount_path"], "/var/lib/otelcol")
        self.assertEqual(record["pod_mounts"][0]["pod_uid"], "uid-collector-0")
        self.assertEqual(record["pod_mounts"][0]["volume_mounts"][0]["mount_propagation"], "None")
        self.assertIn("worker-a", record["scheduled_nodes"])

    def test_claimref_mapping_when_volume_name_is_empty(self):
        data = fixtures()
        data["pvcs"][0]["spec"].pop("volumeName")
        report = build_inventory(**data)
        self.assertEqual(report["pvcs"][0]["volume_name"], "pv-otel")

    def test_flags_unbound_pvc(self):
        data = fixtures()
        data["pvcs"][0]["status"]["phase"] = "Pending"
        data["pvcs"][0]["spec"].pop("volumeName")
        report = build_inventory(**data)
        self.assertIn("PVC_NOT_BOUND", {row["code"] for row in report["findings"]})

    def test_flags_missing_pv_for_bound_claim(self):
        data = fixtures()
        data["pvs"] = []
        report = build_inventory(**data)
        self.assertIn("PVC_BOUND_PV_NOT_IN_EXPORT", {row["code"] for row in report["findings"]})

    def test_flags_storageclass_and_driver_mismatch(self):
        data = fixtures()
        data["storage_classes"][0]["provisioner"] = "other.csi"
        report = build_inventory(**data)
        self.assertIn("PV_CSI_DRIVER_STORAGECLASS_PROVISIONER_MISMATCH",
                      {row["code"] for row in report["findings"]})

    def test_flags_csi_driver_missing_from_node_registration(self):
        data = fixtures()
        data["csi_nodes"][0]["spec"]["drivers"] = []
        report = build_inventory(**data)
        self.assertIn("CSI_DRIVER_NOT_REGISTERED_ON_POD_NODE",
                      {row["code"] for row in report["findings"]})

    def test_backend_handles_node_ids_and_parameter_values_are_redacted(self):
        data = fixtures()
        report = build_inventory(**data)
        rendered = json.dumps(report)
        for secret_like in ("backend-secret-id-123", "snapshot-secret-id-456",
                            "sensitive-node-id", "never-export", "do-not-leak", "not-exported"):
            self.assertNotIn(secret_like, rendered)
        digest = hashlib.sha256(b"backend-secret-id-123").hexdigest()
        self.assertEqual(report["pvcs"][0]["csi"]["volume_handle_sha256"], digest)

    def test_ready_to_use_is_not_application_consistency_proof(self):
        report = build_inventory(**fixtures())
        snapshot = report["volume_snapshots"][0]
        self.assertTrue(snapshot["ready_to_use"])
        self.assertIn("UNKNOWN", snapshot["consistency_class"])
        self.assertIn("SNAPSHOT_READY_TO_USE_NOT_APP_CONSISTENCY_PROOF",
                      {row["code"] for row in report["findings"]})

    def test_group_snapshot_crd_does_not_prove_driver_capability(self):
        report = build_inventory(**fixtures())
        self.assertTrue(report["snapshot_api"]["group_snapshot_crd_names"])
        self.assertIn("NOT_PROVEN", report["snapshot_api"]["volume_group_snapshot_capability"])

    def test_namespace_and_pvc_filtering(self):
        data = fixtures()
        other = obj("PersistentVolumeClaim", "other", "other-ns",
                    {"storageClassName": "fast-csi"}, {"phase": "Pending"})
        data["pvcs"].append(other)
        report = build_inventory(**data, namespace="ot", pvc_name="otel-data")
        self.assertEqual(len(report["pvcs"]), 1)
        self.assertEqual(len(report["volume_snapshots"]), 1)

    def test_pod_sidecar_versions_are_extracted_without_registry_path(self):
        data = fixtures()
        data["pods"].append(obj("Pod", "snapshotter-0", "kube-system", {
            "containers": [{"name": "snapshotter",
                            "image": "registry.private.local/vendor/csi-snapshotter:v8.2.0@sha256:abc"}]
        }, {"phase": "Running"}))
        report = build_inventory(**data)
        entry = report["snapshot_api"]["snapshotter_sidecar_images"][0]
        self.assertEqual(entry["component"], "csi-snapshotter")
        self.assertEqual(entry["version_tag"], "v8.2.0")
        self.assertTrue(entry["digest_pinned"])
        self.assertNotIn("registry.private.local", json.dumps(report))

    def test_optional_missing_export_differs_from_empty_export(self):
        with tempfile.TemporaryDirectory() as root:
            missing = Path(root) / "missing.json"
            _, missing_manifest = _load_items(missing, "VolumeSnapshot", required=False)
            empty = Path(root) / "empty.json"
            empty.write_text(json.dumps({"kind": "VolumeSnapshotList", "items": []}), encoding="utf-8")
            _, empty_manifest = _load_items(empty, "VolumeSnapshot", required=False)
            self.assertEqual(missing_manifest["state"], "NOT_PROVIDED")
            self.assertEqual(empty_manifest["state"], "PROVIDED")

    def test_rejects_wrong_resource_kind(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "wrong.json"
            path.write_text(json.dumps({"kind": "Secret", "metadata": {"name": "x"}}), encoding="utf-8")
            with self.assertRaises(ValueError):
                _load_items(path, "PersistentVolumeClaim", required=True)

    def test_report_is_exclusive_and_private(self):
        with tempfile.TemporaryDirectory() as root:
            output = Path(root) / "report.json"
            write_report({"decision": "INVENTORY_ONLY_NO_READINESS_VERDICT"}, output)
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                write_report({"replace": True}, output)

    def test_sensitive_parameter_key_names_are_redacted(self):
        data = fixtures()
        data["storage_classes"][0]["parameters"]["csi.storage.k8s.io/controller-publish-secret-name"] = "secret-name"
        report = build_inventory(**data)
        serialized = json.dumps(report)
        self.assertNotIn("controller-publish-secret-name", serialized)
        self.assertIn("<sensitive-key-redacted>", report["pvcs"][0]["storage_class"]["parameter_keys"])

    def test_explicitly_supplied_missing_optional_file_is_an_error(self):
        with tempfile.TemporaryDirectory() as root:
            missing = Path(root) / "missing.json"
            with self.assertRaises(ValueError):
                _load_items(missing, "VolumeSnapshot", required=True)

    def test_export_manifest_has_hash_and_stat_metadata(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "pvc.json"
            raw = json.dumps({"kind": "PersistentVolumeClaimList", "metadata": {"resourceVersion": "rv-124"}, "items": []})
            path.write_text(raw, encoding="utf-8")
            _, info = _load_items(path, "PersistentVolumeClaim", required=True)
            self.assertEqual(info["sha256"], hashlib.sha256(raw.encode("utf-8")).hexdigest())
            self.assertEqual(info["size_bytes"], len(raw.encode("utf-8")))
            self.assertEqual(info["resource_version"], "rv-124")
            self.assertTrue(info["modified_at_utc"].endswith("+00:00"))


if __name__ == "__main__":
    unittest.main()
