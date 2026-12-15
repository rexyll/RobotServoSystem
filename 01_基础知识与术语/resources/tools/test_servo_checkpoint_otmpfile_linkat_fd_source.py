#!/usr/bin/env python3
"""Use a verified open fd as linkat source to avoid staging-path substitution."""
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
LIBC = ctypes.CDLL(None, use_errno=True)
LINKAT = LIBC.linkat
LINKAT.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
LINKAT.restype = ctypes.c_int


def os_error(path: str) -> OSError:
    number = ctypes.get_errno()
    return OSError(number, os.strerror(number), path)


def link_fd_to_name(source_fd: int, dirfd: int, name: str) -> None:
    ctypes.set_errno(0)
    rc = LINKAT(AT_FDCWD, os.fsencode(f"/proc/self/fd/{source_fd}"),
                dirfd, os.fsencode(name), AT_SYMLINK_FOLLOW)
    if rc != 0:
        raise os_error(name)


def write_all(fd: int, payload: bytes) -> None:
    view = memoryview(payload)
    while view:
        count = os.write(fd, view)
        if count <= 0:
            raise OSError("short write")
        view = view[count:]


def read_at(dirfd: int, name: str) -> bytes:
    fd = os.open(name, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=dirfd)
    try:
        return os.read(fd, 1024 * 1024)
    finally:
        os.close(fd)


def create_stage(directory: str, dirfd: int, name: str, payload: bytes):
    fd = os.open(directory, os.O_TMPFILE | os.O_RDWR, 0o600)
    try:
        write_all(fd, payload)
        os.fsync(fd)
        link_fd_to_name(fd, dirfd, name)
        st = os.fstat(fd)
        return fd, (st.st_dev, st.st_ino)
    except BaseException:
        os.close(fd)
        raise


class LinkatFdSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux required")
        if not hasattr(os, "O_TMPFILE") or not hasattr(os, "O_PATH"):
            raise unittest.SkipTest("O_TMPFILE and O_PATH required")
        if not os.path.isdir("/proc/self/fd"):
            raise unittest.SkipTest("procfs fd required")
        cls.probe = tempfile.TemporaryDirectory(prefix="servo-linkat-fd-source-probe-")
        dirfd = os.open(cls.probe.name, os.O_RDONLY | os.O_DIRECTORY)
        datafd = -1
        pathfd = -1
        try:
            datafd = os.open(cls.probe.name, os.O_TMPFILE | os.O_RDWR, 0o600)
            write_all(datafd, b"probe")
            link_fd_to_name(datafd, dirfd, ".stage")
            pathfd = os.open(".stage", os.O_PATH | os.O_NOFOLLOW, dir_fd=dirfd)
            link_fd_to_name(pathfd, dirfd, ".final")
        except OSError as exc:
            if exc.errno in (errno.EOPNOTSUPP, errno.ENOTSUP, errno.EINVAL,
                             errno.EISDIR, errno.ENOSYS, errno.EPERM,
                             errno.EXDEV, errno.ENOENT):
                raise unittest.SkipTest(f"fd-based hard-link capability unavailable: {exc}")
            raise
        finally:
            if pathfd >= 0:
                os.close(pathfd)
            if datafd >= 0:
                os.close(datafd)
            for name in (".final", ".stage"):
                try:
                    os.unlink(name, dir_fd=dirfd)
                except FileNotFoundError:
                    pass
            os.close(dirfd)
            cls.probe.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="servo-linkat-fd-source-")
        self.addCleanup(self.temp.cleanup)
        self.stage_dir = os.path.join(self.temp.name, "stage")
        self.final_dir = os.path.join(self.temp.name, "final")
        os.mkdir(self.stage_dir)
        os.mkdir(self.final_dir)
        self.stagefd = os.open(self.stage_dir, os.O_RDONLY | os.O_DIRECTORY)
        self.finalfd = os.open(self.final_dir, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, self.finalfd)
        self.addCleanup(os.close, self.stagefd)
        if os.fstat(self.stagefd).st_dev != os.fstat(self.finalfd).st_dev:
            self.skipTest("directories are on different devices")

    def open_verified_stage(self, name: str, payload: bytes):
        datafd, identity = create_stage(self.stage_dir, self.stagefd, name, payload)
        self.addCleanup(os.close, datafd)
        pathfd = os.open(name, os.O_PATH | os.O_NOFOLLOW, dir_fd=self.stagefd)
        self.addCleanup(os.close, pathfd)
        st = os.fstat(pathfd)
        self.assertTrue(stat.S_ISREG(st.st_mode))
        self.assertEqual((st.st_dev, st.st_ino), identity)
        self.assertEqual(st.st_size, len(payload))
        return pathfd, identity

    def test_replaced_stage_path_does_not_redirect_fd_based_link(self):
        stage, held, final = ".checkpoint.stage", ".checkpoint.stage.verified-inode", "checkpoint.bin"
        original = b"verified-original-checkpoint-object"
        decoy = b"attacker-substituted-stage-object"
        pathfd, identity = self.open_verified_stage(stage, original)
        os.rename(stage, held, src_dir_fd=self.stagefd, dst_dir_fd=self.stagefd)
        decoyfd = os.open(stage, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=self.stagefd)
        try:
            write_all(decoyfd, decoy)
            os.fsync(decoyfd)
        finally:
            os.close(decoyfd)
        os.fsync(self.stagefd)
        link_fd_to_name(pathfd, self.finalfd, final)
        final_stat = os.stat(final, dir_fd=self.finalfd, follow_symlinks=False)
        self.assertEqual((final_stat.st_dev, final_stat.st_ino), identity)
        self.assertEqual(read_at(self.finalfd, final), original)
        self.assertEqual(read_at(self.stagefd, stage), decoy)
        self.assertEqual(read_at(self.stagefd, held), original)
        os.fsync(self.finalfd)

    def test_symlink_substitution_is_not_followed_when_fd_was_opened_first(self):
        stage, held, final = ".checkpoint.stage", ".checkpoint.stage.held", "checkpoint.bin"
        original = b"original-verified-regular-file"
        decoy = b"symlink-target-must-not-be-published"
        pathfd, identity = self.open_verified_stage(stage, original)
        os.rename(stage, held, src_dir_fd=self.stagefd, dst_dir_fd=self.stagefd)
        with open(os.path.join(self.stage_dir, "decoy.bin"), "wb") as stream:
            stream.write(decoy)
            stream.flush()
            os.fsync(stream.fileno())
        os.symlink("decoy.bin", stage, dir_fd=self.stagefd)
        os.fsync(self.stagefd)
        link_fd_to_name(pathfd, self.finalfd, final)
        final_stat = os.stat(final, dir_fd=self.finalfd, follow_symlinks=False)
        self.assertEqual((final_stat.st_dev, final_stat.st_ino), identity)
        self.assertEqual(read_at(self.finalfd, final), original)
        self.assertTrue(stat.S_ISLNK(os.stat(stage, dir_fd=self.stagefd, follow_symlinks=False).st_mode))
        self.assertEqual(read_at(self.stagefd, held), original)
        os.fsync(self.finalfd)

    def test_existing_final_returns_eexist_and_does_not_change_verified_source(self):
        stage, final = ".checkpoint.stage", "checkpoint.bin"
        payload = b"verified-source-must-survive-eexist"
        pathfd, identity = self.open_verified_stage(stage, payload)
        with open(os.path.join(self.final_dir, final), "wb") as stream:
            stream.write(b"existing-final-must-not-be-overwritten")
            stream.flush()
            os.fsync(stream.fileno())
        old = os.stat(final, dir_fd=self.finalfd, follow_symlinks=False)
        with self.assertRaises(OSError) as raised:
            link_fd_to_name(pathfd, self.finalfd, final)
        self.assertEqual(raised.exception.errno, errno.EEXIST)
        after = os.stat(final, dir_fd=self.finalfd, follow_symlinks=False)
        self.assertEqual((after.st_dev, after.st_ino), (old.st_dev, old.st_ino))
        self.assertEqual(os.stat(stage, dir_fd=self.stagefd).st_ino, identity[1])
        self.assertEqual(read_at(self.finalfd, final), b"existing-final-must-not-be-overwritten")
        self.assertEqual(read_at(self.stagefd, stage), payload)


if __name__ == "__main__":
    unittest.main(verbosity=2)
