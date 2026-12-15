#!/usr/bin/env python3
"""Directory-fsync ordering for durable-stage and final-only publication policies."""
from __future__ import annotations

import ctypes
import errno
import os
import stat
import sys
import tempfile
import unittest

AT_FDCWD = -100
AT_SYMLINK_FOLLOW = 0x400
_LIBC = ctypes.CDLL(None, use_errno=True)
_LINKAT = _LIBC.linkat
_LINKAT.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
_LINKAT.restype = ctypes.c_int
_RENAMEAT2 = getattr(_LIBC, "renameat2", None)
if _RENAMEAT2 is not None:
    _RENAMEAT2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    _RENAMEAT2.restype = ctypes.c_int


def _oserror(path: str) -> OSError:
    number = ctypes.get_errno()
    return OSError(number, os.strerror(number), path)


def link_fd(source_fd: int, dirfd: int, name: str) -> None:
    ctypes.set_errno(0)
    rc = _LINKAT(AT_FDCWD, os.fsencode(f"/proc/self/fd/{source_fd}"),
                 dirfd, os.fsencode(name), AT_SYMLINK_FOLLOW)
    if rc != 0:
        raise _oserror(name)


def renameat2(dirfd: int, old_name: str, new_name: str) -> None:
    if _RENAMEAT2 is None:
        raise unittest.SkipTest("libc does not expose renameat2")
    ctypes.set_errno(0)
    rc = _RENAMEAT2(dirfd, os.fsencode(old_name), dirfd, os.fsencode(new_name), 0)
    if rc != 0:
        error = _oserror(new_name)
        if error.errno in (errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP, errno.ENOTSUP):
            raise unittest.SkipTest(f"renameat2 unsupported: {error}")
        raise error


def write_all(fd: int, payload: bytes) -> None:
    view = memoryview(payload)
    while view:
        count = os.write(fd, view)
        if count <= 0:
            raise OSError("short write")
        view = view[count:]


class DirectoryFsyncController:
    def __init__(self, dirfd: int, fail_on_calls: set[int] | None = None):
        self.dirfd = dirfd
        self.fail_on_calls = set(fail_on_calls or ())
        self.calls = 0
        self.trace: list[str] = []

    def sync(self, phase: str) -> None:
        self.calls += 1
        self.trace.append(f"dir-fsync-{phase}-attempt-{self.calls}")
        if self.calls in self.fail_on_calls:
            raise OSError(errno.EIO, os.strerror(errno.EIO), f"directory:{phase}")
        os.fsync(self.dirfd)
        self.trace.append(f"dir-fsync-{phase}-success")


class OTmpfileDirectoryFsyncOrderingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux required")
        if not hasattr(os, "O_TMPFILE") or _RENAMEAT2 is None:
            raise unittest.SkipTest("O_TMPFILE and renameat2 required")
        if not os.path.isdir("/proc/self/fd"):
            raise unittest.SkipTest("/proc/self/fd required")
        cls.probe = tempfile.TemporaryDirectory(prefix="servo-dirsync-order-probe-")
        try:
            fd = os.open(cls.probe.name, os.O_TMPFILE | os.O_RDWR, 0o600)
        except OSError as exc:
            cls.probe.cleanup()
            if exc.errno in (errno.EOPNOTSUPP, errno.ENOTSUP, errno.EINVAL,
                             errno.EISDIR, errno.ENOSYS):
                raise unittest.SkipTest(f"O_TMPFILE unsupported: {exc}")
            raise
        else:
            os.close(fd)
        dirfd = os.open(cls.probe.name, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dirfd)
        finally:
            os.close(dirfd)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.probe.cleanup()

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-dirsync-order-")
        self.addCleanup(self.temp.cleanup)
        self.directory = self.temp.name
        self.dirfd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_CLOEXEC", 0))
        self.addCleanup(os.close, self.dirfd)

    def create_final(self) -> tuple[str, int, os.stat_result]:
        name = "checkpoint.bin"
        path = os.path.join(self.directory, name)
        with open(path, "wb") as stream:
            stream.write(b"old-generation")
            stream.flush()
            os.fsync(stream.fileno())
        oldfd = os.open(path, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0))
        self.addCleanup(os.close, oldfd)
        return name, oldfd, os.fstat(oldfd)

    def create_unnamed(self, payload: bytes, trace: list[str]) -> int:
        fd = os.open(self.directory, os.O_TMPFILE | os.O_RDWR | getattr(os, "O_CLOEXEC", 0), 0o600)
        try:
            write_all(fd, payload)
            os.fsync(fd)
            trace.append("file-fsync")
            self.assertEqual(os.fstat(fd).st_nlink, 0)
            return fd
        except BaseException:
            os.close(fd)
            raise

    def read_file(self, name: str) -> bytes:
        with open(os.path.join(self.directory, name), "rb") as stream:
            return stream.read()

    def test_recoverable_stage_policy_requires_both_directory_fsync_barriers(self) -> None:
        final, oldfd, oldstat = self.create_final()
        stage = ".checkpoint.stage.durable"
        payload = b"new-generation-recoverable-stage"
        trace: list[str] = []
        fd = self.create_unnamed(payload, trace)
        try:
            link_fd(fd, self.dirfd, stage)
            trace.append("linkat-stage")
            self.assertEqual(os.fstat(fd).st_nlink, 1)
            stage_stat = os.stat(stage, dir_fd=self.dirfd, follow_symlinks=False)
            self.assertTrue(stat.S_ISREG(stage_stat.st_mode))
            controller = DirectoryFsyncController(self.dirfd)
            controller.sync("stage")
            trace.extend(controller.trace)
            self.assertEqual(self.read_file(stage), payload)
            self.assertEqual(self.read_file(final), b"old-generation")
            current = os.stat(final, dir_fd=self.dirfd, follow_symlinks=False)
            self.assertEqual((current.st_dev, current.st_ino), (oldstat.st_dev, oldstat.st_ino))
            renameat2(self.dirfd, stage, final)
            trace.append("renameat2")
            controller.sync("final")
            trace.extend(controller.trace[len([x for x in trace if x.startswith("dir-fsync-")]):])
            self.assertEqual(self.read_file(final), payload)
            self.assertFalse(os.path.lexists(os.path.join(self.directory, stage)))
            os.lseek(oldfd, 0, os.SEEK_SET)
            self.assertEqual(os.read(oldfd, 1024), b"old-generation")
            expected = ["file-fsync", "linkat-stage", "dir-fsync-stage-attempt-1",
                        "dir-fsync-stage-success", "renameat2",
                        "dir-fsync-final-attempt-2", "dir-fsync-final-success"]
            self.assertEqual(trace, expected)
        finally:
            os.close(fd)

    def test_first_stage_directory_fsync_error_blocks_rename_until_retry(self) -> None:
        final, _, oldstat = self.create_final()
        stage = ".checkpoint.stage.stage-sync-error"
        payload = b"new-generation-after-stage-sync-retry"
        trace: list[str] = []
        fd = self.create_unnamed(payload, trace)
        try:
            link_fd(fd, self.dirfd, stage)
            trace.append("linkat-stage")
            controller = DirectoryFsyncController(self.dirfd, fail_on_calls={1})
            with self.assertRaises(OSError) as raised:
                controller.sync("stage")
            self.assertEqual(raised.exception.errno, errno.EIO)
            trace.extend(controller.trace)
            self.assertEqual(self.read_file(final), b"old-generation")
            final_stat = os.stat(final, dir_fd=self.dirfd, follow_symlinks=False)
            self.assertEqual((final_stat.st_dev, final_stat.st_ino), (oldstat.st_dev, oldstat.st_ino))
            self.assertEqual(self.read_file(stage), payload)
            self.assertTrue(os.path.lexists(os.path.join(self.directory, stage)))
            self.assertNotIn("renameat2", trace)

            controller.fail_on_calls.clear()
            controller.sync("stage-retry")
            trace.extend(controller.trace[len([x for x in trace if x.startswith("dir-fsync-")]):])
            renameat2(self.dirfd, stage, final)
            trace.append("renameat2")
            controller.sync("final")
            trace.extend(controller.trace[len([x for x in trace if x.startswith("dir-fsync-")]):])
            self.assertEqual(self.read_file(final), payload)
            self.assertFalse(os.path.lexists(os.path.join(self.directory, stage)))
            self.assertEqual(trace.count("renameat2"), 1)
            self.assertIn("dir-fsync-stage-retry-success", trace)
            self.assertIn("dir-fsync-final-success", trace)
        finally:
            os.close(fd)

    def test_final_only_policy_needs_only_post_rename_directory_barrier(self) -> None:
        final, _, oldstat = self.create_final()
        stage = ".checkpoint.stage.ephemeral"
        payload = b"new-generation-final-only"
        trace: list[str] = []
        fd = self.create_unnamed(payload, trace)
        try:
            link_fd(fd, self.dirfd, stage)
            trace.append("linkat-stage")
            current = os.stat(final, dir_fd=self.dirfd, follow_symlinks=False)
            self.assertEqual((current.st_dev, current.st_ino), (oldstat.st_dev, oldstat.st_ino))
            renameat2(self.dirfd, stage, final)
            trace.append("renameat2")
            controller = DirectoryFsyncController(self.dirfd)
            controller.sync("final")
            trace.extend(controller.trace)
            self.assertEqual(self.read_file(final), payload)
            self.assertFalse(os.path.lexists(os.path.join(self.directory, stage)))
            self.assertEqual(trace, ["file-fsync", "linkat-stage", "renameat2",
                                     "dir-fsync-final-attempt-1", "dir-fsync-final-success"])
        finally:
            os.close(fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
