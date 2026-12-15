#!/usr/bin/env python3
"""Cross-directory same-mount O_TMPFILE publication and directory-fsync order."""
from __future__ import annotations

import ctypes
import errno
import os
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
    value = ctypes.get_errno()
    return OSError(value, os.strerror(value), path)


def link_fd(source_fd: int, dirfd: int, name: str) -> None:
    ctypes.set_errno(0)
    result = _LINKAT(AT_FDCWD, os.fsencode(f"/proc/self/fd/{source_fd}"),
                     dirfd, os.fsencode(name), AT_SYMLINK_FOLLOW)
    if result != 0:
        raise _oserror(name)


def renameat2(old_dirfd: int, old_name: str, new_dirfd: int, new_name: str) -> None:
    if _RENAMEAT2 is None:
        raise unittest.SkipTest("libc does not expose renameat2")
    ctypes.set_errno(0)
    result = _RENAMEAT2(old_dirfd, os.fsencode(old_name), new_dirfd,
                        os.fsencode(new_name), 0)
    if result != 0:
        error = _oserror(new_name)
        if error.errno in (errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP, errno.ENOTSUP):
            raise unittest.SkipTest(f"renameat2 unsupported: {error}")
        if error.errno == errno.EXDEV:
            raise unittest.SkipTest("source and destination are on different mounts")
        raise error


def write_all(fd: int, payload: bytes) -> None:
    view = memoryview(payload)
    while view:
        count = os.write(fd, view)
        if count <= 0:
            raise OSError("short write")
        view = view[count:]


class DirectorySync:
    def __init__(self, staging_fd: int, final_fd: int, fail_phase: str | None = None):
        self.staging_fd = staging_fd
        self.final_fd = final_fd
        self.fail_phase = fail_phase
        self.trace: list[str] = []

    def sync(self, phase: str) -> None:
        self.trace.append(f"fsync-{phase}-attempt")
        if self.fail_phase == phase:
            self.fail_phase = None
            raise OSError(errno.EIO, os.strerror(errno.EIO), phase)
        dirfd = self.staging_fd if phase.startswith("staging") else self.final_fd
        os.fsync(dirfd)
        self.trace.append(f"fsync-{phase}-success")


class OTmpfileCrossDirectoryFsyncTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux required")
        if not hasattr(os, "O_TMPFILE") or _RENAMEAT2 is None:
            raise unittest.SkipTest("O_TMPFILE and renameat2 required")
        if not os.path.isdir("/proc/self/fd"):
            raise unittest.SkipTest("/proc/self/fd required")
        cls.probe = tempfile.TemporaryDirectory(prefix="servo-crossdir-fsync-probe-")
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

    @classmethod
    def tearDownClass(cls) -> None:
        cls.probe.cleanup()

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-crossdir-fsync-")
        self.addCleanup(self.temp.cleanup)
        self.staging_dir = os.path.join(self.temp.name, "staging")
        self.final_dir = os.path.join(self.temp.name, "final")
        os.mkdir(self.staging_dir)
        os.mkdir(self.final_dir)
        self.staging_fd = os.open(self.staging_dir, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_CLOEXEC", 0))
        self.final_fd = os.open(self.final_dir, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_CLOEXEC", 0))
        self.addCleanup(os.close, self.final_fd)
        self.addCleanup(os.close, self.staging_fd)
        if os.fstat(self.staging_fd).st_dev != os.fstat(self.final_fd).st_dev:
            self.skipTest("staging and final directories do not share st_dev")

    def create_old_final(self):
        path = os.path.join(self.final_dir, "checkpoint.bin")
        with open(path, "wb") as stream:
            stream.write(b"old-cross-directory-generation")
            stream.flush()
            os.fsync(stream.fileno())
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0))
        self.addCleanup(os.close, fd)
        return fd, os.fstat(fd)

    def create_unnamed(self, payload: bytes) -> int:
        fd = os.open(self.staging_dir, os.O_TMPFILE | os.O_RDWR | getattr(os, "O_CLOEXEC", 0), 0o600)
        try:
            write_all(fd, payload)
            os.fsync(fd)
            self.assertEqual(os.fstat(fd).st_nlink, 0)
            return fd
        except BaseException:
            os.close(fd)
            raise

    def read_path(self, directory: str, name: str) -> bytes:
        with open(os.path.join(directory, name), "rb") as stream:
            return stream.read()

    def test_durable_cross_directory_move_syncs_target_then_source(self) -> None:
        old_fd, old_stat = self.create_old_final()
        final_name = "checkpoint.bin"
        stage_name = ".checkpoint.stage.move"
        payload = b"cross-directory-new-generation"
        fd = self.create_unnamed(payload)
        sync = DirectorySync(self.staging_fd, self.final_fd)
        try:
            link_fd(fd, self.staging_fd, stage_name)
            self.assertEqual(os.fstat(fd).st_nlink, 1)
            sync.sync("staging-before-rename")
            self.assertEqual(self.read_path(self.staging_dir, stage_name), payload)
            self.assertEqual(self.read_path(self.final_dir, final_name), b"old-cross-directory-generation")
            renameat2(self.staging_fd, stage_name, self.final_fd, final_name)
            self.assertFalse(os.path.lexists(os.path.join(self.staging_dir, stage_name)))
            new_stat = os.stat(final_name, dir_fd=self.final_fd, follow_symlinks=False)
            self.assertEqual((new_stat.st_dev, new_stat.st_ino),
                             (os.fstat(fd).st_dev, os.fstat(fd).st_ino))
            self.assertNotEqual((new_stat.st_dev, new_stat.st_ino),
                                (old_stat.st_dev, old_stat.st_ino))
            sync.sync("final-after-rename")
            sync.sync("staging-after-rename")
            self.assertEqual(sync.trace, [
                "fsync-staging-before-rename-attempt", "fsync-staging-before-rename-success",
                "fsync-final-after-rename-attempt", "fsync-final-after-rename-success",
                "fsync-staging-after-rename-attempt", "fsync-staging-after-rename-success",
            ])
            self.assertEqual(self.read_path(self.final_dir, final_name), payload)
            os.lseek(old_fd, 0, os.SEEK_SET)
            self.assertEqual(os.read(old_fd, 4096), b"old-cross-directory-generation")
        finally:
            os.close(fd)

    def test_staging_dir_sync_error_blocks_cross_directory_rename(self) -> None:
        self.create_old_final()
        final_name = "checkpoint.bin"
        stage_name = ".checkpoint.stage.pre-sync-error"
        payload = b"new-cross-directory-after-stage-retry"
        fd = self.create_unnamed(payload)
        sync = DirectorySync(self.staging_fd, self.final_fd, fail_phase="staging-before-rename")
        try:
            link_fd(fd, self.staging_fd, stage_name)
            with self.assertRaises(OSError) as raised:
                sync.sync("staging-before-rename")
            self.assertEqual(raised.exception.errno, errno.EIO)
            self.assertEqual(self.read_path(self.final_dir, final_name), b"old-cross-directory-generation")
            self.assertEqual(self.read_path(self.staging_dir, stage_name), payload)
            self.assertNotIn("final-after-rename-attempt", sync.trace)
            sync.sync("staging-retry-before-rename")
            renameat2(self.staging_fd, stage_name, self.final_fd, final_name)
            sync.sync("final-after-rename")
            sync.sync("staging-after-rename")
            self.assertEqual(self.read_path(self.final_dir, final_name), payload)
            self.assertFalse(os.path.lexists(os.path.join(self.staging_dir, stage_name)))
        finally:
            os.close(fd)

    def test_final_dir_sync_error_defers_source_directory_cleanup_sync(self) -> None:
        self.create_old_final()
        final_name = "checkpoint.bin"
        stage_name = ".checkpoint.stage.final-sync-error"
        payload = b"new-generation-target-sync-error"
        fd = self.create_unnamed(payload)
        sync = DirectorySync(self.staging_fd, self.final_fd, fail_phase="final-after-rename")
        try:
            link_fd(fd, self.staging_fd, stage_name)
            sync.sync("staging-before-rename")
            renameat2(self.staging_fd, stage_name, self.final_fd, final_name)
            self.assertEqual(self.read_path(self.final_dir, final_name), payload)
            self.assertFalse(os.path.lexists(os.path.join(self.staging_dir, stage_name)))
            with self.assertRaises(OSError) as raised:
                sync.sync("final-after-rename")
            self.assertEqual(raised.exception.errno, errno.EIO)
            self.assertNotIn("staging-after-rename-attempt", sync.trace)
            sync.sync("final-after-rename-retry")
            sync.sync("staging-after-rename")
            self.assertEqual(self.read_path(self.final_dir, final_name), payload)
            self.assertIn("fsync-final-after-rename-retry-success", sync.trace)
            self.assertIn("fsync-staging-after-rename-success", sync.trace)
        finally:
            os.close(fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
