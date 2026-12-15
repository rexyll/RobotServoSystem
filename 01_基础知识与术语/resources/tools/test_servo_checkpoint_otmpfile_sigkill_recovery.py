#!/usr/bin/env python3
"""SIGKILL recovery semantics for O_TMPFILE -> linkat staging publication."""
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


def link_fd_to_name(source_fd: int, directory_fd: int, name: str) -> None:
    ctypes.set_errno(0)
    rc = _LINKAT(AT_FDCWD, os.fsencode(f"/proc/self/fd/{source_fd}"),
                 directory_fd, os.fsencode(name), AT_SYMLINK_FOLLOW)
    if rc != 0:
        raise _oserror(name)


def renameat2(directory_fd: int, old_name: str, new_name: str) -> None:
    if _RENAMEAT2 is None:
        raise unittest.SkipTest("libc does not expose renameat2")
    ctypes.set_errno(0)
    rc = _RENAMEAT2(directory_fd, os.fsencode(old_name),
                    directory_fd, os.fsencode(new_name), 0)
    if rc != 0:
        error = _oserror(new_name)
        if error.errno in (errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP, errno.ENOTSUP):
            raise unittest.SkipTest(f"renameat2 is unsupported: {error}")
        raise error


def _write_all(fd: int, payload: bytes) -> None:
    view = memoryview(payload)
    while view:
        written = os.write(fd, view)
        if written <= 0:
            raise OSError("short write while staging payload")
        view = view[written:]


def _child_stage_and_wait(directory: str, stage_name: str, payload_b64: str) -> int:
    """Child: write and fsync data, publish stage link, then await SIGKILL."""
    if not sys.platform.startswith("linux"):
        raise RuntimeError("Linux is required")
    payload = base64.b64decode(payload_b64, validate=True)
    directory_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_CLOEXEC", 0))
    file_fd = -1
    try:
        file_fd = os.open(directory, os.O_TMPFILE | os.O_RDWR | getattr(os, "O_CLOEXEC", 0), 0o600)
        _write_all(file_fd, payload)
        os.fsync(file_fd)
        if os.fstat(file_fd).st_nlink != 0:
            raise RuntimeError("O_TMPFILE inode unexpectedly has a name before linkat")
        link_fd_to_name(file_fd, directory_fd, stage_name)
        st = os.fstat(file_fd)
        if st.st_nlink != 1:
            raise RuntimeError(f"expected one staging link, got st_nlink={st.st_nlink}")
        print(json.dumps({
            "pid": os.getpid(), "stage_name": stage_name,
            "st_dev": st.st_dev, "st_ino": st.st_ino, "st_size": st.st_size,
            "sha256": hashlib.sha256(payload).hexdigest(),
        }, sort_keys=True), flush=True)
        while True:
            time.sleep(60)
    finally:
        if file_fd >= 0:
            os.close(file_fd)
        os.close(directory_fd)


def _kill_and_reap(process: subprocess.Popen[str]) -> int:
    if process.poll() is None:
        process.send_signal(signal.SIGKILL)
    return process.wait(timeout=5)


class OTmpfileSigkillStagingRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux is required")
        if not hasattr(os, "O_TMPFILE"):
            raise unittest.SkipTest("Python does not expose O_TMPFILE")
        if not os.path.isdir("/proc/self/fd"):
            raise unittest.SkipTest("/proc/self/fd is required")
        if _RENAMEAT2 is None:
            raise unittest.SkipTest("libc does not expose renameat2")
        cls.probe_dir = tempfile.TemporaryDirectory(prefix="servo-otmpfile-kill-probe-")
        try:
            probe_fd = os.open(cls.probe_dir.name, os.O_TMPFILE | os.O_RDWR, 0o600)
        except OSError as exc:
            cls.probe_dir.cleanup()
            if exc.errno in (errno.EOPNOTSUPP, errno.ENOTSUP, errno.EINVAL,
                             errno.EISDIR, errno.ENOSYS):
                raise unittest.SkipTest(f"filesystem does not support O_TMPFILE: {exc}")
            raise
        else:
            os.close(probe_fd)

    @classmethod
    def tearDownClass(cls) -> None:
        probe = getattr(cls, "probe_dir", None)
        if probe is not None:
            probe.cleanup()

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-otmpfile-kill-")
        self.addCleanup(self.temp.cleanup)
        self.directory = self.temp.name
        self.directory_fd = os.open(
            self.directory, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_CLOEXEC", 0))
        self.addCleanup(os.close, self.directory_fd)

    def create_old_final(self, payload: bytes = b"old-generation") -> tuple[str, int, os.stat_result]:
        final_name = "checkpoint.bin"
        final_path = os.path.join(self.directory, final_name)
        with open(final_path, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        old_fd = os.open(final_path, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0))
        self.addCleanup(os.close, old_fd)
        return final_name, old_fd, os.fstat(old_fd)

    def spawn_child_stage(self, stage_name: str, payload: bytes) -> tuple[subprocess.Popen[str], dict[str, object]]:
        command = [sys.executable, os.path.abspath(__file__), "--child-stage",
                   self.directory, stage_name, base64.b64encode(payload).decode("ascii")]
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, close_fds=True)
        try:
            ready, _, _ = select.select([process.stdout], [], [], 10.0)
            if not ready:
                raise AssertionError("child did not publish staging-ready record within 10s")
            line = process.stdout.readline()
            if not line:
                stderr = process.stderr.read() if process.stderr else ""
                raise AssertionError(f"child exited without staging-ready record: {stderr}")
            metadata = json.loads(line)
            self.assertEqual(metadata["pid"], process.pid)
            self.assertEqual(metadata["stage_name"], stage_name)
            self.addCleanup(self.cleanup_child, process)
            return process, metadata
        except BaseException:
            _kill_and_reap(process)
            if process.stdout is not None:
                process.stdout.close()
            if process.stderr is not None:
                process.stderr.close()
            raise

    @staticmethod
    def cleanup_child(process: subprocess.Popen[str]) -> None:
        if process.poll() is None:
            _kill_and_reap(process)
        if process.stdout is not None and not process.stdout.closed:
            process.stdout.close()
        if process.stderr is not None and not process.stderr.closed:
            process.stderr.close()

    def kill_child(self, process: subprocess.Popen[str]) -> None:
        self.assertEqual(_kill_and_reap(process), -signal.SIGKILL)

    def open_and_verify_stage(self, stage_name: str, metadata: dict[str, object],
                              expected_payload: bytes) -> os.stat_result:
        flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
        stage_fd = os.open(stage_name, flags, dir_fd=self.directory_fd)
        try:
            st = os.fstat(stage_fd)
            self.assertTrue(stat.S_ISREG(st.st_mode))
            self.assertEqual((st.st_dev, st.st_ino), (metadata["st_dev"], metadata["st_ino"]))
            self.assertEqual(st.st_nlink, 1)
            chunks: list[bytes] = []
            while True:
                chunk = os.read(stage_fd, 65536)
                if not chunk:
                    break
                chunks.append(chunk)
            actual = b"".join(chunks)
            self.assertEqual(actual, expected_payload)
            self.assertEqual(hashlib.sha256(actual).hexdigest(), metadata["sha256"])
            self.assertEqual(len(actual), metadata["st_size"])
            return st
        finally:
            os.close(stage_fd)

    def test_sigkill_after_linkat_keeps_stage_and_old_final_then_recovers(self) -> None:
        final_name, old_reader, old_stat = self.create_old_final()
        payload = b"fully-written-and-fsynced-new-checkpoint-generation"
        stage_name = ".checkpoint.stage.sigkill-recovery"
        process, metadata = self.spawn_child_stage(stage_name, payload)
        try:
            self.assertIsNone(process.poll(), "publisher must still be alive before injected SIGKILL")
            stage_stat = os.stat(stage_name, dir_fd=self.directory_fd, follow_symlinks=False)
            self.assertEqual((stage_stat.st_dev, stage_stat.st_ino),
                             (metadata["st_dev"], metadata["st_ino"]))
            final_stat = os.stat(final_name, dir_fd=self.directory_fd, follow_symlinks=False)
            self.assertEqual((final_stat.st_dev, final_stat.st_ino),
                             (old_stat.st_dev, old_stat.st_ino))
            self.kill_child(process)
        finally:
            if process.poll() is None:
                _kill_and_reap(process)
        self.open_and_verify_stage(stage_name, metadata, payload)
        final_stat = os.stat(final_name, dir_fd=self.directory_fd, follow_symlinks=False)
        self.assertEqual((final_stat.st_dev, final_stat.st_ino), (old_stat.st_dev, old_stat.st_ino))
        with open(os.path.join(self.directory, final_name), "rb") as stream:
            self.assertEqual(stream.read(), b"old-generation")
        renameat2(self.directory_fd, stage_name, final_name)
        final_stat = os.stat(final_name, dir_fd=self.directory_fd, follow_symlinks=False)
        self.assertEqual((final_stat.st_dev, final_stat.st_ino),
                         (metadata["st_dev"], metadata["st_ino"]))
        with open(os.path.join(self.directory, final_name), "rb") as stream:
            self.assertEqual(stream.read(), payload)
        with self.assertRaises(FileNotFoundError):
            os.stat(stage_name, dir_fd=self.directory_fd, follow_symlinks=False)
        os.lseek(old_reader, 0, os.SEEK_SET)
        self.assertEqual(os.read(old_reader, 4096), b"old-generation")

    def test_stale_stage_cleanup_requires_reaped_owner_and_exact_inode_identity(self) -> None:
        final_path = os.path.join(self.directory, "checkpoint.bin")
        with open(final_path, "wb") as stream:
            stream.write(b"authoritative-old-generation")
        payload = b"abandoned-but-intact-stage"
        stage_name = ".checkpoint.stage.stale-cleanup"
        process, metadata = self.spawn_child_stage(stage_name, payload)
        try:
            self.assertIsNone(process.poll())
            self.assertTrue(os.path.exists(os.path.join(self.directory, stage_name)))
            self.assertIsNone(process.poll())
            self.kill_child(process)
        finally:
            if process.poll() is None:
                _kill_and_reap(process)
        stage_stat = os.stat(stage_name, dir_fd=self.directory_fd, follow_symlinks=False)
        self.assertTrue(stat.S_ISREG(stage_stat.st_mode))
        self.assertEqual(stage_stat.st_nlink, 1)
        self.assertEqual((stage_stat.st_dev, stage_stat.st_ino),
                         (metadata["st_dev"], metadata["st_ino"]))
        self.open_and_verify_stage(stage_name, metadata, payload)
        os.unlink(stage_name, dir_fd=self.directory_fd)
        with self.assertRaises(FileNotFoundError):
            os.stat(stage_name, dir_fd=self.directory_fd, follow_symlinks=False)
        with open(final_path, "rb") as stream:
            self.assertEqual(stream.read(), b"authoritative-old-generation")

    def test_recovery_refuses_stage_when_digest_does_not_match_expected_generation(self) -> None:
        final_path = os.path.join(self.directory, "checkpoint.bin")
        with open(final_path, "wb") as stream:
            stream.write(b"known-good-old-generation")
        expected_payload = b"candidate-generation-expected-by-recovery-metadata"
        stage_name = ".checkpoint.stage.digest-mismatch"
        process, metadata = self.spawn_child_stage(stage_name, expected_payload)
        try:
            self.kill_child(process)
        finally:
            if process.poll() is None:
                _kill_and_reap(process)
        stage_fd = os.open(stage_name, os.O_WRONLY | getattr(os, "O_CLOEXEC", 0)
                           | getattr(os, "O_NOFOLLOW", 0), dir_fd=self.directory_fd)
        try:
            os.ftruncate(stage_fd, 0)
            _write_all(stage_fd, b"corrupted-stage-payload")
            os.fsync(stage_fd)
        finally:
            os.close(stage_fd)
        with open(os.path.join(self.directory, stage_name), "rb") as stream:
            actual_digest = hashlib.sha256(stream.read()).hexdigest()
        self.assertNotEqual(actual_digest, metadata["sha256"])
        with open(final_path, "rb") as stream:
            self.assertEqual(stream.read(), b"known-good-old-generation")
        self.assertTrue(os.path.exists(os.path.join(self.directory, stage_name)))


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--child-stage":
        raise SystemExit(_child_stage_and_wait(sys.argv[2], sys.argv[3], sys.argv[4]))
    unittest.main(verbosity=2)
