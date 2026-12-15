#!/usr/bin/env python3
"""Move staging entries into private quarantine before identity-checked cleanup."""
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


def _link_fd_to_name(source_fd: int, dirfd: int, name: str) -> None:
    ctypes.set_errno(0)
    rc = LINKAT(AT_FDCWD, os.fsencode(f"/proc/self/fd/{source_fd}"), dirfd,
                os.fsencode(name), AT_SYMLINK_FOLLOW)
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


def _verify(dirfd: int, name: str, identity: tuple[int, int],
            payload: bytes) -> bool:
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


def quarantine_then_cleanup(stagefd: int, qfd: int, finalfd: int,
                            stage: str, qname: str, final: str,
                            identity: tuple[int, int], payload: bytes,
                            fail_sync: bool = False) -> str:
    if not _verify(finalfd, final, identity, payload):
        return "FINAL_MISMATCH_PRESERVE"
    qst = os.fstat(qfd)
    if not stat.S_ISDIR(qst.st_mode) or stat.S_IMODE(qst.st_mode) & 0o077:
        return "QUARANTINE_NOT_PRIVATE"
    if os.fstat(stagefd).st_dev != qst.st_dev:
        return "QUARANTINE_CROSS_DEVICE"
    try:
        _rename_noreplace(stagefd, stage, qfd, qname)
    except OSError as exc:
        if exc.errno == errno.ENOENT:
            return "STAGE_NOT_FOUND"
        if exc.errno == errno.EEXIST:
            return "QUARANTINE_NAME_COLLISION"
        if exc.errno == errno.EXDEV:
            return "QUARANTINE_CROSS_MOUNT"
        raise
    try:
        if fail_sync:
            raise OSError(errno.EIO, os.strerror(errno.EIO), "quarantine-directory")
        os.fsync(qfd)
        os.fsync(stagefd)
    except OSError:
        return "QUARANTINE_MOVE_SYNC_ERROR_PRESERVE"
    path_flags = getattr(os, "O_PATH", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    if not path_flags:
        return "O_PATH_UNAVAILABLE_PRESERVE"
    try:
        pathfd = os.open(qname, path_flags, dir_fd=qfd)
    except OSError:
        return "QUARANTINE_ENTRY_UNREADABLE_PRESERVE"
    try:
        st = os.fstat(pathfd)
        if not stat.S_ISREG(st.st_mode):
            return "QUARANTINED_NON_REGULAR_PRESERVE"
        if (st.st_dev, st.st_ino) != identity:
            return "QUARANTINED_IDENTITY_MISMATCH_PRESERVE"
    finally:
        os.close(pathfd)
    if not _verify(qfd, qname, identity, payload):
        return "QUARANTINED_CONTENT_MISMATCH_PRESERVE"
    if not _verify(finalfd, final, identity, payload):
        return "FINAL_CHANGED_DURING_CLEANUP_PRESERVE"
    os.unlink(qname, dir_fd=qfd)
    os.fsync(qfd)
    return "STAGE_CLEANED"


def create_published(stage_dir: str, stagefd: int, finalfd: int,
                     stage: str, final: str, payload: bytes):
    fd = os.open(stage_dir, os.O_TMPFILE | os.O_RDWR | getattr(os, "O_CLOEXEC", 0), 0o600)
    try:
        _write_all(fd, payload)
        os.fsync(fd)
        _link_fd_to_name(fd, stagefd, stage)
        os.fsync(stagefd)
        _link_name(stagefd, stage, finalfd, final)
        os.fsync(finalfd)
        st = os.fstat(fd)
        if st.st_nlink != 2:
            raise AssertionError(f"expected two hard links, got {st.st_nlink}")
        return fd, (st.st_dev, st.st_ino)
    except BaseException:
        os.close(fd)
        raise


class StagingQuarantineCleanupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux") or not hasattr(os, "O_TMPFILE"):
            raise unittest.SkipTest("Linux O_TMPFILE required")
        if not hasattr(os, "O_PATH") or RENAMEAT2 is None or not os.path.isdir("/proc/self/fd"):
            raise unittest.SkipTest("O_PATH, renameat2 and procfs required")
        cls.probe = tempfile.TemporaryDirectory(prefix="servo-quarantine-probe-")
        try:
            fd = os.open(cls.probe.name, os.O_TMPFILE | os.O_RDWR, 0o600)
        except OSError as exc:
            cls.probe.cleanup()
            if exc.errno in (errno.EOPNOTSUPP, errno.ENOTSUP, errno.EINVAL, errno.EISDIR, errno.ENOSYS):
                raise unittest.SkipTest(f"O_TMPFILE unsupported: {exc}")
            raise
        else:
            os.close(fd)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.probe.cleanup()

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-quarantine-")
        self.addCleanup(self.temp.cleanup)
        self.stage_dir = os.path.join(self.temp.name, "stage")
        self.q_dir = os.path.join(self.temp.name, "quarantine")
        self.final_dir = os.path.join(self.temp.name, "final")
        os.mkdir(self.stage_dir, 0o700)
        os.mkdir(self.q_dir, 0o700)
        os.mkdir(self.final_dir, 0o700)
        self.stagefd = os.open(self.stage_dir, os.O_RDONLY | os.O_DIRECTORY)
        self.qfd = os.open(self.q_dir, os.O_RDONLY | os.O_DIRECTORY)
        self.finalfd = os.open(self.final_dir, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, self.finalfd)
        self.addCleanup(os.close, self.qfd)
        self.addCleanup(os.close, self.stagefd)
        if len({os.fstat(x).st_dev for x in (self.stagefd, self.qfd, self.finalfd)}) != 1:
            self.skipTest("directories must share st_dev")

    def _read(self, dirfd: int, name: str) -> bytes:
        fd = os.open(name, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=dirfd)
        try:
            return _read_fd(fd)
        finally:
            os.close(fd)

    def _publish(self, payload: bytes):
        fd, identity = create_published(self.stage_dir, self.stagefd, self.finalfd,
                                        ".stage", "checkpoint.bin", payload)
        self.addCleanup(os.close, fd)
        return identity

    def _cleanup(self, qname: str, identity: tuple[int, int], payload: bytes,
                 fail_sync: bool = False) -> str:
        return quarantine_then_cleanup(self.stagefd, self.qfd, self.finalfd,
                                       ".stage", qname, "checkpoint.bin",
                                       identity, payload, fail_sync)

    def test_expected_stage_is_verified_in_quarantine_then_removed(self):
        payload = b"published-checkpoint-stage-to-clean"
        identity = self._publish(payload)
        self.assertEqual(self._cleanup("txn-001", identity, payload), "STAGE_CLEANED")
        self.assertEqual(self._read(self.finalfd, "checkpoint.bin"), payload)
        self.assertFalse(os.path.exists(os.path.join(self.stage_dir, ".stage")))
        self.assertFalse(os.path.exists(os.path.join(self.q_dir, "txn-001")))
        self.assertEqual(os.stat("checkpoint.bin", dir_fd=self.finalfd).st_nlink, 1)

    def test_replaced_regular_file_is_quarantined_but_not_deleted(self):
        payload = b"verified-stage-object-content"
        identity = self._publish(payload)
        os.rename(".stage", ".stage.saved", src_dir_fd=self.stagefd, dst_dir_fd=self.stagefd)
        decoy = b"same-length-decoy-content-1234"
        fd = os.open(".stage", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=self.stagefd)
        try:
            _write_all(fd, decoy)
            os.fsync(fd)
        finally:
            os.close(fd)
        self.assertEqual(self._cleanup("txn-002", identity, payload),
                         "QUARANTINED_IDENTITY_MISMATCH_PRESERVE")
        self.assertEqual(self._read(self.qfd, "txn-002"), decoy)
        self.assertEqual(self._read(self.stagefd, ".stage.saved"), payload)
        self.assertEqual(self._read(self.finalfd, "checkpoint.bin"), payload)

    def test_symlink_replacement_is_quarantined_without_following_target(self):
        payload = b"verified-regular-stage-content"
        identity = self._publish(payload)
        target = b"symlink-target-must-survive"
        with open(os.path.join(self.stage_dir, "target"), "wb") as stream:
            stream.write(target)
            stream.flush()
            os.fsync(stream.fileno())
        os.rename(".stage", ".stage.saved", src_dir_fd=self.stagefd, dst_dir_fd=self.stagefd)
        os.symlink("target", ".stage", dir_fd=self.stagefd)
        self.assertEqual(self._cleanup("txn-003", identity, payload),
                         "QUARANTINED_NON_REGULAR_PRESERVE")
        self.assertTrue(stat.S_ISLNK(os.stat("txn-003", dir_fd=self.qfd, follow_symlinks=False).st_mode))
        self.assertEqual(self._read(self.stagefd, "target"), target)
        self.assertEqual(self._read(self.stagefd, ".stage.saved"), payload)

    def test_quarantine_name_collision_preserves_stage_and_existing_entry(self):
        payload = b"stage-retained-on-quarantine-collision"
        identity = self._publish(payload)
        sentinel = b"existing-quarantine-evidence"
        with open(os.path.join(self.q_dir, "txn-004"), "wb") as stream:
            stream.write(sentinel)
            stream.flush()
            os.fsync(stream.fileno())
        self.assertEqual(self._cleanup("txn-004", identity, payload), "QUARANTINE_NAME_COLLISION")
        self.assertEqual(self._read(self.stagefd, ".stage"), payload)
        self.assertEqual(self._read(self.qfd, "txn-004"), sentinel)

    def test_final_mismatch_prevents_any_staging_move(self):
        payload = b"valid-stage-but-unrelated-final"
        identity = self._publish(payload)
        os.unlink("checkpoint.bin", dir_fd=self.finalfd)
        unrelated = b"unrelated-final-generation"
        fd = os.open("checkpoint.bin", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=self.finalfd)
        try:
            _write_all(fd, unrelated)
            os.fsync(fd)
        finally:
            os.close(fd)
        self.assertEqual(self._cleanup("txn-005", identity, payload), "FINAL_MISMATCH_PRESERVE")
        self.assertEqual(self._read(self.stagefd, ".stage"), payload)
        self.assertEqual(self._read(self.finalfd, "checkpoint.bin"), unrelated)
        self.assertFalse(os.path.exists(os.path.join(self.q_dir, "txn-005")))

    def test_quarantine_sync_error_preserves_moved_entry(self):
        payload = b"preserve-quarantine-entry-on-sync-error"
        identity = self._publish(payload)
        self.assertEqual(self._cleanup("txn-006", identity, payload, fail_sync=True),
                         "QUARANTINE_MOVE_SYNC_ERROR_PRESERVE")
        self.assertFalse(os.path.exists(os.path.join(self.stage_dir, ".stage")))
        self.assertEqual(self._read(self.qfd, "txn-006"), payload)
        self.assertEqual(self._read(self.finalfd, "checkpoint.bin"), payload)


if __name__ == "__main__":
    unittest.main(verbosity=2)
