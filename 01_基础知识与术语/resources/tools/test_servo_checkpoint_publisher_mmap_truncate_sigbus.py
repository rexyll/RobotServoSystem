#!/usr/bin/env python3
"""Isolated Linux probes for mmap behavior after in-place file truncation."""
from __future__ import annotations

import mmap
import os
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


LINUX_PROCFS = sys.platform == "linux" and os.path.isdir("/proc/self")


@unittest.skipUnless(LINUX_PROCFS, "Linux is required for mmap/SIGBUS semantics")
class MmapTruncateSigbusTests(unittest.TestCase):
    def test_truncated_partial_tail_page_is_zero_filled(self) -> None:
        page = mmap.PAGESIZE
        with tempfile.TemporaryDirectory(prefix="servo-mmap-truncate-tail-") as temp:
            path = Path(temp) / "checkpoint.bin"
            payload = b"A" * (2 * page)
            path.write_bytes(payload)
            fd = os.open(path, os.O_RDWR)
            mapping = None
            try:
                mapping = mmap.mmap(fd, len(payload), access=mmap.ACCESS_READ)
                os.ftruncate(fd, page + 128)
                self.assertEqual(mapping[:128], b"A" * 128)
                self.assertEqual(mapping[page:page + 128], b"A" * 128)
                # Linux exposes the remainder of the final partial page as
                # zero-filled bytes; this does not extend the file.
                self.assertEqual(mapping[page + 128:page + 256], b"\x00" * 128)
                self.assertEqual(os.fstat(fd).st_size, page + 128)
            finally:
                if mapping is not None:
                    mapping.close()
                os.close(fd)

    def test_access_to_page_wholly_beyond_new_eof_raises_sigbus_in_child(self) -> None:
        page = mmap.PAGESIZE
        child = r"""
import mmap
import os
import sys

path = sys.argv[1]
page = mmap.PAGESIZE
fd = os.open(path, os.O_RDWR)
mapping = mmap.mmap(fd, 2 * page, access=mmap.ACCESS_READ)
os.ftruncate(fd, page)
os.close(fd)
# The second mapped page is now wholly beyond EOF. On Linux this access
# faults with SIGBUS; keep it in a child process to protect the test runner.
sys.stdout.write("about-to-touch-beyond-eof\n")
sys.stdout.flush()
mapping[page]
sys.exit(91)
"""
        with tempfile.TemporaryDirectory(prefix="servo-mmap-truncate-bus-") as temp:
            path = Path(temp) / "checkpoint.bin"
            path.write_bytes(b"B" * (2 * page))
            result = subprocess.run(
                [sys.executable, "-c", child, str(path)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=False,
            )
            self.assertIn("about-to-touch-beyond-eof", result.stdout)
            self.assertEqual(
                result.returncode,
                -signal.SIGBUS,
                msg=(
                    f"expected child termination by SIGBUS ({signal.SIGBUS}); "
                    f"returncode={result.returncode}, stdout={result.stdout!r}, "
                    f"stderr={result.stderr!r}"
                ),
            )

    def test_replacing_path_does_not_truncate_existing_mapping(self) -> None:
        page = mmap.PAGESIZE
        with tempfile.TemporaryDirectory(prefix="servo-mmap-replace-control-") as temp:
            root = Path(temp)
            target = root / "checkpoint.bin"
            staging = root / "checkpoint.stage"
            old = b"O" * (2 * page)
            new = b"N" * (2 * page)
            target.write_bytes(old)
            staging.write_bytes(new)
            fd = os.open(target, os.O_RDONLY)
            mapping = None
            try:
                mapping = mmap.mmap(fd, len(old), access=mmap.ACCESS_READ)
                os.replace(staging, target)
                self.assertEqual(mapping[:], old)
                self.assertEqual(target.read_bytes(), new)
            finally:
                if mapping is not None:
                    mapping.close()
                os.close(fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
