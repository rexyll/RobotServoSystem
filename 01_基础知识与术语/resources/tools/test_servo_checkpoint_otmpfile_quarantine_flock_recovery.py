#!/usr/bin/env python3
"""Serialize quarantine recovery workers with a shared flock lock."""
from __future__ import annotations

import ctypes
import errno
import fcntl
import hashlib
import os
import select
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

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
    code = ctypes.get_errno()
    return OSError(code, os.strerror(code), path)


def _link_fd(fd: int, dirfd: int, name: str) -> None:
    ctypes.set_errno(0)
    rc = LINKAT(AT_FDCWD, os.fsencode(f"/proc/self/fd/{fd}"), dirfd,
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


def _verify(dirfd: int, name: str, identity: tuple[int, int], payload: bytes) -> bool:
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


def _recover_under_lock(stagefd: int, qfd: int, finalfd: int, stage: str,
                        qname: str, final: str, identity: tuple[int, int],
                        payload: bytes) -> str:
    if not _verify(finalfd, final, identity, payload):
        return "FINAL_MISMATCH_PRESERVE"
    path_flags = getattr(os, "O_PATH", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        pfd = os.open(qname, path_flags, dir_fd=qfd)
    except FileNotFoundError:
        try:
            os.stat(stage, dir_fd=stagefd, follow_symlinks=False)
        except FileNotFoundError:
            return "ALREADY_CLEANED"
        return "STAGE_REMAINS_MOVE_REQUIRED"
    try:
        st = os.fstat(pfd)
        if not stat.S_ISREG(st.st_mode) or (st.st_dev, st.st_ino) != identity:
            return "QUARANTINE_IDENTITY_MISMATCH_PRESERVE"
    finally:
        os.close(pfd)
    if not _verify(qfd, qname, identity, payload):
        return "QUARANTINE_CONTENT_MISMATCH_PRESERVE"
    try:
        stage_st = os.stat(stage, dir_fd=stagefd, follow_symlinks=False)
    except FileNotFoundError:
        stage_st = None
    if stage_st is not None:
        if (stage_st.st_dev, stage_st.st_ino) == identity:
            return "DUPLICATE_STAGE_ALIAS_REQUIRES_RECONCILIATION"
        return "STAGE_COLLISION_PRESERVE"
    os.fsync(qfd)
    os.fsync(stagefd)
    if not _verify(finalfd, final, identity, payload):
        return "FINAL_CHANGED_DURING_RECOVERY_PRESERVE"
    os.unlink(qname, dir_fd=qfd)
    os.fsync(qfd)
    return "QUARANTINE_RECOVERY_CLEANED"


def recover_with_flock(lock_dirfd: int, lock_name: str, stagefd: int, qfd: int,
                       finalfd: int, stage: str, qname: str, final: str,
                       identity: tuple[int, int], payload: bytes,
                       after_lock=None) -> str:
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        lockfd = os.open(lock_name, flags, 0o600, dir_fd=lock_dirfd)
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.EMLINK):
            return "LOCK_PATH_REJECTED"
        raise
    try:
        fcntl.flock(lockfd, fcntl.LOCK_EX)
        if after_lock is not None:
            after_lock()
        return _recover_under_lock(stagefd, qfd, finalfd, stage, qname, final, identity, payload)
    finally:
        try:
            fcntl.flock(lockfd, fcntl.LOCK_UN)
        finally:
            os.close(lockfd)


def _create_quarantined(stage_dir: str, stagefd: int, qfd: int, finalfd: int,
                        stage: str, qname: str, final: str, payload: bytes):
    fd = os.open(stage_dir, os.O_TMPFILE | os.O_RDWR, 0o600)
    try:
        _write_all(fd, payload)
        os.fsync(fd)
        _link_fd(fd, stagefd, stage)
        os.fsync(stagefd)
        _link_name(stagefd, stage, finalfd, final)
        os.fsync(finalfd)
        st = os.fstat(fd)
        _rename_noreplace(stagefd, stage, qfd, qname)
        os.fsync(qfd)
        os.fsync(stagefd)
        return fd, (st.st_dev, st.st_ino)
    except BaseException:
        os.close(fd)
        raise


def _child_hold_lock(lock_path: str) -> int:
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        print("LOCKED", flush=True)
        while True:
            time.sleep(60)
    finally:
        os.close(fd)


class QuarantineFlockRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux") or not hasattr(os, "O_TMPFILE"):
            raise unittest.SkipTest("Linux O_TMPFILE required")
        if not hasattr(os, "O_PATH") or RENAMEAT2 is None or not hasattr(fcntl, "flock"):
            raise unittest.SkipTest("O_PATH, renameat2 and flock required")
        if not os.path.isdir("/proc/self/fd"):
            raise unittest.SkipTest("procfs fd required")
        cls.probe = tempfile.TemporaryDirectory(prefix="servo-quarantine-flock-probe-")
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
        self.temp = tempfile.TemporaryDirectory(prefix="servo-quarantine-flock-")
        self.addCleanup(self.temp.cleanup)
        self.stage_dir = os.path.join(self.temp.name, "stage")
        self.q_dir = os.path.join(self.temp.name, "quarantine")
        self.final_dir = os.path.join(self.temp.name, "final")
        for path in (self.stage_dir, self.q_dir, self.final_dir):
            os.mkdir(path, 0o700)
        self.stagefd = os.open(self.stage_dir, os.O_RDONLY | os.O_DIRECTORY)
        self.qfd = os.open(self.q_dir, os.O_RDONLY | os.O_DIRECTORY)
        self.finalfd = os.open(self.final_dir, os.O_RDONLY | os.O_DIRECTORY)
        self.rootfd = os.open(self.temp.name, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, self.rootfd)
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

    def _create_state(self, payload: bytes):
        fd, identity = _create_quarantined(self.stage_dir, self.stagefd, self.qfd,
                                           self.finalfd, ".stage", "txn.stage",
                                           "checkpoint.bin", payload)
        self.addCleanup(os.close, fd)
        return identity

    def test_two_workers_are_serialized_one_cleans_other_observes_already_cleaned(self):
        payload = b"concurrent-recovery-must-be-idempotent"
        identity = self._create_state(payload)
        barrier = threading.Barrier(2)
        def worker():
            barrier.wait(timeout=5)
            return recover_with_flock(self.rootfd, "checkpoint.recovery.lock",
                                      self.stagefd, self.qfd, self.finalfd,
                                      ".stage", "txn.stage", "checkpoint.bin",
                                      identity, payload,
                                      after_lock=lambda: time.sleep(0.02))
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: worker(), range(2)))
        self.assertCountEqual(results, ["QUARANTINE_RECOVERY_CLEANED", "ALREADY_CLEANED"])
        self.assertFalse(os.path.exists(os.path.join(self.q_dir, "txn.stage")))
        self.assertEqual(self._read(self.finalfd, "checkpoint.bin"), payload)

    def test_lock_path_symlink_is_rejected_without_following_target(self):
        payload = b"lock-symlink-must-not-be-followed"
        identity = self._create_state(payload)
        target = os.path.join(self.temp.name, "attacker-lock-target")
        with open(target, "wb") as stream:
            stream.write(b"not a recovery lock")
        os.symlink("attacker-lock-target", "checkpoint.recovery.lock", dir_fd=self.rootfd)
        result = recover_with_flock(self.rootfd, "checkpoint.recovery.lock",
                                    self.stagefd, self.qfd, self.finalfd,
                                    ".stage", "txn.stage", "checkpoint.bin", identity, payload)
        self.assertEqual(result, "LOCK_PATH_REJECTED")
        self.assertTrue(os.path.exists(os.path.join(self.q_dir, "txn.stage")))
        with open(target, "rb") as stream:
            self.assertEqual(stream.read(), b"not a recovery lock")

    def test_sigkill_owner_releases_kernel_flock_for_next_recovery_worker(self):
        lock_path = os.path.join(self.temp.name, "checkpoint.recovery.lock")
        command = [sys.executable, os.path.abspath(__file__), "--hold-lock", lock_path]
        proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, close_fds=True)
        try:
            ready, _, _ = select.select([proc.stdout], [], [], 10.0)
            self.assertTrue(ready, "lock holder did not announce acquisition")
            self.assertEqual(proc.stdout.readline().strip(), "LOCKED")
            proc.send_signal(signal.SIGKILL)
            self.assertEqual(proc.wait(timeout=5), -signal.SIGKILL)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            for stream in (proc.stdout, proc.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--hold-lock":
        raise SystemExit(_child_hold_lock(sys.argv[2]))
    unittest.main(verbosity=2)
