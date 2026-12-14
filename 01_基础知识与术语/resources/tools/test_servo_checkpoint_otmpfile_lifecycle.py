#!/usr/bin/env python3
"""Linux O_TMPFILE anonymous inode lifecycle and linkat publication tests."""

from __future__ import annotations

import ctypes
import errno
import os
import platform
import stat
import sys
import tempfile
import unittest

AT_FDCWD = -100
AT_SYMLINK_FOLLOW = 0x400
AT_EMPTY_PATH = 0x1000
CAP_DAC_READ_SEARCH = 2

_LIBC = ctypes.CDLL(None, use_errno=True)
_LINKAT = _LIBC.linkat
_LINKAT.argtypes = [
    ctypes.c_int, ctypes.c_char_p,
    ctypes.c_int, ctypes.c_char_p,
    ctypes.c_int,
]
_LINKAT.restype = ctypes.c_int


def linkat(old_dir_fd: int, old_path: str, new_dir_fd: int,
           new_path: str, flags: int) -> None:
    ctypes.set_errno(0)
    result = _LINKAT(
        ctypes.c_int(old_dir_fd),
        ctypes.c_char_p(os.fsencode(old_path)),
        ctypes.c_int(new_dir_fd),
        ctypes.c_char_p(os.fsencode(new_path)),
        ctypes.c_int(flags),
    )
    if result != 0:
        error_number = ctypes.get_errno()
        raise OSError(error_number, os.strerror(error_number), new_path)


def effective_capabilities() -> int:
    with open("/proc/self/status", "r", encoding="ascii") as stream:
        line = next(
            (line for line in stream if line.startswith("CapEff:")),
            None,
        )
    if line is None:
        return 0
    return int(line.split()[1], 16)


def publish_via_procfs(tmp_fd: int, directory_fd: int, name: str) -> None:
    linkat(
        AT_FDCWD,
        f"/proc/self/fd/{tmp_fd}",
        directory_fd,
        name,
        AT_SYMLINK_FOLLOW,
    )


def publish_via_empty_path(tmp_fd: int, directory_fd: int, name: str) -> None:
    linkat(tmp_fd, "", directory_fd, name, AT_EMPTY_PATH)


class OTmpfileLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux O_TMPFILE is required")
        if not hasattr(os, "O_TMPFILE"):
            raise unittest.SkipTest("Python does not expose O_TMPFILE")
        cls.has_cap_dac_read_search = bool(
            effective_capabilities() & (1 << CAP_DAC_READ_SEARCH)
        )
        cls.has_proc_fd = os.path.isdir("/proc/self/fd")

        cls.probe_dir = tempfile.TemporaryDirectory(prefix="servo-otmpfile-probe-")
        try:
            probe = os.open(
                cls.probe_dir.name,
                os.O_TMPFILE | os.O_RDWR | getattr(os, "O_CLOEXEC", 0),
                0o600,
            )
        except OSError as exc:
            cls.probe_dir.cleanup()
            if exc.errno in (
                errno.EOPNOTSUPP,
                errno.ENOTSUP,
                errno.EISDIR,
                errno.ENOSYS,
                errno.EINVAL,
                errno.ENOENT,
            ):
                raise unittest.SkipTest(
                    f"temporary filesystem does not provide O_TMPFILE: {exc}"
                )
            raise
        else:
            os.close(probe)

    @classmethod
    def tearDownClass(cls) -> None:
        probe_dir = getattr(cls, "probe_dir", None)
        if probe_dir is not None:
            probe_dir.cleanup()

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-otmpfile-")
        self.addCleanup(self.temp.cleanup)
        self.directory = self.temp.name
        self.directory_fd = os.open(
            self.directory, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_CLOEXEC", 0)
        )
        self.addCleanup(os.close, self.directory_fd)

    def _new_tmpfile(self, *, exclusive: bool = False) -> int:
        flags = os.O_TMPFILE | os.O_RDWR | getattr(os, "O_CLOEXEC", 0)
        if exclusive:
            flags |= os.O_EXCL
        return os.open(self.directory, flags, 0o600)

    def _assert_published(self, tmp_fd: int, name: str, payload: bytes) -> None:
        tmp_stat = os.fstat(tmp_fd)
        published_path = os.path.join(self.directory, name)
        named_stat = os.stat(published_path, follow_symlinks=False)
        self.assertEqual(
            (named_stat.st_dev, named_stat.st_ino),
            (tmp_stat.st_dev, tmp_stat.st_ino),
        )
        self.assertEqual(tmp_stat.st_nlink, 1)
        self.assertEqual(named_stat.st_nlink, 1)
        fd = os.open(published_path, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0))
        try:
            self.assertEqual(os.read(fd, 4096), payload)
        finally:
            os.close(fd)

    def test_unnamed_inode_has_zero_links_and_disappears_after_last_fd_close(self):
        self.assertEqual(os.listdir(self.directory), [])
        tmp_fd = self._new_tmpfile()
        inode = os.fstat(tmp_fd)
        try:
            self.assertTrue(stat.S_ISREG(inode.st_mode))
            self.assertEqual(inode.st_nlink, 0)
            os.write(tmp_fd, b"anonymous-before-publish")
            os.fsync(tmp_fd)
            self.assertEqual(os.listdir(self.directory), [])
            self.assertEqual(os.fstat(tmp_fd).st_nlink, 0)
        finally:
            os.close(tmp_fd)

        self.assertEqual(os.listdir(self.directory), [])
        with self.assertRaises(OSError) as caught:
            os.fstat(tmp_fd)
        self.assertEqual(caught.exception.errno, errno.EBADF)

    def test_linkat_at_empty_path_publishes_the_existing_unnamed_inode(self):
        if not self.has_cap_dac_read_search:
            self.skipTest("AT_EMPTY_PATH requires effective CAP_DAC_READ_SEARCH")
        payload = b"published-via-AT_EMPTY_PATH"
        tmp_fd = self._new_tmpfile()
        try:
            os.write(tmp_fd, payload)
            os.fsync(tmp_fd)
            before = os.fstat(tmp_fd)
            self.assertEqual(before.st_nlink, 0)

            publish_via_empty_path(tmp_fd, self.directory_fd, "checkpoint.tmp")
            self._assert_published(tmp_fd, "checkpoint.tmp", payload)
            after = os.fstat(tmp_fd)
            self.assertEqual((after.st_dev, after.st_ino), (before.st_dev, before.st_ino))
        finally:
            os.close(tmp_fd)

    def test_proc_self_fd_at_symlink_follow_is_alternative_publication_path(self):
        if not self.has_proc_fd:
            self.skipTest("/proc/self/fd is unavailable")
        payload = b"published-via-proc-self-fd"
        tmp_fd = self._new_tmpfile()
        try:
            os.write(tmp_fd, payload)
            os.fsync(tmp_fd)
            before = os.fstat(tmp_fd)
            publish_via_procfs(tmp_fd, self.directory_fd, "checkpoint.proc")
            self._assert_published(tmp_fd, "checkpoint.proc", payload)
            after = os.fstat(tmp_fd)
            self.assertEqual((after.st_dev, after.st_ino), (before.st_dev, before.st_ino))
        finally:
            os.close(tmp_fd)

    def test_o_tmpfile_excl_prevents_both_publication_paths(self):
        tmp_fd = self._new_tmpfile(exclusive=True)
        try:
            os.write(tmp_fd, b"permanently-unlinkable")
            os.fsync(tmp_fd)
            self.assertEqual(os.fstat(tmp_fd).st_nlink, 0)

            if self.has_cap_dac_read_search:
                with self.assertRaises(OSError):
                    publish_via_empty_path(
                        tmp_fd, self.directory_fd, "forbidden.empty-path"
                    )
                self.assertFalse(
                    os.path.exists(os.path.join(self.directory, "forbidden.empty-path"))
                )

            if self.has_proc_fd:
                with self.assertRaises(OSError) as caught:
                    publish_via_procfs(
                        tmp_fd, self.directory_fd, "forbidden.procfs"
                    )
                self.assertEqual(caught.exception.errno, errno.ENOENT)
                self.assertFalse(
                    os.path.exists(os.path.join(self.directory, "forbidden.procfs"))
                )

            self.assertEqual(os.fstat(tmp_fd).st_nlink, 0)
        finally:
            os.close(tmp_fd)

    def test_linkat_publication_never_overwrites_existing_name(self):
        existing = os.path.join(self.directory, "already-there")
        with open(existing, "wb") as stream:
            stream.write(b"original-content")

        tmp_fd = self._new_tmpfile()
        try:
            os.write(tmp_fd, b"new-content")
            with self.assertRaises(FileExistsError) as caught:
                if self.has_cap_dac_read_search:
                    publish_via_empty_path(
                        tmp_fd, self.directory_fd, "already-there"
                    )
                else:
                    publish_via_procfs(
                        tmp_fd, self.directory_fd, "already-there"
                    )
            self.assertEqual(caught.exception.errno, errno.EEXIST)
            self.assertEqual(os.fstat(tmp_fd).st_nlink, 0)
            with open(existing, "rb") as stream:
                self.assertEqual(stream.read(), b"original-content")

            if self.has_cap_dac_read_search:
                publish_via_empty_path(
                    tmp_fd, self.directory_fd, "published-after-conflict"
                )
            else:
                publish_via_procfs(
                    tmp_fd, self.directory_fd, "published-after-conflict"
                )
            self._assert_published(
                tmp_fd, "published-after-conflict", b"new-content"
            )
        finally:
            os.close(tmp_fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
