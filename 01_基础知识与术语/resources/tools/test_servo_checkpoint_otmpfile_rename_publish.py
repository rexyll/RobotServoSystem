#!/usr/bin/env python3
"""Linux O_TMPFILE staging plus renameat2 publication semantics."""
from __future__ import annotations

import ctypes
import errno
import os
import sys
import tempfile
import threading
import time
import unittest

AT_FDCWD = -100
AT_SYMLINK_FOLLOW = 0x400
RENAME_NOREPLACE = 1

_LIBC = ctypes.CDLL(None, use_errno=True)
_LINKAT = _LIBC.linkat
_LINKAT.argtypes = [
    ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int
]
_LINKAT.restype = ctypes.c_int
_RENAMEAT2 = getattr(_LIBC, "renameat2", None)
if _RENAMEAT2 is not None:
    _RENAMEAT2.argtypes = [
        ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint
    ]
    _RENAMEAT2.restype = ctypes.c_int


def _oserror(path: str) -> OSError:
    error_number = ctypes.get_errno()
    return OSError(error_number, os.strerror(error_number), path)


def link_fd_to_name(source_fd: int, directory_fd: int, name: str) -> None:
    ctypes.set_errno(0)
    rc = _LINKAT(
        AT_FDCWD,
        os.fsencode(f"/proc/self/fd/{source_fd}"),
        directory_fd,
        os.fsencode(name),
        AT_SYMLINK_FOLLOW,
    )
    if rc != 0:
        raise _oserror(name)


def renameat2(directory_fd: int, old_name: str, new_name: str, flags: int = 0) -> None:
    if _RENAMEAT2 is None:
        raise unittest.SkipTest("libc does not expose renameat2")
    ctypes.set_errno(0)
    rc = _RENAMEAT2(
        directory_fd,
        os.fsencode(old_name),
        directory_fd,
        os.fsencode(new_name),
        flags,
    )
    if rc != 0:
        raise _oserror(new_name)


