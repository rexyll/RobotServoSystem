#!/usr/bin/env python3
"""Recovery when directory fsync errors after renameat2 succeeded."""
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
        count = os.write(fd, view)
        if count <= 0:
            raise OSError("short write")
        view = view[count:]


def _child_publish_then_inject_dir_fsync_error(
    directory: str, stage_name: str, final_name: str, payload_b64: str, injected_errno: int
) -> int:
    payload = base64.b64decode(payload_b64, validate=True)
    dirfd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_CLOEXEC", 0))
    fd = -1
    try:
        fd = os.open(directory, os.O_TMPFILE | os.O_RDWR | getattr(os, "O_CLOEXEC", 0), 0o600)
        _write_all(fd, payload)
        os.fsync(fd)
        if os.fstat(fd).st_nlink != 0:
            raise RuntimeError("expected anonymous inode before linkat")
        _link_fd(fd, dirfd, stage_name)
        if os.fstat(fd).st_nlink != 1:
            raise RuntimeError("expected one staging link after linkat")
        _renameat2(dirfd, stage_name, final_name)
        st = os.fstat(fd)
        # Test seam: synthesize fsync(directory_fd) failure only after renameat2 success.
        try:
            raise OSError(injected_errno, os.strerror(injected_errno), directory)
        except OSError as exc:
            if exc.errno != injected_errno:
                raise
            report = {
                "pid": os.getpid(), "stage_name": stage_name, "final_name": final_name,
                "st_dev": st.st_dev, "st_ino": st.st_ino, "st_size": st.st_size,
                "sha256": hashlib.sha256(payload).hexdigest(),
                "renameat2_succeeded": True,
                "directory_fsync_attempted": True,
                "directory_fsync_succeeded": False,
                "directory_fsync_errno": exc.errno,
            }
        print(json.dumps(report, sort_keys=True), flush=True)
        while True:
            time.sleep(60)
    finally:
        if fd >= 0:
            os.close(fd)
        os.close(dirfd)


def _kill_reap_close(process: subprocess.Popen[str]) -> int:
    if process.poll() is None:
        process.send_signal(signal.SIGKILL)
    result = process.wait(timeout=5)
    for stream in (process.stdout, process.stderr):
        if stream is not None and not stream.closed:
            stream.close()
    return result


def _verify_final(dirfd: int, name: str, meta: dict[str, object], payload: bytes) -> bool:
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(name, flags, dir_fd=dirfd)
    except OSError:
        return False
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            return False
        if (st.st_dev, st.st_ino) != (meta["st_dev"], meta["st_ino"]):
            return False
        if st.st_size != meta["st_size"] or st.st_size != len(payload):
            return False
        digest = hashlib.sha256()
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            digest.update(chunk)
        expected = hashlib.sha256(payload).hexdigest()
        return digest.hexdigest() == meta["sha256"] == expected
    finally:
        os.close(fd)


def _retry_directory_fsync(dirfd: int, injected_errno: int | None = None) -> tuple[bool, list[int]]:
    """Test seam for a failed retry followed by one real directory fsync."""
    errors: list[int] = []
    if injected_errno is not None:
        try:
            raise OSError(injected_errno, os.strerror(injected_errno), "directory-fd")
        except OSError as exc:
            errors.append(exc.errno)
    try:
        os.fsync(dirfd)
    except OSError as exc:
        errors.append(exc.errno)
        return False, errors
    return True, errors


class OTmpfileDirectoryFsyncErrorRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux required")
        if not hasattr(os, "O_TMPFILE") or _RENAMEAT2 is None:
            raise unittest.SkipTest("O_TMPFILE and renameat2 are required")
        if not os.path.isdir("/proc/self/fd"):
            raise unittest.SkipTest("/proc/self/fd required")
        cls.probe = tempfile.TemporaryDirectory(prefix="servo-dirfsync-error-probe-")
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
        dirfd = os.open(cls.probe.name, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dirfd)
        except OSError as exc:
            os.close(dirfd)
            cls.probe.cleanup()
            raise unittest.SkipTest(f"directory fsync unsupported: {exc}")
        else:
            os.close(dirfd)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.probe.cleanup()

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-dirfsync-error-")
        self.addCleanup(self.temp.cleanup)
        self.directory = self.temp.name
        self.dirfd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_CLOEXEC", 0))
        self.addCleanup(os.close, self.dirfd)

    def create_old_final(self) -> tuple[str, int, os.stat_result]:
        name = "checkpoint.bin"
        path = os.path.join(self.directory, name)
        with open(path, "wb") as stream:
            stream.write(b"old-generation-before-dir-sync-error")
            stream.flush()
            os.fsync(stream.fileno())
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0))
        self.addCleanup(os.close, fd)
        return name, fd, os.fstat(fd)

    def spawn_publisher(self, stage: str, final: str, payload: bytes, injected_errno: int):
        command = [sys.executable, os.path.abspath(__file__), "--child-publish",
                   self.directory, stage, final, base64.b64encode(payload).decode("ascii"),
                   str(injected_errno)]
        proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, close_fds=True)
        try:
            ready, _, _ = select.select([proc.stdout], [], [], 10.0)
            if not ready:
                raise AssertionError("child did not report injected directory fsync error")
            line = proc.stdout.readline()
            if not line:
                details = proc.stderr.read() if proc.stderr else ""
                raise AssertionError(f"child exited before error report: {details}")
            meta = json.loads(line)
            self.assertEqual(meta["pid"], proc.pid)
            self.assertTrue(meta["renameat2_succeeded"])
            self.assertTrue(meta["directory_fsync_attempted"])
            self.assertFalse(meta["directory_fsync_succeeded"])
            self.assertEqual(meta["directory_fsync_errno"], injected_errno)
            self.addCleanup(_kill_reap_close, proc)
            return proc, meta
        except BaseException:
            _kill_reap_close(proc)
            raise

    def test_eio_and_enospc_do_not_rollback_visible_final_and_can_retry_sync(self) -> None:
        cases = [(errno.EIO, b"durable-retry-after-EIO"),
                 (errno.ENOSPC, b"durable-retry-after-ENOSPC")]
        for injected_errno, payload in cases:
            with self.subTest(errno=errno.errorcode[injected_errno]):
                final_name, old_reader, old_stat = self.create_old_final()
                stage_name = f".checkpoint.stage.error-{injected_errno}"
                process, metadata = self.spawn_publisher(stage_name, final_name, payload, injected_errno)
                try:
                    self.assertIsNone(process.poll())
                    self.assertFalse(os.path.lexists(os.path.join(self.directory, stage_name)))
                    final_stat = os.stat(final_name, dir_fd=self.dirfd, follow_symlinks=False)
                    self.assertEqual((final_stat.st_dev, final_stat.st_ino),
                                     (metadata["st_dev"], metadata["st_ino"]))
                    self.assertNotEqual((final_stat.st_dev, final_stat.st_ino),
                                        (old_stat.st_dev, old_stat.st_ino))
                    self.assertTrue(_verify_final(self.dirfd, final_name, metadata, payload))
                    self.assertEqual(_kill_reap_close(process), -signal.SIGKILL)
                finally:
                    if process.poll() is None:
                        _kill_reap_close(process)
                self.assertTrue(_verify_final(self.dirfd, final_name, metadata, payload))
                os.lseek(old_reader, 0, os.SEEK_SET)
                self.assertEqual(os.read(old_reader, 4096), b"old-generation-before-dir-sync-error")
                synced, errors = _retry_directory_fsync(self.dirfd, injected_errno)
                self.assertTrue(synced)
                self.assertEqual(errors, [injected_errno])
                self.assertTrue(_verify_final(self.dirfd, final_name, metadata, payload))

    def test_sync_error_plus_final_digest_mismatch_fails_closed(self) -> None:
        final_name, _, _ = self.create_old_final()
        payload = b"expected-generation-for-eio-mismatch"
        stage_name = ".checkpoint.stage.error-digest-mismatch"
        process, metadata = self.spawn_publisher(stage_name, final_name, payload, errno.EIO)
        try:
            self.assertEqual(_kill_reap_close(process), -signal.SIGKILL)
        finally:
            if process.poll() is None:
                _kill_reap_close(process)
        final_fd = os.open(final_name, os.O_WRONLY | getattr(os, "O_CLOEXEC", 0), dir_fd=self.dirfd)
        try:
            tampered = bytes([payload[0] ^ 1]) + payload[1:]
            self.assertEqual(len(tampered), len(payload))
            os.ftruncate(final_fd, 0)
            _write_all(final_fd, tampered)
            os.fsync(final_fd)
        finally:
            os.close(final_fd)
        self.assertFalse(_verify_final(self.dirfd, final_name, metadata, payload))
        with open(os.path.join(self.directory, final_name), "rb") as stream:
            self.assertEqual(stream.read(), tampered)


if __name__ == "__main__":
    if len(sys.argv) == 7 and sys.argv[1] == "--child-publish":
        raise SystemExit(_child_publish_then_inject_dir_fsync_error(
            sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], int(sys.argv[6])))
    unittest.main(verbosity=2)
