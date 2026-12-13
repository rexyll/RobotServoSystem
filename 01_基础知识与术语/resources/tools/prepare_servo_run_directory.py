#!/usr/bin/env python3
"""Prepare an isolated, owner-only run directory for a servo analysis CLI.

This helper allocates paths and snapshots the exact input JSON bytes. It does
not execute the analysis CLI and does not change that CLI's overwrite policy.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable


_MANIFEST_FORMAT = "servo-run-directory-manifest"
_MANIFEST_VERSION = 1
_LAYOUT = {
    "input_json": "input/case.json",
    "checkpoint": "checkpoint/bootstrap-checkpoint.json",
    "output_json": "output/result.json",
    "stdout_log": "logs/stdout.log",
    "stderr_log": "logs/stderr.log",
    "manifest": "metadata/run.json",
}
_RUN_SUBDIRECTORIES = ("input", "checkpoint", "output", "logs", "metadata")
_TOKEN_PATTERN = re.compile(r"^[0-9a-f]{12}$")


def _case_slug(case_id: object) -> str:
    if not isinstance(case_id, str):
        return "case"
    slug = re.sub(r"[^A-Za-z0-9]+", "-", case_id).strip("-").lower()
    slug = slug[:32].strip("-")
    return slug or "case"


def _write_private_file(path: Path, payload: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    fd = os.open(str(path), flags, 0o600)
    try:
        view = memoryview(payload)
        while view:
            written = os.write(fd, view)
            if written is None or written <= 0:
                raise OSError("run-directory file write made no forward progress")
            view = view[written:]
        os.fsync(fd)
    finally:
        os.close(fd)


def create_run_directory(
    runs_root: str | os.PathLike[str],
    input_json: str | os.PathLike[str],
    *,
    now: datetime | None = None,
    token_factory: Callable[[], str] = lambda: secrets.token_hex(6),
    max_attempts: int = 32,
) -> dict:
    """Create a collision-safe run directory and return its resolved paths.

    The directory name combines a UTC timestamp, a sanitized case label and a
    random 48-bit suffix. Exclusive mkdir is the final uniqueness check.
    """
    if not isinstance(max_attempts, int) or isinstance(max_attempts, bool) or max_attempts < 1:
        raise ValueError("max_attempts must be a positive integer")

    source = Path(input_json).expanduser().resolve(strict=True)
    source_info = source.stat()
    if not stat.S_ISREG(source_info.st_mode):
        raise ValueError(f"input JSON must be a regular file: {source}")
    input_bytes = source.read_bytes()
    try:
        case = json.loads(input_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"input JSON must be valid UTF-8 JSON: {source}") from exc
    if not isinstance(case, dict):
        raise ValueError("input JSON root must be an object")

    timestamp = now or datetime.now(timezone.utc)
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    timestamp = timestamp.astimezone(timezone.utc)
    created_at = timestamp.isoformat(timespec="microseconds").replace("+00:00", "Z")
    timestamp_slug = timestamp.strftime("%Y%m%dT%H%M%S.%fZ")
    case_id = case.get("case_id")
    slug = _case_slug(case_id)
    input_digest = hashlib.sha256(input_bytes).hexdigest()

    root = Path(runs_root).expanduser().resolve(strict=False)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not root.is_dir():
        raise ValueError(f"runs root must be a directory: {root}")

    run_directory = None
    run_id = None
    for _ in range(max_attempts):
        token = token_factory()
        if not isinstance(token, str) or not _TOKEN_PATTERN.fullmatch(token):
            raise ValueError("token_factory must return exactly 12 lowercase hex characters")
        candidate_id = f"{timestamp_slug}_{slug}_{token}"
        candidate = root / candidate_id
        try:
            candidate.mkdir(mode=0o700)
        except FileExistsError:
            continue
        run_directory = candidate
        run_id = candidate_id
        break
    if run_directory is None or run_id is None:
        raise FileExistsError(
            f"unable to allocate a unique run directory after {max_attempts} attempts"
        )

    try:
        for relative in _RUN_SUBDIRECTORIES:
            (run_directory / relative).mkdir(mode=0o700)

        layout = dict(_LAYOUT)
        manifest = {
            "format": _MANIFEST_FORMAT,
            "version": _MANIFEST_VERSION,
            "run_directory_id": run_id,
            "created_at_utc": created_at,
            "case_id": case_id if isinstance(case_id, str) else None,
            "input_json_sha256": input_digest,
            "layout": layout,
        }
        manifest_bytes = (
            json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        ).encode("utf-8")
        _write_private_file(run_directory / layout["input_json"], input_bytes)
        _write_private_file(run_directory / layout["manifest"], manifest_bytes)
    except BaseException:
        shutil.rmtree(run_directory, ignore_errors=True)
        raise

    result = {
        "run_directory_id": run_id,
        "run_directory": str(run_directory),
        "case_id": manifest["case_id"],
        "input_json_sha256": input_digest,
    }
    for key, relative in layout.items():
        result[key] = str(run_directory / relative)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Allocate a unique, private servo analysis run directory."
    )
    parser.add_argument("--runs-root", type=Path, required=True)
    parser.add_argument("--input-json", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = create_run_directory(args.runs_root, args.input_json)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
