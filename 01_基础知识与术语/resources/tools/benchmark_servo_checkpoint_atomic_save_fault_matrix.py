#!/usr/bin/env python3
"""Exercise atomic checkpoint save failures across the POSIX commit boundary.

This is a deterministic fault-injection matrix over the production
_save_checkpoint_atomic() implementation. It does not simulate power loss or
claim that a hosted runner's filesystem represents physical-device durability.
"""
from __future__ import annotations

import argparse
import copy
import errno
import json
import os
import platform
import stat
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

_TOOL_DIR = Path(__file__).resolve().parent
if str(_TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOL_DIR))

import servo_motor_thermal_profile_bootstrap_precision as precision  # noqa: E402


_CASE = {
    "operation": "bootstrap_profile_precision_assessment",
    "case_id": "SYN-CHECKPOINT-ATOMIC-FAULT-MATRIX",
    "bootstrap_replicate_schedule": [20, 40],
    "random_seeds": [101, 202],
    "endpoint_stability_tolerance": 0.01,
}


def _integrity_is_valid(checkpoint: dict) -> bool:
    payload = dict(checkpoint)
    stored = payload.pop("integrity_sha256", None)
    return (
        isinstance(stored, str)
        and stored == precision._canonical_sha256(payload)
    )


def _fault_injector(stage: str, parent_fd: int):
    """Return a context manager that injects one EIO at the selected phase."""
    if stage == "none":
        from contextlib import nullcontext
        return nullcontext(), {"calls": 0}

    state = {"calls": 0}

    if stage == "temporary_create":
        real_open = os.open

        def fail_temp_open(path, flags, mode=0o777, *, dir_fd=None):
            if (
                dir_fd == parent_fd
                and isinstance(path, str)
                and path.startswith(".checkpoint.json.")
                and path.endswith(".tmp")
            ):
                state["calls"] += 1
                raise OSError(errno.EIO, "injected temporary-file creation failure")
            return real_open(path, flags, mode, dir_fd=dir_fd)

        return patch.object(precision.os, "open", side_effect=fail_temp_open), state

    if stage == "temporary_partial_write":
        real_write = os.write

        def fail_after_partial_write(fd, payload):
            if stat.S_ISREG(os.fstat(fd).st_mode):
                state["calls"] += 1
                if state["calls"] == 1:
                    return real_write(fd, memoryview(payload)[:17])
                if state["calls"] == 2:
                    raise OSError(errno.EIO, "injected partial temporary-file write failure")
            return real_write(fd, payload)

        return patch.object(precision.os, "write", side_effect=fail_after_partial_write), state

    if stage == "temporary_file_sync":
        real_sync = precision._sync_checkpoint_descriptor

        def fail_temp_sync(fd, durability_mode):
            if stat.S_ISREG(os.fstat(fd).st_mode):
                state["calls"] += 1
                raise OSError(errno.EIO, "injected temporary-file fsync failure")
            return real_sync(fd, durability_mode)

        return patch.object(
            precision, "_sync_checkpoint_descriptor", side_effect=fail_temp_sync
        ), state

    if stage == "replace":
        def fail_replace(*args, **kwargs):
            state["calls"] += 1
            raise OSError(errno.EIO, "injected atomic replace failure")

        return patch.object(precision.os, "replace", side_effect=fail_replace), state

    if stage == "parent_directory_sync":
        real_sync = precision._sync_checkpoint_descriptor

        def fail_directory_sync(fd, durability_mode):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                state["calls"] += 1
                raise OSError(errno.EIO, "injected parent-directory fsync failure")
            return real_sync(fd, durability_mode)

        return patch.object(
            precision, "_sync_checkpoint_descriptor", side_effect=fail_directory_sync
        ), state

    raise ValueError(f"unsupported fault stage: {stage}")


