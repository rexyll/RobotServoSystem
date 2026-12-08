#!/usr/bin/env python3
"""Offline cross-layer correlation of Linux host and Kubernetes CSI evidence.

The adapter reads three local inputs only. It does not run kubectl, contact a
Kubernetes API, inspect a container runtime, enter namespaces, call CSI RPCs,
or change host/cluster state. Explicit mapping evidence is referenced, never
opened or independently verified by this program.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
from typing import Any

REQUIRED_MAPPING_FIELDS = (
    "mapping_id", "cluster_id", "namespace", "pvc_name", "pv_name",
    "pod_name", "node_name", "container_name", "volume_name",
    "container_mount_path", "host_profile_id", "host_node_identity",
    "host_target_path", "host_device_major_minor", "host_mount_point",
    "host_filesystem_type", "csi_driver", "node_identity_method",
    "node_identity_evidence_ref", "mount_mapping_method",
    "mount_mapping_evidence_ref", "observed_at_utc", "reviewed_by",
)
NODE_IDENTITY_METHODS = {
    "MACHINE_ID_HASH_MATCH",
    "KUBELET_NODE_NAME_ATTESTATION",
    "CMDB_HOST_ID_MATCH",
    "OPERATOR_ATTESTATION",
}
MOUNT_MAPPING_METHODS = {
    "NODE_MOUNTINFO_AND_KUBELET_MAPPING",
    "CRI_RUNTIME_MOUNT_INSPECTION",
    "CSI_NODE_STAGE_PUBLISH_EVIDENCE",
    "OPERATOR_ATTESTATION",
}


def _parse_time(value: Any) -> dt.datetime | None:
    if not value:
        return None
    try:
        parsed = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(dt.timezone.utc)


def _finding(code: str, severity: str, mapping_id: str, message: str) -> dict[str, str]:
    return {"code": code, "severity": severity, "mapping_id": mapping_id, "message": message}


def _match(checks: dict[str, bool], key: str, expected: Any, actual: Any,
           findings: list[dict[str, str]], mapping_id: str, code: str) -> None:
    ok = bool(expected) and expected == actual
    checks[key] = ok
    if not ok:
        findings.append(_finding(code, "HIGH", mapping_id,
                                 f"{key}: expected value is missing or does not match the source evidence"))


def validate_input_reports(host: dict[str, Any], csi: dict[str, Any]) -> None:
    if host.get("task_id") != "56.175" or host.get("evidence_class") != "READ_ONLY_HOST_OBSERVATION":
        raise ValueError("host report must be a 56.175 READ_ONLY_HOST_OBSERVATION report")
    if csi.get("task_id") != "56.176" or csi.get("data_origin") != "KUBERNETES_API_EXPORT":
        raise ValueError("CSI report must be a 56.176 KUBERNETES_API_EXPORT report")
    if csi.get("decision") != "INVENTORY_ONLY_NO_READINESS_VERDICT":
        raise ValueError("CSI report decision is not the expected inventory-only value")
    if csi.get("production_release_authorized") is not False:
        raise ValueError("CSI report must keep production_release_authorized=false")
    for label, value in (
        ("host profile_id", host.get("profile_id")),
        ("host target", host.get("target")),
        ("host collected_at_utc", host.get("collected_at_utc")),
        ("CSI cluster_id", csi.get("cluster_id")),
        ("CSI collected_at_utc", csi.get("collected_at_utc")),
        ("CSI pvcs", csi.get("pvcs")),
        ("CSI csi_nodes", csi.get("csi_nodes")),
    ):
        if value is None:
            raise ValueError(f"input report is missing {label}")
    if not isinstance(host["target"], dict) or not isinstance(host["target"].get("mount"), dict):
        raise ValueError("host report target/mount structure is invalid")
    if not isinstance(csi["pvcs"], list) or not isinstance(csi["csi_nodes"], list):
        raise ValueError("CSI report pvcs/csi_nodes must be arrays")


def correlate_reports(
    host: dict[str, Any],
    csi: dict[str, Any],
    mappings: list[dict[str, str]],
    *,
    max_evidence_skew_hours: float = 24.0,
) -> dict[str, Any]:
    """Correlate explicit mappings without inferring host paths from container paths."""
    validate_input_reports(host, csi)
    if max_evidence_skew_hours <= 0:
        raise ValueError("max_evidence_skew_hours must be positive")

    findings: list[dict[str, str]] = []
    results: list[dict[str, Any]] = []
    host_time = _parse_time(host.get("collected_at_utc"))
    csi_time = _parse_time(csi.get("collected_at_utc"))
    report_time_skew = None
    report_time_ok = False
    if host_time and csi_time:
        report_time_skew = abs((host_time - csi_time).total_seconds()) / 3600.0
        report_time_ok = report_time_skew <= max_evidence_skew_hours
        if not report_time_ok:
            findings.append(_finding(
                "REPORT_TIME_SKEW_EXCEEDED", "MEDIUM", "*",
                "56.175 host and 56.176 CSI inventory timestamps exceed the configured correlation window",
            ))
    else:
        findings.append(_finding(
            "REPORT_TIMESTAMP_UNPARSEABLE", "MEDIUM", "*",
            "Host or CSI collected_at_utc is missing, timezone-naive, or invalid",
        ))

    ids: dict[str, int] = {}
    for row in mappings:
        mapping_id = str(row.get("mapping_id") or "").strip()
        ids[mapping_id] = ids.get(mapping_id, 0) + 1
    duplicate_ids = {key for key, count in ids.items() if key and count > 1}
    if "" in ids:
        duplicate_ids.add("")

    host_target = host["target"]
    host_mount = host_target["mount"]
    node_driver_map = {
        str(node.get("node_name") or ""): set(node.get("driver_names") or [])
        for node in csi["csi_nodes"] if isinstance(node, dict)
    }

    for index, row in enumerate(mappings, start=1):
        mid = str(row.get("mapping_id") or "").strip() or f"ROW-{index}"
        row_findings: list[dict[str, str]] = []
        checks: dict[str, bool] = {}

        missing = [field for field in REQUIRED_MAPPING_FIELDS if not str(row.get(field) or "").strip()]
        checks["mapping_fields_complete"] = not missing
        if missing:
            row_findings.append(_finding(
                "MAPPING_FIELDS_MISSING", "HIGH", mid,
                "Required mapping fields are blank: " + ", ".join(missing),
            ))
        if mid in duplicate_ids:
            checks["mapping_id_unique"] = False
            row_findings.append(_finding(
                "MAPPING_ID_DUPLICATE", "HIGH", mid,
                "mapping_id must be unique within the mapping CSV",
            ))
        else:
            checks["mapping_id_unique"] = True

        _match(checks, "cluster_id_matches", row.get("cluster_id"), csi.get("cluster_id"),
               row_findings, mid, "CLUSTER_ID_MISMATCH")
        _match(checks, "host_profile_matches", row.get("host_profile_id"), host.get("profile_id"),
               row_findings, mid, "HOST_PROFILE_MISMATCH")
        _match(checks, "host_target_path_matches", row.get("host_target_path"), host_target.get("resolved_path"),
               row_findings, mid, "HOST_TARGET_PATH_MISMATCH")
        _match(checks, "host_device_matches", row.get("host_device_major_minor"), host_target.get("device_major_minor"),
               row_findings, mid, "HOST_DEVICE_MISMATCH")
        _match(checks, "host_mount_point_matches", row.get("host_mount_point"), host_mount.get("mount_point"),
               row_findings, mid, "HOST_MOUNT_POINT_MISMATCH")
        _match(checks, "host_filesystem_matches", row.get("host_filesystem_type"), host_mount.get("filesystem_type"),
               row_findings, mid, "HOST_FILESYSTEM_MISMATCH")
        _match(checks, "host_node_identity_matches_node_name", row.get("host_node_identity"), row.get("node_name"),
               row_findings, mid, "HOST_NODE_IDENTITY_MISMATCH")

        pvc_matches = [
            item for item in csi["pvcs"]
            if isinstance(item, dict)
            and item.get("namespace") == row.get("namespace")
            and item.get("pvc_name") == row.get("pvc_name")
        ]
        checks["pvc_found_exactly_once"] = len(pvc_matches) == 1
        pvc = pvc_matches[0] if len(pvc_matches) == 1 else {}
        if len(pvc_matches) != 1:
            row_findings.append(_finding(
                "PVC_NOT_FOUND_OR_AMBIGUOUS", "HIGH", mid,
                "The namespace/PVC pair must match exactly one CSI inventory record",
            ))
        _match(checks, "pv_name_matches_pvc_binding", row.get("pv_name"), pvc.get("volume_name"),
               row_findings, mid, "PV_BINDING_MISMATCH")
        csi_block = pvc.get("csi") if isinstance(pvc.get("csi"), dict) else {}
        _match(checks, "csi_driver_matches_pv", row.get("csi_driver"), csi_block.get("driver"),
               row_findings, mid, "CSI_DRIVER_MISMATCH")

        pod_mounts = pvc.get("pod_mounts") if isinstance(pvc.get("pod_mounts"), list) else []
        pod_candidates = [
            pod for pod in pod_mounts
            if isinstance(pod, dict)
            and pod.get("pod_name") == row.get("pod_name")
            and pod.get("namespace") == row.get("namespace")
            and pod.get("node_name") == row.get("node_name")
        ]
        checks["pod_node_and_namespace_match"] = len(pod_candidates) == 1
        if len(pod_candidates) != 1:
            row_findings.append(_finding(
                "POD_NODE_OR_NAMESPACE_MISMATCH", "HIGH", mid,
                "Pod, namespace, and scheduled node must match exactly one PVC pod_mounts record",
            ))
        volume_mounts = []
        if len(pod_candidates) == 1:
            volume_mounts = pod_candidates[0].get("volume_mounts") or []
        mount_candidates = [
            mount for mount in volume_mounts
            if isinstance(mount, dict)
            and mount.get("container_name") == row.get("container_name")
            and mount.get("volume_name") == row.get("volume_name")
            and mount.get("mount_path") == row.get("container_mount_path")
        ]
        checks["container_mount_matches_csi_export"] = len(mount_candidates) == 1
        if len(mount_candidates) != 1:
            row_findings.append(_finding(
                "CONTAINER_MOUNT_NOT_FOUND_OR_AMBIGUOUS", "HIGH", mid,
                "Container/volume/mountPath must match exactly one CSI inventory volume_mount record",
            ))

        registered = row.get("csi_driver") in node_driver_map.get(str(row.get("node_name") or ""), set())
        checks["csi_driver_registered_on_node"] = bool(registered)
        if not registered:
            row_findings.append(_finding(
                "CSI_DRIVER_NOT_REGISTERED_ON_NODE_EXPORT", "HIGH", mid,
                "The selected node's CSINode record does not list the mapped CSI driver",
            ))

        node_method = str(row.get("node_identity_method") or "")
        node_ref = str(row.get("node_identity_evidence_ref") or "").strip()
        checks["node_identity_evidence_reference_recorded"] = (
            node_method in NODE_IDENTITY_METHODS and bool(node_ref)
        )
        if not checks["node_identity_evidence_reference_recorded"]:
            row_findings.append(_finding(
                "NODE_IDENTITY_EVIDENCE_INCOMPLETE", "HIGH", mid,
                "A supported node identity method and evidence reference are required",
            ))

        mount_method = str(row.get("mount_mapping_method") or "")
        mount_ref = str(row.get("mount_mapping_evidence_ref") or "").strip()
        checks["mount_mapping_evidence_reference_recorded"] = (
            mount_method in MOUNT_MAPPING_METHODS and bool(mount_ref)
        )
        if not checks["mount_mapping_evidence_reference_recorded"]:
            row_findings.append(_finding(
                "HOST_MOUNT_MAPPING_EVIDENCE_INCOMPLETE", "HIGH", mid,
                "A supported host/container mapping method and evidence reference are required",
            ))

        observed = _parse_time(row.get("observed_at_utc"))
        checks["mapping_timestamp_valid"] = observed is not None
        checks["mapping_timestamp_within_window"] = False
        if observed and host_time and csi_time:
            skew = max(abs((observed - host_time).total_seconds()),
                       abs((observed - csi_time).total_seconds())) / 3600.0
            checks["mapping_timestamp_within_window"] = skew <= max_evidence_skew_hours
            if not checks["mapping_timestamp_within_window"]:
                row_findings.append(_finding(
                    "MAPPING_TIME_SKEW_EXCEEDED", "MEDIUM", mid,
                    "Mapping observation timestamp exceeds the configured window from one or both source reports",
                ))
        else:
            row_findings.append(_finding(
                "MAPPING_TIMESTAMP_UNASSESSABLE", "MEDIUM", mid,
                "Mapping timestamp and both report timestamps must be timezone-aware ISO-8601 values",
            ))

        row_findings.sort(key=lambda item: (item["severity"], item["code"]))
        findings.extend(row_findings)
        passed = all(checks.values()) and report_time_ok
        results.append({
            "mapping_id": mid,
            "status": "MATCHED_RECORDED_EVIDENCE" if passed else "INCOMPLETE_OR_MISMATCHED",
            "checks": checks,
            "check_count": len(checks),
            "passed_check_count": sum(1 for value in checks.values() if value),
            "finding_codes": [item["code"] for item in row_findings],
            "evidence_reference_content_verified": False,
            "container_mount_path_is_host_path": False,
        })

    findings.sort(key=lambda item: (item["severity"], item["code"], item["mapping_id"]))
    matched = sum(1 for row in results if row["status"] == "MATCHED_RECORDED_EVIDENCE")
    return {
        "schema_version": "1.0",
        "task_id": "56.177",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "evidence_class": "OFFLINE_CROSS_LAYER_CORRELATION",
        "decision": "CORRELATION_ONLY_NO_READINESS_VERDICT",
        "production_release_authorized": False,
        "source_reports": {
            "host_task_id": "56.175",
            "host_profile_id": host.get("profile_id"),
            "host_evidence_class": host.get("evidence_class"),
            "host_collected_at_utc": host.get("collected_at_utc"),
            "csi_task_id": "56.176",
            "cluster_id": csi.get("cluster_id"),
            "csi_collected_at_utc": csi.get("collected_at_utc"),
        },
        "correlation_policy": {
            "max_evidence_skew_hours": max_evidence_skew_hours,
            "report_time_skew_hours": report_time_skew,
            "report_time_within_window": report_time_ok,
            "container_mount_path_is_host_path": False,
            "node_identity_evidence_content_verified": False,
            "host_mount_mapping_evidence_content_verified": False,
            "evidence_references_are_not_independent_validation": True,
        },
        "summary": {
            "mapping_count": len(results),
            "matched_recorded_evidence_count": matched,
            "incomplete_or_mismatched_count": len(results) - matched,
            "finding_count": len(findings),
        },
        "correlations": results,
        "findings": findings,
        "limitations": [
            "The tool reads local JSON reports and a CSV mapping only; it performs no network calls, kubectl/API access, CRI inspection, namespace entry, CSI RPC, or host/cluster mutation.",
            "Kubernetes volumeMount.mountPath is a path inside the container filesystem. It is not equated to a node/host mount path.",
            "A mapping row is an operator-supplied assertion backed by evidence references; this tool does not open, authenticate, or independently verify referenced evidence.",
            "The 56.175 report observes the mount namespace of the process that ran that inventory. It may not be the host namespace or the Collector container namespace.",
            "Host target path, device, mount point, filesystem, node identity, and mount mapping must be independently collected on the correct node and namespace by authorized operators.",
            "A correlation match is not proof of CSI durability, fsync semantics, quota, actual Collector service identity, snapshot consistency, backup independence, restore success, or production readiness.",
            "Input reports may be partial, stale, or generated from different collection windows. resourceVersion values are not a cross-kind clock.",
        ],
        "scope": {
            "network_calls": 0,
            "kubernetes_api_calls": 0,
            "kubectl_executed": False,
            "cri_calls": 0,
            "mount_namespace_entries": 0,
            "csi_rpc_calls": 0,
            "host_configuration_changed": False,
            "cluster_mutations": 0,
            "input_files_modified": False,
        },
    }


def read_mapping_csv(path: Path) -> list[dict[str, str]]:
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            headers = set(reader.fieldnames or [])
            missing = [field for field in REQUIRED_MAPPING_FIELDS if field not in headers]
            if missing:
                raise ValueError("mapping CSV missing required columns: " + ", ".join(missing))
            return [{key: (value or "").strip() for key, value in row.items() if key}
                    for row in reader]
    except OSError as exc:
        raise ValueError(f"cannot read mapping CSV {path}: {exc}") from exc


def _load_json(path: Path, label: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read {label} JSON {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{label} JSON root must be an object")
    return value


def _file_fingerprint(path: Path) -> dict[str, Any]:
    payload = path.read_bytes()
    stat_value = path.stat()
    return {
        "file_name": path.name,
        "sha256": hashlib.sha256(payload).hexdigest(),
        "size_bytes": len(payload),
        "modified_at_utc": dt.datetime.fromtimestamp(
            stat_value.st_mtime, dt.timezone.utc
        ).isoformat(),
    }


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
    parser.add_argument("--host-report", required=True, type=Path)
    parser.add_argument("--csi-report", required=True, type=Path)
    parser.add_argument("--mapping", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--max-evidence-skew-hours", type=float, default=24.0)
    args = parser.parse_args()
    try:
        host = _load_json(args.host_report, "host")
        csi = _load_json(args.csi_report, "CSI")
        mappings = read_mapping_csv(args.mapping)
        report = correlate_reports(
            host, csi, mappings,
            max_evidence_skew_hours=args.max_evidence_skew_hours,
        )
        report["input_files"] = {
            "host_report": _file_fingerprint(args.host_report),
            "csi_report": _file_fingerprint(args.csi_report),
            "mapping_csv": _file_fingerprint(args.mapping),
        }
        write_report(report, args.output)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({
        "ok": True,
        "output": str(args.output.resolve()),
        **report["summary"],
        "decision": report["decision"],
        "production_release_authorized": report["production_release_authorized"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
