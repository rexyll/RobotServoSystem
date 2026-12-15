#!/usr/bin/env python3
"""Linux O_TMPFILE cross-filesystem linkat and retry boundary tests."""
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
_LINKAT.argtypes = [
    ctypes.c_int,
    ctypes.c_char_p,
    ctypes.c_int,
    ctypes.c_char_p,
    ctypes.c_int,
]
_LINKAT.restype = ctypes.c_int


def linkat_procfs(source_fd: int, destination_dir_fd: int, name: str) -> None:
    """Publish source_fd through /proc/self/fd into destination_dir_fd."""
    ctypes.set_errno(0)
    rc = _LINKAT(
        AT_FDCWD,
        os.fsencode(f"/proc/self/fd/{source_fd}"),
        destination_dir_fd,
        os.fsencode(name),
        AT_SYMLINK_FOLLOW,
    )
    if rc != 0:
        error_number = ctypes.get_errno()
        raise OSError(error_number, os.strerror(error_number), name)


def temporary_directory_under(root: str) -> tempfile.TemporaryDirectory[str]:
    return tempfile.TemporaryDirectory(prefix="servo-otmpfile-crossfs-", dir=root)


class OTmpfileCrossFilesystemTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux linkat/O_TMPFILE semantics are required")
        if not hasattr(os, "O_TMPFILE"):
            raise unittest.SkipTest("Python does not expose O_TMPFILE")
        if not os.path.isdir("/proc/self/fd"):
            raise unittest.SkipTest(
                "/proc/self/fd is required for the unprivileged linkat path"
            )

        roots = ("/tmp", "/dev/shm", "/run", "/var/tmp", "/mnt")
        probes: list[tuple[str, tempfile.TemporaryDirectory[str], int, bool]] = []
        for root in roots:
            if not os.path.isdir(root) or not os.access(root, os.W_OK | os.X_OK):
                continue
            try:
                temp_dir = temporary_directory_under(root)
            except OSError:
                continue
            device = os.stat(temp_dir.name).st_dev
            supports_tmpfile = False
            try:
                probe_fd = os.open(
                    temp_dir.name,
                    os.O_TMPFILE | os.O_RDWR | getattr(os, "O_CLOEXEC", 0),
                    0o600,
                )
            except OSError as exc:
                if exc.errno not in (
                    errno.EOPNOTSUPP,
                    errno.ENOTSUP,
                    errno.EINVAL,
                    errno.EISDIR,
                    errno.ENOSYS,
                ):
                    temp_dir.cleanup()
                    continue
            else:
                supports_tmpfile = True
                os.close(probe_fd)
            probes.append((root, temp_dir, device, supports_tmpfile))

        source_candidates = [item for item in probes if item[3]]
        selected = None
        for source in source_candidates:
            destination = next((item for item in probes if item[2] != source[2]), None)
            if destination is not None:
                selected = (source, destination)
                break

        if selected is None:
            for _, temp_dir, _, _ in probes:
                temp_dir.cleanup()
            raise unittest.SkipTest(
                "need an O_TMPFILE-capable source mount and a writable destination "
                "with different st_dev"
            )

        cls._probe_dirs = [item[1] for item in probes]
        source, destination = selected
        cls.source_root = source[0]
        cls.source_device = source[2]
        cls.destination_root = destination[0]
        cls.destination_device = destination[2]

    @classmethod
    def tearDownClass(cls) -> None:
        for temp_dir in getattr(cls, "_probe_dirs", []):
            temp_dir.cleanup()

    def setUp(self) -> None:
        self.source_temp = temporary_directory_under(self.source_root)
        self.destination_temp = temporary_directory_under(self.destination_root)
        self.addCleanup(self.source_temp.cleanup)
        self.addCleanup(self.destination_temp.cleanup)

        self.source_fd = os.open(
            self.source_temp.name,
            os.O_TMPFILE | os.O_RDWR | getattr(os, "O_CLOEXEC", 0),
            0o600,
        )
        self.source_dir_fd = os.open(
            self.source_temp.name,
            os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_CLOEXEC", 0),
        )
        self.destination_dir_fd = os.open(
            self.destination_temp.name,
            os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_CLOEXEC", 0),
        )
        self.addCleanup(self._close_source_fd)
        self.addCleanup(os.close, self.source_dir_fd)
        self.addCleanup(os.close, self.destination_dir_fd)

        self.assertNotEqual(
            os.fstat(self.source_fd).st_dev,
            os.fstat(self.destination_dir_fd).st_dev,
        )

    def _close_source_fd(self) -> None:
        if getattr(self, "source_fd", -1) >= 0:
            os.close(self.source_fd)
            self.source_fd = -1

    def assert_cross_mount_rejected(self, name: str) -> OSError:
        with self.assertRaises(OSError) as caught:
            linkat_procfs(self.source_fd, self.destination_dir_fd, name)
        self.assertEqual(caught.exception.errno, errno.EXDEV)
        return caught.exception

    def test_cross_filesystem_linkat_returns_exdev_and_preserves_anonymous_inode(self) -> None:
        payload = b"O_TMPFILE-cross-filesystem-must-not-publish"
        os.write(self.source_fd, payload)
        before = os.fstat(self.source_fd)
        self.assertEqual(before.st_nlink, 0)
        self.assertEqual(os.listdir(self.destination_temp.name), [])

        self.assert_cross_mount_rejected("crossfs.bin")

        after = os.fstat(self.source_fd)
        self.assertEqual(
            (after.st_dev, after.st_ino, after.st_nlink),
            (before.st_dev, before.st_ino, 0),
        )
        self.assertEqual(os.listdir(self.destination_temp.name), [])
        os.lseek(self.source_fd, 0, os.SEEK_SET)
        self.assertEqual(os.read(self.source_fd, len(payload)), payload)

    def test_exdev_failure_can_retry_into_source_filesystem(self) -> None:
        payload = b"same-filesystem-retry-after-EXDEV"
        os.write(self.source_fd, payload)
        before = os.fstat(self.source_fd)

        self.assert_cross_mount_rejected("first-attempt.bin")
        self.assertEqual(os.fstat(self.source_fd).st_nlink, 0)
        self.assertEqual(os.listdir(self.destination_temp.name), [])

        linkat_procfs(self.source_fd, self.source_dir_fd, "retry.bin")
        after = os.fstat(self.source_fd)
        named_path = os.path.join(self.source_temp.name, "retry.bin")
        named = os.stat(named_path, follow_symlinks=False)
        self.assertEqual((named.st_dev, named.st_ino), (before.st_dev, before.st_ino))
        self.assertEqual(after.st_nlink, 1)
        self.assertEqual(named.st_nlink, 1)
        with open(named_path, "rb") as stream:
            self.assertEqual(stream.read(), payload)
        self.assertEqual(os.listdir(self.destination_temp.name), [])

    def test_close_after_exdev_discards_unpublished_inode(self) -> None:
        os.write(self.source_fd, b"discard-unpublished-after-EXDEV")
        self.assertEqual(os.fstat(self.source_fd).st_nlink, 0)
        self.assert_cross_mount_rejected("discard.bin")

        self._close_source_fd()
        self.assertEqual(os.listdir(self.source_temp.name), [])
        self.assertEqual(os.listdir(self.destination_temp.name), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
