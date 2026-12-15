#!/usr/bin/env python3
"""Recovery when linkat creates final but final-directory fsync fails."""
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
LIBC = ctypes.CDLL(None, use_errno=True)
LINKAT = LIBC.linkat
LINKAT.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
LINKAT.restype = ctypes.c_int


def os_error(path: str) -> OSError:
    value = ctypes.get_errno()
    return OSError(value, os.strerror(value), path)


def link_fd(source_fd: int, dirfd: int, name: str) -> None:
    ctypes.set_errno(0)
    rc = LINKAT(AT_FDCWD, os.fsencode(f"/proc/self/fd/{source_fd}"),
                dirfd, os.fsencode(name), AT_SYMLINK_FOLLOW)
    if rc != 0:
        raise os_error(name)


def link_name(old_dirfd: int, old_name: str, new_dirfd: int, new_name: str) -> None:
    ctypes.set_errno(0)
    rc = LINKAT(old_dirfd, os.fsencode(old_name), new_dirfd, os.fsencode(new_name), 0)
    if rc != 0:
        raise os_error(new_name)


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


def verify_at(dirfd: int, name: str, meta: dict[str, object], payload: bytes) -> bool:
    try:
        fd = os.open(name, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) |
                     getattr(os, "O_NOFOLLOW", 0), dir_fd=dirfd)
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
            part = os.read(fd, 65536)
            if not part:
                break
            digest.update(part)
        return digest.hexdigest() == meta["sha256"] == hashlib.sha256(payload).hexdigest()
    finally:
        os.close(fd)


def recover_publication(stage_fd: int, final_fd: int, stage_name: str,
                        final_name: str, meta: dict[str, object], payload: bytes) -> str:
    if not verify_at(stage_fd, stage_name, meta, payload):
        return "STAGE_MISMATCH_PRESERVE"
    try:
        final_stat = os.stat(final_name, dir_fd=final_fd, follow_symlinks=False)
    except FileNotFoundError:
        final_stat = None
    if final_stat is not None:
        if not stat.S_ISREG(final_stat.st_mode):
            return "FINAL_TYPE_MISMATCH_PRESERVE"
        if (final_stat.st_dev, final_stat.st_ino) != (meta["st_dev"], meta["st_ino"]):
            return "FINAL_COLLISION_PRESERVE"
        if not verify_at(final_fd, final_name, meta, payload):
            return "FINAL_DIGEST_MISMATCH_PRESERVE"
    else:
        try:
            link_name(stage_fd, stage_name, final_fd, final_name)
        except OSError as exc:
            if exc.errno == errno.EEXIST:
                return "FINAL_RACE_COLLISION_PRESERVE"
            raise
        if not verify_at(final_fd, final_name, meta, payload):
            return "FINAL_CREATED_BUT_VERIFY_FAILED_PRESERVE"
    os.fsync(final_fd)
    os.unlink(stage_name, dir_fd=stage_fd)
    os.fsync(stage_fd)
    return "PUBLISHED_AND_STAGE_CLEANED"


def child_publish_wait(stage_dir: str, final_dir: str, stage_name: str,
                       final_name: str, payload_b64: str) -> int:
    payload = base64.b64decode(payload_b64, validate=True)
    stage_dirfd = os.open(stage_dir, os.O_RDONLY | os.O_DIRECTORY)
    final_dirfd = os.open(final_dir, os.O_RDONLY | os.O_DIRECTORY)
    fd = -1
    try:
        fd = os.open(stage_dir, os.O_TMPFILE | os.O_RDWR, 0o600)
        write_all(fd, payload)
        os.fsync(fd)
        link_fd(fd, stage_dirfd, stage_name)
        os.fsync(stage_dirfd)
        link_name(stage_dirfd, stage_name, final_dirfd, final_name)
        st = os.fstat(fd)
        meta = {
            "pid": os.getpid(), "stage_name": stage_name, "final_name": final_name,
            "st_dev": st.st_dev, "st_ino": st.st_ino, "st_size": st.st_size,
            "sha256": hashlib.sha256(payload).hexdigest(),
            "stage_dir_synced": True, "final_link_created": True,
            "final_dir_fsync_succeeded": False, "final_dir_fsync_errno": errno.EIO,
        }
        # Fault injection seam: synthesize EIO after linkat success.
        print(json.dumps(meta, sort_keys=True), flush=True)
        while True:
            time.sleep(60)
    finally:
        if fd >= 0:
            os.close(fd)
        os.close(final_dirfd)
        os.close(stage_dirfd)


class LinkatDirectoryFsyncRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux required")
        if not hasattr(os, "O_TMPFILE") or not os.path.isdir("/proc/self/fd"):
            raise unittest.SkipTest("O_TMPFILE and procfs fd required")
        cls.probe = tempfile.TemporaryDirectory(prefix="servo-linkat-dirfsync-probe-")
        dirfd = os.open(cls.probe.name, os.O_RDONLY | os.O_DIRECTORY)
        fd = -1
        try:
            fd = os.open(cls.probe.name, os.O_TMPFILE | os.O_RDWR, 0o600)
            write_all(fd, b"probe")
            link_fd(fd, dirfd, ".probe-stage")
            link_name(dirfd, ".probe-stage", dirfd, ".probe-final")
        except OSError as exc:
            if exc.errno in (errno.EOPNOTSUPP, errno.ENOTSUP, errno.EINVAL,
                             errno.EISDIR, errno.ENOSYS, errno.EPERM,
                             errno.EMLINK, errno.EXDEV):
                raise unittest.SkipTest(f"hard-link capability unavailable: {exc}")
            raise
        finally:
            if fd >= 0:
                os.close(fd)
            for name in (".probe-final", ".probe-stage"):
                try:
                    os.unlink(name, dir_fd=dirfd)
                except FileNotFoundError:
                    pass
            os.close(dirfd)
            cls.probe.cleanup()

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-linkat-dirfsync-")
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
            self.skipTest("source and target directories are on different devices")

    def spawn_child(self, stage_name: str, final_name: str, payload: bytes):
        command = [sys.executable, os.path.abspath(__file__), "--child-publish",
                   self.stage_dir, self.final_dir, stage_name, final_name,
                   base64.b64encode(payload).decode("ascii")]
        proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, close_fds=True)
        try:
            ready, _, _ = select.select([proc.stdout], [], [], 10.0)
            if not ready:
                raise AssertionError("publisher did not report linkat completion")
            line = proc.stdout.readline()
            if not line:
                detail = proc.stderr.read() if proc.stderr else ""
                raise AssertionError(f"publisher exited before report: {detail}")
            meta = json.loads(line)
            self.assertEqual(meta["pid"], proc.pid)
            self.assertTrue(meta["stage_dir_synced"])
            self.assertTrue(meta["final_link_created"])
            self.assertFalse(meta["final_dir_fsync_succeeded"])
            self.assertEqual(meta["final_dir_fsync_errno"], errno.EIO)
            self.addCleanup(self.cleanup_child, proc)
            return proc, meta
        except BaseException:
            self.kill_reap(proc)
            raise

    @staticmethod
    def kill_reap(proc: subprocess.Popen[str]) -> int:
        if proc.poll() is None:
            proc.send_signal(signal.SIGKILL)
        result = proc.wait(timeout=5)
        for stream in (proc.stdout, proc.stderr):
            if stream is not None and not stream.closed:
                stream.close()
        return result

    @classmethod
    def cleanup_child(cls, proc: subprocess.Popen[str]) -> None:
        if proc.poll() is None:
            cls.kill_reap(proc)
        else:
            for stream in (proc.stdout, proc.stderr):
                if stream is not None and not stream.closed:
                    stream.close()

    def test_final_sync_error_after_linkat_keeps_both_names_then_recovery_cleans_stage(self) -> None:
        payload = b"linkat-published-final-with-final-dir-sync-pending"
        stage, final = ".checkpoint.stage.pending", "checkpoint.bin"
        proc, meta = self.spawn_child(stage, final, payload)
        try:
            self.assertEqual(self.kill_reap(proc), -signal.SIGKILL)
        finally:
            if proc.poll() is None:
                self.kill_reap(proc)
        self.assertTrue(verify_at(self.stage_fd, stage, meta, payload))
        self.assertTrue(verify_at(self.final_fd, final, meta, payload))
        self.assertEqual(os.stat(stage, dir_fd=self.stage_fd).st_ino,
                         os.stat(final, dir_fd=self.final_fd).st_ino)
        result = recover_publication(self.stage_fd, self.final_fd, stage, final, meta, payload)
        self.assertEqual(result, "PUBLISHED_AND_STAGE_CLEANED")
        self.assertEqual(read_at(self.final_fd, final), payload)
        with self.assertRaises(FileNotFoundError):
            os.stat(stage, dir_fd=self.stage_fd, follow_symlinks=False)
        self.assertEqual(os.stat(final, dir_fd=self.final_fd).st_nlink, 1)

    def test_final_missing_recovery_recreates_link_from_durable_stage(self) -> None:
        payload = b"linkat-recovery-final-link-was-not-retained"
        stage, final = ".checkpoint.stage.final-missing", "checkpoint.bin"
        proc, meta = self.spawn_child(stage, final, payload)
        try:
            self.assertEqual(self.kill_reap(proc), -signal.SIGKILL)
        finally:
            if proc.poll() is None:
                self.kill_reap(proc)
        os.unlink(final, dir_fd=self.final_fd)  # synthetic post-crash namespace outcome
        result = recover_publication(self.stage_fd, self.final_fd, stage, final, meta, payload)
        self.assertEqual(result, "PUBLISHED_AND_STAGE_CLEANED")
        self.assertEqual(read_at(self.final_fd, final), payload)
        with self.assertRaises(FileNotFoundError):
            os.stat(stage, dir_fd=self.stage_fd, follow_symlinks=False)

    def test_unrelated_final_collision_is_preserved_with_durable_stage(self) -> None:
        payload = b"candidate-stage-payload-for-collision"
        stage, final = ".checkpoint.stage.collision", "checkpoint.bin"
        proc, meta = self.spawn_child(stage, final, payload)
        try:
            self.assertEqual(self.kill_reap(proc), -signal.SIGKILL)
        finally:
            if proc.poll() is None:
                self.kill_reap(proc)
        os.unlink(final, dir_fd=self.final_fd)
        with open(os.path.join(self.final_dir, final), "wb") as stream:
            stream.write(b"unrelated-authoritative-final")
            stream.flush()
            os.fsync(stream.fileno())
        result = recover_publication(self.stage_fd, self.final_fd, stage, final, meta, payload)
        self.assertEqual(result, "FINAL_COLLISION_PRESERVE")
        self.assertEqual(read_at(self.final_fd, final), b"unrelated-authoritative-final")
        self.assertEqual(read_at(self.stage_fd, stage), payload)


if __name__ == "__main__":
    if len(sys.argv) == 7 and sys.argv[1] == "--child-publish":
        raise SystemExit(child_publish_wait(sys.argv[2], sys.argv[3], sys.argv[4],
                                            sys.argv[5], sys.argv[6]))
    unittest.main(verbosity=2)
