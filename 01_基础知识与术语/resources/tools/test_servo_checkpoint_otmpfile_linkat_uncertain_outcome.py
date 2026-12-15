#!/usr/bin/env python3
"""Reconcile ambiguous linkat outcomes using inode and payload identity."""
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


def os_error(path: str) -> OSError:
    code = ctypes.get_errno()
    return OSError(code, os.strerror(code), path)


def link_fd(fd: int, dirfd: int, name: str) -> None:
    ctypes.set_errno(0)
    rc = LINKAT(AT_FDCWD, os.fsencode(f"/proc/self/fd/{fd}"),
                dirfd, os.fsencode(name), AT_SYMLINK_FOLLOW)
    if rc != 0:
        raise os_error(name)


def link_name(oldfd: int, oldname: str, newfd: int, newname: str) -> None:
    ctypes.set_errno(0)
    rc = LINKAT(oldfd, os.fsencode(oldname), newfd, os.fsencode(newname), 0)
    if rc != 0:
        raise os_error(newname)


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
        chunks = []
        while True:
            data = os.read(fd, 65536)
            if not data:
                return b"".join(chunks)
            chunks.append(data)
    finally:
        os.close(fd)


def make_stage(directory: str, dirfd: int, stage_name: str, payload: bytes):
    fd = os.open(directory, os.O_TMPFILE | os.O_RDWR, 0o600)
    try:
        write_all(fd, payload)
        os.fsync(fd)
        link_fd(fd, dirfd, stage_name)
        os.fsync(dirfd)
        st = os.fstat(fd)
        meta = {"st_dev": st.st_dev, "st_ino": st.st_ino, "st_size": st.st_size,
                "sha256": hashlib.sha256(payload).hexdigest()}
        return fd, meta
    except BaseException:
        os.close(fd)
        raise


def inspect_linkat_outcome(stagefd: int, finalfd: int, stage: str, final: str,
                           meta: dict[str, object], payload: bytes) -> str:
    try:
        stage_st = os.stat(stage, dir_fd=stagefd, follow_symlinks=False)
    except OSError:
        return "STAGE_MISSING_OR_UNREADABLE"
    if not stat.S_ISREG(stage_st.st_mode):
        return "STAGE_TYPE_MISMATCH"
    if (stage_st.st_dev, stage_st.st_ino) != (meta["st_dev"], meta["st_ino"]):
        return "STAGE_IDENTITY_MISMATCH"
    if stage_st.st_size != meta["st_size"]:
        return "STAGE_SIZE_MISMATCH"
    if hashlib.sha256(read_at(stagefd, stage)).hexdigest() != meta["sha256"]:
        return "STAGE_DIGEST_MISMATCH"
    try:
        final_st = os.stat(final, dir_fd=finalfd, follow_symlinks=False)
    except FileNotFoundError:
        return "FINAL_NOT_OBSERVED_RETRYABLE"
    if not stat.S_ISREG(final_st.st_mode):
        return "FINAL_TYPE_COLLISION"
    if (final_st.st_dev, final_st.st_ino) != (meta["st_dev"], meta["st_ino"]):
        return "FINAL_DIFFERENT_INODE_COLLISION"
    if final_st.st_size != meta["st_size"]:
        return "FINAL_SIZE_MISMATCH"
    final_payload = read_at(finalfd, final)
    if hashlib.sha256(final_payload).hexdigest() != meta["sha256"]:
        return "FINAL_CONTENT_MISMATCH"
    if final_payload != payload:
        return "FINAL_PAYLOAD_MISMATCH"
    return "LINK_APPLIED_ACK_UNCERTAIN"


class LinkatUncertainOutcomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not sys.platform.startswith("linux") or not hasattr(os, "O_TMPFILE"):
            raise unittest.SkipTest("Linux O_TMPFILE required")
        if not os.path.isdir("/proc/self/fd"):
            raise unittest.SkipTest("procfs fd required")
        cls.probe = tempfile.TemporaryDirectory(prefix="servo-linkat-uncertain-probe-")
        dirfd = os.open(cls.probe.name, os.O_RDONLY | os.O_DIRECTORY)
        fd = -1
        try:
            fd = os.open(cls.probe.name, os.O_TMPFILE | os.O_RDWR, 0o600)
            write_all(fd, b"probe")
            link_fd(fd, dirfd, ".stage")
            link_name(dirfd, ".stage", dirfd, ".final")
        except OSError as exc:
            if exc.errno in (errno.EOPNOTSUPP, errno.ENOTSUP, errno.EINVAL,
                             errno.EISDIR, errno.ENOSYS, errno.EPERM,
                             errno.EMLINK, errno.EXDEV):
                raise unittest.SkipTest(f"O_TMPFILE/hardlink unsupported: {exc}")
            raise
        finally:
            if fd >= 0:
                os.close(fd)
            for name in (".stage", ".final"):
                try:
                    os.unlink(name, dir_fd=dirfd)
                except FileNotFoundError:
                    pass
            os.close(dirfd)
            cls.probe.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="servo-linkat-uncertain-")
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

    def test_error_after_server_side_link_is_detected_as_same_transaction_link(self):
        payload = b"nfs-like-server-applied-link-but-client-saw-error"
        stage, final = ".stage.txn-1", "checkpoint.bin"
        fd, meta = make_stage(self.stage_dir, self.stagefd, stage, payload)
        try:
            link_name(self.stagefd, stage, self.finalfd, final)
            with self.assertRaises(OSError) as raised:
                raise OSError(errno.EIO, os.strerror(errno.EIO), "simulated-linkat-rpc")
            self.assertEqual(raised.exception.errno, errno.EIO)
            result = inspect_linkat_outcome(self.stagefd, self.finalfd, stage, final, meta, payload)
            self.assertEqual(result, "LINK_APPLIED_ACK_UNCERTAIN")
            self.assertEqual(os.stat(stage, dir_fd=self.stagefd).st_ino,
                             os.stat(final, dir_fd=self.finalfd).st_ino)
        finally:
            os.close(fd)

    def test_error_without_observed_final_is_retryable_from_verified_stage(self):
        payload = b"linkat-outcome-not-observed-yet"
        stage, final = ".stage.txn-2", "checkpoint.bin"
        fd, meta = make_stage(self.stage_dir, self.stagefd, stage, payload)
        try:
            with self.assertRaises(OSError) as raised:
                raise OSError(errno.EIO, os.strerror(errno.EIO), "simulated-linkat-rpc")
            self.assertEqual(raised.exception.errno, errno.EIO)
            result = inspect_linkat_outcome(self.stagefd, self.finalfd, stage, final, meta, payload)
            self.assertEqual(result, "FINAL_NOT_OBSERVED_RETRYABLE")
            link_name(self.stagefd, stage, self.finalfd, final)
            self.assertEqual(inspect_linkat_outcome(self.stagefd, self.finalfd, stage, final, meta, payload),
                             "LINK_APPLIED_ACK_UNCERTAIN")
            os.fsync(self.finalfd)
            self.assertEqual(read_at(self.finalfd, final), payload)
        finally:
            os.close(fd)

    def test_unrelated_final_inode_is_collision_not_success_or_cleanup(self):
        payload = b"trusted-stage-candidate"
        stage, final = ".stage.txn-3", "checkpoint.bin"
        fd, meta = make_stage(self.stage_dir, self.stagefd, stage, payload)
        try:
            with open(os.path.join(self.final_dir, final), "wb") as stream:
                stream.write(b"another-publishers-final")
                stream.flush()
                os.fsync(stream.fileno())
            result = inspect_linkat_outcome(self.stagefd, self.finalfd, stage, final, meta, payload)
            self.assertEqual(result, "FINAL_DIFFERENT_INODE_COLLISION")
            self.assertEqual(read_at(self.stagefd, stage), payload)
            self.assertEqual(read_at(self.finalfd, final), b"another-publishers-final")
        finally:
            os.close(fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
