#!/usr/bin/env python3
"""Pin the parent and lock directories before opening a sidecar flock inode."""
from __future__ import annotations

import errno
import fcntl
import os
import stat
import tempfile
import unittest

O_CLOEXEC = getattr(os, "O_CLOEXEC", 0)
O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
O_DIRECTORY = getattr(os, "O_DIRECTORY", 0)


def identity(fd: int) -> tuple[int, int]:
    st = os.fstat(fd)
    return st.st_dev, st.st_ino


def open_verified_directory(parentfd: int, name: str,
                            expected_parent: tuple[int, int],
                            expected_child: tuple[int, int]) -> tuple[str, int | None]:
    if identity(parentfd) != expected_parent:
        return "PARENT_DIRECTORY_IDENTITY_MISMATCH", None
    try:
        fd = os.open(name, os.O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC,
                     dir_fd=parentfd)
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOTDIR):
            return "LOCK_DIRECTORY_PATH_REJECTED", None
        raise
    st = os.fstat(fd)
    if not stat.S_ISDIR(st.st_mode) or (st.st_dev, st.st_ino) != expected_child:
        os.close(fd)
        return "LOCK_DIRECTORY_IDENTITY_MISMATCH", None
    return "DIRECTORY_VERIFIED", fd


def open_verified_lock(lockdirfd: int, lock_name: str,
                       expected_dir: tuple[int, int],
                       expected_lock: tuple[int, int],
                       expected_uid: int) -> tuple[str, int | None]:
    if identity(lockdirfd) != expected_dir:
        return "LOCK_DIRECTORY_IDENTITY_MISMATCH", None
    try:
        fd = os.open(lock_name, os.O_RDWR | O_NOFOLLOW | O_CLOEXEC,
                     dir_fd=lockdirfd)
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOTDIR):
            return "LOCK_FILE_PATH_REJECTED", None
        raise
    st = os.fstat(fd)
    if not stat.S_ISREG(st.st_mode):
        os.close(fd)
        return "LOCK_FILE_TYPE_REJECTED", None
    if st.st_uid != expected_uid or stat.S_IMODE(st.st_mode) & 0o077:
        os.close(fd)
        return "LOCK_FILE_PERMISSIONS_REJECTED", None
    if (st.st_dev, st.st_ino) != expected_lock:
        os.close(fd)
        return "LOCK_FILE_IDENTITY_MISMATCH", None
    if identity(lockdirfd) != expected_dir:
        os.close(fd)
        return "LOCK_DIRECTORY_CHANGED", None
    fcntl.flock(fd, fcntl.LOCK_EX)
    return "LOCK_ACQUIRED", fd


class LockDirectoryAnchorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-lock-dir-anchor-")
        self.addCleanup(self.temp.cleanup)
        self.rootfd = os.open(self.temp.name, os.O_RDONLY | O_DIRECTORY | O_CLOEXEC)
        self.root_identity = identity(self.rootfd)
        self.addCleanup(os.close, self.rootfd)
        os.mkdir("service", 0o700, dir_fd=self.rootfd)
        self.servicefd = os.open("service", os.O_RDONLY | O_DIRECTORY | O_NOFOLLOW,
                                 dir_fd=self.rootfd)
        self.addCleanup(os.close, self.servicefd)
        os.mkdir("locks", 0o700, dir_fd=self.servicefd)
        self.lockdirfd = os.open("locks", os.O_RDONLY | O_DIRECTORY | O_NOFOLLOW,
                                 dir_fd=self.servicefd)
        self.addCleanup(os.close, self.lockdirfd)
        self.parent_identity = identity(self.servicefd)
        self.lockdir_identity = identity(self.lockdirfd)
        lockfd = os.open("checkpoint.lock", os.O_CREAT | os.O_EXCL | os.O_RDWR,
                         0o600, dir_fd=self.lockdirfd)
        os.write(lockfd, b"checkpoint-sidecar-v1")
        os.fsync(lockfd)
        self.lock_identity = identity(lockfd)
        os.close(lockfd)

    def verified_open(self) -> tuple[str, int | None, int | None]:
        status, lockdir = open_verified_directory(
            self.servicefd, "locks", self.parent_identity, self.lockdir_identity
        )
        if status != "DIRECTORY_VERIFIED":
            return status, None, None
        assert lockdir is not None
        status, lockfd = open_verified_lock(
            lockdir, "checkpoint.lock", self.lockdir_identity,
            self.lock_identity, os.geteuid()
        )
        if status != "LOCK_ACQUIRED":
            os.close(lockdir)
            return status, None, None
        return status, lockdir, lockfd

    def test_expected_lock_directory_and_file_are_opened_by_pinned_dirfds(self) -> None:
        status, lockdir, lockfd = self.verified_open()
        self.assertEqual(status, "LOCK_ACQUIRED")
        assert lockdir is not None and lockfd is not None
        try:
            self.assertEqual(identity(lockdir), self.lockdir_identity)
            self.assertEqual(identity(lockfd), self.lock_identity)
            fcntl.flock(lockfd, fcntl.LOCK_UN)
        finally:
            os.close(lockfd)
            os.close(lockdir)

    def test_same_content_directory_replacement_is_rejected_before_flock(self) -> None:
        original_lock = os.open("checkpoint.lock", os.O_RDWR, dir_fd=self.lockdirfd)
        fcntl.flock(original_lock, fcntl.LOCK_EX)
        try:
            os.rename("locks", "locks.original", src_dir_fd=self.servicefd,
                      dst_dir_fd=self.servicefd)
            os.mkdir("locks", 0o700, dir_fd=self.servicefd)
            decoy_dirfd = os.open("locks", os.O_RDONLY | O_DIRECTORY, dir_fd=self.servicefd)
            try:
                decoy = os.open("checkpoint.lock", os.O_CREAT | os.O_EXCL | os.O_RDWR,
                                0o600, dir_fd=decoy_dirfd)
                try:
                    os.write(decoy, b"checkpoint-sidecar-v1")
                    os.fsync(decoy)
                    self.assertNotEqual(identity(decoy), self.lock_identity)
                finally:
                    os.close(decoy)
            finally:
                os.close(decoy_dirfd)

            status, lockdir, lockfd = self.verified_open()
            self.assertEqual(status, "LOCK_DIRECTORY_IDENTITY_MISMATCH")
            self.assertIsNone(lockdir)
            self.assertIsNone(lockfd)

            # Without the directory inode check, the decoy file accepts an independent flock.
            path_based_dir = os.open("locks", os.O_RDONLY | O_DIRECTORY, dir_fd=self.servicefd)
            try:
                decoy_fd = os.open("checkpoint.lock", os.O_RDWR, dir_fd=path_based_dir)
                try:
                    fcntl.flock(decoy_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    fcntl.flock(decoy_fd, fcntl.LOCK_UN)
                finally:
                    os.close(decoy_fd)
            finally:
                os.close(path_based_dir)

            # The original dirfd still reaches the original lock object.
            pinned = os.open("checkpoint.lock", os.O_RDWR, dir_fd=self.lockdirfd)
            try:
                self.assertEqual(identity(pinned), self.lock_identity)
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(pinned, fcntl.LOCK_EX | fcntl.LOCK_NB)
            finally:
                os.close(pinned)
        finally:
            fcntl.flock(original_lock, fcntl.LOCK_UN)
            os.close(original_lock)

    def test_lock_directory_symlink_replacement_is_rejected(self) -> None:
        os.rename("locks", "locks.original", src_dir_fd=self.servicefd,
                  dst_dir_fd=self.servicefd)
        os.symlink("locks.original", "locks", dir_fd=self.servicefd)
        status, lockdir, lockfd = self.verified_open()
        self.assertEqual(status, "LOCK_DIRECTORY_PATH_REJECTED")
        self.assertIsNone(lockdir)
        self.assertIsNone(lockfd)

    def test_parent_directory_path_replacement_does_not_redirect_pinned_parent_fd(self) -> None:
        os.rename("service", "service.original", src_dir_fd=self.rootfd,
                  dst_dir_fd=self.rootfd)
        os.mkdir("service", 0o700, dir_fd=self.rootfd)
        decoy_service = os.open("service", os.O_RDONLY | O_DIRECTORY, dir_fd=self.rootfd)
        try:
            os.mkdir("locks", 0o700, dir_fd=decoy_service)
            decoy_lockdir = os.open("locks", os.O_RDONLY | O_DIRECTORY, dir_fd=decoy_service)
            try:
                decoy_file = os.open("checkpoint.lock", os.O_CREAT | os.O_EXCL | os.O_RDWR,
                                     0o600, dir_fd=decoy_lockdir)
                os.close(decoy_file)
                self.assertNotEqual(identity(decoy_lockdir), self.lockdir_identity)
            finally:
                os.close(decoy_lockdir)
        finally:
            os.close(decoy_service)

        # A fresh resolution from the trusted root sees the replacement and rejects it.
        fresh_status, fresh_parent = open_verified_directory(
            self.rootfd, "service", self.root_identity, self.parent_identity
        )
        self.assertEqual(fresh_status, "LOCK_DIRECTORY_IDENTITY_MISMATCH")
        self.assertIsNone(fresh_parent)

        # The already-pinned parent fd still resolves the original lock directory and file.
        status, lockdir, lockfd = self.verified_open()
        self.assertEqual(status, "LOCK_ACQUIRED")
        assert lockdir is not None and lockfd is not None
        try:
            self.assertEqual(identity(lockdir), self.lockdir_identity)
            self.assertEqual(identity(lockfd), self.lock_identity)
            fcntl.flock(lockfd, fcntl.LOCK_UN)
        finally:
            os.close(lockfd)
            os.close(lockdir)


if __name__ == "__main__":
    unittest.main(verbosity=2)
