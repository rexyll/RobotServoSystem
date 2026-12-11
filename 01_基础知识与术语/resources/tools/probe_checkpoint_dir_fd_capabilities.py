#!/usr/bin/env python3
"""Report and exercise Python dir_fd capabilities used by checkpoint persistence."""
from __future__ import annotations

import inspect
import json
import os
import platform
import stat
import sys
import tempfile


def supported(function):
    return function in getattr(os, "supports_dir_fd", set())


def main():
    advertised = {
        "open": supported(os.open),
        "stat": supported(os.stat),
        "unlink": supported(os.unlink),
        "rename": supported(os.rename),
        "replace": supported(os.replace),
    }
    supplementary = {
        "mkdir": supported(os.mkdir),
        "rmdir": supported(os.rmdir),
    }
    replace_signature = inspect.signature(os.replace).parameters
    result = {
        "platform": sys.platform,
        "os_name": os.name,
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "dir_fd_operations_advertised": advertised,
        "supplementary_dir_fd_operations_advertised": supplementary,
        "os_replace_dir_fd_parameters_in_signature": (
            "src_dir_fd" in replace_signature and "dst_dir_fd" in replace_signature
        ),
        "checks": {},
        "scope": (
            "Runtime capability probe only; does not prove race freedom, "
            "filesystem crash durability, or storage-device persistence."
        ),
    }

    required = all(advertised[name] for name in ("open", "stat", "unlink", "rename"))
    if not required:
        result["checks"]["open_stat_unlink_rename_dir_fd"] = "unavailable"
    else:
        with tempfile.TemporaryDirectory(prefix="servo-dir-fd-probe-") as root:
            root_fd = os.open(root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                def write_entry(name, payload):
                    fd = os.open(
                        name, os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                        0o600, dir_fd=root_fd,
                    )
                    try:
                        os.write(fd, payload)
                    finally:
                        os.close(fd)

                write_entry("rename-source.tmp", b"rename-source")
                write_entry("rename-target.json", b"old-target")
                source_stat = os.stat(
                    "rename-source.tmp", dir_fd=root_fd, follow_symlinks=False
                )
                assert stat.S_ISREG(source_stat.st_mode)
                os.rename(
                    "rename-source.tmp", "rename-target.json",
                    src_dir_fd=root_fd, dst_dir_fd=root_fd,
                )
                fd = os.open("rename-target.json", os.O_RDONLY, dir_fd=root_fd)
                try:
                    assert os.read(fd, 128) == b"rename-source"
                finally:
                    os.close(fd)
                result["checks"]["open_stat_rename_overwrite_unlink"] = "success"

                if result["os_replace_dir_fd_parameters_in_signature"]:
                    write_entry("replace-source.tmp", b"replace-source")
                    try:
                        os.replace(
                            "replace-source.tmp", "rename-target.json",
                            src_dir_fd=root_fd, dst_dir_fd=root_fd,
                        )
                        fd = os.open("rename-target.json", os.O_RDONLY, dir_fd=root_fd)
                        try:
                            assert os.read(fd, 128) == b"replace-source"
                        finally:
                            os.close(fd)
                        result["checks"]["replace_dir_fd_overwrite"] = "success"
                    except (NotImplementedError, TypeError, OSError) as exc:
                        result["checks"]["replace_dir_fd_overwrite"] = {
                            "error": type(exc).__name__,
                            "errno": getattr(exc, "errno", None),
                            "message": str(exc),
                        }

                os.unlink("rename-target.json", dir_fd=root_fd)
            finally:
                os.close(root_fd)

    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
