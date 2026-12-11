#!/usr/bin/env python3
"""Report and exercise Python dir_fd capabilities used by checkpoint persistence."""
from __future__ import annotations

import json
import os
import platform
import stat
import sys
import tempfile


def supported(function):
    return function in getattr(os, "supports_dir_fd", set())


def main():
    core = {
        "open": supported(os.open),
        "stat": supported(os.stat),
        "unlink": supported(os.unlink),
        "replace": supported(os.replace),
    }
    supplementary = {
        "mkdir": supported(os.mkdir),
        "rmdir": supported(os.rmdir),
    }
    result = {
        "platform": sys.platform,
        "os_name": os.name,
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "core_dir_fd_operations_advertised": core,
        "supplementary_dir_fd_operations_advertised": supplementary,
        "checks": {},
        "scope": (
            "Runtime capability probe only; does not prove race freedom, "
            "filesystem crash durability, or storage-device persistence."
        ),
    }

    if not all(core.values()):
        result["checks"]["core_dir_fd_set"] = "unavailable"
    else:
        with tempfile.TemporaryDirectory(prefix="servo-dir-fd-probe-") as root:
            root_fd = os.open(root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                fd = os.open(
                    "source.tmp",
                    os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                    0o600,
                    dir_fd=root_fd,
                )
                try:
                    os.write(fd, b"dir-fd-checkpoint-probe")
                finally:
                    os.close(fd)
                source_stat = os.stat(
                    "source.tmp", dir_fd=root_fd, follow_symlinks=False
                )
                assert stat.S_ISREG(source_stat.st_mode)
                os.replace(
                    "source.tmp",
                    "checkpoint.json",
                    src_dir_fd=root_fd,
                    dst_dir_fd=root_fd,
                )
                target_fd = os.open("checkpoint.json", os.O_RDONLY, dir_fd=root_fd)
                try:
                    assert os.read(target_fd, 128) == b"dir-fd-checkpoint-probe"
                finally:
                    os.close(target_fd)
                os.unlink("checkpoint.json", dir_fd=root_fd)
                result["checks"]["open_stat_replace_unlink"] = "success"
            finally:
                os.close(root_fd)

    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
