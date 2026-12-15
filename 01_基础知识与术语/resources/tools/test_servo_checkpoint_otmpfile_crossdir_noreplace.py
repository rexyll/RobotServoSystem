#!/usr/bin/env python3
"""Cross-directory RENAME_NOREPLACE collision and concurrent-publisher behavior."""
from __future__ import annotations

import concurrent.futures
import ctypes
import errno
import os
import sys
import tempfile
import threading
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


def os_error(path: str) -> OSError:
    number = ctypes.get_errno()
    return OSError(number, os.strerror(number), path)


def link_fd(source_fd: int, dirfd: int, name: str) -> None:
    ctypes.set_errno(0)
    result = LINKAT(AT_FDCWD, os.fsencode(f"/proc/self/fd/{source_fd}"),
                    dirfd, os.fsencode(name), AT_SYMLINK_FOLLOW)
    if result != 0:
        raise os_error(name)


def rename_noreplace(old_dirfd: int, old_name: str,
                     new_dirfd: int, new_name: str) -> None:
    if RENAMEAT2 is None:
        raise unittest.SkipTest("libc does not expose renameat2")
    ctypes.set_errno(0)
    result = RENAMEAT2(old_dirfd, os.fsencode(old_name), new_dirfd,
                       os.fsencode(new_name), RENAME_NOREPLACE)
    if result == 0:
        return
    error = os_error(new_name)
    if error.errno in (errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP, errno.ENOTSUP):
        raise unittest.SkipTest(f"RENAME_NOREPLACE unsupported: {error}")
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


def create_stage(directory: str, dirfd: int, name: str,
                 payload: bytes) -> tuple[int, tuple[int, int]]:
    fd = os.open(directory, os.O_TMPFILE | os.O_RDWR |
                 getattr(os, "O_CLOEXEC", 0), 0o600)
    try:
        write_all(fd, payload)
        os.fsync(fd)
        if os.fstat(fd).st_nlink != 0:
            raise AssertionError("expected unnamed inode before linkat")
        link_fd(fd, dirfd, name)
        st = os.fstat(fd)
        if st.st_nlink != 1:
            raise AssertionError("expected one link after linkat")
        return fd, (st.st_dev, st.st_ino)
    except BaseException:
        os.close(fd)
        raise


class CrossDirectoryNoReplaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux required")
        if not hasattr(os, "O_TMPFILE") or RENAMEAT2 is None:
            raise unittest.SkipTest("O_TMPFILE and renameat2 required")
        if not os.path.isdir("/proc/self/fd"):
            raise unittest.SkipTest("/proc/self/fd required")
        cls.probe = tempfile.TemporaryDirectory(prefix="servo-crossdir-noreplace-probe-")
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
            # A missing oldpath should reach ENOENT if the flag is recognized.
            try:
                rename_noreplace(dirfd, "missing-source", dirfd, "missing-target")
            except FileNotFoundError:
                pass
        finally:
            os.close(dirfd)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.probe.cleanup()

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-crossdir-noreplace-")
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
            self.skipTest("source and target directories do not share st_dev")

    def create_existing_final(self):
        path = os.path.join(self.final_dir, "checkpoint.bin")
        with open(path, "wb") as stream:
            stream.write(b"authoritative-old-generation")
            stream.flush()
            os.fsync(stream.fileno())
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0))
        st = os.fstat(fd)
        self.addCleanup(os.close, fd)
        return fd, (st.st_dev, st.st_ino)

    def test_existing_target_returns_eexist_and_stage_remains_retryable(self) -> None:
        old_fd, old_identity = self.create_existing_final()
        stage_name = ".checkpoint.stage.collision"
        payload = b"new-candidate-generation"
        stage_fd, stage_identity = create_stage(self.stage_dir, self.stage_fd, stage_name, payload)
        self.addCleanup(os.close, stage_fd)
        os.fsync(self.stage_fd)
        with self.assertRaises(OSError) as raised:
            rename_noreplace(self.stage_fd, stage_name, self.final_fd, "checkpoint.bin")
        self.assertEqual(raised.exception.errno, errno.EEXIST)
        self.assertEqual(read_at(self.final_fd, "checkpoint.bin"), b"authoritative-old-generation")
        self.assertEqual(read_at(self.stage_fd, stage_name), payload)
        self.assertEqual(os.stat(stage_name, dir_fd=self.stage_fd).st_ino, stage_identity[1])
        self.assertEqual(os.stat("checkpoint.bin", dir_fd=self.final_fd).st_ino, old_identity[1])
        os.lseek(old_fd, 0, os.SEEK_SET)
        self.assertEqual(os.read(old_fd, 4096), b"authoritative-old-generation")
        rename_noreplace(self.stage_fd, stage_name, self.final_fd, "checkpoint.generation-2.bin")
        os.fsync(self.final_fd)
        os.fsync(self.stage_fd)
        self.assertEqual(read_at(self.final_fd, "checkpoint.generation-2.bin"), payload)
        self.assertEqual(read_at(self.final_fd, "checkpoint.bin"), b"authoritative-old-generation")
        self.assertFalse(os.path.lexists(os.path.join(self.stage_dir, stage_name)))

    def test_two_publishers_racing_for_one_final_have_exactly_one_winner(self) -> None:
        a_name, b_name = ".stage.publisher-A", ".stage.publisher-B"
        a_payload, b_payload = b"publisher-A-payload", b"publisher-B-payload"
        a_fd, a_identity = create_stage(self.stage_dir, self.stage_fd, a_name, a_payload)
        b_fd, b_identity = create_stage(self.stage_dir, self.stage_fd, b_name, b_payload)
        self.addCleanup(os.close, a_fd)
        self.addCleanup(os.close, b_fd)
        os.fsync(self.stage_fd)
        barrier = threading.Barrier(2)

        def attempt(name: str):
            barrier.wait(timeout=5)
            try:
                rename_noreplace(self.stage_fd, name, self.final_fd, "checkpoint.bin")
                return name, None
            except OSError as exc:
                return name, exc.errno

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, [a_name, b_name]))
        winners = [name for name, error in results if error is None]
        collisions = [name for name, error in results if error == errno.EEXIST]
        unexpected = [(name, error) for name, error in results
                      if error not in (None, errno.EEXIST)]
        self.assertEqual(len(winners), 1, results)
        self.assertEqual(len(collisions), 1, results)
        self.assertEqual(unexpected, [], results)
        payloads = {a_name: a_payload, b_name: b_payload}
        identities = {a_name: a_identity, b_name: b_identity}
        winner, loser = winners[0], collisions[0]
        self.assertEqual(read_at(self.final_fd, "checkpoint.bin"), payloads[winner])
        final_stat = os.stat("checkpoint.bin", dir_fd=self.final_fd, follow_symlinks=False)
        self.assertEqual((final_stat.st_dev, final_stat.st_ino), identities[winner])
        self.assertFalse(os.path.lexists(os.path.join(self.stage_dir, winner)))
        self.assertTrue(os.path.lexists(os.path.join(self.stage_dir, loser)))
        self.assertEqual(read_at(self.stage_fd, loser), payloads[loser])
        os.fsync(self.final_fd)
        os.fsync(self.stage_fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
