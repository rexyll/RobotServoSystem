#!/usr/bin/env python3
"""Read-only Linux inventory of the filesystem mounted at a Collector data path.

Only the requested output report is written. The inspected target directory is
never created, modified, filled, chmod'ed, or probed by writing test files.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import re
import shlex
import stat
from pathlib import Path
from typing import Any

_MOUNT_ESCAPE = re.compile(r"\\([0-7]{3})")
_SENSITIVE_OPTION = re.compile(r"(password|passwd|pass|secret|token|credential|username|private[_-]?key)", re.I)


def decode_mount_field(value: str) -> str:
    """Decode octal escapes used by /proc/self/mountinfo."""
    return _MOUNT_ESCAPE.sub(lambda match: chr(int(match.group(1), 8)), value)


def redact_mount_options(value: str) -> str:
    """Redact common sensitive key=value mount options."""
    safe: list[str] = []
    for item in value.split(","):
        if "=" not in item:
            safe.append(item)
            continue
        key, _option_value = item.split("=", 1)
        safe.append(f"{key}=<redacted>" if _SENSITIVE_OPTION.search(key) else item)
    return ",".join(safe)


def redact_mount_source(value: str) -> str:
    """Redact common inline userinfo forms from mount sources."""
    value = re.sub(r"(://)[^/@\s]+@", r"\1<redacted>@", value)
    return re.sub(r"(?<=//)[^/@:\s]+:[^/@\s]+@", "<redacted>@", value)


def parse_mountinfo_text(text: str) -> list[dict[str, Any]]:
    """Parse mountinfo; unknown optional fields are preserved."""
    mounts: list[dict[str, Any]] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        if " - " not in line:
            raise ValueError(f"mountinfo line {line_number}: missing separator")
        left, right = line.split(" - ", 1)
        before, after = left.split(), right.split()
        if len(before) < 6 or len(after) < 3:
            raise ValueError(f"mountinfo line {line_number}: incomplete record")
        mounts.append({
            "mount_id": before[0],
            "parent_id": before[1],
            "major_minor": before[2],
            "root": decode_mount_field(before[3]),
            "mount_point": decode_mount_field(before[4]),
            "mount_options": redact_mount_options(decode_mount_field(before[5])),
            "optional_fields": [decode_mount_field(item) for item in before[6:]],
            "filesystem_type": decode_mount_field(after[0]),
            "mount_source": redact_mount_source(decode_mount_field(after[1])),
            "super_options": redact_mount_options(decode_mount_field(after[2])),
        })
    return mounts


def select_mount_for_path(target_path: Path, mounts: list[dict[str, Any]]) -> dict[str, Any]:
    """Return the deepest mountpoint containing target_path."""
    target = str(target_path)
    matches = []
    for item in mounts:
        mount_point = str(item["mount_point"]).rstrip("/") or "/"
        if target == mount_point or target.startswith(mount_point.rstrip("/") + "/") or mount_point == "/":
            matches.append(item)
    if not matches:
        raise ValueError(f"no mountinfo entry contains target path: {target}")
    return max(matches, key=lambda item: len(str(item["mount_point"])))


def read_os_release(path: Path = Path("/etc/os-release")) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return values
    for line in lines:
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        try:
            parsed = shlex.split(value, posix=True)
            values[key] = parsed[0] if parsed else ""
        except ValueError:
            values[key] = value.strip().strip('"').strip("'")
    return values


def _statvfs_values(target: Path) -> dict[str, Any]:
    values = os.statvfs(target)
    fragment = int(values.f_frsize or values.f_bsize)
    inode_supported = int(values.f_files) > 0
    return {
        "block_size_bytes": int(values.f_bsize),
        "fragment_size_bytes": fragment,
        "total_bytes": fragment * int(values.f_blocks),
        "free_bytes": fragment * int(values.f_bfree),
        "available_bytes_unprivileged": fragment * int(values.f_bavail),
        "total_inodes": int(values.f_files) if inode_supported else None,
        "free_inodes": int(values.f_ffree) if inode_supported else None,
        "available_inodes_unprivileged": int(values.f_favail) if inode_supported else None,
        "inode_metrics_supported": inode_supported,
        "read_only_flag": bool(int(values.f_flag) & int(getattr(os, "ST_RDONLY", 1))),
        "filesystem_flags": int(values.f_flag),
        "name_max_bytes": int(values.f_namemax),
    }


def collect_inventory(
    storage_path: Path,
    *,
    mountinfo_path: Path = Path("/proc/self/mountinfo"),
    os_release_path: Path = Path("/etc/os-release"),
    environment: str = "UNCLASSIFIED",
    profile_id: str = "UNASSIGNED",
) -> dict[str, Any]:
    """Capture host/path/mount metadata without writing to the inspected path."""
    try:
        target = storage_path.expanduser().resolve(strict=True)
    except OSError as exc:
        raise ValueError(f"target path cannot be resolved: {exc}") from exc
    if not target.is_dir():
        raise ValueError(f"target path is not a directory: {target}")
    try:
        mounts = parse_mountinfo_text(mountinfo_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"cannot read mountinfo {mountinfo_path}: {exc}") from exc
    mount = select_mount_for_path(target, mounts)

    target_stat = target.stat()
    capacity = _statvfs_values(target)
    process_uid = os.geteuid() if hasattr(os, "geteuid") else None
    process_gid = os.getegid() if hasattr(os, "getegid") else None
    return {
        "schema_version": "1.0",
        "task_id": "56.175",
        "profile_id": profile_id,
        "environment": environment,
        "evidence_class": "READ_ONLY_HOST_OBSERVATION",
        "collected_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "host": {
            "system": platform.system(),
            "kernel_release": platform.release(),
            "machine_architecture": platform.machine(),
            "os_release": read_os_release(os_release_path),
        },
        "process_context": {
            "effective_uid": process_uid,
            "effective_gid": process_gid,
            "target_directory_uid": int(target_stat.st_uid),
            "target_directory_gid": int(target_stat.st_gid),
            "target_directory_mode_octal": oct(stat.S_IMODE(target_stat.st_mode)),
            "owner_matches_effective_uid": process_uid == int(target_stat.st_uid) if process_uid is not None else None,
            "access_checks": {
                "effective_read_execute_check": os.access(target, os.R_OK | os.X_OK),
                "effective_write_execute_check": os.access(target, os.W_OK | os.X_OK),
                "note": "Checks current-process access only; no write is attempted and Collector service identity is not verified.",
            },
            "collector_service_identity_verified": False,
        },
        "target": {
            "requested_path": str(storage_path),
            "resolved_path": str(target),
            "is_directory": True,
            "device_major_minor": f"{os.major(target_stat.st_dev)}:{os.minor(target_stat.st_dev)}",
            "mount": mount,
            "filesystem_capacity": capacity,
        },
        "not_discovered": {
            "quota_bytes": "UNKNOWN_REQUIRES_PLATFORM_SPECIFIC_QUERY",
            "quota_inodes": "UNKNOWN_REQUIRES_PLATFORM_SPECIFIC_QUERY",
            "storage_class": "UNKNOWN_NOT_DISCOVERED_BY_LOCAL_HOST_PROBE",
            "pvc_pv_csi_volume_id": "UNKNOWN_NOT_DISCOVERED_BY_LOCAL_HOST_PROBE",
            "csi_driver_and_provider": "UNKNOWN_NOT_DISCOVERED_BY_LOCAL_HOST_PROBE",
            "fsync_durability_semantics": "UNKNOWN_REQUIRES_VENDOR_AND_STACK_EVIDENCE",
            "snapshot_consistency_and_group_snapshot_support": "UNKNOWN_REQUIRES_PROVIDER_VERSIONED_EVIDENCE",
            "collector_service_identity": "UNKNOWN_RUN_AS_COLLECTOR_SERVICE_ACCOUNT_FOR_PERMISSION_CONTEXT",
        },
        "scope": {
            "target_directory_write_attempted": False,
            "target_directory_mutated": False,
            "network_calls": 0,
            "host_configuration_changed": False,
            "report_output_is_separate_from_target_path": "CHECKED_OUTSIDE_TARGET_DIRECTORY_AND_DEVICE",
        },
        "limitations": [
            "Run on the target Linux host and, for meaningful permission context, under the actual Collector service account.",
            "statvfs reports filesystem-level counters, not necessarily project, user, container, or storage-provider quota.",
            "f_bavail and f_favail are unprivileged-user availability figures; they can differ from total free blocks or inode entries.",
            "mountinfo reflects this process mount namespace and can differ from the host namespace.",
            "Mount options and source are redacted, but review the report before external sharing.",
            "Permission checks do not create files and do not prove a durable write, fsync, or power-loss guarantee.",
            "No CSI, cloud storage, snapshot, bbolt, Collector configuration, or OT network API is queried.",
        ],
    }


def write_report(report: dict[str, Any], output_path: Path, target_path: Path) -> None:
    """Create a new JSON evidence file on a different filesystem device."""
    target = target_path.resolve(strict=True)
    output = output_path.expanduser().resolve(strict=False)
    if output == target or target in output.parents:
        raise ValueError("report output must not be inside the inspected target directory")
    if not output.parent.is_dir():
        raise ValueError(f"report parent directory does not exist: {output.parent}")
    target_device = target.stat().st_dev
    output_parent = output.parent.resolve(strict=True)
    output_device = output_parent.stat().st_dev
    if target_device == output_device:
        raise ValueError("report output parent must be on a different filesystem device from the inspected target")
    output = output_parent / output.name
    encoded = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    descriptor = os.open(output, flags, 0o600)
    try:
        with os.fdopen(descriptor, "wb", closefd=False) as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(descriptor)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--storage-path", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--environment", default="UNCLASSIFIED")
    parser.add_argument("--profile-id", default="UNASSIGNED")
    parser.add_argument("--mountinfo", type=Path, default=Path("/proc/self/mountinfo"))
    parser.add_argument("--os-release", type=Path, default=Path("/etc/os-release"))
    args = parser.parse_args()
    try:
        report = collect_inventory(
            args.storage_path,
            mountinfo_path=args.mountinfo,
            os_release_path=args.os_release,
            environment=args.environment,
            profile_id=args.profile_id,
        )
        write_report(report, args.output, args.storage_path)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({
        "ok": True,
        "output": str(args.output.resolve()),
        "profile_id": args.profile_id,
        "evidence_class": report["evidence_class"],
        "filesystem_type": report["target"]["mount"]["filesystem_type"],
        "target_directory_mutated": report["scope"]["target_directory_mutated"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
