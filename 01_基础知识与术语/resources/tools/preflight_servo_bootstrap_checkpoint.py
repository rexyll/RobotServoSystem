#!/usr/bin/env python3
"""Read-only compatibility preflight for a thermal-bootstrap checkpoint."""
from __future__ import annotations
import argparse, fcntl, json, os, stat
from contextlib import contextmanager
from pathlib import Path
import servo_motor_thermal_profile_bootstrap_precision as production

def _read_input(path):
    with Path(path).open("r", encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError("input case must be a JSON object")
    return value

@contextmanager
def _locked_checkpoint_snapshot(path):
    path = Path(path).expanduser().resolve(strict=True)
    parent_fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        lock_path = path.with_name(path.name + ".lock")
        lock_info = os.stat(lock_path, follow_symlinks=False)
        if not stat.S_ISREG(lock_info.st_mode) or lock_info.st_nlink != 1:
            raise ValueError("checkpoint lock sidecar must be a regular single-link file")
        lock_fd = os.open(lock_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            opened = os.fstat(lock_fd)
            if (opened.st_dev, opened.st_ino) != (lock_info.st_dev, lock_info.st_ino):
                raise RuntimeError("checkpoint lock sidecar changed while opening")
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise RuntimeError("checkpoint is currently locked by a writer") from exc
            initial_info = os.stat(path.name, dir_fd=parent_fd, follow_symlinks=False)
            if not stat.S_ISREG(initial_info.st_mode) or initial_info.st_nlink != 1:
                raise ValueError("checkpoint must be a regular single-link file")
            checkpoint = production._read_checkpoint_at(parent_fd, path)
            if checkpoint is None:
                raise FileNotFoundError(path)
            info = os.stat(path.name, dir_fd=parent_fd, follow_symlinks=False)
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                    or (initial_info.st_dev, initial_info.st_ino)
                    != (info.st_dev, info.st_ino)):
                raise RuntimeError("checkpoint identity changed during preflight snapshot")
            snapshot = {
                "checkpoint_sha256": production._canonical_sha256(checkpoint),
                "checkpoint_device": info.st_dev,
                "checkpoint_inode": info.st_ino,
                "checkpoint_size_bytes": info.st_size,
            }
            yield checkpoint, snapshot
        finally:
            os.close(lock_fd)
    finally:
        os.close(parent_fd)

def preflight(case, checkpoint):
    try:
        if (not isinstance(checkpoint, dict)
                or checkpoint.get("format") != production._CHECKPOINT_FORMAT
                or checkpoint.get("format_version") != production._CHECKPOINT_VERSION):
            raise ValueError("unsupported checkpoint format/version")
        integrity = checkpoint.get("integrity_sha256")
        payload = dict(checkpoint); payload.pop("integrity_sha256", None)
        if not isinstance(integrity, str) or integrity != production._canonical_sha256(payload):
            raise ValueError("checkpoint integrity digest mismatch")
        schedule = production._integer_list(case.get("bootstrap_replicate_schedule"),
            "bootstrap_replicate_schedule", 20, 500, 2, 8)
        if schedule != sorted(schedule):
            raise ValueError("current replicate schedule is not strictly increasing")
        seeds = production._integer_list(case.get("random_seeds"), "random_seeds",
            -2147483648, 2147483647, 2, 5)
        if checkpoint.get("run_definition_sha256") != production._checkpoint_run_fingerprint(case):
            raise ValueError("run-definition fingerprint mismatch")
        if checkpoint.get("source_fingerprint_sha256") != production._checkpoint_source_fingerprint():
            raise ValueError("source-code fingerprint mismatch")
        if checkpoint.get("environment") != production._checkpoint_environment():
            raise ValueError("Python implementation/version or PRNG version mismatch")
        status = checkpoint.get("status")
        if type(status) is not str or status not in ("IN_PROGRESS", "COMPLETED"):
            raise ValueError("unsupported checkpoint status")
        if status == "COMPLETED" and type(checkpoint.get("completed_overall_status")) is not str:
            raise ValueError("completed checkpoint lacks completed_overall_status")
        old_schedule = production._checkpoint_integer_list(checkpoint.get("bootstrap_replicate_schedule"),
            "checkpoint.bootstrap_replicate_schedule", 20, 500, 2, 8)
        if old_schedule != sorted(old_schedule):
            raise ValueError("checkpoint schedule is not strictly increasing")
        if len(schedule) < len(old_schedule) or schedule[:len(old_schedule)] != old_schedule:
            raise ValueError("current schedule does not preserve checkpoint schedule as exact prefix")
        old_seeds = production._checkpoint_integer_list(checkpoint.get("random_seeds"),
            "checkpoint.random_seeds", -2147483648, 2147483647, 2, 5)
        if old_seeds != seeds:
            raise ValueError("random seeds mismatch")
        production._checkpoint_nonnegative_integer(checkpoint.get("resume_count"))
        cache = production._checkpoint_replicate_cache(checkpoint.get("replicate_cache"))
        return {"validation_status":"RESUME_ELIGIBLE","reasons":[],"checkpoint_status":status,
            "checkpoint_format_version":production._CHECKPOINT_VERSION,
            "resume_count_before":checkpoint["resume_count"],"replicate_cache_entries":len(cache),
            "replicate_attempt_records":sum(len(v["attempt_records"]) for v in cache.values()),
            "read_only":True,"restore_executed":False}
    except (ValueError, KeyError, TypeError, OverflowError) as exc:
        return {"validation_status":"RESUME_INCOMPATIBLE","reasons":[str(exc)],
            "read_only":True,"restore_executed":False}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-json",required=True,type=Path)
    parser.add_argument("--checkpoint",required=True,type=Path)
    args=parser.parse_args(argv)
    try:
        case = _read_input(args.input_json)
        with _locked_checkpoint_snapshot(args.checkpoint) as (checkpoint, snapshot):
            result = preflight(case, checkpoint)
            result.update(snapshot)
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        result={"validation_status":"RESUME_UNCERTAIN","reasons":[str(exc)],
            "read_only":True,"restore_executed":False}
    print(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2))
    return 0 if result["validation_status"]=="RESUME_ELIGIBLE" else 2

if __name__=="__main__":
    raise SystemExit(main())
