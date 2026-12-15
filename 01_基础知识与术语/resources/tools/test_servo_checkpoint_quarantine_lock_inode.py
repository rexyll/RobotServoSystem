#!/usr/bin/env python3
"""Pin and verify the sidecar flock inode to prevent split-lock path replacement."""
from __future__ import annotations

import errno
import fcntl
import os
import stat
import tempfile
import unittest


def open_verified_lock(dirfd: int, name: str, expected: tuple[int, int]) -> tuple[str, int | None]:
    flags = os.O_RDWR | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(name, flags, dir_fd=dirfd)
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.EMLINK):
            return "LOCK_PATH_REJECTED", None
        raise
    st = os.fstat(fd)
    if not stat.S_ISREG(st.st_mode):
        os.close(fd)
        return "LOCK_TYPE_REJECTED", None
    if st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) & 0o077:
        os.close(fd)
        return "LOCK_PERMISSIONS_REJECTED", None
    if (st.st_dev, st.st_ino) != expected:
        os.close(fd)
        return "LOCK_IDENTITY_MISMATCH", None
    fcntl.flock(fd, fcntl.LOCK_EX)
    return "LOCK_ACQUIRED", fd


class LockInodePinningTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-lock-inode-")
        self.addCleanup(self.temp.cleanup)
        self.dirfd = os.open(self.temp.name, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, self.dirfd)
        lockfd = os.open("checkpoint.lock", os.O_CREAT | os.O_EXCL | os.O_RDWR,
                         0o600, dir_fd=self.dirfd)
        os.write(lockfd, b"servo-checkpoint-recovery-lock-v1")
        os.fsync(lockfd)
        st = os.fstat(lockfd)
        self.identity = (st.st_dev, st.st_ino)
        os.close(lockfd)

    def test_expected_lock_inode_is_opened_and_flocked(self) -> None:
        result, fd = open_verified_lock(self.dirfd, "checkpoint.lock", self.identity)
        self.assertEqual(result, "LOCK_ACQUIRED")
        self.assertIsNotNone(fd)
        try:
            st = os.fstat(fd)
            self.assertEqual((st.st_dev, st.st_ino), self.identity)
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)

    def test_replaced_regular_lock_path_is_rejected_even_with_same_contents(self) -> None:
        os.rename("checkpoint.lock", "checkpoint.lock.original",
                  src_dir_fd=self.dirfd, dst_dir_fd=self.dirfd)
        decoy = os.open("checkpoint.lock", os.O_CREAT | os.O_EXCL | os.O_RDWR,
                        0o600, dir_fd=self.dirfd)
        try:
            os.write(decoy, b"servo-checkpoint-recovery-lock-v1")
            os.fsync(decoy)
            decoy_st = os.fstat(decoy)
            self.assertNotEqual((decoy_st.st_dev, decoy_st.st_ino), self.identity)
        finally:
            os.close(decoy)
        result, fd = open_verified_lock(self.dirfd, "checkpoint.lock", self.identity)
        self.assertEqual(result, "LOCK_IDENTITY_MISMATCH")
        self.assertIsNone(fd)
        with open(os.path.join(self.temp.name, "checkpoint.lock"), "rb") as stream:
            self.assertEqual(stream.read(), b"servo-checkpoint-recovery-lock-v1")

    def test_symlink_lock_path_is_rejected_without_following(self) -> None:
        target = os.open("lock-target", os.O_CREAT | os.O_EXCL | os.O_RDWR,
                         0o600, dir_fd=self.dirfd)
        os.write(target, b"not-the-recovery-lock")
        os.close(target)
        os.unlink("checkpoint.lock", dir_fd=self.dirfd)
        os.symlink("lock-target", "checkpoint.lock", dir_fd=self.dirfd)
        result, fd = open_verified_lock(self.dirfd, "checkpoint.lock", self.identity)
        self.assertEqual(result, "LOCK_PATH_REJECTED")
        self.assertIsNone(fd)
        with open(os.path.join(self.temp.name, "lock-target"), "rb") as stream:
            self.assertEqual(stream.read(), b"not-the-recovery-lock")

    def test_already_open_lock_fd_stays_pinned_when_path_is_replaced(self) -> None:
        result, held_fd = open_verified_lock(self.dirfd, "checkpoint.lock", self.identity)
        self.assertEqual(result, "LOCK_ACQUIRED")
        assert held_fd is not None
        try:
            os.rename("checkpoint.lock", "checkpoint.lock.old",
                      src_dir_fd=self.dirfd, dst_dir_fd=self.dirfd)
            newfd = os.open("checkpoint.lock", os.O_CREAT | os.O_EXCL | os.O_RDWR,
                            0o600, dir_fd=self.dirfd)
            try:
                os.write(newfd, b"replacement-lock-inode")
                os.fsync(newfd)
            finally:
                os.close(newfd)
            held_st = os.fstat(held_fd)
            self.assertEqual((held_st.st_dev, held_st.st_ino), self.identity)
            result, new_lock_fd = open_verified_lock(self.dirfd, "checkpoint.lock", self.identity)
            self.assertEqual(result, "LOCK_IDENTITY_MISMATCH")
            self.assertIsNone(new_lock_fd)
            second_fd = os.open("checkpoint.lock.old", os.O_RDWR, dir_fd=self.dirfd)
            try:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(second_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            finally:
                os.close(second_fd)
            fcntl.flock(held_fd, fcntl.LOCK_UN)
        finally:
            os.close(held_fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
