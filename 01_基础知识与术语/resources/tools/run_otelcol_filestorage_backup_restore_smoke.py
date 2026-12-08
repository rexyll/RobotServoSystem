#!/usr/bin/env python3
"""Exercise a quiesced file_storage copy and restore with a pinned Collector binary.

This is a software-level test using synthetic OTLP logs and temporary local
directories. The backup and restore copies stay on the same CI host; this does
not prove independent-site backup, volume snapshots, power-loss durability, or
production disaster recovery.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from http.server import ThreadingHTTPServer

from run_otelcol_filestorage_restart_smoke import (
    PINNED_VERSION,
    CapturingSinkHandler,
    free_tcp_port,
    launch_collector,
    post_otlp_log,
    read_collector_logs,
    sha256_file,
    wait_for_database_files,
    wait_for_listener,
)

REPORT_SCHEMA = "robot_ot_filestorage_backup_restore_smoke.v1"


def storage_manifest(storage_dir: Path) -> list[dict[str, Any]]:
    """Hash each regular file by path, size, and content digest."""
    if not storage_dir.is_dir():
        raise FileNotFoundError(f"Storage directory does not exist: {storage_dir}")
    manifest: list[dict[str, Any]] = []
    for path in sorted(storage_dir.rglob("*")):
        if path.is_symlink():
            raise RuntimeError(f"Symlinks are not accepted in the storage manifest: {path}")
        if path.is_file():
            manifest.append({
                "relative_path": path.relative_to(storage_dir).as_posix(),
                "size_bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            })
    if not manifest:
        raise RuntimeError(f"Storage directory contains no regular files: {storage_dir}")
    return manifest


def manifest_sha256(manifest: list[dict[str, Any]]) -> str:
    payload = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def graceful_stop(process: subprocess.Popen[Any], timeout: float) -> int:
    if process.poll() is not None:
        raise RuntimeError(f"Collector exited before planned shutdown (code={process.returncode})")
    process.send_signal(signal.SIGTERM)
    try:
        code = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError("Collector did not complete a graceful SIGTERM shutdown") from exc
    if code != 0:
        raise RuntimeError(f"Collector graceful shutdown returned exit code {code}")
    return code


def run_backup_restore(
    binary: Path, config: Path, events: int, timeout: float, expected_version: str
) -> dict[str, Any]:
    if os.name != "posix":
        raise RuntimeError("This smoke requires POSIX signal semantics (CI target: Linux)")
    if events < 1:
        raise ValueError("events must be at least 1")
    binary = binary.resolve()
    config = config.resolve()
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise FileNotFoundError(f"Collector binary is not executable: {binary}")
    if not config.is_file():
        raise FileNotFoundError(f"Collector config not found: {config}")

    temp_root = tempfile.TemporaryDirectory(prefix="robot-ot-filestorage-backup-restore-")
    root = Path(temp_root.name)
    source_storage = root / "source-storage"
    backup_storage = root / "quiesced-backup"
    restored_storage = root / "restored-storage"
    receiver_port = free_tcp_port()
    sink_port = free_tcp_port()
    env = dict(os.environ)
    env.update({
        "ROBOT_OT_STORAGE_DIR": str(source_storage),
        "ROBOT_OT_RECEIVER_ENDPOINT": f"127.0.0.1:{receiver_port}",
        "ROBOT_OT_SINK_ENDPOINT": f"http://127.0.0.1:{sink_port}",
    })

    report: dict[str, Any] = {
        "report_schema": REPORT_SCHEMA,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "success": False,
        "data_classification": "SYNTHETIC",
        "evidence_class": "ACTUAL_COLLECTOR_SOFTWARE_BACKUP_RESTORE_SMOKE",
        "production_release_authorized": False,
        "independent_failure_domain": False,
        "expected_collector_version": expected_version,
        "binary_sha256": sha256_file(binary),
        "config_sha256": sha256_file(config),
        "platform": platform.platform(),
        "python_version": platform.python_version(),
        "source_storage_path": str(source_storage),
        "backup_storage_path": str(backup_storage),
        "restore_storage_path": str(restored_storage),
        "expected_event_count": events,
        "accepted_event_count": 0,
        "source_shutdown_signal": "SIGTERM",
        "source_exit_code": None,
        "quiesced_shutdown": False,
        "backup_created_after_quiesce": False,
        "backup_method": "quiesced_directory_copy_same_host",
        "source_backup_manifest_match": False,
        "backup_restore_manifest_match": False,
        "source_unchanged_after_restore": False,
        "backup_unchanged_after_restore": False,
        "restored_from_backup": False,
        "restored_storage_is_distinct": False,
        "delivered_request_count": 0,
        "unique_payload_count": 0,
        "duplicate_request_count": 0,
        "missing_event_count": events,
    }
    processes: list[subprocess.Popen[Any]] = []
    log_handles = []
    log_paths: list[Path] = []
    sink_server: ThreadingHTTPServer | None = None
    sink_thread: threading.Thread | None = None
    started = time.monotonic()

    try:
        version_result = subprocess.run(
            [str(binary), "--version"], check=True, capture_output=True,
            text=True, timeout=15,
        )
        version_text = (version_result.stdout + version_result.stderr).strip()
        report["version_output"] = version_text
        if expected_version not in version_text:
            raise RuntimeError(f"Expected Collector {expected_version}, got: {version_text}")
        report["collector_version"] = expected_version

        validation = subprocess.run(
            [str(binary), "validate", "--config", str(config)],
            capture_output=True, text=True, env=env, timeout=30,
        )
        report["config_validate_returncode"] = validation.returncode
        report["config_validate_output"] = (validation.stdout + validation.stderr).strip()
        if validation.returncode != 0:
            raise RuntimeError(f"Collector config validation failed: {report['config_validate_output']}")

        source_log = root / "collector-source.log"
        source_process, source_handle = launch_collector(binary, config, env, source_log)
        processes.append(source_process)
        log_handles.append(source_handle)
        log_paths.append(source_log)
        wait_for_listener(source_process, "127.0.0.1", receiver_port, timeout)

        for index in range(events):
            post_otlp_log(receiver_port, f"robot-ot-backup-restore-{index:04d}")
            report["accepted_event_count"] += 1

        report["source_db_files_before_shutdown"] = wait_for_database_files(source_storage, timeout)
        report["source_exit_code"] = graceful_stop(source_process, timeout)
        source_handle.close()
        report["quiesced_shutdown"] = True

        source_manifest = storage_manifest(source_storage)
        report["source_file_count"] = len(source_manifest)
        report["source_manifest_sha256"] = manifest_sha256(source_manifest)

        shutil.copytree(source_storage, backup_storage, copy_function=shutil.copy2)
        report["backup_created_after_quiesce"] = True
        backup_manifest = storage_manifest(backup_storage)
        report["backup_file_count"] = len(backup_manifest)
        report["backup_manifest_sha256"] = manifest_sha256(backup_manifest)
        report["source_backup_manifest_match"] = source_manifest == backup_manifest

        shutil.copytree(backup_storage, restored_storage, copy_function=shutil.copy2)
        restore_manifest = storage_manifest(restored_storage)
        report["restore_file_count"] = len(restore_manifest)
        report["restore_manifest_sha256_before_start"] = manifest_sha256(restore_manifest)
        report["backup_restore_manifest_match"] = backup_manifest == restore_manifest
        report["restored_storage_is_distinct"] = (
            len({source_storage.resolve(), backup_storage.resolve(), restored_storage.resolve()}) == 3
        )

        restored_env = dict(env)
        restored_env["ROBOT_OT_STORAGE_DIR"] = str(restored_storage)
        restore_log = root / "collector-restored.log"
        restored_process, restored_handle = launch_collector(binary, config, restored_env, restore_log)
        processes.append(restored_process)
        log_handles.append(restored_handle)
        log_paths.append(restore_log)
        wait_for_listener(restored_process, "127.0.0.1", receiver_port, timeout)
        report["restored_from_backup"] = True

        class SinkServer(ThreadingHTTPServer):
            daemon_threads = True

        sink_server = SinkServer(("127.0.0.1", sink_port), CapturingSinkHandler)
        sink_server.payload_hashes = []  # type: ignore[attr-defined]
        sink_thread = threading.Thread(target=sink_server.serve_forever, daemon=True)
        sink_thread.start()

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if len(sink_server.payload_hashes) >= events:
                time.sleep(1.0)
                break
            if restored_process.poll() is not None:
                raise RuntimeError(
                    f"Restored Collector exited unexpectedly (code={restored_process.returncode})"
                )
            time.sleep(0.1)

        hashes = list(sink_server.payload_hashes)
        unique_hashes = set(hashes)
        report["delivered_request_count"] = len(hashes)
        report["unique_payload_count"] = len(unique_hashes)
        report["duplicate_request_count"] = len(hashes) - len(unique_hashes)
        report["missing_event_count"] = max(0, events - len(unique_hashes))
        report["elapsed_recovery_seconds"] = round(time.monotonic() - started, 3)

        report["source_unchanged_after_restore"] = (
            source_manifest == storage_manifest(source_storage)
        )
        report["backup_unchanged_after_restore"] = (
            backup_manifest == storage_manifest(backup_storage)
        )

        if not report["source_backup_manifest_match"]:
            raise RuntimeError("Quiesced source and backup manifests differ")
        if not report["backup_restore_manifest_match"]:
            raise RuntimeError("Backup and restored-copy manifests differ before restore startup")
        if not report["source_unchanged_after_restore"] or not report["backup_unchanged_after_restore"]:
            raise RuntimeError("Restore run modified the source or backup copy")
        if len(hashes) != events or len(unique_hashes) != events:
            raise RuntimeError(
                f"Expected {events} unique restored deliveries, observed {len(hashes)} requests "
                f"and {len(unique_hashes)} unique payloads"
            )
        report["success"] = True

    except Exception as exc:
        report["failure_reason"] = f"{type(exc).__name__}: {exc}"
        report["elapsed_recovery_seconds"] = round(time.monotonic() - started, 3)
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
        for handle in log_handles:
            if not handle.closed:
                handle.close()
        if sink_server is not None:
            sink_server.shutdown()
            sink_server.server_close()
        if sink_thread is not None:
            sink_thread.join(timeout=2)
        report["collector_logs"] = read_collector_logs(log_paths)
        temp_root.cleanup()
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collector", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--events", type=int, default=8)
    parser.add_argument("--timeout", type=float, default=45.0)
    parser.add_argument("--expected-version", default=PINNED_VERSION)
    args = parser.parse_args()
    report = run_backup_restore(args.collector, args.config, args.events, args.timeout, args.expected_version)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    log_path = args.report.with_suffix(args.report.suffix + ".collector.log")
    log_path.write_text(report.get("collector_logs", ""), encoding="utf-8")
    report["collector_log_file"] = str(log_path)
    report.pop("collector_logs", None)
    args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    keys = (
        "success", "collector_version", "quiesced_shutdown", "source_exit_code",
        "source_backup_manifest_match", "backup_restore_manifest_match", "restored_from_backup",
        "accepted_event_count", "delivered_request_count", "unique_payload_count",
        "duplicate_request_count", "missing_event_count", "source_unchanged_after_restore",
        "backup_unchanged_after_restore", "independent_failure_domain",
        "production_release_authorized", "failure_reason",
    )
    print(json.dumps({key: report.get(key) for key in keys}, indent=2))
    return 0 if report.get("success") else 1


if __name__ == "__main__":
    sys.exit(main())
