#!/usr/bin/env python3
"""Run a real otelcol-contrib file_storage SIGKILL/restart smoke with synthetic OTLP logs.

This is a software-level integration test only. It does not emulate power loss,
kernel crashes, storage-device failure, or production/robot OT behavior.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


PINNED_VERSION = "0.166.0"
REPORT_SCHEMA = "robot_ot_file_storage_software_smoke.v1"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def free_tcp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_for_listener(process: subprocess.Popen[Any], host: str, port: int, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    last_error = "listener did not become available"
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Collector exited before listener became ready (code={process.returncode})")
        try:
            with socket.create_connection((host, port), timeout=0.2):
                return
        except OSError as exc:
            last_error = str(exc)
            time.sleep(0.1)
    raise TimeoutError(f"Timed out waiting for {host}:{port}: {last_error}")


def make_otlp_log_payload(event_id: str) -> bytes:
    log_record = {
        "timeUnixNano": str(time.time_ns()),
        "severityNumber": 9,
        "severityText": "INFO",
        "body": {"stringValue": f"robot-ot-file-storage-smoke:{event_id}"},
        "attributes": [
            {"key": "event.id", "value": {"stringValue": event_id}},
            {"key": "test.classification", "value": {"stringValue": "SYNTHETIC"}},
        ],
    }
    payload = {
        "resourceLogs": [
            {
                "resource": {
                    "attributes": [
                        {"key": "service.name", "value": {"stringValue": "robot-ot-filestorage-smoke"}}
                    ]
                },
                "scopeLogs": [
                    {
                        "scope": {"name": "robot-ot-filestorage-smoke", "version": "1.0"},
                        "logRecords": [log_record],
                    }
                ],
            }
        ]
    }
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def post_otlp_log(receiver_port: int, event_id: str) -> None:
    request = urllib.request.Request(
        f"http://127.0.0.1:{receiver_port}/v1/logs",
        data=make_otlp_log_payload(event_id),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        if response.status != 200:
            raise RuntimeError(f"OTLP receiver returned HTTP {response.status}")


def wait_for_database_files(storage_dir: Path, timeout: float) -> list[dict[str, Any]]:
    deadline = time.monotonic() + timeout
    last: list[dict[str, Any]] = []
    while time.monotonic() < deadline:
        observations = []
        for path in storage_dir.rglob("*"):
            try:
                if path.is_file() and path.stat().st_size > 0:
                    observations.append({"name": path.name, "size_bytes": path.stat().st_size})
            except OSError:
                continue
        if observations:
            return sorted(observations, key=lambda item: item["name"])
        last = observations
        time.sleep(0.1)
    raise TimeoutError(f"No non-empty file appeared in file_storage directory: {storage_dir}; last={last}")


def launch_collector(binary: Path, config: Path, env: dict[str, str], log_path: Path):
    log_handle = log_path.open("w", encoding="utf-8")
    process = subprocess.Popen(
        [str(binary), "--config", str(config)],
        stdout=log_handle,
        stderr=subprocess.STDOUT,
        env=env,
    )
    return process, log_handle


def read_collector_logs(paths: list[Path]) -> str:
    chunks = []
    for path in paths:
        try:
            chunks.append(f"\n===== {path.name} =====\n{path.read_text(encoding='utf-8', errors='replace')}")
        except OSError as exc:
            chunks.append(f"\n===== {path.name}: {exc} =====\n")
    return "".join(chunks)


class CapturingSinkHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        if not self.path.endswith("/v1/logs"):
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        if not body:
            self.send_error(400, "empty OTLP payload")
            return
        self.server.payload_hashes.append(hashlib.sha256(body).hexdigest())  # type: ignore[attr-defined]
        self.send_response(200)
        self.send_header("Content-Type", "application/x-protobuf")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, fmt: str, *args: Any) -> None:
        return


def run_smoke(binary: Path, config: Path, events: int, timeout: float, expected_version: str) -> dict[str, Any]:
    if os.name != "posix":
        raise RuntimeError("This smoke requires POSIX SIGKILL semantics (CI target: Linux)")
    if events < 1:
        raise ValueError("events must be at least 1")
    binary = binary.resolve()
    config = config.resolve()
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise FileNotFoundError(f"Collector binary is not executable: {binary}")
    if not config.is_file():
        raise FileNotFoundError(f"Collector config not found: {config}")

    report: dict[str, Any] = {
        "report_schema": REPORT_SCHEMA,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "success": False,
        "data_classification": "SYNTHETIC",
        "evidence_class": "ACTUAL_COLLECTOR_SOFTWARE_SMOKE",
        "production_release_authorized": False,
        "expected_collector_version": expected_version,
        "binary_sha256": sha256_file(binary),
        "config_sha256": sha256_file(config),
        "platform": platform.platform(),
        "python_version": platform.python_version(),
        "accepted_event_count": 0,
        "expected_event_count": events,
        "db_files_nonempty": False,
        "exit_mode": "SIGKILL",
        "restarted_same_storage": False,
        "delivered_request_count": 0,
        "unique_payload_count": 0,
        "duplicate_request_count": 0,
        "missing_event_count": events,
    }

    temp_root = tempfile.TemporaryDirectory(prefix="robot-ot-filestorage-smoke-")
    root = Path(temp_root.name)
    storage_dir = root / "file_storage"
    receiver_port = free_tcp_port()
    sink_port = free_tcp_port()
    env = dict(os.environ)
    env.update(
        {
            "ROBOT_OT_STORAGE_DIR": str(storage_dir),
            "ROBOT_OT_RECEIVER_ENDPOINT": f"127.0.0.1:{receiver_port}",
            "ROBOT_OT_SINK_ENDPOINT": f"http://127.0.0.1:{sink_port}",
        }
    )
    report["receiver_endpoint"] = env["ROBOT_OT_RECEIVER_ENDPOINT"]
    report["sink_endpoint"] = env["ROBOT_OT_SINK_ENDPOINT"]

    processes: list[subprocess.Popen[Any]] = []
    log_handles = []
    log_paths: list[Path] = []
    sink_server: ThreadingHTTPServer | None = None
    sink_thread: threading.Thread | None = None
    started = time.monotonic()

    try:
        version_result = subprocess.run(
            [str(binary), "--version"],
            check=True,
            capture_output=True,
            text=True,
            timeout=15,
        )
        version_text = (version_result.stdout + version_result.stderr).strip()
        report["version_output"] = version_text
        if expected_version not in version_text:
            raise RuntimeError(f"Expected Collector {expected_version}, got: {version_text}")
        report["collector_version"] = expected_version

        validation = subprocess.run(
            [str(binary), "validate", "--config", str(config)],
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
        )
        report["config_validate_returncode"] = validation.returncode
        report["config_validate_output"] = (validation.stdout + validation.stderr).strip()
        if validation.returncode != 0:
            raise RuntimeError(f"Collector config validation failed: {report['config_validate_output']}")

        first_log = root / "collector-first.log"
        process, handle = launch_collector(binary, config, env, first_log)
        processes.append(process)
        log_handles.append(handle)
        log_paths.append(first_log)
        wait_for_listener(process, "127.0.0.1", receiver_port, timeout)

        for index in range(events):
            post_otlp_log(receiver_port, f"robot-ot-smoke-{index:04d}")
            report["accepted_event_count"] += 1

        db_observations = wait_for_database_files(storage_dir, timeout)
        report["db_files_nonempty"] = True
        report["db_files_before_kill"] = db_observations
        report["storage_directory_nonempty"] = True

        process.kill()
        process.wait(timeout=10)
        handle.close()
        report["first_process_exit_code"] = process.returncode
        if process.returncode != -9:
            raise RuntimeError(f"Expected SIGKILL exit code -9, got {process.returncode}")

        second_log = root / "collector-restarted.log"
        restarted, restarted_handle = launch_collector(binary, config, env, second_log)
        processes.append(restarted)
        log_handles.append(restarted_handle)
        log_paths.append(second_log)
        wait_for_listener(restarted, "127.0.0.1", receiver_port, timeout)
        report["restarted_same_storage"] = True

        class SinkServer(ThreadingHTTPServer):
            daemon_threads = True

        sink_server = SinkServer(("127.0.0.1", sink_port), CapturingSinkHandler)
        sink_server.payload_hashes = []  # type: ignore[attr-defined]
        sink_thread = threading.Thread(target=sink_server.serve_forever, daemon=True)
        sink_thread.start()

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            delivered = len(sink_server.payload_hashes)
            if delivered >= events:
                time.sleep(1.0)
                break
            if restarted.poll() is not None:
                raise RuntimeError(f"Restarted Collector exited unexpectedly (code={restarted.returncode})")
            time.sleep(0.1)

        hashes = list(sink_server.payload_hashes)
        unique_hashes = set(hashes)
        report["delivered_request_count"] = len(hashes)
        report["unique_payload_count"] = len(unique_hashes)
        report["duplicate_request_count"] = len(hashes) - len(unique_hashes)
        report["missing_event_count"] = max(0, events - len(unique_hashes))
        report["elapsed_recovery_seconds"] = round(time.monotonic() - started, 3)
        report["sink_payload_hashes"] = hashes
        if len(hashes) != events:
            raise RuntimeError(f"Expected {events} delivered requests, observed {len(hashes)}")
        if len(unique_hashes) != events:
            raise RuntimeError(f"Expected {events} unique payloads, observed {len(unique_hashes)}")
        report["success"] = True

    except Exception as exc:  # produce an auditable failure report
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
    parser.add_argument("--collector", required=True, type=Path, help="Pinned otelcol-contrib executable")
    parser.add_argument("--config", required=True, type=Path, help="file_storage smoke YAML")
    parser.add_argument("--report", required=True, type=Path, help="JSON report output path")
    parser.add_argument("--events", type=int, default=8)
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--expected-version", default=PINNED_VERSION)
    args = parser.parse_args()

    report = run_smoke(args.collector, args.config, args.events, args.timeout, args.expected_version)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    log_path = args.report.with_suffix(args.report.suffix + ".collector.log")
    log_path.write_text(report.get("collector_logs", ""), encoding="utf-8")
    report["collector_log_file"] = str(log_path)
    report.pop("collector_logs", None)
    args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({key: report.get(key) for key in (
        "success", "collector_version", "expected_collector_version", "accepted_event_count",
        "delivered_request_count", "unique_payload_count", "duplicate_request_count",
        "missing_event_count", "db_files_nonempty", "restarted_same_storage",
        "production_release_authorized", "failure_reason"
    )}, indent=2))
    return 0 if report.get("success") else 1


if __name__ == "__main__":
    sys.exit(main())
