#!/usr/bin/env python3
"""Read-only Linux node and container mount-namespace evidence collector.

Reads procfs for PID 1 and an operator-identified container process. It never
runs kubectl/crictl, contacts a runtime socket, enters a namespace, or changes
host/cluster state. Identity and process-to-Pod relationships require external
evidence references supplied by an authorized operator.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import stat
from pathlib import Path
from typing import Any

_MOUNT_ESCAPE = re.compile(r"\\([0-7]{3})")
_HEX_ID = re.compile(r"^[0-9a-fA-F]{32,64}$")
_HEX_CANDIDATE = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{32,64}(?![0-9a-fA-F])")
_SENSITIVE_OPTION = re.compile(
    r"(password|passwd|secret|token|credential|username|private.?key|access.?key|sas.?token)",
    re.IGNORECASE,
)


def sha256_text(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def decode_mount_field(value: str) -> str:
    return _MOUNT_ESCAPE.sub(lambda match: chr(int(match.group(1), 8)), value)


def redact_options(value: str) -> str:
    safe: list[str] = []
    for item in value.split(","):
        if "=" not in item:
            safe.append(item)
            continue
        key, _ = item.split("=", 1)
        safe.append(f"{key}=<redacted>" if _SENSITIVE_OPTION.search(key) else item)
    return ",".join(safe)


def parse_mountinfo(text: str) -> list[dict[str, Any]]:
    mounts: list[dict[str, Any]] = []
    for line_number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        if " - " not in line:
            raise ValueError(f"mountinfo line {line_number}: missing separator")
        left, right = line.split(" - ", 1)
        before, after = left.split(), right.split()
        if len(before) < 6 or len(after) < 3:
            raise ValueError(f"mountinfo line {line_number}: incomplete entry")
        source = decode_mount_field(after[1])
        mounts.append({
            "mount_id": before[0],
            "parent_id": before[1],
            "device_major_minor": before[2],
            "root_sha256": sha256_text(decode_mount_field(before[3])),
            "mount_point": decode_mount_field(before[4]),
            "mount_options": redact_options(decode_mount_field(before[5])),
            "propagation_fields": [decode_mount_field(x) for x in before[6:]],
            "filesystem_type": decode_mount_field(after[0]),
            "source_sha256": sha256_text(source),
            "source_kind": "BLOCK_DEVICE" if source.startswith("/dev/") else "OTHER_OR_PROVIDER_DEFINED",
            "super_options": redact_options(decode_mount_field(after[2])),
        })
    return mounts


def validate_absolute_path(value: str, label: str) -> str:
    if not value or not value.startswith("/") or "\x00" in value:
        raise ValueError(f"{label} must be an absolute path")
    if any(part == ".." for part in value.split("/")):
        raise ValueError(f"{label} must not contain parent traversal")
    normalized = os.path.normpath(value)
    if normalized != value.rstrip("/") and value != "/":
        raise ValueError(f"{label} must be normalized without dot segments")
    return normalized


def select_mount(path: str, mounts: list[dict[str, Any]]) -> dict[str, Any]:
    normalized = validate_absolute_path(path, "mount lookup path")
    matches = []
    for item in mounts:
        mount_point = str(item["mount_point"]).rstrip("/") or "/"
        if normalized == mount_point or mount_point == "/" or normalized.startswith(mount_point.rstrip("/") + "/"):
            matches.append(item)
    if not matches:
        raise ValueError(f"no mountinfo entry contains path {normalized!r}")
    return max(matches, key=lambda item: len(str(item["mount_point"])))


def _read_text(path: Path, label: str) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"cannot read {label} at {path}: {exc}") from exc


def _namespace_link(proc_root: Path, pid: str, namespace: str) -> str:
    path = proc_root / pid / "ns" / namespace
    try:
        return os.readlink(path)
    except OSError as exc:
        raise ValueError(f"cannot read {namespace} namespace identity for PID {pid}: {exc}") from exc


def _start_ticks(proc_root: Path, pid: int) -> int:
    text = _read_text(proc_root / str(pid) / "stat", f"PID {pid} stat").strip()
    closing = text.rfind(")")
    if closing < 0:
        raise ValueError(f"PID {pid} stat has invalid comm delimiter")
    fields_after_comm = text[closing + 1 :].strip().split()
    if len(fields_after_comm) <= 19:
        raise ValueError(f"PID {pid} stat is missing starttime field")
    try:
        return int(fields_after_comm[19])
    except ValueError as exc:
        raise ValueError(f"PID {pid} stat starttime is not an integer") from exc


def _effective_ids(status_text: str) -> dict[str, int | None]:
    result: dict[str, int | None] = {"effective_uid": None, "effective_gid": None}
    for line in status_text.splitlines():
        if line.startswith("Uid:"):
            values = line.split()[1:]
            if len(values) >= 2:
                result["effective_uid"] = int(values[1])
        elif line.startswith("Gid:"):
            values = line.split()[1:]
            if len(values) >= 2:
                result["effective_gid"] = int(values[1])
    return result


def _container_id_value(value: str) -> str:
    raw = value.strip()
    if "://" in raw:
        raw = raw.rsplit("://", 1)[1]
    raw = raw.lower()
    if not _HEX_ID.fullmatch(raw):
        raise ValueError("container ID must end in a 32-64 character hexadecimal runtime ID")
    return raw


def _cgroup_match(cgroup_text: str, container_id: str) -> dict[str, Any]:
    candidates = sorted({match.group(0).lower() for match in _HEX_CANDIDATE.finditer(cgroup_text)})
    expected_hash = sha256_text(container_id)
    hashes = [sha256_text(item) for item in candidates]
    if expected_hash in hashes:
        state = "MATCHED"
    elif candidates:
        state = "NOT_MATCHED"
    else:
        state = "NOT_OBSERVED"
    return {
        "state": state,
        "provided_container_id_sha256": expected_hash,
        "cgroup_candidate_id_sha256": hashes,
        "raw_cgroup_content_exported": False,
    }


def _stat_path(path: Path, label: str) -> dict[str, Any]:
    try:
        item = path.stat()
    except OSError as exc:
        raise ValueError(f"cannot stat {label}: {exc}") from exc
    return {
        "exists": True,
        "is_directory": stat.S_ISDIR(item.st_mode),
        "device_major_minor": f"{os.major(item.st_dev)}:{os.minor(item.st_dev)}",
        "device_number": int(item.st_dev),
        "uid": int(item.st_uid),
        "gid": int(item.st_gid),
        "mode_octal": oct(stat.S_IMODE(item.st_mode)),
    }


def _target_view(proc_root: Path, pid: int, path_value: str, label: str) -> dict[str, Any]:
    path_value = validate_absolute_path(path_value, label)
    proc_pid = proc_root / str(pid)
    mountinfo = parse_mountinfo(_read_text(proc_pid / "mountinfo", f"PID {pid} mountinfo"))
    selected = select_mount(path_value, mountinfo)
    stat_values = _stat_path(proc_pid / "root" / path_value.lstrip("/"), f"{label} in PID {pid} root")
    stat_values["device_matches_mountinfo"] = (
        stat_values["device_major_minor"] == selected["device_major_minor"]
    )
    return {
        "path_in_process_root": path_value,
        "process_mount_namespace_id_sha256": sha256_text(_namespace_link(proc_root, str(pid), "mnt")),
        "path_stat": stat_values,
        "selected_mount": selected,
    }


def collect_evidence(
    *,
    proc_root: Path,
    process_pid: int,
    node_name: str,
    pod_uid: str,
    pod_namespace: str,
    pod_name: str,
    container_name: str,
    container_id: str,
    volume_name: str,
    container_mount_path: str,
    container_mount_propagation: str,
    container_mount_read_only: bool,
    host_target_path: str,
    cri_process_evidence_ref: str,
    node_identity_evidence_ref: str,
    proc1_identity_evidence_ref: str,
    mount_mapping_evidence_ref: str,
    reviewed_by: str,
    machine_id_path: Path = Path("/etc/machine-id"),
    hostname_path: Path = Path("/etc/hostname"),
) -> tuple[dict[str, Any], set[int]]:
    if process_pid <= 1:
        raise ValueError("process PID must be greater than 1; PID 1 is reserved for the node baseline view")
    required = {
        "node_name": node_name,
        "pod_uid": pod_uid,
        "pod_namespace": pod_namespace,
        "pod_name": pod_name,
        "container_name": container_name,
        "volume_name": volume_name,
        "cri_process_evidence_ref": cri_process_evidence_ref,
        "node_identity_evidence_ref": node_identity_evidence_ref,
        "proc1_identity_evidence_ref": proc1_identity_evidence_ref,
        "mount_mapping_evidence_ref": mount_mapping_evidence_ref,
        "reviewed_by": reviewed_by,
    }
    missing = [key for key, value in required.items() if not str(value).strip()]
    if missing:
        raise ValueError("required identity/evidence fields are blank: " + ", ".join(missing))
    if container_mount_propagation not in {"None", "HostToContainer", "Bidirectional"}:
        raise ValueError("container_mount_propagation must be None, HostToContainer, or Bidirectional")
    container_id_value = _container_id_value(container_id)
    container_mount_path = validate_absolute_path(container_mount_path, "container mount path")
    host_target_path = validate_absolute_path(host_target_path, "host target path")

    host_pid_before = _start_ticks(proc_root, 1)
    process_start_before = _start_ticks(proc_root, process_pid)
    observer_pid_ns = _namespace_link(proc_root, "self", "pid")
    pid1_pid_ns = _namespace_link(proc_root, "1", "pid")
    process_pid_ns = _namespace_link(proc_root, str(process_pid), "pid")
    observer_mnt_ns = _namespace_link(proc_root, "self", "mnt")
    pid1_mnt_ns = _namespace_link(proc_root, "1", "mnt")
    process_mnt_ns = _namespace_link(proc_root, str(process_pid), "mnt")

    process_status = _read_text(proc_root / str(process_pid) / "status", f"PID {process_pid} status")
    process_cgroup = _read_text(proc_root / str(process_pid) / "cgroup", f"PID {process_pid} cgroup")
    process_ids = _effective_ids(process_status)
    cgroup_identity = _cgroup_match(process_cgroup, container_id_value)

    container_view = _target_view(proc_root, process_pid, container_mount_path, "container mount path")
    node_view = _target_view(proc_root, 1, host_target_path, "node host target path")
    process_start_after = _start_ticks(proc_root, process_pid)
    host_pid_after = _start_ticks(proc_root, 1)

    findings: list[dict[str, str]] = []
    if process_start_before != process_start_after:
        findings.append({"code": "PROCESS_PID_REUSED_DURING_COLLECTION", "severity": "HIGH"})
    if host_pid_before != host_pid_after:
        findings.append({"code": "PROC1_PID_REUSED_DURING_COLLECTION", "severity": "CRITICAL"})
    if cgroup_identity["state"] == "NOT_MATCHED":
        findings.append({"code": "CGROUP_CONTAINER_ID_MISMATCH", "severity": "HIGH"})
    elif cgroup_identity["state"] == "NOT_OBSERVED":
        findings.append({"code": "CGROUP_CONTAINER_ID_NOT_OBSERVED", "severity": "INFO"})
    if not container_view["path_stat"]["is_directory"] or not node_view["path_stat"]["is_directory"]:
        findings.append({"code": "OBSERVED_TARGET_NOT_DIRECTORY", "severity": "HIGH"})
    if not container_view["path_stat"]["device_matches_mountinfo"]:
        findings.append({"code": "CONTAINER_STAT_MOUNT_DEVICE_MISMATCH", "severity": "HIGH"})
    if not node_view["path_stat"]["device_matches_mountinfo"]:
        findings.append({"code": "NODE_STAT_MOUNT_DEVICE_MISMATCH", "severity": "HIGH"})

    machine_id = machine_id_path.read_text(encoding="utf-8").strip() if machine_id_path.exists() else ""
    hostname = hostname_path.read_text(encoding="utf-8").strip() if hostname_path.exists() else ""
    report = {
        "schema_version": "1.0",
        "task_id": "56.178",
        "collected_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "evidence_class": "READ_ONLY_NODE_AND_PROCESS_MOUNT_OBSERVATION",
        "decision": "NODE_VIEW_CAPTURE_ONLY_NO_READINESS_VERDICT",
        "production_release_authorized": False,
        "node_identity": {
            "kubernetes_node_name_asserted_by_operator": node_name,
            "pod_uid_asserted_by_operator": pod_uid,
            "pod_namespace": pod_namespace,
            "pod_name": pod_name,
            "container_name": container_name,
            "machine_id_sha256": sha256_text(machine_id),
            "hostname_sha256": sha256_text(hostname),
            "node_identity_evidence_ref": node_identity_evidence_ref,
            "proc1_identity_evidence_ref": proc1_identity_evidence_ref,
            "operator_assertion_verified_by_tool": False,
        },
        "container_identity": {
            "process_pid": process_pid,
            "process_starttime_ticks_before": process_start_before,
            "process_starttime_ticks_after": process_start_after,
            "process_identity_stable_during_observation": process_start_before == process_start_after,
            "container_id_sha256": sha256_text(container_id_value),
            "cgroup_container_id_observation": cgroup_identity,
            "pod_uid": pod_uid,
            "volume_name": volume_name,
            "container_mount_path": container_mount_path,
            "container_mount_propagation": container_mount_propagation,
            "container_mount_read_only": container_mount_read_only,
            "effective_uid": process_ids["effective_uid"],
            "effective_gid": process_ids["effective_gid"],
            "cri_process_evidence_ref": cri_process_evidence_ref,
            "process_to_pod_mapping_verified_by_tool": False,
        },
        "namespace_context": {
            "observer_pid_namespace_id_sha256": sha256_text(observer_pid_ns),
            "proc1_pid_namespace_id_sha256": sha256_text(pid1_pid_ns),
            "target_process_pid_namespace_id_sha256": sha256_text(process_pid_ns),
            "observer_pid_namespace_matches_proc1": observer_pid_ns == pid1_pid_ns,
            "target_process_pid_namespace_matches_proc1": process_pid_ns == pid1_pid_ns,
            "observer_mount_namespace_id_sha256": sha256_text(observer_mnt_ns),
            "proc1_mount_namespace_id_sha256": sha256_text(pid1_mnt_ns),
            "target_process_mount_namespace_id_sha256": sha256_text(process_mnt_ns),
            "observer_mount_namespace_matches_proc1": observer_mnt_ns == pid1_mnt_ns,
            "target_process_mount_namespace_matches_proc1": process_mnt_ns == pid1_mnt_ns,
            "namespace_switch_or_setns_performed": False,
        },
        "node_host_view": {
            "baseline_pid": 1,
            "baseline_pid_starttime_ticks_before": host_pid_before,
            "baseline_pid_starttime_ticks_after": host_pid_after,
            "target": node_view,
        },
        "container_process_view": {"target_pid": process_pid, "target": container_view},
        "mapping": {
            "node_name_and_host_identity_mapping_evidence_ref": node_identity_evidence_ref,
            "proc1_host_baseline_identity_evidence_ref": proc1_identity_evidence_ref,
            "cri_process_to_pod_container_evidence_ref": cri_process_evidence_ref,
            "container_mount_to_host_path_mapping_evidence_ref": mount_mapping_evidence_ref,
            "evidence_reference_contents_verified": False,
            "container_mount_path_assumed_equal_to_host_path": False,
        },
        "findings": findings,
        "finding_count": len(findings),
        "limitations": [
            "PID 1 is a node baseline only when the operator independently proves that procfs PID 1 is the intended node init process; the supplied reference is not verified.",
            "The Kubernetes node name, Pod UID, container ID, and process PID relationship are operator assertions supported by external CRI/control-plane evidence; this tool does not query either interface.",
            "container_mount_propagation and container_mount_read_only are copied from the operator-reviewed Pod export and are not independently queried.",
            "The target process mountinfo and /proc/PID/root path represent that process view; they do not reveal or prove the backend host volume source or CSI volume mapping.",
            "The host target is observed through /proc/1/mountinfo and /proc/1/root; it is not inferred from the container mountPath.",
            "Cgroup layouts are runtime and systemd dependent. A missing container ID in cgroup is UNKNOWN/NOT_OBSERVED, not proof of mismatch.",
            "Mount source and root values are not exported in plaintext; only hashes and source kind are retained. Review remaining mount options before external sharing.",
            "This collector does not inspect Collector configuration, service unit, environment, command line, secrets, CRI sockets, CSI RPC, quota, fsync durability, snapshot consistency, or production readiness.",
            "A distinct st_dev output filesystem is only a local separation check, not an independent storage failure domain.",
        ],
        "scope": {
            "procfs_reads_only": True,
            "network_calls": 0,
            "kubectl_executed": False,
            "crictl_executed": False,
            "cri_socket_calls": 0,
            "csi_rpc_calls": 0,
            "namespace_switch_or_setns_calls": 0,
            "mount_or_umount_calls": 0,
            "host_configuration_changed": False,
            "cluster_mutations": 0,
            "target_path_write_attempted": False,
            "target_path_mutated": False,
        },
    }
    return report, {node_view["path_stat"]["device_number"], container_view["path_stat"]["device_number"]}


def write_report(report: dict[str, Any], output: Path, protected_devices: set[int]) -> None:
    output = output.expanduser().resolve(strict=False)
    if not output.parent.is_dir():
        raise ValueError(f"report parent directory does not exist: {output.parent}")
    parent = output.parent.resolve(strict=True)
    if parent.stat().st_dev in protected_devices:
        raise ValueError("report parent must be on a different filesystem device from both observed target paths")
    payload = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(parent / output.name, flags, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(fd)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proc-root", type=Path, default=Path("/proc"))
    parser.add_argument("--process-pid", required=True, type=int)
    parser.add_argument("--node-name", required=True)
    parser.add_argument("--pod-uid", required=True)
    parser.add_argument("--pod-namespace", required=True)
    parser.add_argument("--pod-name", required=True)
    parser.add_argument("--container-name", required=True)
    parser.add_argument("--container-id", required=True)
    parser.add_argument("--volume-name", required=True)
    parser.add_argument("--container-mount-path", required=True)
    parser.add_argument("--container-mount-propagation", required=True,
                        choices=["None", "HostToContainer", "Bidirectional"])
    parser.add_argument("--container-mount-read-only", required=True, choices=["true", "false"])
    parser.add_argument("--host-target-path", required=True)
    parser.add_argument("--cri-process-evidence-ref", required=True)
    parser.add_argument("--node-identity-evidence-ref", required=True)
    parser.add_argument("--proc1-identity-evidence-ref", required=True)
    parser.add_argument("--mount-mapping-evidence-ref", required=True)
    parser.add_argument("--reviewed-by", required=True)
    parser.add_argument("--machine-id-file", type=Path, default=Path("/etc/machine-id"))
    parser.add_argument("--hostname-file", type=Path, default=Path("/etc/hostname"))
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        report, devices = collect_evidence(
            proc_root=args.proc_root,
            process_pid=args.process_pid,
            node_name=args.node_name,
            pod_uid=args.pod_uid,
            pod_namespace=args.pod_namespace,
            pod_name=args.pod_name,
            container_name=args.container_name,
            container_id=args.container_id,
            volume_name=args.volume_name,
            container_mount_path=args.container_mount_path,
            container_mount_propagation=args.container_mount_propagation,
            container_mount_read_only=(args.container_mount_read_only == "true"),
            host_target_path=args.host_target_path,
            cri_process_evidence_ref=args.cri_process_evidence_ref,
            node_identity_evidence_ref=args.node_identity_evidence_ref,
            proc1_identity_evidence_ref=args.proc1_identity_evidence_ref,
            mount_mapping_evidence_ref=args.mount_mapping_evidence_ref,
            reviewed_by=args.reviewed_by,
            machine_id_path=args.machine_id_file,
            hostname_path=args.hostname_file,
        )
        write_report(report, args.output, devices)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({
        "ok": True,
        "output": str(args.output.resolve()),
        "task_id": report["task_id"],
        "node_name": report["node_identity"]["kubernetes_node_name_asserted_by_operator"],
        "container_mount_device": report["container_process_view"]["target"]["path_stat"]["device_major_minor"],
        "host_mount_device": report["node_host_view"]["target"]["path_stat"]["device_major_minor"],
        "finding_count": report["finding_count"],
        "decision": report["decision"],
        "production_release_authorized": report["production_release_authorized"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