def _run_one(stage: str) -> dict:
    started = time.perf_counter_ns()
    with tempfile.TemporaryDirectory(prefix=f"servo-atomic-fault-{stage}-") as directory:
        root = Path(directory)
        checkpoint_path = root / "checkpoint.json"

        with precision._checkpoint_lock(checkpoint_path, _CASE) as parent_fd:
            checkpoint, resumed = precision._load_or_create_checkpoint(
                checkpoint_path, _CASE, parent_dir_fd=parent_fd
            )
            if resumed:
                raise RuntimeError("fresh test directory unexpectedly resumed a checkpoint")
            precision._save_checkpoint_atomic(
                checkpoint_path, checkpoint, parent_dir_fd=parent_fd
            )
            old_bytes = checkpoint_path.read_bytes()
            old_checkpoint = json.loads(old_bytes)
            changed = copy.deepcopy(checkpoint)
            changed["resume_count"] = 73

            injector, state = _fault_injector(stage, parent_fd)
            caught = None
            with injector:
                try:
                    precision._save_checkpoint_atomic(
                        checkpoint_path, changed, parent_dir_fd=parent_fd
                    )
                except OSError as exc:
                    caught = exc

            if stage == "none":
                if caught is not None:
                    raise RuntimeError(f"control save unexpectedly failed: {caught}")
            else:
                if caught is None:
                    raise RuntimeError(f"{stage} fault was not observed")
                if caught.errno != errno.EIO:
                    raise RuntimeError(
                        f"{stage} fault returned errno {caught.errno}, expected EIO"
                    )
                if state["calls"] < 1:
                    raise RuntimeError(f"{stage} injection hook was not reached")

            visible_bytes = checkpoint_path.read_bytes()
            visible_checkpoint = json.loads(visible_bytes)
            new_visible = visible_checkpoint.get("resume_count") == 73
            old_preserved = visible_bytes == old_bytes
            integrity_valid = _integrity_is_valid(visible_checkpoint)
            temporary_files = list(root.glob(".checkpoint.json.*.tmp"))

            if stage in (
                "temporary_create",
                "temporary_partial_write",
                "temporary_file_sync",
                "replace",
            ):
                if not old_preserved or new_visible:
                    raise RuntimeError(
                        f"{stage} must preserve the exact old checkpoint before replace"
                    )
            elif stage == "parent_directory_sync":
                if old_preserved or not new_visible:
                    raise RuntimeError(
                        "directory-sync failure must leave the replaced checkpoint visible"
                    )
            elif stage == "none":
                if not new_visible:
                    raise RuntimeError("control save did not publish the new checkpoint")

            if not integrity_valid:
                raise RuntimeError(f"{stage} left a checkpoint with invalid integrity digest")
            if temporary_files:
                raise RuntimeError(
                    f"{stage} left temporary files: {[item.name for item in temporary_files]}"
                )

            recovered, was_resumed = precision._load_or_create_checkpoint(
                checkpoint_path, _CASE, parent_dir_fd=parent_fd
            )
            if not was_resumed:
                raise RuntimeError(f"{stage} checkpoint could not be resumed")
            expected_resume_count = 73 if new_visible else 1
            if recovered["resume_count"] != expected_resume_count:
                raise RuntimeError(
                    f"{stage} recovered resume_count={recovered['resume_count']}, "
                    f"expected {expected_resume_count}"
                )
            if not _integrity_is_valid(json.loads(checkpoint_path.read_text(encoding="utf-8"))):
                raise RuntimeError(f"{stage} durable checkpoint became invalid after reload")

            committed = new_visible
            return {
                "stage": stage,
                "injection_reached": stage == "none" or state["calls"] > 0,
                "exception_type": type(caught).__name__ if caught else None,
                "exception_errno": caught.errno if caught else None,
                "exception_message": str(caught) if caught else None,
                "old_checkpoint_preserved_exactly": old_preserved,
                "new_checkpoint_visible": new_visible,
                "replace_committed": committed,
                "integrity_valid": integrity_valid,
                "temporary_files_left": len(temporary_files),
                "resume_load_succeeded": was_resumed,
                "recovered_resume_count": recovered["resume_count"],
                "phase_classification": (
                    "VISIBLE_COMMIT_DURABILITY_UNCONFIRMED"
                    if stage == "parent_directory_sync"
                    else "NO_COMMIT_OLD_VERSION_RETAINED"
                    if stage != "none"
                    else "COMMIT_AND_DIRECTORY_SYNC_SUCCEEDED"
                ),
                "elapsed_ms": round((time.perf_counter_ns() - started) / 1_000_000.0, 6),
                "old_checkpoint_bytes": len(old_bytes),
                "visible_checkpoint_bytes": len(visible_bytes),
            }


def run_matrix() -> dict:
    if os.name != "posix":
        raise RuntimeError(
            "this fault matrix requires POSIX flock and dir_fd checkpoint operations"
        )
    stages = [
        "none",
        "temporary_create",
        "temporary_partial_write",
        "temporary_file_sync",
        "replace",
        "parent_directory_sync",
    ]
    rows = [_run_one(stage) for stage in stages]
    return {
        "benchmark_version": 1,
        "benchmark_kind": "checkpoint_atomic_save_fault_matrix",
        "generated_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "environment": {
            "platform": sys.platform,
            "system": platform.platform(),
            "machine": platform.machine(),
            "python_implementation": platform.python_implementation(),
            "python_version": platform.python_version(),
            "git_commit": os.environ.get("GITHUB_SHA"),
            "durability_mode": "os-fsync",
            "storage_identity": "device/model identity not captured",
        },
        "fault_matrix": rows,
        "summary": {
            "scenarios": len(rows),
            "fault_scenarios": len(rows) - 1,
            "all_resume_loads_succeeded": all(row["resume_load_succeeded"] for row in rows),
            "all_integrity_checks_passed": all(row["integrity_valid"] for row in rows),
            "pre_replace_failures_preserved_old_checkpoint": all(
                row["old_checkpoint_preserved_exactly"]
                for row in rows
                if row["stage"] in (
                    "temporary_create",
                    "temporary_partial_write",
                    "temporary_file_sync",
                    "replace",
                )
            ),
            "post_replace_directory_sync_failure_visible": next(
                row["new_checkpoint_visible"]
                for row in rows
                if row["stage"] == "parent_directory_sync"
            ),
        },
        "limitations": [
            "controlled userspace exception injection; not SIGKILL, kernel crash or power-loss simulation",
            "hosted-runner local filesystem; no NFS, SMB, network storage or physical-device cache guarantee",
            "POSIX dir_fd path only; Windows native HANDLE checkpoint implementation is not covered",
            "each stage is one deterministic sample; elapsed time is diagnostic and not a performance benchmark",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = run_matrix()
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    rendered = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
