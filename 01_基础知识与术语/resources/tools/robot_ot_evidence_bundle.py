#!/usr/bin/env python3
"""Build and verify an offline, hash-inventoried RobotServoSystem evidence bundle.

This tool verifies file-byte integrity relative to an unsigned manifest. It does
not authenticate people, timestamps, evidence truth, or production readiness.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import mimetypes
import os
import re
import shutil
import stat
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

TASK_ID = "56.180"
SCHEMA_VERSION = "1.0"
DECISION = "PACKAGE_INTEGRITY_ONLY_NO_AUTHENTICITY_OR_READINESS_VERDICT"
EVIDENCE_CLASS = "OFFLINE_FOUR_LAYER_EVIDENCE_PACKAGE"
CHUNK_SIZE = 1024 * 1024
DEFAULT_MAX_FILE_BYTES = 1024 * 1024 * 1024
DEFAULT_MAX_TOTAL_BYTES = 5 * 1024 * 1024 * 1024

REQUIRED_REPORTS = {
    "host_report": {
        "task_id": "56.175",
        "evidence_class": "READ_ONLY_HOST_OBSERVATION",
        "decision": None,
        "bundle_path": "reports/host-inventory.json",
    },
    "csi_report": {
        "task_id": "56.176",
        "evidence_class": "OFFLINE_READ_ONLY_INVENTORY",
        "decision": "INVENTORY_ONLY_NO_READINESS_VERDICT",
        "bundle_path": "reports/csi-inventory.json",
    },
    "node_report": {
        "task_id": "56.178",
        "evidence_class": "READ_ONLY_NODE_AND_PROCESS_MOUNT_OBSERVATION",
        "decision": "NODE_VIEW_CAPTURE_ONLY_NO_READINESS_VERDICT",
        "bundle_path": "reports/node-mount-observation.json",
    },
    "correlation_report": {
        "task_id": "56.179",
        "evidence_class": "OFFLINE_FOUR_LAYER_CROSS_LAYER_CORRELATION",
        "decision": "CORRELATION_ONLY_NO_READINESS_VERDICT",
        "bundle_path": "reports/four-layer-correlation.json",
    },
}
ATTACHMENT_COLUMNS = (
    "evidence_id", "role", "source_path", "bundle_path", "classification",
    "collected_at_utc", "owner", "reviewer", "description",
)
ALLOWED_CLASSIFICATIONS = {"PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"}
RESERVED_PATHS = {"manifest.json", "manifest.sha256"}


class BundleError(ValueError):
    """Invalid or unsafe evidence bundle input."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise BundleError(f"duplicate JSON object key: {key}")
        obj[key] = value
    return obj


def _open_source_no_follow(path: Path):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    handle = os.fdopen(fd, "rb")
    before = os.fstat(handle.fileno())
    if not stat.S_ISREG(before.st_mode):
        handle.close()
        raise BundleError(f"source is not a regular file: {path.name}")
    return handle, before


def load_json(path: Path, label: str) -> dict[str, Any]:
    try:
        handle, before = _open_source_no_follow(path)
        with handle:
            payload = handle.read()
            after = os.fstat(handle.fileno())
        before_fields = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
        after_fields = (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
        if before_fields != after_fields or len(payload) != before.st_size:
            raise BundleError(f"{label} changed while being read")
        value = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique_object)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise BundleError(f"cannot read {label} JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise BundleError(f"{label} JSON root must be an object")
    return value


def safe_bundle_path(value: str) -> str:
    if not isinstance(value, str) or not value or "\\" in value or "\x00" in value:
        raise BundleError("bundle_path must be a non-empty POSIX relative path")
    raw_parts = value.split("/")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in raw_parts):
        raise BundleError(f"unsafe bundle_path: {value!r}")
    normalized = path.as_posix()
    if normalized in RESERVED_PATHS:
        raise BundleError(f"bundle_path is reserved: {normalized}")
    return normalized


def resolve_source(path_text: str, relative_to: Path | None = None) -> Path:
    raw = Path(path_text).expanduser()
    if not raw.is_absolute() and relative_to is not None:
        raw = relative_to / raw
    try:
        parent = raw.parent.resolve(strict=True)
        candidate = parent / raw.name
        metadata = candidate.lstat()
    except OSError as exc:
        raise BundleError(f"source file is unavailable: {path_text}: {exc}") from exc
    if stat.S_ISLNK(metadata.st_mode):
        raise BundleError(f"source file must not be a symlink: {path_text}")
    if not stat.S_ISREG(metadata.st_mode):
        raise BundleError(f"source must be a regular file: {path_text}")
    return candidate


