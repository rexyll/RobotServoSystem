#!/usr/bin/env python3
"""Linux openat2 RESOLVE_BENEATH TOCTOU and symlink-swap stress tests."""

from __future__ import annotations

import ctypes
import errno
import os
import platform
import sys
import tempfile
import threading
import time
import unittest

SYS_OPENAT2_X86_64 = 437
AT_FDCWD = -100
RESOLVE_NO_MAGICLINKS = 0x02
RESOLVE_BENEATH = 0x08


class OpenHow(ctypes.Structure):
    _fields_ = [
        ("flags", ctypes.c_uint64),
        ("mode", ctypes.c_uint64),
        ("resolve", ctypes.c_uint64),
    ]


_LIBC = ctypes.CDLL(None, use_errno=True)
_SYSCALL = _LIBC.syscall
_SYSCALL.restype = ctypes.c_long


def openat2_beneath(dirfd: int, path: str) -> int:
    how = OpenHow()
    how.flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
    how.mode = 0
    how.resolve = RESOLVE_BENEATH | RESOLVE_NO_MAGICLINKS
    ctypes.set_errno(0)
    result = _SYSCALL(
        ctypes.c_long(SYS_OPENAT2_X86_64),
        ctypes.c_int(dirfd),
        ctypes.c_char_p(os.fsencode(path)),
        ctypes.byref(how),
        ctypes.c_size_t(ctypes.sizeof(how)),
    )
    if result < 0:
        error_number = ctypes.get_errno()
        raise OSError(error_number, os.strerror(error_number), path)
    return int(result)


def read_and_close(fd: int) -> bytes:
    try:
        return os.read(fd, 4096)
    finally:
        os.close(fd)


class Openat2BeneathRaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux openat2 is required")
        if platform.machine().lower() not in ("x86_64", "amd64"):
            raise unittest.SkipTest("SYS_openat2 mapping is currently x86_64 only")
        try:
            probe = openat2_beneath(AT_FDCWD, ".")
        except OSError as exc:
            if exc.errno == errno.ENOSYS:
                raise unittest.SkipTest("kernel does not implement openat2 (Linux 5.6+)")
            raise
        else:
            os.close(probe)

    def test_realpath_preflight_then_symlink_swap_escapes_plain_openat_but_beneath_blocks(self):
        with tempfile.TemporaryDirectory(prefix="servo-openat2-toctou-") as base:
            root = os.path.join(base, "trusted")
            inside = os.path.join(root, "inside")
            outside = os.path.join(base, "outside")
            os.mkdir(root)
            os.mkdir(inside)
            os.mkdir(outside)
            with open(os.path.join(inside, "marker"), "wb") as stream:
                stream.write(b"IN_TREE")
            with open(os.path.join(outside, "marker"), "wb") as stream:
                stream.write(b"OUTSIDE_TREE")
            pivot = os.path.join(root, "pivot")
            os.symlink("inside", pivot)

            checked_path = os.path.realpath(os.path.join(root, "pivot", "marker"))
            self.assertEqual(
                os.path.commonpath([root, checked_path]), root,
                msg=f"preflight unexpectedly escaped: {checked_path}",
            )
            self.assertEqual(checked_path, os.path.join(inside, "marker"))

            replacement = os.path.join(root, ".pivot-outside")
            os.symlink("../outside", replacement)
            os.replace(replacement, pivot)

            root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
            try:
                # openat() resolves through the now-replaced symlink and reads
                # outside the directory, despite the earlier realpath preflight.
                plain_fd = os.open("pivot/marker", os.O_RDONLY, dir_fd=root_fd)
                self.assertEqual(read_and_close(plain_fd), b"OUTSIDE_TREE")

                # openat2 performs the constraint during the actual lookup;
                # the same escape is rejected with EXDEV.
                with self.assertRaises(OSError) as caught:
                    openat2_beneath(root_fd, "pivot/marker")
                self.assertEqual(caught.exception.errno, errno.EXDEV)
            finally:
                os.close(root_fd)

    def test_beneath_never_returns_outside_payload_during_atomic_symlink_target_swaps(self):
        with tempfile.TemporaryDirectory(prefix="servo-openat2-symlink-race-") as base:
            root = os.path.join(base, "trusted")
            inside = os.path.join(root, "inside")
            outside = os.path.join(base, "outside")
            os.mkdir(root)
            os.mkdir(inside)
            os.mkdir(outside)
            with open(os.path.join(inside, "marker"), "wb") as stream:
                stream.write(b"IN_TREE")
            with open(os.path.join(outside, "marker"), "wb") as stream:
                stream.write(b"OUTSIDE_TREE")

            pivot = os.path.join(root, "pivot")
            os.symlink("inside", pivot)
            root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
            start = threading.Barrier(2)
            writer_done = threading.Event()
            writer_errors: list[str] = []
            writer_replacements = 0

            def writer() -> None:
                nonlocal writer_replacements
                try:
                    start.wait(timeout=5)
                    for index in range(500):
                        target = "inside" if index % 2 == 0 else "../outside"
                        temporary = os.path.join(root, f".pivot-{index}")
                        os.symlink(target, temporary)
                        os.replace(temporary, pivot)
                        writer_replacements += 1
                        if index % 5 == 0:
                            time.sleep(0.0001)
                except BaseException as exc:
                    writer_errors.append(repr(exc))
                finally:
                    writer_done.set()

            thread = threading.Thread(target=writer, name="symlink-target-writer")
            thread.start()
            start.wait(timeout=5)

            opened_inside = 0
            rejected_escape = 0
            raced_eagain = 0
            benign_miss = 0
            unexpected: list[str] = []
            try:
                for index in range(600):
                    try:
                        payload = read_and_close(
                            openat2_beneath(root_fd, "pivot/marker")
                        )
                    except OSError as exc:
                        if exc.errno == errno.EXDEV:
                            rejected_escape += 1
                        elif exc.errno == errno.EAGAIN:
                            raced_eagain += 1
                        elif exc.errno == errno.ENOENT:
                            benign_miss += 1
                        else:
                            unexpected.append(f"errno={exc.errno}: {exc}")
                    else:
                        if payload == b"IN_TREE":
                            opened_inside += 1
                        elif payload == b"OUTSIDE_TREE":
                            unexpected.append("openat2 returned outside payload")
                        else:
                            unexpected.append(f"unexpected payload {payload!r}")
                    if index % 5 == 0:
                        time.sleep(0.0001)
            finally:
                thread.join(timeout=10)
                os.close(root_fd)

            self.assertFalse(thread.is_alive(), "symlink writer did not terminate")
            self.assertFalse(writer_errors, writer_errors)
            self.assertEqual(writer_replacements, 500)
            self.assertFalse(unexpected, unexpected)
            self.assertGreater(opened_inside, 0)
            self.assertEqual(
                opened_inside + rejected_escape + raced_eagain + benign_miss, 600
            )
            # EAGAIN is a documented possible race result, not a required one:
            # whether it occurs depends on scheduling and kernel path-walk timing.


if __name__ == "__main__":
    unittest.main(verbosity=2)
