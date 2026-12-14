#!/usr/bin/env python3
"""Linux openat2 BENEATH hard-link alias and flock identity tests."""

from __future__ import annotations

import ctypes
import errno
import fcntl
import os
import platform
import sys
import tempfile
import unittest

SYS_OPENAT2_X86_64 = 437
AT_FDCWD = -100
RESOLVE_NO_XDEV = 0x01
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


def openat2(dirfd: int, path: str, resolve: int) -> int:
    how = OpenHow()
    how.flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
    how.mode = 0
    how.resolve = resolve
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


class Openat2HardlinkBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux openat2 is required")
        if platform.machine().lower() not in ("x86_64", "amd64"):
            raise unittest.SkipTest("SYS_openat2 mapping is currently x86_64 only")
        try:
            probe = openat2(AT_FDCWD, ".", 0)
        except OSError as exc:
            if exc.errno == errno.ENOSYS:
                raise unittest.SkipTest("kernel does not implement openat2 (Linux 5.6+)")
            raise
        else:
            os.close(probe)

    def test_beneath_and_no_xdev_allow_in_tree_hardlink_alias_to_same_outside_inode(self):
        with tempfile.TemporaryDirectory(prefix="servo-openat2-hardlink-") as base:
            root = os.path.join(base, "trusted")
            outside = os.path.join(base, "outside")
            os.mkdir(root)
            os.mkdir(outside)
            outside_path = os.path.join(outside, "checkpoint.lock")
            inside_alias = os.path.join(root, "checkpoint.lock")
            with open(outside_path, "wb") as stream:
                stream.write(b"same-inode-checkpoint-lock")

            # A hard link adds a second directory entry for the same inode.
            os.link(outside_path, inside_alias)
            original = os.stat(outside_path, follow_symlinks=False)
            alias = os.stat(inside_alias, follow_symlinks=False)
            self.assertEqual((alias.st_dev, alias.st_ino), (original.st_dev, original.st_ino))
            self.assertEqual(original.st_nlink, 2)

            # A symlink escape is rejected, but a hard-link alias is a direct
            # in-tree directory entry and therefore remains path-confined.
            os.symlink("../outside/checkpoint.lock", os.path.join(root, "escape-link"))
            root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
            try:
                resolve = RESOLVE_BENEATH | RESOLVE_NO_XDEV | RESOLVE_NO_MAGICLINKS
                fd = openat2(root_fd, "checkpoint.lock", resolve)
                try:
                    opened = os.fstat(fd)
                    self.assertEqual((opened.st_dev, opened.st_ino), (original.st_dev, original.st_ino))
                    self.assertEqual(opened.st_nlink, 2)
                    self.assertEqual(os.read(fd, 4096), b"same-inode-checkpoint-lock")
                finally:
                    os.close(fd)

                with self.assertRaises(OSError) as caught:
                    openat2(root_fd, "escape-link", resolve)
                self.assertEqual(caught.exception.errno, errno.EXDEV)
            finally:
                os.close(root_fd)

    def test_flock_through_inside_hardlink_and_outside_name_uses_same_inode_lock_domain(self):
        with tempfile.TemporaryDirectory(prefix="servo-openat2-hardlink-flock-") as base:
            root = os.path.join(base, "trusted")
            outside = os.path.join(base, "outside")
            os.mkdir(root)
            os.mkdir(outside)
            outside_path = os.path.join(outside, "intent.lock")
            inside_alias = os.path.join(root, "intent.lock")
            with open(outside_path, "wb") as stream:
                stream.write(b"lock-domain")
            os.link(outside_path, inside_alias)

            root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
            inside_fd = openat2(
                root_fd,
                "intent.lock",
                RESOLVE_BENEATH | RESOLVE_NO_XDEV | RESOLVE_NO_MAGICLINKS,
            )
            outside_fd = os.open(outside_path, os.O_RDONLY)
            try:
                inside_stat = os.fstat(inside_fd)
                outside_stat = os.fstat(outside_fd)
                self.assertEqual(
                    (inside_stat.st_dev, inside_stat.st_ino),
                    (outside_stat.st_dev, outside_stat.st_ino),
                )
                self.assertEqual(inside_stat.st_nlink, 2)

                fcntl.flock(inside_fd, fcntl.LOCK_EX)
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(outside_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

                fcntl.flock(inside_fd, fcntl.LOCK_UN)
                fcntl.flock(outside_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(outside_fd, fcntl.LOCK_UN)
            finally:
                os.close(outside_fd)
                os.close(inside_fd)
                os.close(root_fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