def hash_regular_file(path: Path) -> tuple[str, int]:
    """Hash a stable regular file without following its final symlink."""
    try:
        link_meta = path.lstat()
    except OSError as exc:
        raise BundleError(f"cannot stat file {path.name}: {exc}") from exc
    if stat.S_ISLNK(link_meta.st_mode) or not stat.S_ISREG(link_meta.st_mode):
        raise BundleError(f"file must be a non-symlink regular file: {path.name}")
    handle, before = _open_source_no_follow(path)
    if (before.st_dev, before.st_ino) != (link_meta.st_dev, link_meta.st_ino):
        handle.close()
        raise BundleError(f"file changed while opening: {path.name}")
    digest = hashlib.sha256()
    total = 0
    try:
        while True:
            block = handle.read(CHUNK_SIZE)
            if not block:
                break
            total += len(block)
            digest.update(block)
        after = os.fstat(handle.fileno())
        before_fields = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
        after_fields = (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
        if before_fields != after_fields or total != before.st_size:
            raise BundleError(f"file changed while hashing: {path.name}")
    finally:
        handle.close()
    return digest.hexdigest(), total


def validate_report(path: Path, role: str) -> dict[str, Any]:
    expected = REQUIRED_REPORTS[role]
    report = load_json(path, role)
    if report.get("task_id") != expected["task_id"]:
        raise BundleError(f"{role} task_id must be {expected['task_id']}")
    if report.get("schema_version") != SCHEMA_VERSION:
        raise BundleError(f"{role} schema_version must be {SCHEMA_VERSION}")
    if report.get("evidence_class") != expected["evidence_class"]:
        raise BundleError(f"{role} evidence_class is not recognized")
    if expected["decision"] is not None and report.get("decision") != expected["decision"]:
        raise BundleError(f"{role} decision is not the required non-readiness value")
    if role != "host_report" and report.get("production_release_authorized") is not False:
        raise BundleError(f"{role} must keep production_release_authorized=false")
    if role == "host_report":
        host_scope = report.get("scope")
        if not isinstance(host_scope, dict) or host_scope.get("network_calls") != 0:
            raise BundleError("host_report must declare zero network calls")
    return report


def copy_and_hash(
    source: Path,
    destination: Path,
    *,
    max_file_bytes: int,
) -> tuple[str, int, dict[str, int]]:
    """Copy one regular file without following a final symlink; hash copied bytes."""
    try:
        link_meta = source.lstat()
    except OSError as exc:
        raise BundleError(f"cannot stat source {source.name}: {exc}") from exc
    if stat.S_ISLNK(link_meta.st_mode) or not stat.S_ISREG(link_meta.st_mode):
        raise BundleError(f"source must be a non-symlink regular file: {source.name}")
    handle, before = _open_source_no_follow(source)
    try:
        if (before.st_dev, before.st_ino) != (link_meta.st_dev, link_meta.st_ino):
            raise BundleError(f"source changed while opening: {source.name}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        out_fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
        digest = hashlib.sha256()
        total = 0
        try:
            with os.fdopen(out_fd, "wb") as output:
                while True:
                    block = handle.read(CHUNK_SIZE)
                    if not block:
                        break
                    total += len(block)
                    if total > max_file_bytes:
                        raise BundleError(f"file exceeds max_file_bytes: {source.name}")
                    digest.update(block)
                    output.write(block)
                output.flush()
                os.fsync(output.fileno())
            after = os.fstat(handle.fileno())
            before_fields = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            after_fields = (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
            if before_fields != after_fields or total != before.st_size:
                raise BundleError(f"source changed during copy: {source.name}")
        except Exception:
            try:
                destination.unlink()
            except OSError:
                pass
            raise
        return digest.hexdigest(), total, {
            "source_size_bytes": int(before.st_size),
            "source_mtime_ns": int(before.st_mtime_ns),
        }
    finally:
        handle.close()


def _artifact_record(
    *, evidence_id: str, role: str, source: Path, bundle_path: str,
    classification: str, collected_at_utc: str | None, owner: str | None,
    reviewer: str | None, description: str | None, destination_root: Path,
    max_file_bytes: int,
) -> dict[str, Any]:
    safe_path = safe_bundle_path(bundle_path)
    digest, size, metadata = copy_and_hash(source, destination_root / safe_path, max_file_bytes=max_file_bytes)
    media_type, _ = mimetypes.guess_type(source.name)
    record: dict[str, Any] = {
        "evidence_id": evidence_id,
        "role": role,
        "bundle_path": safe_path,
        "source_basename": source.name,
        "source_size_bytes": metadata["source_size_bytes"],
        "source_mtime_ns": metadata["source_mtime_ns"],
        "size_bytes": size,
        "sha256": digest,
        "media_type": media_type or "application/octet-stream",
        "classification": classification,
        "source_kind": "USER_SUPPLIED_FILE",
    }
    if collected_at_utc:
        record["collected_at_utc"] = collected_at_utc
    if owner:
        record["owner"] = owner
    if reviewer:
        record["reviewer"] = reviewer
    if description:
        record["description"] = description
    return record


def parse_utc(value: str, label: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise BundleError(f"{label} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise BundleError(f"{label} must include a timezone")
    return parsed.astimezone(timezone.utc)


def read_attachment_index(index_path: Path | None) -> list[dict[str, str]]:
    if index_path is None:
        return []
    try:
        with index_path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames is None:
                raise BundleError("attachment index is empty")
            missing = [name for name in ATTACHMENT_COLUMNS if name not in reader.fieldnames]
            if missing:
                raise BundleError(f"attachment index missing columns: {', '.join(missing)}")
            rows = []
            for number, raw in enumerate(reader, start=2):
                row = {key: (raw.get(key) or "").strip() for key in ATTACHMENT_COLUMNS}
                if not any(row.values()):
                    continue
                for required in ("evidence_id", "role", "source_path", "bundle_path", "classification"):
                    if not row[required]:
                        raise BundleError(f"attachment row {number}: {required} is required")
                if row["classification"] not in ALLOWED_CLASSIFICATIONS:
                    raise BundleError(f"attachment row {number}: unsupported classification")
                row["bundle_path"] = safe_bundle_path(row["bundle_path"])
                if row["collected_at_utc"]:
                    parse_utc(row["collected_at_utc"], f"attachment row {number} collected_at_utc")
                rows.append(row)
    except OSError as exc:
        raise BundleError(f"cannot read attachment index: {exc}") from exc
    return rows


def validate_correlation_links(
    host: dict[str, Any], csi: dict[str, Any], node: dict[str, Any],
    correlation: dict[str, Any], hashes: dict[str, str],
) -> None:
    source_reports = correlation.get("source_reports")
    inputs = correlation.get("input_files")
    if not isinstance(source_reports, dict) or not isinstance(inputs, dict):
        raise BundleError("correlation report must contain source_reports and input_files")
    expected_ids = {"host_task_id": "56.175", "csi_task_id": "56.176", "node_task_id": "56.178"}
    for key, expected in expected_ids.items():
        if source_reports.get(key) != expected:
            raise BundleError(f"correlation source_reports.{key} mismatch")
    if source_reports.get("host_evidence_class") != host.get("evidence_class"):
        raise BundleError("correlation report host evidence_class does not match host report")
    if source_reports.get("host_collected_at_utc") != host.get("collected_at_utc"):
        raise BundleError("correlation report host timestamp does not match host report")
    if source_reports.get("csi_collected_at_utc") != csi.get("collected_at_utc"):
        raise BundleError("correlation report CSI timestamp does not match CSI report")
    if source_reports.get("node_collected_at_utc") != node.get("collected_at_utc"):
        raise BundleError("correlation report node timestamp does not match node report")
    if source_reports.get("node_report_sha256") != hashes["node_report"]:
        raise BundleError("correlation report node SHA-256 does not match supplied node report")
    for role in ("host_report", "csi_report", "node_report", "mapping_csv"):
        record = inputs.get(role)
        if not isinstance(record, dict) or record.get("sha256") != hashes[role]:
            raise BundleError(f"correlation report input_files.{role} SHA-256 mismatch")
    policy = correlation.get("correlation_policy")
    if not isinstance(policy, dict) or policy.get("container_mount_path_is_host_path") is not False:
        raise BundleError("correlation report must not equate container mountPath with host path")


def build_bundle(args: argparse.Namespace) -> dict[str, Any]:
    if not args.bundle_id.strip() or not args.case_id.strip():
        raise BundleError("bundle_id and case_id must be non-empty")
    if args.max_file_bytes <= 0 or args.max_total_bytes <= 0:
        raise BundleError("file and total size limits must be positive")

    source_paths: dict[str, Path] = {}
    reports: dict[str, dict[str, Any]] = {}
    for role, option in (
        ("host_report", args.host_report),
        ("csi_report", args.csi_report),
        ("node_report", args.node_report),
        ("correlation_report", args.correlation_report),
    ):
        path = resolve_source(str(option))
        source_paths[role] = path
        reports[role] = validate_report(path, role)
    mapping_path = resolve_source(str(args.mapping_csv))
    source_paths["mapping_csv"] = mapping_path

    unique_sources: dict[Path, str] = {}
    for role, path in source_paths.items():
        if path in unique_sources:
            raise BundleError(f"same source file supplied for {role} and {unique_sources[path]}")
        unique_sources[path] = role

    attachment_rows = read_attachment_index(args.attachment_index)
    ids = {f"{role}-001" for role in REQUIRED_REPORTS}
    ids.update({"mapping-csv-001", "bundle-readme-001"})
    bundle_paths = {item["bundle_path"] for item in REQUIRED_REPORTS.values()}
    bundle_paths.add("evidence/mapping-input.csv")
    for row in attachment_rows:
        if row["evidence_id"] in ids:
            raise BundleError(f"duplicate attachment evidence_id: {row['evidence_id']}")
        if row["role"] in set(REQUIRED_REPORTS) | {"mapping_csv", "package_instructions"}:
            raise BundleError(f"attachment row cannot override reserved role: {row['role']}")
        ids.add(row["evidence_id"])
        if row["bundle_path"] in bundle_paths:
            raise BundleError(f"duplicate or reserved bundle_path: {row['bundle_path']}")
        bundle_paths.add(row["bundle_path"])

    hashes = {role: hash_regular_file(path)[0] for role, path in source_paths.items()}
    validate_correlation_links(
        reports["host_report"], reports["csi_report"], reports["node_report"],
        reports["correlation_report"], hashes,
    )

    output_root = Path(args.output_dir).expanduser().absolute()
    if output_root.exists() or output_root.is_symlink():
        raise BundleError("output_dir must not already exist; refusing to overwrite")
    output_root.parent.mkdir(parents=True, exist_ok=True)

    artifact_records: list[dict[str, Any]] = []
    total_size = 0
    try:
        output_root.mkdir(mode=0o700)
        for role in ("host_report", "csi_report", "node_report", "correlation_report"):
            source = source_paths[role]
            info = REQUIRED_REPORTS[role]
            record = _artifact_record(
                evidence_id=f"{role}-001", role=role, source=source,
                bundle_path=info["bundle_path"], classification="INTERNAL",
                collected_at_utc=reports[role].get("collected_at_utc") or reports[role].get("generated_at_utc"),
                owner=None, reviewer=None, description="Required read-only source report",
                destination_root=output_root, max_file_bytes=args.max_file_bytes,
            )
            if record["sha256"] != hashes[role]:
                raise BundleError(f"source changed between linkage validation and package copy: {role}")
            total_size += record["size_bytes"]
            if total_size > args.max_total_bytes:
                raise BundleError("bundle exceeds max_total_bytes")
            artifact_records.append(record)
        mapping_record = _artifact_record(
            evidence_id="mapping-csv-001", role="mapping_csv", source=mapping_path,
            bundle_path="evidence/mapping-input.csv", classification="INTERNAL",
            collected_at_utc=None, owner=None, reviewer=None,
            description="Required source mapping input for the 56.179 correlation report",
            destination_root=output_root, max_file_bytes=args.max_file_bytes,
        )
        if mapping_record["sha256"] != hashes["mapping_csv"]:
            raise BundleError("mapping CSV changed between linkage validation and package copy")
        total_size += mapping_record["size_bytes"]
        if total_size > args.max_total_bytes:
            raise BundleError("bundle exceeds max_total_bytes")
        artifact_records.append(mapping_record)

        index_base = args.attachment_index.parent if args.attachment_index else Path.cwd()
        for row in attachment_rows:
            source = resolve_source(row["source_path"], index_base)
            if source in unique_sources:
                raise BundleError(f"attachment duplicates required source role {unique_sources[source]}")
            unique_sources[source] = row["evidence_id"]
            record = _artifact_record(
                evidence_id=row["evidence_id"], role=row["role"], source=source,
                bundle_path=row["bundle_path"], classification=row["classification"],
                collected_at_utc=row["collected_at_utc"] or None,
                owner=row["owner"] or None, reviewer=row["reviewer"] or None,
                description=row["description"] or None, destination_root=output_root,
                max_file_bytes=args.max_file_bytes,
            )
            total_size += record["size_bytes"]
            artifact_records.append(record)
            if total_size > args.max_total_bytes:
                raise BundleError("bundle exceeds max_total_bytes")

        copied_hashes = {item["role"]: item["sha256"] for item in artifact_records}
        copied_reports = {
            role: validate_report(output_root / REQUIRED_REPORTS[role]["bundle_path"], role)
            for role in REQUIRED_REPORTS
        }
        validate_correlation_links(
            copied_reports["host_report"], copied_reports["csi_report"], copied_reports["node_report"],
            copied_reports["correlation_report"], copied_hashes,
        )

        readme = (
            "Robot Servo System offline evidence bundle\n"
            f"Bundle ID: {args.bundle_id}\n"
            f"Case ID: {args.case_id}\n"
            "Verify with: python robot_ot_evidence_bundle.py verify --bundle <bundle-directory>\n"
            "This package is unsigned. A successful verification checks file bytes against the manifest only.\n"
            "It does not authenticate evidence producers, reviewers, timestamps, or operational claims.\n"
        ).encode("utf-8")
        readme_path = output_root / "README.txt"
        fd = os.open(readme_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as output:
            output.write(readme)
            output.flush()
            os.fsync(output.fileno())
        artifact_records.append({
            "evidence_id": "bundle-readme-001", "role": "package_instructions",
            "bundle_path": "README.txt", "source_basename": "README.txt",
            "source_size_bytes": len(readme), "source_mtime_ns": None,
            "size_bytes": len(readme), "sha256": hashlib.sha256(readme).hexdigest(),
            "media_type": "text/plain", "classification": "INTERNAL",
            "source_kind": "GENERATED_BY_BUNDLE_TOOL",
        })

        required = {}
        for role, spec in REQUIRED_REPORTS.items():
            record = next(item for item in artifact_records if item["role"] == role)
            required[role] = {
                "task_id": spec["task_id"], "evidence_class": spec["evidence_class"],
                "bundle_path": record["bundle_path"], "sha256": record["sha256"],
            }
        manifest = {
            "schema_version": SCHEMA_VERSION, "task_id": TASK_ID,
            "bundle_id": args.bundle_id, "case_id": args.case_id,
            "generated_at_utc": utc_now(), "evidence_class": EVIDENCE_CLASS,
            "decision": DECISION, "production_release_authorized": False,
            "required_reports": required,
            "required_mapping_input": {
                "task_id": "56.179 input mapping CSV",
                "bundle_path": mapping_record["bundle_path"], "sha256": mapping_record["sha256"],
            },
            "integrity": {
                "algorithm": "SHA-256", "manifest_digest_file": "manifest.sha256",
                "manifest_digest_scope": "exact manifest.json byte stream",
                "artifact_digest_scope": "exact byte stream of each listed artifact",
                "signature_status": "UNSIGNED", "signature_verified": False,
                "external_trust_anchor_required": True,
            },
            "artifacts": sorted(artifact_records, key=lambda item: item["bundle_path"]),
            "scope": {
                "network_calls": 0, "kubernetes_api_calls": 0, "cri_calls": 0,
                "csi_rpc_calls": 0, "host_configuration_changed": False,
                "cluster_mutations": 0, "source_files_modified": False,
                "source_files_deleted": False, "signature_created": False,
            },
            "limitations": [
                "This unsigned package only checks artifact bytes against hashes recorded in manifest.json.",
                "manifest.sha256 is a checksum sidecar, not an independent trust anchor; an actor able to replace both manifest and sidecar can rewrite the package undetected.",
                "A successful verification does not authenticate the collector, operator, reviewer, timestamps, source system, or truth of any evidence claim.",
                "A hash proves byte equality relative to a trusted digest, not that a report or attachment is accurate, complete, authorized, or representative.",
                "The package does not assess persistence, application consistency, functional safety, HIL, site acceptance, or production readiness.",
                "Confidential and restricted artifacts require approved access controls and retention outside the public Git repository.",
            ],
        }
        manifest_bytes = (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
        manifest_path = output_root / "manifest.json"
        fd = os.open(manifest_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as output:
            output.write(manifest_bytes)
            output.flush()
            os.fsync(output.fileno())
        manifest_hash = hashlib.sha256(manifest_bytes).hexdigest()
        sidecar = f"{manifest_hash}  manifest.json\n".encode("ascii")
        fd = os.open(output_root / "manifest.sha256", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as output:
            output.write(sidecar)
            output.flush()
            os.fsync(output.fileno())
        return {
            "ok": True, "bundle_id": args.bundle_id, "case_id": args.case_id,
            "output_dir": str(output_root), "artifact_count": len(artifact_records),
            "artifact_bytes": total_size + len(readme), "manifest_sha256": manifest_hash,
            "decision": DECISION, "production_release_authorized": False,
        }
    except Exception:
        shutil.rmtree(output_root, ignore_errors=True)
        raise


def verify_bundle(bundle_dir: Path) -> dict[str, Any]:
    requested_root = bundle_dir.expanduser().absolute()
    if requested_root.is_symlink():
        raise BundleError("bundle path must not be a symlink")
    root = requested_root.resolve(strict=True)
    if not root.is_dir():
        raise BundleError("bundle path must be a real directory")
    manifest_path, sidecar_path = root / "manifest.json", root / "manifest.sha256"
    for required in (manifest_path, sidecar_path):
        try:
            mode = required.lstat().st_mode
        except OSError as exc:
            raise BundleError(f"required bundle file missing: {required.name}") from exc
        if stat.S_ISLNK(mode) or not stat.S_ISREG(mode):
            raise BundleError(f"required bundle file is not a regular file: {required.name}")
    manifest_bytes = manifest_path.read_bytes()
    expected_line = sidecar_path.read_text(encoding="ascii").strip()
    match = re.fullmatch(r"([0-9a-f]{64})  manifest\.json", expected_line)
    expected_hash = match.group(1) if match else ""
    actual_hash = hashlib.sha256(manifest_bytes).hexdigest()
    if expected_hash != actual_hash:
        raise BundleError("manifest.sha256 does not match manifest.json")
    try:
        manifest = json.loads(manifest_bytes.decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise BundleError(f"manifest JSON is invalid: {exc}") from exc
    if not isinstance(manifest, dict):
        raise BundleError("manifest root must be an object")
    if manifest.get("task_id") != TASK_ID or manifest.get("schema_version") != SCHEMA_VERSION:
        raise BundleError("manifest task_id or schema_version is unsupported")
    if manifest.get("evidence_class") != EVIDENCE_CLASS or manifest.get("decision") != DECISION:
        raise BundleError("manifest evidence class or decision is unsupported")
    if manifest.get("production_release_authorized") is not False:
        raise BundleError("manifest must keep production_release_authorized=false")
    integrity = manifest.get("integrity", {})
    if not isinstance(integrity, dict) or any((
        integrity.get("algorithm") != "SHA-256",
        integrity.get("manifest_digest_file") != "manifest.sha256",
        integrity.get("signature_status") != "UNSIGNED",
        integrity.get("signature_verified") is not False,
        integrity.get("external_trust_anchor_required") is not True,
    )):
        raise BundleError("manifest integrity policy is unsupported or not explicitly unsigned")
    scope = manifest.get("scope")
    expected_scope = {
        "network_calls": 0, "kubernetes_api_calls": 0, "cri_calls": 0,
        "csi_rpc_calls": 0, "host_configuration_changed": False,
        "cluster_mutations": 0, "source_files_modified": False,
        "source_files_deleted": False, "signature_created": False,
    }
    if not isinstance(scope, dict) or any(scope.get(key) != value for key, value in expected_scope.items()):
        raise BundleError("manifest scope declarations are invalid")

    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise BundleError("manifest artifacts must be a non-empty array")
    expected_files = {"manifest.json", "manifest.sha256"}
    seen_paths, seen_ids = set(), set()
    total_bytes = 0
    for item in artifacts:
        if not isinstance(item, dict):
            raise BundleError("artifact entries must be objects")
        relative = safe_bundle_path(item.get("bundle_path"))
        evidence_id = item.get("evidence_id")
        if not isinstance(evidence_id, str) or not evidence_id:
            raise BundleError("artifact evidence_id must be non-empty")
        if relative in seen_paths or evidence_id in seen_ids:
            raise BundleError("duplicate artifact path or evidence_id")
        seen_paths.add(relative)
        seen_ids.add(evidence_id)
        file_path = root.joinpath(*PurePosixPath(relative).parts)
        current = root
        for part in PurePosixPath(relative).parts:
            current = current / part
            if current.is_symlink():
                raise BundleError(f"symlink found in bundle artifact path: {relative}")
        try:
            metadata = file_path.lstat()
        except OSError as exc:
            raise BundleError(f"artifact missing: {relative}") from exc
        if not stat.S_ISREG(metadata.st_mode):
            raise BundleError(f"artifact is not a regular file: {relative}")
        digest, hashed_size = hash_regular_file(file_path)
        if metadata.st_size != item.get("size_bytes") or hashed_size != item.get("size_bytes") or digest != item.get("sha256"):
            raise BundleError(f"artifact integrity mismatch: {relative}")
        total_bytes += metadata.st_size
        expected_files.add(relative)

    actual_files = set()
    for path in root.rglob("*"):
        if path.is_symlink():
            raise BundleError(f"unexpected symlink in bundle: {path.relative_to(root)}")
        if path.is_file():
            actual_files.add(path.relative_to(root).as_posix())
    if actual_files != expected_files:
        missing = sorted(expected_files - actual_files)
        extra = sorted(actual_files - expected_files)
        raise BundleError(f"bundle inventory mismatch; missing={missing}, extra={extra}")

    by_role = {item.get("role"): item for item in artifacts}
    for role, expected in REQUIRED_REPORTS.items():
        item = by_role.get(role)
        declared = manifest.get("required_reports", {}).get(role)
        if not item or not isinstance(declared, dict):
            raise BundleError(f"required report missing: {role}")
        if declared.get("task_id") != expected["task_id"] or declared.get("evidence_class") != expected["evidence_class"]:
            raise BundleError(f"required report declaration mismatch: {role}")
        if declared.get("bundle_path") != item.get("bundle_path") or declared.get("sha256") != item.get("sha256"):
            raise BundleError(f"required report digest mismatch: {role}")
    mapping = by_role.get("mapping_csv")
    mapping_declared = manifest.get("required_mapping_input")
    if not mapping or not isinstance(mapping_declared, dict):
        raise BundleError("required mapping CSV is missing")
    if mapping_declared.get("bundle_path") != mapping.get("bundle_path") or mapping_declared.get("sha256") != mapping.get("sha256"):
        raise BundleError("required mapping CSV digest mismatch")

    packaged_reports = {
        role: validate_report(root / by_role[role]["bundle_path"], role)
        for role in REQUIRED_REPORTS
    }
    packaged_hashes = {
        role: by_role[role]["sha256"]
        for role in ("host_report", "csi_report", "node_report")
    }
    packaged_hashes["mapping_csv"] = mapping["sha256"]
    validate_correlation_links(
        packaged_reports["host_report"], packaged_reports["csi_report"], packaged_reports["node_report"],
        packaged_reports["correlation_report"], packaged_hashes,
    )
    return {
        "ok": True, "bundle_id": manifest.get("bundle_id"), "case_id": manifest.get("case_id"),
        "artifact_count": len(artifacts), "artifact_bytes": total_bytes,
        "manifest_sha256": actual_hash, "signature_status": "UNSIGNED",
        "integrity_scope": "FILE_CONTENT_SHA256_VS_MANIFEST", "decision": DECISION,
        "production_release_authorized": False, "limitations": manifest.get("limitations", []),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build", help="build a new four-layer evidence package")
    build.add_argument("--bundle-id", required=True)
    build.add_argument("--case-id", required=True)
    build.add_argument("--host-report", required=True, type=Path)
    build.add_argument("--csi-report", required=True, type=Path)
    build.add_argument("--node-report", required=True, type=Path)
    build.add_argument("--mapping-csv", required=True, type=Path)
    build.add_argument("--correlation-report", required=True, type=Path)
    build.add_argument("--attachment-index", type=Path)
    build.add_argument("--output-dir", required=True, type=Path)
    build.add_argument("--max-file-bytes", type=int, default=DEFAULT_MAX_FILE_BYTES)
    build.add_argument("--max-total-bytes", type=int, default=DEFAULT_MAX_TOTAL_BYTES)
    verify = sub.add_parser("verify", help="verify bundle manifest and all listed files")
    verify.add_argument("--bundle", required=True, type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = build_bundle(args) if args.command == "build" else verify_bundle(args.bundle)
    except (OSError, BundleError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
