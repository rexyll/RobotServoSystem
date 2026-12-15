#!/usr/bin/env python3
"""Recovery from stale staging aliases after cross-directory rename."""
from __future__ import annotations

import ctypes
import errno
import hashlib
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
RENAMEAT2 = getattr(LIBC, "renameat2", None)
if RENAMEAT2 is not None:
    RENAMEAT2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    RENAMEAT2.restype = ctypes.c_int


def os_error(path: str) -> OSError:
    number = ctypes.get_errno()
    return OSError(number, os.strerror(number), path)


def link_fd(source_fd: int, dirfd: int, name: str) -> None:
    ctypes.set_errno(0)
    result = LINKAT(AT_FDCWD, os.fsencode(f"/proc/self/fd/{source_fd}"),
                    dirfd, os.fsencode(name), AT_SYMLINK_FOLLOW)
    if result != 0:
        raise os_error(name)


def renameat2(old_dirfd: int, old_name: str, new_dirfd: int, new_name: str) -> None:
    if RENAMEAT2 is None:
        raise unittest.SkipTest("libc does not expose renameat2")
    ctypes.set_errno(0)
    result = RENAMEAT2(old_dirfd, os.fsencode(old_name), new_dirfd, os.fsencode(new_name), 0)
    if result != 0:
        error = os_error(new_name)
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


def read_at(dirfd: int, name: str) -> bytes:
    fd = os.open(name, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) |
                 getattr(os, "O_NOFOLLOW", 0), dir_fd=dirfd)
    try:
        chunks = []
        while True:
            part = os.read(fd, 65536)
            if not part:
                return b"".join(chunks)
            chunks.append(part)
    finally:
        os.close(fd)


def verify_candidate(dirfd: int, name: str, identity: tuple[int, int],
                     expected_payload: bytes) -> bool:
    try:
        fd = os.open(name, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) |
                     getattr(os, "O_NOFOLLOW", 0), dir_fd=dirfd)
    except OSError:
        return False
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            return False
        if (st.st_dev, st.st_ino) != identity or st.st_size != len(expected_payload):
            return False
        digest = hashlib.sha256()
        while True:
            part = os.read(fd, 65536)
            if not part:
                break
            digest.update(part)
        return digest.digest() == hashlib.sha256(expected_payload).digest()
    finally:
        os.close(fd)


def recover_stale_stage_alias(staging_fd: int, final_fd: int, stage_name: str,
                              final_name: str, identity: tuple[int, int],
                              expected_payload: bytes) -> str:
    if not verify_candidate(final_fd, final_name, identity, expected_payload):
        return "FINAL_MISMATCH_PRESERVE"
    try:
        stage_stat = os.stat(stage_name, dir_fd=staging_fd, follow_symlinks=False)
    except FileNotFoundError:
        return "NO_STALE_STAGE"
    if not stat.S_ISREG(stage_stat.st_mode):
        return "STAGE_TYPE_MISMATCH_PRESERVE"
    if (stage_stat.st_dev, stage_stat.st_ino) != identity:
        return "STAGE_IDENTITY_MISMATCH_PRESERVE"
    if not verify_candidate(staging_fd, stage_name, identity, expected_payload):
        return "STAGE_DIGEST_MISMATCH_PRESERVE"
    os.unlink(stage_name, dir_fd=staging_fd)
    os.fsync(staging_fd)
    return "DUPLICATE_ALIAS_REMOVED"


class CrossDirectorySourceSyncRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux required")
        if not hasattr(os, "O_TMPFILE") or RENAMEAT2 is None:
            raise unittest.SkipTest("O_TMPFILE and renameat2 required")
        if not os.path.isdir("/proc/self/fd"):
            raise unittest.SkipTest("/proc/self/fd required")
        cls.probe = tempfile.TemporaryDirectory(prefix="servo-crossdir-recovery-probe-")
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
        self.temp = tempfile.TemporaryDirectory(prefix="servo-crossdir-source-recovery-")
        self.addCleanup(self.temp.cleanup)
        self.stage_dir = os.path.join(self.temp.name, "staging")
        self.final_dir = os.path.join(self.temp.name, "final")
        os.mkdir(self.stage_dir)
        os.mkdir(self.final_dir)
        self.stage_fd = os.open(self.stage_dir, os.O_RDONLY | os.O_DIRECTORY |
                                getattr(os, "O_CLOEXEC", 0))
        self.final_fd = os.open(self.final_dir, os.O_RDONLY | os.O_DIRECTORY |
                                getattr(os, "O_CLOEXEC", 0))
        self.addCleanup(os.close, self.final_fd)
        self.addCleanup(os.close, self.stage_fd)
        if os.fstat(self.stage_fd).st_dev != os.fstat(self.final_fd).st_dev:
            self.skipTest("directories do not share st_dev")

    def create_old_final(self) -> None:
        with open(os.path.join(self.final_dir, "checkpoint.bin"), "wb") as stream:
            stream.write(b"old-final-generation")
            stream.flush()
            os.fsync(stream.fileno())

    def publish_crossdir_with_source_sync_error(self, payload: bytes):
        self.create_old_final()
        stage_name, final_name = ".checkpoint.stage.crossdir", "checkpoint.bin"
        fd = os.open(self.stage_dir, os.O_TMPFILE | os.O_RDWR |
                     getattr(os, "O_CLOEXEC", 0), 0o600)
        try:
            write_all(fd, payload)
            os.fsync(fd)
            link_fd(fd, self.stage_fd, stage_name)
            os.fsync(self.stage_fd)
            renameat2(self.stage_fd, stage_name, self.final_fd, final_name)
            os.fsync(self.final_fd)
            st = os.fstat(fd)
            # Synthetic API error after destination directory sync succeeded.
            with self.assertRaises(OSError) as raised:
                raise OSError(errno.EIO, os.strerror(errno.EIO), "staging-source-directory")
            self.assertEqual(raised.exception.errno, errno.EIO)
            self.assertFalse(os.path.lexists(os.path.join(self.stage_dir, stage_name)))
            self.assertEqual(read_at(self.final_fd, final_name), payload)
            return stage_name, final_name, payload, (st.st_dev, st.st_ino)
        finally:
            os.close(fd)

    def create_stale_stage_alias(self, stage_name: str, final_name: str) -> None:
        os.link(final_name, stage_name, src_dir_fd=self.final_fd,
                dst_dir_fd=self.stage_fd, follow_symlinks=False)

    def test_same_inode_alias_is_removed_only_after_final_verification(self) -> None:
        stage, final, payload, identity = self.publish_crossdir_with_source_sync_error(
            b"new-crossdir-transaction-final-synced")
        self.create_stale_stage_alias(stage, final)
        final_stat = os.stat(final, dir_fd=self.final_fd, follow_symlinks=False)
        stage_stat = os.stat(stage, dir_fd=self.stage_fd, follow_symlinks=False)
        self.assertEqual((final_stat.st_dev, final_stat.st_ino), identity)
        self.assertEqual((stage_stat.st_dev, stage_stat.st_ino), identity)
        self.assertGreaterEqual(final_stat.st_nlink, 2)
        decision = recover_stale_stage_alias(self.stage_fd, self.final_fd, stage, final,
                                             identity, payload)
        self.assertEqual(decision, "DUPLICATE_ALIAS_REMOVED")
        with self.assertRaises(FileNotFoundError):
            os.stat(stage, dir_fd=self.stage_fd, follow_symlinks=False)
        self.assertEqual(read_at(self.final_fd, final), payload)
        self.assertEqual(os.stat(final, dir_fd=self.final_fd).st_nlink, 1)

    def test_different_inode_stage_is_preserved(self) -> None:
        stage, final, payload, identity = self.publish_crossdir_with_source_sync_error(
            b"authoritative-new-final-generation")
        with open(os.path.join(self.stage_dir, stage), "wb") as stream:
            stream.write(b"unrelated-stage-candidate")
            stream.flush()
            os.fsync(stream.fileno())
        decision = recover_stale_stage_alias(self.stage_fd, self.final_fd, stage, final,
                                             identity, payload)
        self.assertEqual(decision, "STAGE_IDENTITY_MISMATCH_PRESERVE")
        self.assertEqual(read_at(self.final_fd, final), payload)
        self.assertEqual(read_at(self.stage_fd, stage), b"unrelated-stage-candidate")

    def test_final_digest_mismatch_prevents_stage_cleanup(self) -> None:
        stage, final, payload, identity = self.publish_crossdir_with_source_sync_error(
            b"final-digest-must-be-verified")
        self.create_stale_stage_alias(stage, final)
        fd = os.open(final, os.O_WRONLY, dir_fd=self.final_fd)
        try:
            altered = bytes([payload[0] ^ 1]) + payload[1:]
            self.assertEqual(len(altered), len(payload))
            os.ftruncate(fd, 0)
            write_all(fd, altered)
            os.fsync(fd)
        finally:
            os.close(fd)
        decision = recover_stale_stage_alias(self.stage_fd, self.final_fd, stage, final,
                                             identity, payload)
        self.assertEqual(decision, "FINAL_MISMATCH_PRESERVE")
        self.assertTrue(os.path.lexists(os.path.join(self.stage_dir, stage)))
        self.assertEqual(read_at(self.final_fd, final), altered)


if __name__ == "__main__":
    unittest.main(verbosity=2)
