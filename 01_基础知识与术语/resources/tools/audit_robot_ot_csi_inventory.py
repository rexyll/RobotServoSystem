#!/usr/bin/env python3
"""Build a sanitized CSI/PVC/VolumeSnapshot inventory from offline kubectl JSON exports.

This adapter never starts kubectl, contacts an API server, mutates a cluster,
or reads Kubernetes Secret objects. It reads exported JSON files only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

REQUIRED_INPUTS = {
    "pvcs": "PersistentVolumeClaim",
    "pvs": "PersistentVolume",
    "storage_classes": "StorageClass",
    "csi_drivers": "CSIDriver",
    "csi_nodes": "CSINode",
}
OPTIONAL_INPUTS = {
    "pods": "Pod",
    "volume_snapshots": "VolumeSnapshot",
    "volume_snapshot_contents": "VolumeSnapshotContent",
    "volume_snapshot_classes": "VolumeSnapshotClass",
    "volume_group_snapshots": "VolumeGroupSnapshot",
    "volume_group_snapshot_contents": "VolumeGroupSnapshotContent",
    "volume_group_snapshot_classes": "VolumeGroupSnapshotClass",
    "crds": "CustomResourceDefinition",
}
SENSITIVE_KEY = re.compile(
    r"(secret|password|passwd|token|credential|private.?key|access.?key|client.?key|"
    r"connection.?string|sas.?token|username|user.?data)", re.IGNORECASE
)


def sha256_text(value: Any) -> str | None:
    if value is None or value == "":
        return None
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def _metadata(item: dict[str, Any]) -> dict[str, Any]:
    value = item.get("metadata") or {}
    return value if isinstance(value, dict) else {}


def _name(item: dict[str, Any]) -> str:
    return str(_metadata(item).get("name") or "")


def _namespace(item: dict[str, Any]) -> str:
    return str(_metadata(item).get("namespace") or "")


def _spec(item: dict[str, Any]) -> dict[str, Any]:
    value = item.get("spec") or {}
    return value if isinstance(value, dict) else {}


def _status(item: dict[str, Any]) -> dict[str, Any]:
    value = item.get("status") or {}
    return value if isinstance(value, dict) else {}


def _capacity(value: Any) -> str | None:
    if not isinstance(value, dict) or value.get("storage") is None:
        return None
    return str(value["storage"])


def _safe_mount_options(value: Any) -> list[str]:
    result = []
    for option in value or []:
        text = str(option)
        if "=" in text:
            key, _ = text.split("=", 1)
            if SENSITIVE_KEY.search(key):
                result.append(key + "=<redacted>")
                continue
        result.append(text)
    return result


def _parameter_summary(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {"keys": [], "values_redacted": False}
    keys = []
    for key in sorted((str(item) for item in value)):
        keys.append("<sensitive-key-redacted>" if SENSITIVE_KEY.search(key) else key)
    return {"keys": keys, "values_redacted": bool(value)}


def _load_items(path: Path, expected_kind: str, *, required: bool) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not path.exists():
        if required:
            raise ValueError(f"required export is missing: {path}")
        return [], {"state": "NOT_PROVIDED", "path": str(path), "count": 0}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read JSON export {path}: {exc}") from exc

    if isinstance(raw, list):
        items, observed_kind = raw, "JSON_ARRAY"
    elif isinstance(raw, dict) and isinstance(raw.get("items"), list):
        items, observed_kind = raw["items"], str(raw.get("kind") or "LIST")
    elif isinstance(raw, dict) and raw.get("kind") == expected_kind:
        items, observed_kind = [raw], expected_kind
    else:
        raise ValueError(f"{path}: expected Kubernetes {expected_kind} or a List with items")
    valid = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"{path}: item {index} is not an object")
        kind = str(item.get("kind") or "")
        if kind and kind != expected_kind:
            raise ValueError(f"{path}: item {index} kind {kind!r} is not {expected_kind!r}")
        valid.append(item)
    try:
        raw_bytes = path.read_bytes()
        stat_result = path.stat()
    except OSError as exc:
        raise ValueError(f"cannot fingerprint JSON export {path}: {exc}") from exc
    list_metadata = raw.get("metadata") if isinstance(raw, dict) else {}
    list_metadata = list_metadata if isinstance(list_metadata, dict) else {}
    return valid, {
        "state": "PROVIDED", "path": str(path), "kind": observed_kind, "count": len(valid),
        "resource_version": list_metadata.get("resourceVersion"),
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "size_bytes": len(raw_bytes),
        "modified_at_utc": dt.datetime.fromtimestamp(stat_result.st_mtime, dt.timezone.utc).isoformat(),
    }


def _filter_namespace(items: list[dict[str, Any]], namespace: str | None) -> list[dict[str, Any]]:
    return [item for item in items if not namespace or _namespace(item) == namespace]


def _crd_record(item: dict[str, Any]) -> dict[str, Any]:
    spec = _spec(item)
    names = spec.get("names") or {}
    versions = []
    for version in spec.get("versions") or []:
        if isinstance(version, dict):
            versions.append({
                "name": version.get("name"),
                "served": bool(version.get("served")),
                "storage": bool(version.get("storage")),
            })
    return {
        "name": _name(item),
        "group": spec.get("group"),
        "kind": names.get("kind"),
        "plural": names.get("plural"),
        "versions": versions,
    }


def _pod_mounts(pods: list[dict[str, Any]], namespace: str, claim_name: str) -> list[dict[str, Any]]:
    matches = []
    for pod in pods:
        if _namespace(pod) != namespace:
            continue
        spec = _spec(pod)
        matching_volumes = {
            str(volume.get("name") or "")
            for volume in (spec.get("volumes") or [])
            if str(((volume.get("persistentVolumeClaim") or {}).get("claimName") or "")) == claim_name
        }
        if not matching_volumes:
            continue
        mounts = []
        for group in ("initContainers", "containers", "ephemeralContainers"):
            for container in spec.get(group) or []:
                for mount in container.get("volumeMounts") or []:
                    if mount.get("name") in matching_volumes:
                        mounts.append({
                            "container_name": container.get("name"),
                            "container_group": group,
                            "volume_name": mount.get("name"),
                            "mount_path": mount.get("mountPath"),
                            "read_only": bool(mount.get("readOnly", False)),
                            "sub_path_present": bool(mount.get("subPath") or mount.get("subPathExpr")),
                            "mount_propagation": mount.get("mountPropagation") or "None",
                        })
        matches.append({
            "pod_name": _name(pod),
            "pod_uid": _metadata(pod).get("uid"),
            "namespace": namespace,
            "node_name": spec.get("nodeName"),
            "phase": _status(pod).get("phase"),
            "volume_mounts": mounts,
        })
    return matches


def _sidecar_images(pods: list[dict[str, Any]]) -> list[dict[str, Any]]:
    wanted = (
        "csi-snapshotter", "snapshot-controller", "snapshot-validation-webhook",
        "csi-provisioner", "csi-attacher", "csi-resizer",
    )
    found = {}
    for pod in pods:
        for group in ("initContainers", "containers"):
            for container in _spec(pod).get(group) or []:
                image = str(container.get("image") or "")
                base = image.rsplit("/", 1)[-1]
                before_digest = image.split("@", 1)[0]
                basename_with_tag = before_digest.rsplit("/", 1)[-1]
                basename, separator, tag = basename_with_tag.partition(":")
                if not any(term in basename for term in wanted):
                    continue
                record = {
                    "component": basename,
                    "version_tag": tag if separator else None,
                    "digest_pinned": "@" in image,
                    "namespace": _namespace(pod),
                    "pod_name": _name(pod),
                    "container_name": container.get("name"),
                }
                found[json.dumps(record, sort_keys=True)] = record
    return sorted(found.values(), key=lambda row: (row["component"], row["namespace"], row["pod_name"]))


def build_inventory(
    *,
    pvcs: list[dict[str, Any]],
    pvs: list[dict[str, Any]],
    storage_classes: list[dict[str, Any]],
    csi_drivers: list[dict[str, Any]],
    csi_nodes: list[dict[str, Any]],
    pods: list[dict[str, Any]] | None = None,
    volume_snapshots: list[dict[str, Any]] | None = None,
    volume_snapshot_contents: list[dict[str, Any]] | None = None,
    volume_snapshot_classes: list[dict[str, Any]] | None = None,
    volume_group_snapshots: list[dict[str, Any]] | None = None,
    volume_group_snapshot_contents: list[dict[str, Any]] | None = None,
    volume_group_snapshot_classes: list[dict[str, Any]] | None = None,
    crds: list[dict[str, Any]] | None = None,
    cluster_id: str = "UNASSIGNED",
    namespace: str | None = None,
    pvc_name: str | None = None,
    export_manifest: dict[str, Any] | None = None,
) -> dict[str, Any]:
    pods = pods or []
    snapshots = _filter_namespace(volume_snapshots or [], namespace)
    snapshots = [
        item for item in snapshots
        if not pvc_name or ((_spec(item).get("source") or {}).get("persistentVolumeClaimName") == pvc_name)
    ]
    selected_pvcs = _filter_namespace(pvcs, namespace)
    if pvc_name:
        selected_pvcs = [item for item in selected_pvcs if _name(item) == pvc_name]

    pv_by_name = {_name(item): item for item in pvs if _name(item)}
    sc_by_name = {_name(item): item for item in storage_classes if _name(item)}
    driver_by_name = {_name(item): item for item in csi_drivers if _name(item)}
    content_by_name = {_name(item): item for item in (volume_snapshot_contents or []) if _name(item)}
    snapshot_class_by_name = {_name(item): item for item in (volume_snapshot_classes or []) if _name(item)}

    node_driver_names: dict[str, set[str]] = {}
    node_records = []
    for node in csi_nodes:
        node_name = _name(node)
        names = {
            str(driver.get("name") or "")
            for driver in (_spec(node).get("drivers") or [])
            if driver.get("name")
        }
        node_driver_names[node_name] = names
        node_records.append({"node_name": node_name, "driver_names": sorted(names), "driver_count": len(names)})

    findings: list[dict[str, str]] = []

    def finding(code: str, severity: str, message: str) -> None:
        findings.append({"code": code, "severity": severity, "message": message})

    pvc_records = []
    for pvc in sorted(selected_pvcs, key=lambda row: (_namespace(row), _name(row))):
        spec, status = _spec(pvc), _status(pvc)
        claim_ns, claim_name = _namespace(pvc), _name(pvc)
        pv_name = str(spec.get("volumeName") or "")
        pv = pv_by_name.get(pv_name) if pv_name else None
        if pv is None:
            candidates = [
                item for item in pvs
                if ((_spec(item).get("claimRef") or {}).get("namespace") == claim_ns
                    and (_spec(item).get("claimRef") or {}).get("name") == claim_name)
            ]
            if len(candidates) == 1:
                pv, pv_name = candidates[0], _name(candidates[0])
            elif len(candidates) > 1:
                finding("PVC_MULTIPLE_PV_CLAIMREF_MATCHES", "HIGH",
                        f"PVC {claim_ns}/{claim_name} matches multiple PV claimRefs")
        if status.get("phase") == "Bound" and pv is None:
            finding("PVC_BOUND_PV_NOT_IN_EXPORT", "HIGH",
                    f"PVC {claim_ns}/{claim_name} is Bound but its PV is absent from the supplied export")
        if status.get("phase") != "Bound":
            finding("PVC_NOT_BOUND", "MEDIUM",
                    f"PVC {claim_ns}/{claim_name} phase is {status.get('phase') or 'UNKNOWN'}")

        pv_spec = _spec(pv) if pv else {}
        pv_status = _status(pv) if pv else {}
        csi = pv_spec.get("csi") or {}
        csi_driver = str(csi.get("driver") or "")
        sc_name = str(spec.get("storageClassName") or pv_spec.get("storageClassName") or "")
        sc_obj = sc_by_name.get(sc_name)
        # StorageClass is a cluster-scoped top-level API object; its fields are not nested in spec.
        sc_fields = sc_obj or {}
        if sc_name and sc_obj is None:
            finding("STORAGECLASS_NOT_IN_EXPORT", "MEDIUM",
                    f"PVC {claim_ns}/{claim_name} references StorageClass {sc_name} absent from the supplied export")
        provisioner = str(sc_fields.get("provisioner") or "")
        if csi_driver and provisioner and csi_driver != provisioner:
            finding("PV_CSI_DRIVER_STORAGECLASS_PROVISIONER_MISMATCH", "HIGH",
                    f"PV {pv_name}: CSI driver does not match StorageClass provisioner")
        driver_obj = driver_by_name.get(csi_driver) if csi_driver else None
        if csi_driver and driver_obj is None:
            finding("CSI_DRIVER_OBJECT_NOT_EXPORTED", "MEDIUM",
                    f"CSIDriver object for {csi_driver} is absent from the supplied export")

        pod_mounts = _pod_mounts(pods, claim_ns, claim_name)
        scheduled_nodes = sorted({row["node_name"] for row in pod_mounts if row.get("node_name")})
        for node_name in scheduled_nodes:
            if csi_driver and csi_driver not in node_driver_names.get(node_name, set()):
                finding("CSI_DRIVER_NOT_REGISTERED_ON_POD_NODE", "HIGH",
                        f"CSI driver {csi_driver} is not listed in exported CSINode {node_name}")

        source_types = sorted(key for key in (
            "csi", "nfs", "iscsi", "local", "hostPath", "fc", "awsElasticBlockStore",
            "azureDisk", "vsphereVolume", "rbd", "cephfs"
        ) if key in pv_spec)
        claim_ref = pv_spec.get("claimRef") or {}
        if pv and claim_ref and (
            claim_ref.get("namespace") != claim_ns or claim_ref.get("name") != claim_name
        ):
            finding("PV_CLAIMREF_MISMATCH", "HIGH",
                    f"PV {pv_name} claimRef does not match PVC {claim_ns}/{claim_name}")
        driver_spec = _spec(driver_obj) if driver_obj else {}
        params = _parameter_summary(sc_fields.get("parameters"))
        pv_records = {
            "namespace": claim_ns,
            "pvc_name": claim_name,
            "phase": status.get("phase"),
            "requested_capacity": _capacity((spec.get("resources") or {}).get("requests")),
            "reported_capacity": _capacity(status.get("capacity")),
            "access_modes": sorted(spec.get("accessModes") or []),
            "volume_mode": spec.get("volumeMode") or "Filesystem (Kubernetes default when omitted)",
            "storage_class_name": sc_name or None,
            "volume_name": pv_name or None,
            "pv_phase": pv_status.get("phase") if pv else None,
            "pv_reclaim_policy": pv_spec.get("persistentVolumeReclaimPolicy") if pv else None,
            "pv_access_modes": sorted(pv_spec.get("accessModes") or []) if pv else [],
            "pv_volume_mode": (pv_spec.get("volumeMode") or "Filesystem (Kubernetes default when omitted)") if pv else None,
            "pv_capacity": _capacity(pv_spec.get("capacity")) if pv else None,
            "persistent_volume_source_types": source_types,
            "csi": {
                "driver": csi_driver or None,
                "volume_handle_present": bool(csi.get("volumeHandle")),
                "volume_handle_sha256": sha256_text(csi.get("volumeHandle")),
                "fs_type": csi.get("fsType"),
                "volume_attribute_keys": sorted((csi.get("volumeAttributes") or {}).keys()),
                "controller_publish_secret_ref_present": bool(csi.get("controllerPublishSecretRef")),
                "node_stage_secret_ref_present": bool(csi.get("nodeStageSecretRef")),
                "node_publish_secret_ref_present": bool(csi.get("nodePublishSecretRef")),
            } if csi else None,
            "storage_class": {
                "name": sc_name,
                "provisioner": provisioner or None,
                "reclaim_policy": sc_fields.get("reclaimPolicy") or "Delete (Kubernetes default)",
                "volume_binding_mode": sc_fields.get("volumeBindingMode") or "Immediate (Kubernetes default)",
                "allow_volume_expansion": sc_fields.get("allowVolumeExpansion"),
                "mount_options": _safe_mount_options(sc_fields.get("mountOptions")),
                "parameter_keys": params["keys"],
                "parameter_values_redacted": params["values_redacted"],
            } if sc_obj else None,
            "csi_driver_object": {
                "attach_required": driver_spec.get("attachRequired"),
                "pod_info_on_mount": driver_spec.get("podInfoOnMount"),
                "fs_group_policy": driver_spec.get("fsGroupPolicy"),
                "volume_lifecycle_modes": sorted(driver_spec.get("volumeLifecycleModes") or []),
                "storage_capacity_advertised": driver_spec.get("storageCapacity"),
            } if csi_driver else None,
            "pod_mounts": pod_mounts,
            "scheduled_nodes": scheduled_nodes,
        }
        pvc_records.append(pv_records)

    snapshot_records = []
    for snapshot in sorted(snapshots, key=lambda row: (_namespace(row), _name(row))):
        spec, status = _spec(snapshot), _status(snapshot)
        source = spec.get("source") or {}
        content_name = str(status.get("boundVolumeSnapshotContentName") or "")
        content = content_by_name.get(content_name)
        content_spec = _spec(content) if content else {}
        content_status = _status(content) if content else {}
        class_name = str(spec.get("volumeSnapshotClassName") or "")
        # VolumeSnapshotClass, like StorageClass, stores driver/deletionPolicy/parameters at top level.
        class_obj = snapshot_class_by_name.get(class_name)
        class_fields = class_obj or {}
        if class_name and class_obj is None:
            finding("VOLUMESNAPSHOTCLASS_NOT_IN_EXPORT", "MEDIUM",
                    f"VolumeSnapshot {_namespace(snapshot)}/{_name(snapshot)} references VolumeSnapshotClass {class_name} absent from the supplied export")
        params = _parameter_summary(class_fields.get("parameters"))
        snapshot_records.append({
            "namespace": _namespace(snapshot),
            "snapshot_name": _name(snapshot),
            "source_pvc_name": source.get("persistentVolumeClaimName"),
            "volume_snapshot_class_name": class_name or None,
            "bound_content_name": content_name or None,
            "ready_to_use": status.get("readyToUse"),
            "restore_size": status.get("restoreSize"),
            "snapshot_content": {
                "driver": content_spec.get("driver"),
                "deletion_policy": content_spec.get("deletionPolicy"),
                "source_volume_mode": content_spec.get("sourceVolumeMode"),
                "source_volume_handle_sha256": sha256_text((content_spec.get("source") or {}).get("volumeHandle")),
                "snapshot_handle_sha256": sha256_text(
                    (content_spec.get("source") or {}).get("snapshotHandle") or content_status.get("snapshotHandle")
                ),
            } if content else None,
            "snapshot_class": {
                "driver": class_fields.get("driver"),
                "deletion_policy": class_fields.get("deletionPolicy"),
                "parameter_keys": params["keys"],
                "parameter_values_redacted": params["values_redacted"],
            } if class_obj else None,
            "consistency_class": "UNKNOWN_NOT_DERIVABLE_FROM_KUBERNETES_READY_TO_USE",
        })
        if status.get("readyToUse") is True:
            finding("SNAPSHOT_READY_TO_USE_NOT_APP_CONSISTENCY_PROOF", "INFO",
                    f"VolumeSnapshot {_namespace(snapshot)}/{_name(snapshot)} is readyToUse; application consistency requires separate evidence")
        if content_name and content is None:
            finding("VOLUMESNAPSHOTCONTENT_NOT_IN_EXPORT", "MEDIUM",
                    f"VolumeSnapshot {_namespace(snapshot)}/{_name(snapshot)} references content absent from supplied export")

    driver_records = []
    for driver in sorted(csi_drivers, key=_name):
        spec = _spec(driver)
        driver_records.append({
            "driver_name": _name(driver),
            "attach_required": spec.get("attachRequired"),
            "pod_info_on_mount": spec.get("podInfoOnMount"),
            "fs_group_policy": spec.get("fsGroupPolicy"),
            "volume_lifecycle_modes": sorted(spec.get("volumeLifecycleModes") or []),
            "storage_capacity_advertised": spec.get("storageCapacity"),
        })

    crd_records = [_crd_record(item) for item in crds or []]
    crd_names = {str(row.get("name") or "") for row in crd_records}
    snapshot_crds = sorted(name for name in crd_names if name.startswith("volumesnapshot"))
    group_crds = sorted(name for name in crd_names if "volumegroupsnapshot" in name)
    group_snapshots = volume_group_snapshots or []
    group_contents = volume_group_snapshot_contents or []
    group_classes = volume_group_snapshot_classes or []
    findings.sort(key=lambda item: (item["severity"], item["code"], item["message"]))

    crd_export_state = ((export_manifest or {}).get("crds") or {}).get("state", "NOT_PROVIDED")
    return {
        "schema_version": "1.0",
        "task_id": "56.176",
        "cluster_id": cluster_id,
        "collected_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "data_origin": "KUBERNETES_API_EXPORT",
        "evidence_class": "OFFLINE_READ_ONLY_INVENTORY",
        "decision": "INVENTORY_ONLY_NO_READINESS_VERDICT",
        "production_release_authorized": False,
        "input_exports": export_manifest or {},
        "selection": {"namespace": namespace, "pvc_name": pvc_name},
        "resource_counts": {
            "pvcs": len(selected_pvcs), "pvs": len(pvs), "storage_classes": len(storage_classes),
            "csi_drivers": len(csi_drivers), "csi_nodes": len(csi_nodes), "pods": len(pods),
            "volume_snapshots": len(snapshots), "volume_snapshot_contents": len(volume_snapshot_contents or []),
            "volume_snapshot_classes": len(volume_snapshot_classes or []),
            "volume_group_snapshots": len(group_snapshots),
            "volume_group_snapshot_contents": len(group_contents),
            "volume_group_snapshot_classes": len(group_classes),
        },
        "pvcs": pvc_records,
        "csi_drivers": driver_records,
        "csi_nodes": node_records,
        "volume_snapshots": snapshot_records,
        "snapshot_api": {
            "crd_export_state": crd_export_state,
            "snapshot_crds_observed": bool(snapshot_crds),
            "snapshot_crd_names": snapshot_crds,
            "group_snapshot_crd_names": group_crds,
            "snapshotter_sidecar_images": _sidecar_images(pods),
            "volume_group_snapshot_objects_exported": bool(group_snapshots or group_contents or group_classes),
            "volume_group_snapshot_capability": "NOT_PROVEN_REQUIRES_VENDOR_CSI_RPC_AND_VERSIONED_SUPPORT_EVIDENCE",
            "application_consistency": "NOT_PROVEN_REQUIRES_QUIESCE_OR_APPLICATION_BACKUP_EVIDENCE",
        },
        "findings": findings,
        "finding_count": len(findings),
        "redaction": {
            "volume_handle": "SHA256_ONLY",
            "snapshot_handle": "SHA256_ONLY",
            "storage_class_and_snapshot_class_parameter_values": "OMITTED",
            "csi_node_id": "NOT_EXPORTED",
            "secret_objects": "NOT_READ",
            "pod_environment_and_command_fields": "NOT_EXPORTED",
            "annotations_and_labels": "NOT_EXPORTED",
        },
        "scope": {
            "kubectl_executed_by_adapter": False,
            "kubernetes_api_calls": 0,
            "network_calls": 0,
            "cluster_mutations": 0,
            "secret_objects_read": 0,
            "source_exports_modified": False,
        },
        "limitations": [
            "This tool parses offline JSON exports; it does not connect to Kubernetes or run kubectl.",
            "Exports may be partial, stale, namespace-filtered, RBAC-filtered, or collected at different points in time.",
            "Object relationships and observed status do not prove provider durability, fsync behavior, application consistency, or successful restore.",
            "CSIDriver and CSINode objects do not enumerate all driver RPC capabilities; group snapshot support requires driver/vendor and sidecar/version evidence.",
            "VolumeSnapshot readyToUse is a controller state, not proof of application-consistent data.",
            "StorageClass and VolumeSnapshotClass parameter values are omitted and require vendor/operator review in a controlled evidence process.",
            "AccessModes do not prove that a mounted filesystem enforces read-only or single-writer behavior.",
            "Local mount, filesystem, quota, UID/GID and fsync observations must be correlated with the 56.175 host inventory.",
            "A successful inventory parse is not a staging acceptance or production release decision.",
        ],
    }


def load_export_bundle(args: argparse.Namespace) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    objects, manifest = {}, {}
    for field, kind in REQUIRED_INPUTS.items():
        items, info = _load_items(getattr(args, field), kind, required=True)
        objects[field], manifest[field] = items, info
    for field, kind in OPTIONAL_INPUTS.items():
        path = getattr(args, field)
        if path is None:
            objects[field] = []
            manifest[field] = {"state": "NOT_PROVIDED", "path": None, "count": 0}
        else:
            # If the operator explicitly supplied a path, a missing/unreadable file is an error.
            items, info = _load_items(path, kind, required=True)
            objects[field], manifest[field] = items, info
    return objects, manifest


def write_report(report: dict[str, Any], output_path: Path) -> None:
    output = output_path.expanduser().resolve(strict=False)
    if not output.parent.is_dir():
        raise ValueError(f"output parent directory does not exist: {output.parent}")
    payload = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    descriptor = os.open(output, flags, 0o600)
    try:
        with os.fdopen(descriptor, "wb", closefd=False) as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(descriptor)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for field in REQUIRED_INPUTS:
        parser.add_argument("--" + field.replace("_", "-"), required=True, type=Path)
    for field in OPTIONAL_INPUTS:
        parser.add_argument("--" + field.replace("_", "-"), type=Path)
    parser.add_argument("--cluster-id", required=True)
    parser.add_argument("--namespace")
    parser.add_argument("--pvc-name")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        objects, manifest = load_export_bundle(args)
        report = build_inventory(
            **objects, cluster_id=args.cluster_id, namespace=args.namespace,
            pvc_name=args.pvc_name, export_manifest=manifest
        )
        write_report(report, args.output)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({
        "ok": True,
        "output": str(args.output.resolve()),
        "cluster_id": report["cluster_id"],
        "pvc_count": report["resource_counts"]["pvcs"],
        "snapshot_count": report["resource_counts"]["volume_snapshots"],
        "finding_count": report["finding_count"],
        "decision": report["decision"],
        "production_release_authorized": report["production_release_authorized"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
