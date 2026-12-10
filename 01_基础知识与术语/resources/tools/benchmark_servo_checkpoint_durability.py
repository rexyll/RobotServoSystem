#!/usr/bin/env python3
"""Measure macOS checkpoint fsync syscall latency on the current temporary volume.

This is an observational benchmark, not a durability proof. Results describe only
the current runner, OS, storage stack, and time window.
"""

import argparse
import fcntl
import json
import math
import os
import platform
import statistics
import stat
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path


_MODES = ("os-fsync", "macos-fullfsync")
_PAYLOAD = b"servo-bootstrap-checkpoint-durability-benchmark\n" + (b"x" * 4096)


def _sync_descriptor(fd, mode):
    if mode == "os-fsync":
        os.fsync(fd)
    elif mode == "macos-fullfsync":
        fcntl.fcntl(fd, fcntl.F_FULLFSYNC)
    else:
        raise ValueError(f"unsupported durability mode: {mode}")


def _percentile(values, quantile):
    if not values:
        raise ValueError("percentile requires at least one sample")
    if not 0.0 <= quantile <= 1.0:
        raise ValueError("quantile must be in [0, 1]")
    ordered = sorted(values)
    position = (len(ordered) - 1) * quantile
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return float(ordered[lower])
    fraction = position - lower
    return float(ordered[lower] + (ordered[upper] - ordered[lower]) * fraction)


def _summarize(samples_ns):
    if not samples_ns:
        raise ValueError("at least one timing sample is required")
    return {
        "sample_count": len(samples_ns),
        "p50_us": round(_percentile(samples_ns, 0.50) / 1000.0, 3),
        "p95_us": round(_percentile(samples_ns, 0.95) / 1000.0, 3),
        "p99_us": round(_percentile(samples_ns, 0.99) / 1000.0, 3),
        "mean_us": round(statistics.fmean(samples_ns) / 1000.0, 3),
        "min_us": round(min(samples_ns) / 1000.0, 3),
        "max_us": round(max(samples_ns) / 1000.0, 3),
    }


def run_benchmark(sample_count=100, warmup_count=8):
    if sys.platform != "darwin":
        raise RuntimeError("this benchmark requires a native macOS runner")
    if not hasattr(fcntl, "F_FULLFSYNC"):
        raise RuntimeError("fcntl.F_FULLFSYNC is unavailable in this Python build")
    if not isinstance(sample_count, int) or sample_count < 10:
        raise ValueError("sample_count must be an integer >= 10")
    if not isinstance(warmup_count, int) or warmup_count < 1:
        raise ValueError("warmup_count must be an integer >= 1")

    samples = {
        mode: {"file_sync": [], "parent_directory_sync": []}
        for mode in _MODES
    }
    rounds = warmup_count + sample_count
    with tempfile.TemporaryDirectory(prefix="servo-checkpoint-durability-bench-") as directory:
        root = Path(directory)
        directory_fd = os.open(
            str(root), os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
        )
        try:
            if not stat.S_ISDIR(os.fstat(directory_fd).st_mode):
                raise RuntimeError("temporary benchmark directory descriptor is not a directory")
            for iteration in range(rounds):
                # Alternate policy order to reduce systematic first/second bias.
                modes = _MODES if iteration % 2 == 0 else tuple(reversed(_MODES))
                for mode in modes:
                    temporary_path = root / f".{mode}-{iteration}.tmp"
                    final_path = root / f"{mode}.json"
                    descriptor = os.open(
                        str(temporary_path),
                        os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                        0o600,
                    )
                    try:
                        offset = 0
                        while offset < len(_PAYLOAD):
                            written = os.write(descriptor, _PAYLOAD[offset:])
                            if written <= 0:
                                raise OSError("zero-length write during benchmark setup")
                            offset += written
                        started = time.perf_counter_ns()
                        _sync_descriptor(descriptor, mode)
                        file_elapsed = time.perf_counter_ns() - started
                    finally:
                        os.close(descriptor)

                    try:
                        os.replace(temporary_path, final_path)
                        started = time.perf_counter_ns()
                        _sync_descriptor(directory_fd, mode)
                        directory_elapsed = time.perf_counter_ns() - started
                    except Exception:
                        try:
                            temporary_path.unlink()
                        except FileNotFoundError:
                            pass
                        raise

                    if iteration >= warmup_count:
                        samples[mode]["file_sync"].append(file_elapsed)
                        samples[mode]["parent_directory_sync"].append(directory_elapsed)
        finally:
            os.close(directory_fd)

    return {
        "benchmark_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "environment": {
            "platform": sys.platform,
            "macos_version": platform.mac_ver()[0],
            "machine": platform.machine(),
            "python_version": platform.python_version(),
            "temporary_directory_root": tempfile.gettempdir(),
            "storage_identity": "not captured; no filesystem/device identity is inferred",
        },
        "method": {
            "sample_count_per_mode_and_operation": sample_count,
            "warmup_count_per_mode": warmup_count,
            "payload_bytes": len(_PAYLOAD),
            "timed_regions": {
                "file_sync": "only the fsync/F_FULLFSYNC call after a 4 KiB temporary-file write",
                "parent_directory_sync": "only the fsync/F_FULLFSYNC call after os.replace",
            },
            "policy_order": "alternating per iteration",
            "scope": "ephemeral temporary volume of this GitHub-hosted macOS runner and this run only",
            "not_a_proof": "does not simulate power loss or verify drive/controller cache behavior",
        },
        "results": {
            mode: {
                operation: _summarize(values)
                for operation, values in operations.items()
            }
            for mode, operations in samples.items()
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample-count", type=int, default=100)
    parser.add_argument("--warmup-count", type=int, default=8)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = run_benchmark(args.sample_count, args.warmup_count)
    except (OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    rendered = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
