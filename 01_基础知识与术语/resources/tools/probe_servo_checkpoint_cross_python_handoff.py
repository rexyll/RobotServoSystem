"""Exercise real checkpoint handoff between CPython runtimes on POSIX."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
from pathlib import Path

import servo_motor_thermal_profile_bootstrap_precision as production
from test_servo_motor_thermal_profile_bootstrap_precision import _case


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def environment() -> dict:
    return production._checkpoint_environment()


def produce(checkpoint_path: Path) -> dict:
    if os.name != "posix" or production.fcntl is None:
        raise RuntimeError("cross-Python checkpoint handoff requires POSIX flock")
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    case = _case()
    with production._checkpoint_lock(checkpoint_path, case) as parent_fd:
        checkpoint, resumed = production._load_or_create_checkpoint(
            checkpoint_path, case, parent_dir_fd=parent_fd
        )
        if resumed:
            raise AssertionError("producer unexpectedly resumed an existing checkpoint")
        production._save_checkpoint_atomic(
            checkpoint_path, checkpoint, parent_dir_fd=parent_fd
        )
    stored = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    return {
        "mode": "produce",
        "producer_environment": environment(),
        "producer_system": platform.system(),
        "producer_release": platform.release(),
        "producer_machine": platform.machine(),
        "stored_environment": stored["environment"],
        "checkpoint_sha256": sha256(checkpoint_path),
        "format_version": stored["format_version"],
        "status": stored["status"],
        "resume_count": stored["resume_count"],
    }


def restore(checkpoint_path: Path) -> dict:
    if os.name != "posix" or production.fcntl is None:
        raise RuntimeError("consumer requires POSIX flock")
    before = sha256(checkpoint_path)
    stored = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    stored_environment = stored.get("environment")
    current_environment = environment()
    expected = stored_environment == current_environment
    case = _case()
    outcome = None
    restored_resume_count = None
    with production._checkpoint_lock(checkpoint_path, case) as parent_fd:
        try:
            checkpoint, resumed = production._load_or_create_checkpoint(
                checkpoint_path, case, parent_dir_fd=parent_fd
            )
            if not expected:
                raise AssertionError(
                    "production loader accepted a checkpoint from a different Python environment"
                )
            if not resumed:
                raise AssertionError("matching-environment checkpoint was not resumed")
            restored_resume_count = checkpoint["resume_count"]
            outcome = "ACCEPTED"
        except ValueError as exc:
            if expected:
                raise
            if str(exc) != "bootstrap checkpoint Python environment mismatch":
                raise
            outcome = "REJECTED_ENVIRONMENT_MISMATCH"
    after = sha256(checkpoint_path)
    if before != after:
        raise AssertionError("consumer modified the handed-off checkpoint bytes")
    expected_outcome = "ACCEPTED" if expected else "REJECTED_ENVIRONMENT_MISMATCH"
    if outcome != expected_outcome:
        raise AssertionError((outcome, expected_outcome))
    return {
        "mode": "restore",
        "consumer_environment": current_environment,
        "consumer_system": platform.system(),
        "consumer_release": platform.release(),
        "consumer_machine": platform.machine(),
        "machine": platform.machine(),
        "stored_environment": stored_environment,
        "environment_match": expected,
        "outcome": outcome,
        "resume_count_in_memory": restored_resume_count,
        "checkpoint_sha256_before": before,
        "checkpoint_sha256_after": after,
        "checkpoint_bytes_unchanged": before == after,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("produce", "restore"), required=True)
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    checkpoint_path = Path(args.checkpoint)
    result = produce(checkpoint_path) if args.mode == "produce" else restore(checkpoint_path)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
