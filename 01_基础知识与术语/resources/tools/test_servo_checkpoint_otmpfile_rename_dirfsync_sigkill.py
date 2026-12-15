#!/usr/bin/env python3
"""SIGKILL after renameat2 but before parent-directory fsync."""
from __future__ import annotations

import base64
import ctypes
import errno
import hashlib
import json
import os
import select
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest

AT_FDCWD = -100
AT_SYMLINK_FOLLOW = 0x400
_LIBC = ctypes.CDLL(None, use_errno=True)
_LINKAT = _LIBC.linkat
_LINKAT.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
_LINKAT.restype = ctypes.c_int
_RENAMEAT2 = getattr(_LIBC, "renameat2", None)
if _RENAMEAT2 is not None:
    _RENAMEAT2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    _RENAMEAT2.restype = ctypes.c_int


def _oserror(path: str) -> OSError:
    number = ctypes.get_errno()
    return OSError(number, os.strerror(number), path)


def _link_fd(source_fd: int, directory_fd: int, name: str) -> None:
    ctypes.set_errno(0)
    rc = _LINKAT(AT_FDCWD, os.fsencode(f"/proc/self/fd/{source_fd}"),
                 directory_fd, os.fsencode(name), AT_SYMLINK_FOLLOW)
    if rc != 0:
        raise _oserror(name)


def _renameat2(directory_fd: int, old_name: str, new_name: str) -> None:
    if _RENAMEAT2 is None:
        raise unittest.SkipTest("libc does not expose renameat2")
    ctypes.set_errno(0)
    rc = _RENAMEAT2(directory_fd, os.fsencode(old_name),
                    directory_fd, os.fsencode(new_name), 0)
    if rc != 0:
        error = _oserror(new_name)
        if error.errno in (errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP, errno.ENOTSUP):
            raise unittest.SkipTest(f"renameat2 unsupported: {error}")
        raise error


def _write_all(fd: int, payload: bytes) -> None:
    view = memoryview(payload)
    while view:
        n = os.write(fd, view)
        if n <= 0:
            raise OSError("short write")
        view = view[n:]


def _child_publish_and_wait(directory: str, stage_name: str, final_name: str,
                            payload_b64: str) -> int:
    payload = base64.b64decode(payload_b64, validate=True)
    dirfd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_CLOEXEC", 0))
    fd = -1
    try:
        fd = os.open(directory, os.O_TMPFILE | os.O_RDWR | getattr(os, "O_CLOEXEC", 0), 0o600)
        _write_all(fd, payload)
        os.fsync(fd)
        if os.fstat(fd).st_nlink != 0:
            raise RuntimeError("expected unnamed inode before linkat")
        _link_fd(fd, dirfd, stage_name)
        if os.fstat(fd).st_nlink != 1:
            raise RuntimeError("expected one staging link after linkat")
        _renameat2(dirfd, stage_name, final_name)
        st = os.fstat(fd)
        print(json.dumps({
            "pid": os.getpid(), "stage_name": stage_name, "final_name": final_name,
            "st_dev": st.st_dev, "st_ino": st.st_ino, "st_size": st.st_size,
            "sha256": hashlib.sha256(payload).hexdigest(),
            "directory_fsync_performed": False,
        }, sort_keys=True), flush=True)
        while True:
            time.sleep(60)
    finally:
        if fd >= 0:
            os.close(fd)
        os.close(dirfd)


def _kill_reap_close(process: subprocess.Popen[str]) -> int:
    if process.poll() is None:
        process.send_signal(signal.SIGKILL)
    rc = process.wait(timeout=5)
    if process.stdout is not None and not process.stdout.closed:
        process.stdout.close()
    if process.stderr is not None and not process.stderr.closed:
        process.stderr.close()
    return rc


def _matches_expected_final(directory_fd: int, name: str,
                            metadata: dict[str, object], expected: bytes) -> bool:
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(name, flags, dir_fd=directory_fd)
    except OSError:
        return False
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            return False
        if (st.st_dev, st.st_ino) != (metadata["st_dev"], metadata["st_ino"]):
            return False
        if st.st_size != metadata["st_size"]:
            return False
        digest = hashlib.sha256()
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            digest.update(chunk)
        expected_digest = hashlib.sha256(expected).digest()
        return digest.hexdigest() == metadata["sha256"] and digest.digest() == expected_digest
    finally:
        os.close(fd)


class OTmpfileRenameDirFsyncSigkillTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux required")
        if not hasattr(os, "O_TMPFILE") or _RENAMEAT2 is None:
            raise unittest.SkipTest("O_TMPFILE and renameat2 are required")
        if not os.path.isdir("/proc/self/fd"):
            raise unittest.SkipTest("/proc/self/fd required")
        cls.probe = tempfile.TemporaryDirectory(prefix="servo-rename-dirfsync-probe-")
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
        self.temp = tempfile.TemporaryDirectory(prefix="servo-rename-dirfsync-")
        self.addCleanup(self.temp.cleanup)
        self.directory = self.temp.name
        self.dirfd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_CLOEXEC", 0))
        self.addCleanup(os.close, self.dirfd)

    def create_old_final(self) -> tuple[str, int, os.stat_result]:
        name = "checkpoint.bin"
        path = os.path.join(self.directory, name)
        with open(path, "wb") as stream:
            stream.write(b"old-generation-before-rename")
            stream.flush()
            os.fsync(stream.fileno())
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0))
        self.addCleanup(os.close, fd)
        return name, fd, os.fstat(fd)

    def spawn_publisher(self, stage: str, final: str, payload: bytes) -> tuple[subprocess.Popen[str], dict[str, object]]:
        command = [sys.executable, os.path.abspath(__file__), "--child-publish",
                   self.directory, stage, final, base64.b64encode(payload).decode("ascii")]
        proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, close_fds=True)
        try:
            ready, _, _ = select.select([proc.stdout], [], [], 10.0)
            if not ready:
                raise AssertionError("child did not report completed renameat2")
            line = proc.stdout.readline()
            if not line:
                detail = proc.stderr.read() if proc.stderr else ""
                raise AssertionError(f"child exited before report: {detail}")
            meta = json.loads(line)
            self.assertEqual(meta["pid"], proc.pid)
            self.assertFalse(meta["directory_fsync_performed"])
            self.addCleanup(_kill_reap_close, proc)
            return proc, meta
        except BaseException:
            _kill_reap_close(proc)
            raise

    def test_sigkill_after_rename_before_directory_fsync_keeps_new_final(self) -> None:
        final_name, old_fd, old_stat = self.create_old_final()
        payload = b"new-generation-renamed-before-dir-fsync"
        stage_name = ".checkpoint.stage.rename-complete"
        proc, meta = self.spawn_publisher(stage_name, final_name, payload)
        try:
            self.assertIsNone(proc.poll())
            self.assertFalse(os.path.lexists(os.path.join(self.directory, stage_name)))
            final_stat = os.stat(final_name, dir_fd=self.dirfd, follow_symlinks=False)
            self.assertEqual((final_stat.st_dev, final_stat.st_ino), (meta["st_dev"], meta["st_ino"]))
            self.assertNotEqual((final_stat.st_dev, final_stat.st_ino), (old_stat.st_dev, old_stat.st_ino))
            self.assertTrue(_matches_expected_final(self.dirfd, final_name, meta, payload))
            self.assertEqual(_kill_reap_close(proc), -signal.SIGKILL)
        finally:
            if proc.poll() is None:
                _kill_reap_close(proc)
        self.assertFalse(os.path.lexists(os.path.join(self.directory, stage_name)))
        self.assertTrue(_matches_expected_final(self.dirfd, final_name, meta, payload))
        os.lseek(old_fd, 0, os.SEEK_SET)
        self.assertEqual(os.read(old_fd, 4096), b"old-generation-before-rename")
        os.fsync(self.dirfd)
        self.assertTrue(_matches_expected_final(self.dirfd, final_name, meta, payload))

    def test_idempotent_recovery_accepts_matching_final_and_rejects_digest_mismatch(self) -> None:
        final_name, _, _ = self.create_old_final()
        payload = b"generation-already-published-before-crash"
        stage_name = ".checkpoint.stage.idempotent"
        proc, meta = self.spawn_publisher(stage_name, final_name, payload)
        try:
            self.assertEqual(_kill_reap_close(proc), -signal.SIGKILL)
        finally:
            if proc.poll() is None:
                _kill_reap_close(proc)
        self.assertFalse(os.path.lexists(os.path.join(self.directory, stage_name)))
        self.assertTrue(_matches_expected_final(self.dirfd, final_name, meta, payload))
        final_fd = os.open(final_name, os.O_WRONLY | getattr(os, "O_CLOEXEC", 0), dir_fd=self.dirfd)
        try:
            # Keep the same length so this assertion specifically reaches SHA-256 validation.
            tampered_payload = bytes([payload[0] ^ 0x01]) + payload[1:]
            self.assertEqual(len(tampered_payload), len(payload))
            os.ftruncate(final_fd, 0)
            _write_all(final_fd, tampered_payload)
            os.fsync(final_fd)
        finally:
            os.close(final_fd)
        self.assertFalse(_matches_expected_final(self.dirfd, final_name, meta, payload))
        self.assertFalse(os.path.lexists(os.path.join(self.directory, stage_name)))


if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "--child-publish":
        raise SystemExit(_child_publish_and_wait(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]))
    unittest.main(verbosity=2)
