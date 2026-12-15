#!/usr/bin/env python3
"""Idempotent recovery of staging entries already moved into quarantine."""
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
RENAME_NOREPLACE = 1
LIBC = ctypes.CDLL(None, use_errno=True)
LINKAT = LIBC.linkat
LINKAT.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
LINKAT.restype = ctypes.c_int
RENAMEAT2 = getattr(LIBC, "renameat2", None)
if RENAMEAT2 is not None:
    RENAMEAT2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    RENAMEAT2.restype = ctypes.c_int


def _oserror(path: str) -> OSError:
    number = ctypes.get_errno()
    return OSError(number, os.strerror(number), path)


def _link_fd(source_fd: int, dirfd: int, name: str) -> None:
    ctypes.set_errno(0)
    rc = LINKAT(AT_FDCWD, os.fsencode(f"/proc/self/fd/{source_fd}"),
                dirfd, os.fsencode(name), AT_SYMLINK_FOLLOW)
    if rc != 0:
        raise _oserror(name)


def _link_name(oldfd: int, oldname: str, newfd: int, newname: str) -> None:
    ctypes.set_errno(0)
    rc = LINKAT(oldfd, os.fsencode(oldname), newfd, os.fsencode(newname), 0)
    if rc != 0:
        raise _oserror(newname)


def _rename_noreplace(oldfd: int, oldname: str, newfd: int, newname: str) -> None:
    if RENAMEAT2 is None:
        raise OSError(errno.ENOSYS, "renameat2 unavailable")
    ctypes.set_errno(0)
    rc = RENAMEAT2(oldfd, os.fsencode(oldname), newfd, os.fsencode(newname), RENAME_NOREPLACE)
    if rc != 0:
        raise _oserror(newname)


def _write_all(fd: int, payload: bytes) -> None:
    view = memoryview(payload)
    while view:
        count = os.write(fd, view)
        if count <= 0:
            raise OSError("short write")
        view = view[count:]


def _read_fd(fd: int) -> bytes:
    os.lseek(fd, 0, os.SEEK_SET)
    chunks = []
    while True:
        part = os.read(fd, 65536)
        if not part:
            return b"".join(chunks)
        chunks.append(part)


def _verify_at(dirfd: int, name: str, identity: tuple[int, int], payload: bytes) -> bool:
    try:
        fd = os.open(name, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=dirfd)
    except OSError:
        return False
    try:
        st = os.fstat(fd)
        return (stat.S_ISREG(st.st_mode)
                and (st.st_dev, st.st_ino) == identity
                and st.st_size == len(payload)
                and hashlib.sha256(_read_fd(fd)).digest() == hashlib.sha256(payload).digest())
    finally:
        os.close(fd)