class OTmpfileRenamePublicationTests(unittest.TestCase):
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

        cls.probe_dir = tempfile.TemporaryDirectory(
            prefix="servo-otmpfile-rename-probe-"
        )
        try:
            fd = os.open(
                cls.probe_dir.name,
                os.O_TMPFILE | os.O_RDWR,
                0o600,
            )
        except OSError as exc:
            cls.probe_dir.cleanup()
            if exc.errno in (
                errno.EOPNOTSUPP, errno.ENOTSUP, errno.EINVAL,
                errno.EISDIR, errno.ENOSYS,
            ):
                raise unittest.SkipTest(
                    f"filesystem does not support O_TMPFILE: {exc}"
                )
            raise
        else:
            os.close(fd)

    @classmethod
    def tearDownClass(cls) -> None:
        probe = getattr(cls, "probe_dir", None)
        if probe is not None:
            probe.cleanup()

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(
            prefix="servo-otmpfile-rename-"
        )
        self.addCleanup(self.temp.cleanup)
        self.directory = self.temp.name
        self.directory_fd = os.open(
            self.directory,
            os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_CLOEXEC", 0),
        )
        self.addCleanup(os.close, self.directory_fd)

    def create_unnamed(self, payload: bytes) -> int:
        fd = os.open(
            self.directory,
            os.O_TMPFILE | os.O_RDWR | getattr(os, "O_CLOEXEC", 0),
            0o600,
        )
        try:
            written = os.write(fd, payload)
            if written != len(payload):
                raise AssertionError(f"short write: {written} != {len(payload)}")
            os.fsync(fd)
            self.assertEqual(os.fstat(fd).st_nlink, 0)
            return fd
        except BaseException:
            os.close(fd)
            raise

    def assert_file_bytes(self, name: str, expected: bytes) -> os.stat_result:
        path = os.path.join(self.directory, name)
        with open(path, "rb") as stream:
            actual = stream.read()
        self.assertEqual(actual, expected)
        return os.stat(path, follow_symlinks=False)

    def test_linkat_stage_is_visible_before_atomic_replace_and_old_fd_survives(self) -> None:
        final_name = "checkpoint.bin"
        stage_name = ".checkpoint.stage.1"
        final_path = os.path.join(self.directory, final_name)
        with open(final_path, "wb") as stream:
            stream.write(b"old-generation")
        old_reader = os.open(final_path, os.O_RDONLY)
        self.addCleanup(os.close, old_reader)
        old_stat = os.fstat(old_reader)

        new_payload = b"new-generation-from-anonymous-inode"
        tmp_fd = self.create_unnamed(new_payload)
        self.addCleanup(os.close, tmp_fd)
        new_stat = os.fstat(tmp_fd)
        link_fd_to_name(tmp_fd, self.directory_fd, stage_name)

        self.assertEqual(os.fstat(tmp_fd).st_nlink, 1)
        stage_stat = self.assert_file_bytes(stage_name, new_payload)
        self.assertEqual(
            (stage_stat.st_dev, stage_stat.st_ino),
            (new_stat.st_dev, new_stat.st_ino),
        )
        before_replace = self.assert_file_bytes(
            final_name, b"old-generation"
        )
        self.assertEqual(
            (before_replace.st_dev, before_replace.st_ino),
            (old_stat.st_dev, old_stat.st_ino),
        )

        renameat2(self.directory_fd, stage_name, final_name, 0)
        after_replace = self.assert_file_bytes(final_name, new_payload)
        self.assertEqual(
            (after_replace.st_dev, after_replace.st_ino),
            (new_stat.st_dev, new_stat.st_ino),
        )
        self.assertFalse(
            os.path.lexists(os.path.join(self.directory, stage_name))
        )
        os.lseek(old_reader, 0, os.SEEK_SET)
        self.assertEqual(os.read(old_reader, 4096), b"old-generation")

    def test_renameat2_noreplace_refuses_existing_final_and_keeps_stage_retryable(self) -> None:
        final_name = "existing.bin"
        stage_name = ".existing.stage"
        final_path = os.path.join(self.directory, final_name)
        with open(final_path, "wb") as stream:
            stream.write(b"must-remain-existing")

        tmp_fd = self.create_unnamed(b"candidate-new-file")
        self.addCleanup(os.close, tmp_fd)
        tmp_stat = os.fstat(tmp_fd)
        link_fd_to_name(tmp_fd, self.directory_fd, stage_name)

        try:
            renameat2(
                self.directory_fd, stage_name, final_name, RENAME_NOREPLACE
            )
        except OSError as exc:
            if exc.errno in (
                errno.EINVAL, errno.ENOSYS, errno.EOPNOTSUPP, errno.ENOTSUP
            ):
                self.skipTest(
                    f"filesystem/kernel does not support RENAME_NOREPLACE: {exc}"
                )
            self.assertEqual(exc.errno, errno.EEXIST)
        else:
            self.fail(
                "RENAME_NOREPLACE unexpectedly replaced an existing target"
            )

        self.assert_file_bytes(final_name, b"must-remain-existing")
        stage_stat = self.assert_file_bytes(stage_name, b"candidate-new-file")
        self.assertEqual(
            (stage_stat.st_dev, stage_stat.st_ino),
            (tmp_stat.st_dev, tmp_stat.st_ino),
        )

        os.unlink(final_path)
        renameat2(
            self.directory_fd, stage_name, final_name, RENAME_NOREPLACE
        )
        published = self.assert_file_bytes(
            final_name, b"candidate-new-file"
        )
        self.assertEqual(
            (published.st_dev, published.st_ino),
            (tmp_stat.st_dev, tmp_stat.st_ino),
        )
        self.assertFalse(
            os.path.lexists(os.path.join(self.directory, stage_name))
        )

    def test_concurrent_readers_observe_only_complete_old_or_new_target(self) -> None:
        final_name = "live.bin"
        final_path = os.path.join(self.directory, final_name)
        allowed = {
            b"generation-000",
            *(f"generation-{i:03d}".encode() for i in range(1, 31)),
        }
        with open(final_path, "wb") as stream:
            stream.write(b"generation-000")

        started = threading.Event()
        finished = threading.Event()
        errors: list[str] = []
        reads = [0]

        def reader() -> None:
            started.set()
            while not finished.is_set():
                try:
                    with open(final_path, "rb") as stream:
                        data = stream.read()
                    if data not in allowed:
                        errors.append(f"unexpected/partial payload: {data!r}")
                        return
                    reads[0] += 1
                except FileNotFoundError:
                    errors.append("final pathname was temporarily missing")
                    return
                except OSError as exc:
                    errors.append(f"reader error: {exc!r}")
                    return

        thread = threading.Thread(target=reader, daemon=True)
        thread.start()
        self.assertTrue(started.wait(timeout=2.0))
        try:
            for i in range(1, 31):
                payload = f"generation-{i:03d}".encode()
                stage_name = f".live.stage.{i}"
                tmp_fd = self.create_unnamed(payload)
                try:
                    link_fd_to_name(tmp_fd, self.directory_fd, stage_name)
                    renameat2(
                        self.directory_fd, stage_name, final_name, 0
                    )
                finally:
                    os.close(tmp_fd)
                time.sleep(0.001)
        finally:
            finished.set()
            thread.join(timeout=2.0)

        self.assertFalse(thread.is_alive(), "reader thread did not stop")
        self.assertGreater(reads[0], 0, "reader observed no file generations")
        self.assertEqual(errors, [])
        self.assert_file_bytes(final_name, f"generation-{30:03d}".encode())


if __name__ == "__main__":
    unittest.main(verbosity=2)
