#!/usr/bin/env python3
"""Measure complete thermal-bootstrap checkpoint snapshot save and load costs.

This is an observational benchmark. It builds schema-valid synthetic cache entries,
then exercises the production checkpoint save/load functions. It does not perform
bootstrap simulations and does not establish physical storage durability.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import random
import statistics
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

_TOOL_DIR = Path(__file__).resolve().parent
if str(_TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOL_DIR))

from servo_motor_thermal_profile_bootstrap_precision import (  # noqa: E402
    _canonical_checkpoint_path,
    _canonical_sha256,
    _checkpoint_lock,
    _checkpoint_replicate_cache,
    _checkpoint_run_fingerprint,
    _checkpoint_source_fingerprint,
    _load_or_create_checkpoint,
    _save_checkpoint_atomic,
)

_DEFAULT_CASE = (
    _TOOL_DIR.parent
    / "examples"
    / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
)


def _parse_integer_list(value: str, name: str, minimum: int, maximum: int) -> list[int]:
    try:
        values = [int(part.strip()) for part in value.split(",") if part.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{name} must be comma-separated integers") from exc
    if not values:
        raise argparse.ArgumentTypeError(f"{name} must contain at least one value")
    if len(set(values)) != len(values):
        raise argparse.ArgumentTypeError(f"{name} must not contain duplicates")
    if any(item < minimum or item > maximum for item in values):
        raise argparse.ArgumentTypeError(
            f"{name} values must be from {minimum} through {maximum}"
        )
    return values


def _rng_state_json(seed: int) -> list[object]:
    state = random.Random(seed).getstate()
    return [state[0], list(state[1]), state[2]]


def _synthetic_replicate_cache(entry_count: int, attempts_per_entry: int) -> dict:
    """Create deterministic checkpoint states accepted by the production validator."""
    cache = {}
    for entry_index in range(entry_count):
        seed = 710_000 + entry_index
        identity = {
            "benchmark_version": 1,
            "entry_index": entry_index,
            "seed": seed,
            "null_value": 0.25 + entry_index / 1000.0,
            "purpose": "checkpoint_snapshot_size_measurement",
        }
        cache_key = _canonical_sha256(identity)
        fit_values = [0.51 + entry_index / 100_000.0, 52.0 + entry_index / 100.0]
        unrestricted_fit = {
            "values": fit_values,
            "score": 1.25 + entry_index / 1000.0,
            "converged": True,
            "sweeps": 2,
            "start_index": 0,
            "retained_start_candidate": False,
        }
        constrained_fit = {
            "values": [identity["null_value"], fit_values[1]],
            "score": 1.75 + entry_index / 1000.0,
            "converged": True,
            "sweeps": 2,
        }
        attempts = [
            {
                "lr": 0.1 + attempt_index / 10_000.0,
                "failed": False,
                "nonnested_numerical": 0,
                "unrestricted_nonconverged": 0,
                "constrained_nonconverged": 0,
                "optimizer_fit_invocations": 2,
                "optimizer_sweeps_completed": 4,
            }
            for attempt_index in range(attempts_per_entry)
        ]
        cache[cache_key] = {
            "state_version": 2,
            "case_fingerprint": cache_key,
            "seed": seed,
            "null_value": identity["null_value"],
            "attempt_records": attempts,
            "rng_state": _rng_state_json(seed),
            "observed": {
                "unrestricted_fit": unrestricted_fit,
                "constrained_observed_fit": constrained_fit,
                "observed_lr": 0.5,
                "null_means": [[25.1, 26.8], [26.3, 27.0]],
                "optimizer_fit_invocations": 2,
                "optimizer_sweeps_completed": 4,
            },
        }
    return _checkpoint_replicate_cache(cache)


def _snapshot_rewrite_factor(
    snapshot_write_bytes: int, cache_json_bytes: int, cache_entries: int
) -> float | None:
    if cache_entries == 0:
        return None
    return round(snapshot_write_bytes / max(1, cache_json_bytes), 6)


def _summarize(samples_ns: list[int]) -> dict:
    if not samples_ns:
        raise ValueError("at least one sample is required")
    ordered = sorted(samples_ns)

    def percentile(q: float) -> float:
        position = (len(ordered) - 1) * q
        lower = math.floor(position)
        upper = math.ceil(position)
        if lower == upper:
            return float(ordered[lower])
        fraction = position - lower
        return float(ordered[lower] + (ordered[upper] - ordered[lower]) * fraction)

    return {
        "sample_count": len(samples_ns),
        "p50_ms": round(percentile(0.50) / 1_000_000.0, 6),
        "p95_ms": round(percentile(0.95) / 1_000_000.0, 6),
        "p99_ms": round(percentile(0.99) / 1_000_000.0, 6),
        "mean_ms": round(statistics.fmean(samples_ns) / 1_000_000.0, 6),
        "min_ms": round(min(samples_ns) / 1_000_000.0, 6),
        "max_ms": round(max(samples_ns) / 1_000_000.0, 6),
    }


def _measure_snapshot_scenario(
    case: dict,
    entry_count: int,
    attempts_per_entry: int,
    sample_count: int,
    warmup_count: int,
    durability_mode: str,
) -> dict:
    cache = _synthetic_replicate_cache(entry_count, attempts_per_entry)
    cache_bytes = len(
        json.dumps(cache, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    )
    digest_samples = []
    render_encode_samples = []
    save_samples = []
    load_samples = []

    with tempfile.TemporaryDirectory(prefix="servo-checkpoint-snapshot-bench-") as directory:
        root = Path(directory)
        checkpoint_path = _canonical_checkpoint_path(root / "checkpoint.json")
        # Match the production CLI's POSIX path: hold the sidecar lock and use
        # the pinned parent-directory descriptor for checkpoint reads and writes.
        with _checkpoint_lock(checkpoint_path, case) as parent_dir_fd:
            checkpoint, resumed = _load_or_create_checkpoint(
                checkpoint_path, case, parent_dir_fd=parent_dir_fd
            )
            if resumed:
                raise RuntimeError("fresh benchmark directory unexpectedly resumed a checkpoint")
            checkpoint["replicate_cache"] = cache

            # Establish a valid snapshot before timing; setup cost is intentionally excluded.
            _save_checkpoint_atomic(
                checkpoint_path, checkpoint, durability_mode,
                parent_dir_fd=parent_dir_fd,
            )
            snapshot_bytes = checkpoint_path.stat().st_size

            for iteration in range(warmup_count + sample_count):
                integrity_payload = dict(checkpoint)
                integrity_payload.pop("integrity_sha256", None)

                started = time.perf_counter_ns()
                digest = _canonical_sha256(integrity_payload)
                digest_elapsed = time.perf_counter_ns() - started

                rendered_payload = dict(integrity_payload)
                rendered_payload["integrity_sha256"] = digest
                started = time.perf_counter_ns()
                rendered = json.dumps(
                    rendered_payload, ensure_ascii=False, indent=2, allow_nan=False
                ) + "\n"
                encoded = rendered.encode("utf-8")
                render_elapsed = time.perf_counter_ns() - started

                started = time.perf_counter_ns()
                _save_checkpoint_atomic(
                    checkpoint_path, checkpoint, durability_mode,
                    parent_dir_fd=parent_dir_fd,
                )
                save_elapsed = time.perf_counter_ns() - started

                started = time.perf_counter_ns()
                loaded, loaded_existing = _load_or_create_checkpoint(
                    checkpoint_path, case, parent_dir_fd=parent_dir_fd
                )
                load_elapsed = time.perf_counter_ns() - started
                if not loaded_existing or len(loaded["replicate_cache"]) != entry_count:
                    raise RuntimeError("checkpoint reload did not preserve the synthetic cache")

                if iteration >= warmup_count:
                    digest_samples.append(digest_elapsed)
                    render_encode_samples.append(render_elapsed)
                    save_samples.append(save_elapsed)
                    load_samples.append(load_elapsed)

            final_bytes = checkpoint_path.stat().st_size
            if final_bytes != snapshot_bytes:
                raise RuntimeError("checkpoint snapshot size changed during a fixed-payload benchmark")

    total_snapshot_write_bytes = snapshot_bytes * sample_count
    return {
        "cache_shape": {
            "cache_entries": entry_count,
            "attempts_per_entry": attempts_per_entry,
            "attempt_records_total": entry_count * attempts_per_entry,
            "observed_fit_payloads": entry_count,
            "cache_json_bytes": cache_bytes,
        },
        "snapshot": {
            "checkpoint_file_bytes": snapshot_bytes,
            "measured_full_snapshot_save_count": sample_count,
            "measured_full_snapshot_write_bytes": total_snapshot_write_bytes,
            "snapshot_rewrite_factor_vs_cache_json": _snapshot_rewrite_factor(
                total_snapshot_write_bytes, cache_bytes, entry_count
            ),
        },
        "timings": {
            "canonical_integrity_digest": _summarize(digest_samples),
            "pretty_json_render_and_utf8_encode": _summarize(render_encode_samples),
            "complete_atomic_checkpoint_save": _summarize(save_samples),
            "checkpoint_load_parse_integrity_and_cache_validation": _summarize(load_samples),
        },
    }


def run_benchmark(
    case_path: Path = _DEFAULT_CASE,
    entry_counts: list[int] | None = None,
    attempt_counts: list[int] | None = None,
    sample_count: int = 5,
    warmup_count: int = 1,
    durability_mode: str = "os-fsync",
) -> dict:
    if entry_counts is None:
        entry_counts = [0, 1, 8, 32]
    if attempt_counts is None:
        attempt_counts = [20, 100, 500]
    if sample_count < 3:
        raise ValueError("sample_count must be at least 3 for useful tail-percentile observations")
    if warmup_count < 1:
        raise ValueError("warmup_count must be at least 1")
    if not entry_counts or any(value < 0 for value in entry_counts):
        raise ValueError("entry_counts must be non-empty and non-negative")
    if os.name != "posix":
        raise RuntimeError("the complete checkpoint snapshot benchmark requires POSIX flock and dir_fd support")
    if not attempt_counts or any(value < 1 or value > 500 for value in attempt_counts):
        raise ValueError("attempt_counts must be from 1 through 500")
    if durability_mode not in ("os-fsync", "macos-fullfsync"):
        raise ValueError("unsupported durability mode")

    case_path = Path(case_path).expanduser().resolve()
    case = json.loads(case_path.read_text(encoding="utf-8"))
    run_definition_sha256 = _checkpoint_run_fingerprint(case)
    source_fingerprint_sha256 = _checkpoint_source_fingerprint()
    scenarios = []
    for entry_count in entry_counts:
        counts = [0] if entry_count == 0 else attempt_counts
        for attempts_per_entry in counts:
            scenarios.append(
                _measure_snapshot_scenario(
                    case,
                    entry_count,
                    attempts_per_entry,
                    sample_count,
                    warmup_count,
                    durability_mode,
                )
            )

    temporary_directory = Path(tempfile.gettempdir())
    stat_info = os.stat(temporary_directory)
    statvfs = os.statvfs(temporary_directory) if hasattr(os, "statvfs") else None
    return {
        "benchmark_version": 1,
        "benchmark_kind": "complete_checkpoint_snapshot_save_load",
        "generated_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "run_definition_sha256": run_definition_sha256,
        "source_fingerprint_sha256": source_fingerprint_sha256,
        "environment": {
            "platform": sys.platform,
            "system": platform.platform(),
            "machine": platform.machine(),
            "python_implementation": platform.python_implementation(),
            "python_version": platform.python_version(),
            "git_commit": os.environ.get("GITHUB_SHA"),
            "temporary_directory_root": str(temporary_directory),
            "temporary_directory_device_id": stat_info.st_dev,
            "filesystem_fragment_size_bytes": (
                statvfs.f_frsize if statvfs is not None else None
            ),
            "storage_identity": "device/model identity not captured",
            "durability_mode": durability_mode,
        },
        "method": {
            "case_input": str(case_path),
            "synthetic_cache_only": True,
            "bootstrap_simulations_executed": False,
            "warmup_count_per_scenario": warmup_count,
            "measured_sample_count_per_scenario": sample_count,
            "save_measurement": "production _save_checkpoint_atomic with the production POSIX parent_dir_fd branch, including digest, render, encode, complete temp-file write, file sync, replace and parent-directory sync",
            "load_measurement": "production _load_or_create_checkpoint with the pinned parent directory descriptor, including read, JSON parse, integrity and environment/source identity checks, and full replicate-cache validation",
            "checkpoint_lock": "production _checkpoint_lock is held for the scenario, matching the CLI lock lifetime; acquisition time is excluded from per-save/per-load samples",
            "phase_measurements": "canonical digest and pretty JSON render/UTF-8 encode are measured separately; these timings overlap work included in complete save and must not be added to save time",
            "limitations": [
                "synthetic cache records are schema-valid representative payloads, not optimizer output from a thermal calibration",
                "temporary-directory results describe only this runner and current filesystem",
                "does not simulate power loss or prove physical-device cache behavior",
                "percentiles are descriptive; small sample counts have limited tail precision",
            ],
        },
        "scenarios": scenarios,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=Path, default=_DEFAULT_CASE)
    parser.add_argument(
        "--entry-counts",
        type=lambda value: _parse_integer_list(value, "entry-counts", 0, 4000),
        default=[0, 1, 8, 32],
    )
    parser.add_argument(
        "--attempt-counts",
        type=lambda value: _parse_integer_list(value, "attempt-counts", 1, 500),
        default=[20, 100, 500],
    )
    parser.add_argument("--sample-count", type=int, default=5)
    parser.add_argument("--warmup-count", type=int, default=1)
    parser.add_argument(
        "--durability-mode",
        choices=("os-fsync", "macos-fullfsync"),
        default="os-fsync",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = run_benchmark(
            args.case,
            args.entry_counts,
            args.attempt_counts,
            args.sample_count,
            args.warmup_count,
            args.durability_mode,
        )
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    rendered = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