def recover_quarantined_entry(stagefd: int, qfd: int, finalfd: int,
                              stage_name: str, qname: str, final_name: str,
                              identity: tuple[int, int], payload: bytes,
                              inject_sync_error: bool = False) -> str:
    if not _verify_at(finalfd, final_name, identity, payload):
        return "FINAL_MISMATCH_PRESERVE"
    path_flags = getattr(os, "O_PATH", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    if not path_flags:
        return "O_PATH_UNAVAILABLE_PRESERVE"
    try:
        qpathfd = os.open(qname, path_flags, dir_fd=qfd)
    except FileNotFoundError:
        try:
            os.stat(stage_name, dir_fd=stagefd, follow_symlinks=False)
        except FileNotFoundError:
            return "ALREADY_CLEANED"
        return "STAGE_REMAINS_MOVE_REQUIRED"
    except OSError:
        return "QUARANTINE_ENTRY_UNREADABLE_PRESERVE"
    try:
        qst = os.fstat(qpathfd)
        if not stat.S_ISREG(qst.st_mode):
            return "QUARANTINE_NON_REGULAR_PRESERVE"
        if (qst.st_dev, qst.st_ino) != identity:
            return "QUARANTINE_IDENTITY_MISMATCH_PRESERVE"
    finally:
        os.close(qpathfd)
    if not _verify_at(qfd, qname, identity, payload):
        return "QUARANTINE_CONTENT_MISMATCH_PRESERVE"
    try:
        stage_st = os.stat(stage_name, dir_fd=stagefd, follow_symlinks=False)
    except FileNotFoundError:
        stage_st = None
    if stage_st is not None:
        if (stage_st.st_dev, stage_st.st_ino) == identity:
            return "DUPLICATE_STAGE_ALIAS_REQUIRES_RECONCILIATION"
        return "STAGE_COLLISION_PRESERVE"
    try:
        if inject_sync_error:
            raise OSError(errno.EIO, os.strerror(errno.EIO), "quarantine-recovery-sync")
        os.fsync(qfd)
        os.fsync(stagefd)
    except OSError:
        return "QUARANTINE_SYNC_PENDING_PRESERVE"
    if not _verify_at(finalfd, final_name, identity, payload):
        return "FINAL_CHANGED_DURING_RECOVERY_PRESERVE"
    os.unlink(qname, dir_fd=qfd)
    os.fsync(qfd)
    return "QUARANTINE_RECOVERY_CLEANED"


def create_published(stage_dir: str, stagefd: int, finalfd: int,
                     stage_name: str, final_name: str, payload: bytes):
    fd = os.open(stage_dir, os.O_TMPFILE | os.O_RDWR, 0o600)
    try:
        _write_all(fd, payload)
        os.fsync(fd)
        _link_fd(fd, stagefd, stage_name)
        os.fsync(stagefd)
        _link_name(stagefd, stage_name, finalfd, final_name)
        os.fsync(finalfd)
        st = os.fstat(fd)
        return fd, (st.st_dev, st.st_ino)
    except BaseException:
        os.close(fd)
        raise


class QuarantineRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux") or not hasattr(os, "O_TMPFILE"):
            raise unittest.SkipTest("Linux O_TMPFILE required")
        if not hasattr(os, "O_PATH") or RENAMEAT2 is None or not os.path.isdir("/proc/self/fd"):
            raise unittest.SkipTest("O_PATH, renameat2 and procfs required")
        cls.probe = tempfile.TemporaryDirectory(prefix="servo-quarantine-recovery-probe-")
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
        self.temp = tempfile.TemporaryDirectory(prefix="servo-quarantine-recovery-")
        self.addCleanup(self.temp.cleanup)
        self.stage_dir = os.path.join(self.temp.name, "stage")
        self.q_dir = os.path.join(self.temp.name, "quarantine")
        self.final_dir = os.path.join(self.temp.name, "final")
        for path in (self.stage_dir, self.q_dir, self.final_dir):
            os.mkdir(path, 0o700)
        self.stagefd = os.open(self.stage_dir, os.O_RDONLY | os.O_DIRECTORY)
        self.qfd = os.open(self.q_dir, os.O_RDONLY | os.O_DIRECTORY)
        self.finalfd = os.open(self.final_dir, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, self.finalfd)
        self.addCleanup(os.close, self.qfd)
        self.addCleanup(os.close, self.stagefd)
        if len({os.fstat(fd).st_dev for fd in (self.stagefd, self.qfd, self.finalfd)}) != 1:
            self.skipTest("directories must share st_dev")

    def _read(self, dirfd: int, name: str) -> bytes:
        fd = os.open(name, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=dirfd)
        try:
            return _read_fd(fd)
        finally:
            os.close(fd)

    def _published_and_quarantined(self, payload: bytes):
        stage, qname, final = ".stage", "txn-001", "checkpoint.bin"
        fd, identity = create_published(self.stage_dir, self.stagefd, self.finalfd,
                                        stage, final, payload)
        self.addCleanup(os.close, fd)
        _rename_noreplace(self.stagefd, stage, self.qfd, qname)
        os.fsync(self.qfd)
        os.fsync(self.stagefd)
        return stage, qname, final, identity

    def test_recovery_finishes_cleanup_after_process_died_before_unlink(self):
        payload = b"checkpoint-quarantined-before-crash"
        stage, qname, final, identity = self._published_and_quarantined(payload)
        self.assertEqual(recover_quarantined_entry(self.stagefd, self.qfd, self.finalfd,
                                                   stage, qname, final, identity, payload),
                         "QUARANTINE_RECOVERY_CLEANED")
        self.assertFalse(os.path.exists(os.path.join(self.q_dir, qname)))
        self.assertEqual(self._read(self.finalfd, final), payload)
        self.assertEqual(os.stat(final, dir_fd=self.finalfd).st_nlink, 1)

    def test_sync_error_preserves_quarantine_then_later_retry_cleans(self):
        payload = b"quarantine-preserved-after-sync-error"
        stage, qname, final, identity = self._published_and_quarantined(payload)
        first = recover_quarantined_entry(self.stagefd, self.qfd, self.finalfd,
                                           stage, qname, final, identity, payload,
                                           inject_sync_error=True)
        self.assertEqual(first, "QUARANTINE_SYNC_PENDING_PRESERVE")
        self.assertTrue(os.path.exists(os.path.join(self.q_dir, qname)))
        second = recover_quarantined_entry(self.stagefd, self.qfd, self.finalfd,
                                            stage, qname, final, identity, payload)
        self.assertEqual(second, "QUARANTINE_RECOVERY_CLEANED")
        self.assertFalse(os.path.exists(os.path.join(self.q_dir, qname)))
        self.assertEqual(self._read(self.finalfd, final), payload)

    def test_unexpected_quarantine_inode_is_preserved(self):
        payload = b"expected-checkpoint-object"
        stage, qname, final, identity = self._published_and_quarantined(payload)
        os.unlink(qname, dir_fd=self.qfd)
        decoy = b"different-quarantine-object"
        fd = os.open(qname, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=self.qfd)
        try:
            _write_all(fd, decoy)
            os.fsync(fd)
        finally:
            os.close(fd)
        result = recover_quarantined_entry(self.stagefd, self.qfd, self.finalfd,
                                           stage, qname, final, identity, payload)
        self.assertEqual(result, "QUARANTINE_IDENTITY_MISMATCH_PRESERVE")
        self.assertEqual(self._read(self.qfd, qname), decoy)
        self.assertEqual(self._read(self.finalfd, final), payload)

    def test_final_mismatch_keeps_quarantine_entry(self):
        payload = b"final-must-match-before-cleanup"
        stage, qname, final, identity = self._published_and_quarantined(payload)
        os.unlink(final, dir_fd=self.finalfd)
        decoy = b"unrelated-final"
        fd = os.open(final, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=self.finalfd)
        try:
            _write_all(fd, decoy)
            os.fsync(fd)
        finally:
            os.close(fd)
        result = recover_quarantined_entry(self.stagefd, self.qfd, self.finalfd,
                                           stage, qname, final, identity, payload)
        self.assertEqual(result, "FINAL_MISMATCH_PRESERVE")
        self.assertEqual(self._read(self.qfd, qname), payload)
        self.assertEqual(self._read(self.finalfd, final), decoy)

    def test_duplicate_stage_alias_blocks_completion_without_deleting_quarantine(self):
        payload = b"duplicate-name-layout-requires-separate-reconciliation"
        stage, qname, final, identity = self._published_and_quarantined(payload)
        held_fd = os.open(qname, os.O_RDONLY, dir_fd=self.qfd)
        try:
            _link_fd(held_fd, self.stagefd, stage)
        finally:
            os.close(held_fd)
        result = recover_quarantined_entry(self.stagefd, self.qfd, self.finalfd,
                                           stage, qname, final, identity, payload)
        self.assertEqual(result, "DUPLICATE_STAGE_ALIAS_REQUIRES_RECONCILIATION")
        self.assertEqual(self._read(self.qfd, qname), payload)
        self.assertEqual(self._read(self.stagefd, stage), payload)

    def test_missing_quarantine_and_stage_is_already_cleaned(self):
        payload = b"already-cleaned-transaction-final"
        fd, identity = create_published(self.stage_dir, self.stagefd, self.finalfd,
                                        ".stage", "checkpoint.bin", payload)
        self.addCleanup(os.close, fd)
        os.unlink(".stage", dir_fd=self.stagefd)
        result = recover_quarantined_entry(self.stagefd, self.qfd, self.finalfd,
                                           ".stage", "txn-missing", "checkpoint.bin",
                                           identity, payload)
        self.assertEqual(result, "ALREADY_CLEANED")
        self.assertEqual(self._read(self.finalfd, "checkpoint.bin"), payload)


if __name__ == "__main__":
    unittest.main(verbosity=2)
