#!/usr/bin/env python3
"""Read-only lifecycle inventory for isolated servo CLI run directories.

This tool never deletes, renames, archives, or modifies run-directory content.
A successful non-blocking flock probe is only a point-in-time observation.
"""
from __future__ import annotations

import argparse
import json
import os
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import fcntl
except ImportError:  # pragma: no cover - exercised on non-POSIX platforms
    fcntl = None


_LAYOUT = {
    "input_json": "input/case.json",
    "checkpoint": "checkpoint/bootstrap-checkpoint.json",
    "output_json": "output/result.json",
    "manifest": "metadata/run.json",
}
_LOCK_RELATIVE = "checkpoint/bootstrap-checkpoint.json.lock"


def _read_json(path: Path):
    try:
        if path.is_symlink() or not path.is_file():
            return None, "not_regular_file"
        return json.loads(path.read_text(encoding="utf-8")), None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, f"{type(exc).__name__}: {exc}"


def _lock_state(path: Path) -> str:
    if not path.exists() and not path.is_symlink():
        return "absent"
    if fcntl is None or not hasattr(os, "O_NOFOLLOW"):
        return "unsupported"
    flags = os.O_RDONLY | os.O_NOFOLLOW
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    try:
        fd = os.open(str(path), flags)
    except OSError as exc:
        return f"probe_error:{exc.errno}"
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            return "unsafe_lock_file"
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return "held"
        except OSError as exc:
            return f"probe_error:{exc.errno}"
        else:
            fcntl.flock(fd, fcntl.LOCK_UN)
            return "unheld"
    finally:
        os.close(fd)


def inspect_run_directory(run_dir: Path, *, now: datetime | None = None,
                          completed_retention_days: int = 30,
                          incomplete_retention_days: int = 90) -> dict:
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    run_dir = run_dir.resolve(strict=True)
    if not run_dir.is_dir() or run_dir.is_symlink():
        raise ValueError("run directory must be a real directory")

    manifest_path = run_dir / _LAYOUT["manifest"]
    manifest, manifest_error = _read_json(manifest_path)
    lock_state = _lock_state(run_dir / _LOCK_RELATIVE)
    checkpoint_path = run_dir / _LAYOUT["checkpoint"]
    output_path = run_dir / _LAYOUT["output_json"]
    checkpoint, checkpoint_error = _read_json(checkpoint_path)
    output, output_error = _read_json(output_path)

    if manifest_error or not isinstance(manifest, dict):
        state = "UNKNOWN"
        created_at = None
    else:
        created_at_text = manifest.get("created_at_utc")
        try:
            created_at = datetime.fromisoformat(created_at_text.replace("Z", "+00:00"))
            if created_at.tzinfo is None:
                raise ValueError("manifest timestamp has no timezone")
            created_at = created_at.astimezone(timezone.utc)
        except (AttributeError, TypeError, ValueError):
            created_at = None

        layout = manifest.get("layout")
        layout_valid = (
            manifest.get("format") == "servo-run-directory-manifest"
            and manifest.get("version") == 1
            and manifest.get("run_directory_id") == run_dir.name
            and isinstance(layout, dict)
            and all(layout.get(key) == value for key, value in _LAYOUT.items())
            and layout.get("stdout_log") == "logs/stdout.log"
            and layout.get("stderr_log") == "logs/stderr.log"
        )
        if not layout_valid or created_at is None:
            state = "UNKNOWN"
        elif lock_state == "held":
            state = "ACTIVE_LOCKED"
        elif lock_state not in ("absent", "unheld"):
            state = "LOCK_STATE_UNCERTAIN"
        elif checkpoint_error is None and isinstance(checkpoint, dict):
            checkpoint_status = checkpoint.get("status")
            if checkpoint_status == "IN_PROGRESS":
                state = "INTERRUPTED_OR_IDLE"
            elif checkpoint_status == "COMPLETED":
                result_checkpoint = (
                    output.get("checkpointing", {}).get("checkpoint_path")
                    if isinstance(output, dict)
                    and isinstance(output.get("checkpointing"), dict)
                    else None
                )
                if (
                    checkpoint_error is None
                    and output_error is None
                    and isinstance(output, dict)
                    and result_checkpoint == str(checkpoint_path.resolve())
                    and output.get("checkpointing", {}).get("status") == "COMPLETED"
                ):
                    state = "COMPLETED"
                else:
                    state = "COMPLETION_INCONSISTENT"
            else:
                state = "UNKNOWN"
        elif lock_state in ("absent", "unheld") and not checkpoint_path.exists():
            state = "ALLOCATED_OR_NOT_STARTED"
        else:
            state = "UNKNOWN"

    age_seconds = None
    review_after = None
    recommendation = "MANUAL_REVIEW"
    if created_at is not None:
        age_seconds = max(0, int((now.astimezone(timezone.utc) - created_at).total_seconds()))
        if state == "COMPLETED":
            review_after = completed_retention_days * 86400
            recommendation = "REVIEW_FOR_ARCHIVE_AFTER_RETENTION"
        elif state in ("INTERRUPTED_OR_IDLE", "ALLOCATED_OR_NOT_STARTED"):
            review_after = incomplete_retention_days * 86400
            recommendation = "REVIEW_FOR_RECOVERY_OR_ARCHIVE"
        elif state == "ACTIVE_LOCKED":
            recommendation = "NEVER_CLEAN_WHILE_LOCK_HELD"
        elif state == "LOCK_STATE_UNCERTAIN":
            recommendation = "DO_NOT_CLEAN_LOCK_STATE_UNCERTAIN"
        elif state == "COMPLETION_INCONSISTENT":
            recommendation = "RECONCILE_CHECKPOINT_AND_OUTPUT_BEFORE_ARCHIVE"

    return {
        "run_directory": str(run_dir),
        "run_directory_id": run_dir.name,
        "state": state,
        "lock_state": lock_state,
        "created_at_utc": created_at.isoformat().replace("+00:00", "Z") if created_at else None,
        "age_seconds": age_seconds,
        "review_after_seconds": review_after,
        "recommendation": recommendation,
        "checkpoint_error": checkpoint_error,
        "output_error": output_error,
        "manifest_error": manifest_error,
        "mutated": False,
    }


def inventory_runs(runs_root: Path, **kwargs) -> list[dict]:
    root = runs_root.expanduser().resolve(strict=True)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("runs root must be a real directory")
    entries = []
    for child in sorted(root.iterdir(), key=lambda item: item.name):
        if child.is_symlink() or not child.is_dir():
            continue
        entries.append(inspect_run_directory(child, **kwargs))
    return entries


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Read-only servo run lifecycle inventory.")
    parser.add_argument("--runs-root", type=Path, required=True)
    parser.add_argument("--completed-retention-days", type=int, default=30)
    parser.add_argument("--incomplete-retention-days", type=int, default=90)
    args = parser.parse_args(argv)
    if args.completed_retention_days < 0 or args.incomplete_retention_days < 0:
        parser.error("retention days must be non-negative")
    try:
        rows = inventory_runs(
            args.runs_root,
            completed_retention_days=args.completed_retention_days,
            incomplete_retention_days=args.incomplete_retention_days,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({
        "format": "servo-run-lifecycle-inventory",
        "version": 1,
        "read_only": True,
        "runs_root": str(args.runs_root.resolve()),
        "run_count": len(rows),
        "runs": rows,
    }, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
