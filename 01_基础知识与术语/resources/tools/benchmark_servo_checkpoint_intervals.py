#!/usr/bin/env python3
"""Compare end-to-end checkpoint intervals and controlled interruption recovery.

Runs the real precision CLI with a fixed synthetic case and records complete
snapshot writes, CLI wall time, simulated replicates, and replay after interruption.
No production checkpoint format or runtime code is changed.
"""
from __future__ import annotations

import argparse
import hashlib
import contextlib
import io
import json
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

import servo_motor_thermal_profile_bootstrap as bootstrap_module  # noqa: E402
import servo_motor_thermal_profile_bootstrap_precision as precision_module  # noqa: E402

_DEFAULT_CASE = (
    _TOOL_DIR.parent
    / "examples"
    / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
)


class _InjectedInterruption(BaseException):
    """Bypass CLI Exception handlers after a known unsaved progress callback."""


def _parse_intervals(value: str) -> list[int]:
    try:
        intervals = [int(part.strip()) for part in value.split(",") if part.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("intervals must be comma-separated integers") from exc
    if not intervals:
        raise argparse.ArgumentTypeError("at least one checkpoint interval is required")
    if len(set(intervals)) != len(intervals):
        raise argparse.ArgumentTypeError("checkpoint intervals must be unique")
    if any(interval < 1 or interval > 100 for interval in intervals):
        raise argparse.ArgumentTypeError("checkpoint intervals must be from 1 through 100")
    return intervals


def _total_attempts(cache: dict) -> int:
    return sum(
        len(state.get("attempt_records", []))
        for state in cache.values()
        if isinstance(state, dict)
    )


def _cache_entry_count(cache: dict) -> int:
    return sum(isinstance(state, dict) for state in cache.values())


def _new_cache_attempt_count(before: dict, after: dict) -> int:
    before_total = _total_attempts(before)
    after_total = _total_attempts(after)
    if after_total < before_total:
        raise RuntimeError("checkpoint cache attempt count decreased during resume")
    return after_total - before_total


def _cache_attempts_sha256(cache: dict) -> str:
    rendered = json.dumps(
        cache, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        allow_nan=False,
    )
    return hashlib.sha256(rendered.encode("utf-8")).hexdigest()


class _Recorder:
    def __init__(self):
        self.phase = "normal"
        self.save_events: list[dict] = []
        self.simulations_by_phase: dict[str, int] = {}

    @contextlib.contextmanager
    def installed(self):
        original_save = precision_module._save_checkpoint_atomic
        original_simulate = bootstrap_module._simulate_runs

        def measured_save(*args, **kwargs):
            started = time.perf_counter_ns()
            result = original_save(*args, **kwargs)
            elapsed = time.perf_counter_ns() - started
            checkpoint_path = Path(args[0])
            self.save_events.append({
                "phase": self.phase,
                "elapsed_ns": elapsed,
                "snapshot_bytes": checkpoint_path.stat().st_size,
            })
            return result

        def measured_simulate(*args, **kwargs):
            self.simulations_by_phase[self.phase] = (
                self.simulations_by_phase.get(self.phase, 0) + 1
            )
            return original_simulate(*args, **kwargs)

        precision_module._save_checkpoint_atomic = measured_save
        bootstrap_module._simulate_runs = measured_simulate
        try:
            yield
        finally:
            precision_module._save_checkpoint_atomic = original_save
            bootstrap_module._simulate_runs = original_simulate

    def phase_summary(self, phase: str) -> dict:
        events = [item for item in self.save_events if item["phase"] == phase]
        return {
            "checkpoint_write_count": len(events),
            "checkpoint_save_wall_time_ms": round(
                sum(item["elapsed_ns"] for item in events) / 1_000_000.0, 6
            ),
            "snapshot_write_bytes_total": sum(
                item["snapshot_bytes"] for item in events
            ),
            "snapshot_sizes_bytes": [
                item["snapshot_bytes"] for item in events
            ],
            "simulated_replicates": self.simulations_by_phase.get(phase, 0),
        }


def _invoke_cli(
    case_path: Path,
    checkpoint_path: Path,
    output_path: Path,
    interval: int,
) -> tuple[dict, int]:
    argv = [
        str(_TOOL_DIR / "servo_motor_thermal_profile_bootstrap_precision.py"),
        str(case_path),
        "--checkpoint",
        str(checkpoint_path),
        "--output",
        str(output_path),
        "--checkpoint-every-replicates",
        str(interval),
    ]
    previous_argv = sys.argv
    sys.argv = argv
    started = time.perf_counter_ns()
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            exit_code = precision_module.main()
    finally:
        elapsed = time.perf_counter_ns() - started
        sys.argv = previous_argv
    if exit_code != 0:
        raise RuntimeError(f"precision CLI returned exit code {exit_code}")
    if not output_path.is_file():
        raise RuntimeError("precision CLI did not create its result output")
    result = json.loads(output_path.read_text(encoding="utf-8"))
    return result, elapsed


def _run_complete_workload(case_path: Path, interval: int) -> dict:
    recorder = _Recorder()
    with tempfile.TemporaryDirectory(prefix=f"servo-checkpoint-interval-{interval}-") as directory:
        root = Path(directory)
        checkpoint_path = root / "checkpoint.json"
        output_path = root / "result.json"
        with recorder.installed():
            result, elapsed_ns = _invoke_cli(
                case_path, checkpoint_path, output_path, interval
            )
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        metrics = recorder.phase_summary("normal")
        cli_writes = result["checkpointing"]["checkpoint_write_count"]
        if cli_writes != metrics["checkpoint_write_count"]:
            raise RuntimeError(
                "instrumented checkpoint write count disagrees with CLI metadata"
            )
        if result["checkpointing"]["status"] != "COMPLETED":
            raise RuntimeError("precision CLI did not complete the checkpoint")
        cache = checkpoint["replicate_cache"]
        attempts = _total_attempts(cache)
        if metrics["simulated_replicates"] != attempts:
            raise RuntimeError(
                "simulated replicate count disagrees with persisted attempt records"
            )
        return {
            "checkpoint_every_replicates": interval,
            "status": result["overall_status"],
            "total_cli_wall_time_ms": round(elapsed_ns / 1_000_000.0, 6),
            "checkpoint": {
                **metrics,
                "final_checkpoint_file_bytes": checkpoint_path.stat().st_size,
                "cache_entries": _cache_entry_count(cache),
                "attempt_records_retained": attempts,
                "attempt_records_sha256": _cache_attempts_sha256(cache),
                "resume_count": checkpoint["resume_count"],
                "checkpoint_write_count_reported_by_cli": cli_writes,
            },
            "work": {
                "configuration_runs_completed": result["experiment_design"]["configuration_runs_completed"],
                "configuration_runs_planned": result["experiment_design"]["configuration_runs_planned"],
                "cache_entries_reported": result["bootstrap_replicate_cache_summary"]["cache_entries"],
                "bootstrap_replicates_requested": result["bootstrap_replicate_cache_summary"]["work_and_reuse_metrics"]["bootstrap_replicates_requested"],
                "bootstrap_replicates_reused": result["bootstrap_replicate_cache_summary"]["work_and_reuse_metrics"]["bootstrap_replicates_reused"],
                "bootstrap_replicates_computed": result["bootstrap_replicate_cache_summary"]["work_and_reuse_metrics"]["bootstrap_replicates_computed"],
            },
        }


def _run_interruption_recovery(case_path: Path, interval: int) -> dict:
    recorder = _Recorder()
    with tempfile.TemporaryDirectory(prefix=f"servo-checkpoint-recovery-{interval}-") as directory:
        root = Path(directory)
        checkpoint_path = root / "checkpoint.json"
        output_path = root / "interrupted-result.json"
        original_assessment = precision_module.assess_bootstrap_profile_precision
        interruption = {}

        def interrupting_assessment(case, bootstrap_replicate_cache=None, checkpoint_callback=None):
            callback_count = 0

            def progress(updated_cache):
                nonlocal callback_count
                callback_count += 1
                if callback_count == interval + 1:
                    durable = json.loads(checkpoint_path.read_text(encoding="utf-8"))
                    durable_attempts = _total_attempts(durable["replicate_cache"])
                    memory_attempts = _total_attempts(updated_cache)
                    interruption.update({
                        "progress_callbacks_before_interruption": callback_count,
                        "durable_attempt_records": durable_attempts,
                        "in_memory_attempt_records": memory_attempts,
                        "durable_checkpoint_file_bytes": checkpoint_path.stat().st_size,
                        "uncommitted_attempt_records": memory_attempts - durable_attempts,
                    })
                    raise _InjectedInterruption(
                        "controlled interruption after in-memory progress and before the next CLI checkpoint callback"
                    )
                if checkpoint_callback is not None:
                    checkpoint_callback(updated_cache)

            return original_assessment(
                case, bootstrap_replicate_cache, progress
            )

        recorder.phase = "interrupted_first_run"
        try:
            with recorder.installed():
                precision_module.assess_bootstrap_profile_precision = interrupting_assessment
                try:
                    _invoke_cli(
                        case_path, checkpoint_path, output_path, interval
                    )
                except _InjectedInterruption:
                    pass
                else:
                    raise RuntimeError(
                        "interruption point was not reached; workload may be too small"
                    )
                finally:
                    precision_module.assess_bootstrap_profile_precision = original_assessment

                if not checkpoint_path.is_file():
                    raise RuntimeError("interruption did not leave a durable checkpoint")
                durable_checkpoint = json.loads(
                    checkpoint_path.read_text(encoding="utf-8")
                )
                durable_attempts = _total_attempts(
                    durable_checkpoint["replicate_cache"]
                )
                if durable_attempts != interruption.get("durable_attempt_records"):
                    raise RuntimeError("durable attempt count changed after interruption")
                if interruption.get("uncommitted_attempt_records") != 1:
                    raise RuntimeError(
                        "controlled interruption should leave exactly one unsaved attempt"
                    )

                before_recovery_cache = durable_checkpoint["replicate_cache"]
                before_recovery_attempts = _total_attempts(before_recovery_cache)
                recorder.phase = "resume"
                recovery_output = root / "recovered-result.json"
                result, recovery_elapsed_ns = _invoke_cli(
                    case_path, checkpoint_path, recovery_output, interval
                )

            final_checkpoint = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            final_cache = final_checkpoint["replicate_cache"]
            final_attempts = _total_attempts(final_cache)
            recovery_simulations = recorder.simulations_by_phase.get("resume", 0)
            expected_new_attempts = _new_cache_attempt_count(
                before_recovery_cache, final_cache
            )
            if recovery_simulations != expected_new_attempts:
                raise RuntimeError(
                    "recovery simulation count disagrees with new persisted attempt records"
                )
            if result["checkpointing"]["status"] != "COMPLETED":
                raise RuntimeError("recovery CLI did not complete checkpoint")
            return {
                "checkpoint_every_replicates": interval,
                "recovery_cli_wall_time_ms": round(
                    recovery_elapsed_ns / 1_000_000.0, 6
                ),
                "interruption": {
                    **interruption,
                    "pre_interruption_checkpoint_io": recorder.phase_summary(
                        "interrupted_first_run"
                    ),
                    "durable_checkpoint_attempt_records": durable_attempts,
                    "durable_checkpoint_file_bytes": interruption[
                        "durable_checkpoint_file_bytes"
                    ],
                },
                "recovery": {
                    **recorder.phase_summary("resume"),
                    "resumed_attempt_records_before": before_recovery_attempts,
                    "attempt_records_after_recovery": final_attempts,
                    "new_attempt_records_during_recovery": expected_new_attempts,
                    "uncommitted_attempts_replayed": interruption[
                        "uncommitted_attempt_records"
                    ],
                    "resume_count": final_checkpoint["resume_count"],
                    "final_checkpoint_file_bytes": checkpoint_path.stat().st_size,
                    "status": final_checkpoint["status"],
                },
            }
        finally:
            precision_module.assess_bootstrap_profile_precision = original_assessment



def _run_max_window_interruption_recovery(
    case_path: Path,
    interval: int,
    uninterrupted_attempt_records_sha256: str,
) -> dict:
    """Interrupt at callback k before its interval-k persistence callback runs."""
    recorder = _Recorder()
    with tempfile.TemporaryDirectory(
        prefix=f"servo-checkpoint-max-window-{interval}-"
    ) as directory:
        root = Path(directory)
        checkpoint_path = root / "checkpoint.json"
        interrupted_output = root / "interrupted-result.json"
        original_assessment = precision_module.assess_bootstrap_profile_precision
        interruption = {}
        callback_count = 0

        def interrupting_assessment(
            case, bootstrap_replicate_cache=None, checkpoint_callback=None
        ):
            def progress(updated_cache):
                nonlocal callback_count
                callback_count += 1
                if callback_count == interval:
                    durable = json.loads(
                        checkpoint_path.read_text(encoding="utf-8")
                    )
                    durable_cache = durable["replicate_cache"]
                    durable_attempts = _total_attempts(durable_cache)
                    memory_attempts = _total_attempts(updated_cache)
                    interruption.update({
                        "progress_callback_index": callback_count,
                        "durable_attempt_records": durable_attempts,
                        "in_memory_attempt_records": memory_attempts,
                        "uncommitted_attempt_records": _new_cache_attempt_count(
                            durable_cache, updated_cache
                        ),
                        "durable_checkpoint_file_bytes": checkpoint_path.stat().st_size,
                        "durable_checkpoint_status": durable["status"],
                    })
                    raise _InjectedInterruption(
                        "controlled interruption immediately before the interval persistence callback"
                    )
                if checkpoint_callback is not None:
                    checkpoint_callback(updated_cache)

            return original_assessment(case, bootstrap_replicate_cache, progress)

        recorder.phase = "max_window_interrupted_first_run"
        try:
            with recorder.installed():
                precision_module.assess_bootstrap_profile_precision = (
                    interrupting_assessment
                )
                try:
                    _invoke_cli(
                        case_path, checkpoint_path, interrupted_output, interval
                    )
                except _InjectedInterruption:
                    pass
                else:
                    raise RuntimeError(
                        "maximum-window interruption point was not reached"
                    )
                finally:
                    precision_module.assess_bootstrap_profile_precision = (
                        original_assessment
                    )

                if not checkpoint_path.is_file():
                    raise RuntimeError(
                        "maximum-window interruption left no durable checkpoint"
                    )
                durable_checkpoint = json.loads(
                    checkpoint_path.read_text(encoding="utf-8")
                )
                durable_cache = durable_checkpoint["replicate_cache"]
                durable_attempts = _total_attempts(durable_cache)
                if durable_attempts != interruption.get("durable_attempt_records"):
                    raise RuntimeError(
                        "durable attempt count changed after maximum-window interruption"
                    )
                if interruption.get("progress_callback_index") != interval:
                    raise RuntimeError(
                        "maximum-window interruption callback index is incorrect"
                    )
                if interruption.get("uncommitted_attempt_records") != interval:
                    raise RuntimeError(
                        "unsaved attempt count does not equal the configured interval"
                    )
                if durable_checkpoint.get("status") != "IN_PROGRESS":
                    raise RuntimeError(
                        "maximum-window interruption did not preserve IN_PROGRESS checkpoint"
                    )

                recorder.phase = "max_window_resume"
                recovered_output = root / "recovered-result.json"
                result, recovery_elapsed_ns = _invoke_cli(
                    case_path, checkpoint_path, recovered_output, interval
                )

            final_checkpoint = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            final_cache = final_checkpoint["replicate_cache"]
            final_attempts = _total_attempts(final_cache)
            recovery_simulations = recorder.simulations_by_phase.get(
                "max_window_resume", 0
            )
            new_attempts = _new_cache_attempt_count(durable_cache, final_cache)
            if recovery_simulations != new_attempts:
                raise RuntimeError(
                    "maximum-window recovery simulations disagree with new attempt records"
                )
            final_digest = _cache_attempts_sha256(final_cache)
            matches_baseline = (
                final_digest == uninterrupted_attempt_records_sha256
            )
            if not matches_baseline:
                raise RuntimeError(
                    "maximum-window recovered attempt records differ from uninterrupted baseline"
                )
            if result["checkpointing"]["status"] != "COMPLETED":
                raise RuntimeError(
                    "maximum-window recovery did not complete the checkpoint"
                )
            return {
                "checkpoint_every_replicates": interval,
                "recovery_cli_wall_time_ms": round(
                    recovery_elapsed_ns / 1_000_000.0, 6
                ),
                "interruption": {
                    **interruption,
                    "pre_interruption_checkpoint_io": recorder.phase_summary(
                        "max_window_interrupted_first_run"
                    ),
                },
                "recovery": {
                    **recorder.phase_summary("max_window_resume"),
                    "attempt_records_after_recovery": final_attempts,
                    "new_attempt_records_during_recovery": new_attempts,
                    "uncommitted_attempts_replayed": interruption[
                        "uncommitted_attempt_records"
                    ],
                    "attempt_records_sha256": final_digest,
                    "matches_uninterrupted_attempt_records": matches_baseline,
                    "resume_count": final_checkpoint["resume_count"],
                    "final_checkpoint_file_bytes": checkpoint_path.stat().st_size,
                    "status": final_checkpoint["status"],
                },
            }
        finally:
            precision_module.assess_bootstrap_profile_precision = original_assessment

def run_benchmark(
    case_path: Path = _DEFAULT_CASE,
    intervals: list[int] | None = None,
) -> dict:
    if os.name != "posix":
        raise RuntimeError("interval workload benchmark requires POSIX checkpoint locking")
    if intervals is None:
        intervals = [1, 5, 20, 50, 100]
    if not intervals or any(type(item) is not int or item < 1 or item > 100 for item in intervals):
        raise ValueError("intervals must contain values from 1 through 100")
    if len(set(intervals)) != len(intervals):
        raise ValueError("intervals must be unique")
    case_path = Path(case_path).expanduser().resolve()
    case = json.loads(case_path.read_text(encoding="utf-8"))
    run_definition_sha256 = precision_module._checkpoint_run_fingerprint(case)
    source_fingerprint_sha256 = precision_module._checkpoint_source_fingerprint()

    complete_runs = []
    recovery_runs = []
    maximum_window_recovery_runs = []
    for interval in intervals:
        complete = _run_complete_workload(case_path, interval)
        complete_runs.append(complete)
        recovery_runs.append(_run_interruption_recovery(case_path, interval))
        maximum_window_recovery_runs.append(
            _run_max_window_interruption_recovery(
                case_path,
                interval,
                complete["checkpoint"]["attempt_records_sha256"],
            )
        )

    return {
        "benchmark_version": 1,
        "benchmark_kind": "checkpoint_interval_end_to_end_workload",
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
            "durability_mode": "os-fsync (CLI default)",
            "temporary_directory_root": tempfile.gettempdir(),
            "storage_identity": "device/model identity not captured",
        },
        "method": {
            "case_input": str(case_path),
            "intervals": intervals,
            "complete_workload": "one fresh, complete precision CLI run per interval",
            "recovery_workload": "one controlled interruption at progress callback interval+1 after the updated cache contains the attempt but before the CLI checkpoint callback is invoked, then resume to COMPLETED",
            "maximum_window_recovery_workload": "one additional interruption for each interval at progress callback k before the interval-k persistence callback is invoked; expect k attempts to be absent from the durable checkpoint, then resume and compare the canonical attempt-cache digest with the uninterrupted run",
            "interruption_semantics": "BaseException is raised inside the progress wrapper after the current attempt has been added to the in-memory cache but before the CLI persistence callback is invoked; it bypasses CLI Exception persistence and exercises durable-checkpoint recovery. It is not an OS SIGKILL or power-loss test.",
            "snapshot_write_bytes": "sum of actual checkpoint file sizes after every successful call to production _save_checkpoint_atomic",
            "save_wall_time": "sum of production checkpoint save function wall times, excluding CLI computation",
            "total_cli_wall_time": "wall time around the real precision CLI main() invocation, including startup, compute, checkpoint saves and result publication",
            "simulated_replicates": "count of production _simulate_runs calls, checked against persisted attempt_records",
            "replay_count": "in-memory attempt_records minus durable attempt_records at controlled interruption; expected to equal one for each interval",
            "limitations": [
                "single sample per interval; descriptive comparison, not statistical SLA",
                "synthetic thermal precision workload; not measured motor data",
                "temporary filesystem and hosted runner results are not portable storage guarantees",
                "recovery simulation count includes replayed uncommitted work and all remaining work after restart",
            ],
        },
        "complete_runs": complete_runs,
        "interruption_recovery_runs": recovery_runs,
        "maximum_window_interruption_recovery_runs": maximum_window_recovery_runs,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=Path, default=_DEFAULT_CASE)
    parser.add_argument(
        "--intervals",
        type=_parse_intervals,
        default=[1, 5, 20, 50, 100],
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = run_benchmark(args.case, args.intervals)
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
