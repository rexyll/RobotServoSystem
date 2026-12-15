#!/usr/bin/env python3
"""linkat(stage, final) as an atomic no-overwrite hard-link publication path."""
from __future__ import annotations

import concurrent.futures
import ctypes
import errno
import os
import stat
import sys
import tempfile
import threading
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


def link_fd_to_name(source_fd: int, dirfd: int, name: str) -> None:
    ctypes.set_errno(0)
    rc = LINKAT(AT_FDCWD, os.fsencode(f"/proc/self/fd/{source_fd}"),
                dirfd, os.fsencode(name), AT_SYMLINK_FOLLOW)
    if rc != 0:
        raise os_error(name)


def link_name_no_replace(old_dirfd: int, old_name: str,
                         new_dirfd: int, new_name: str) -> None:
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
        chunks: list[bytes] = []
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
            raise AssertionError("expected unnamed inode before stage link")
        link_fd_to_name(fd, dirfd, name)
        st = os.fstat(fd)
        if st.st_nlink != 1:
            raise AssertionError("expected one staging link")
        return fd, (st.st_dev, st.st_ino)
    except BaseException:
        os.close(fd)
        raise


class LinkatNoReplaceFallbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux required")
        if not hasattr(os, "O_TMPFILE") or not os.path.isdir("/proc/self/fd"):
            raise unittest.SkipTest("O_TMPFILE and procfs fd support required")
        cls.probe = tempfile.TemporaryDirectory(prefix="servo-linkat-noreplace-probe-")
        dirfd = os.open(cls.probe.name, os.O_RDONLY | os.O_DIRECTORY)
        probe_fd = -1
        try:
            probe_fd = os.open(cls.probe.name, os.O_TMPFILE | os.O_RDWR, 0o600)
            write_all(probe_fd, b"probe")
            link_fd_to_name(probe_fd, dirfd, ".probe-stage")
            link_name_no_replace(dirfd, ".probe-stage", dirfd, ".probe-final")
            left = os.stat(".probe-stage", dir_fd=dirfd, follow_symlinks=False)
            right = os.stat(".probe-final", dir_fd=dirfd, follow_symlinks=False)
            if (left.st_dev, left.st_ino) != (right.st_dev, right.st_ino):
                raise RuntimeError("linkat names do not refer to the same inode")
        except OSError as exc:
            if exc.errno in (errno.EOPNOTSUPP, errno.ENOTSUP, errno.EINVAL,
                             errno.EISDIR, errno.ENOSYS, errno.EPERM,
                             errno.EMLINK, errno.EXDEV):
                raise unittest.SkipTest(f"required hard-link capability unavailable: {exc}")
            raise
        finally:
            if probe_fd >= 0:
                os.close(probe_fd)
            for name in (".probe-final", ".probe-stage"):
                try:
                    os.unlink(name, dir_fd=dirfd)
                except FileNotFoundError:
                    pass
            os.close(dirfd)
            cls.probe.cleanup()

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-linkat-noreplace-")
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
            self.skipTest("staging and final directories are on different devices")

    def create_existing_final(self) -> tuple[int, tuple[int, int]]:
        path = os.path.join(self.final_dir, "checkpoint.bin")
        with open(path, "wb") as stream:
            stream.write(b"authoritative-existing-generation")
            stream.flush()
            os.fsync(stream.fileno())
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0))
        st = os.fstat(fd)
        self.addCleanup(os.close, fd)
        return fd, (st.st_dev, st.st_ino)

    def test_existing_final_returns_eexist_without_overwrite_and_stage_remains(self) -> None:
        old_fd, old_identity = self.create_existing_final()
        stage_name = ".checkpoint.stage.collision"
        payload = b"new-candidate-for-existing-name"
        stage_fd, stage_identity = create_stage(self.stage_dir, self.stage_fd, stage_name, payload)
        self.addCleanup(os.close, stage_fd)
        os.fsync(self.stage_fd)
        with self.assertRaises(OSError) as raised:
            link_name_no_replace(self.stage_fd, stage_name, self.final_fd, "checkpoint.bin")
        self.assertEqual(raised.exception.errno, errno.EEXIST)
        final_stat = os.stat("checkpoint.bin", dir_fd=self.final_fd, follow_symlinks=False)
        stage_stat = os.stat(stage_name, dir_fd=self.stage_fd, follow_symlinks=False)
        self.assertEqual((final_stat.st_dev, final_stat.st_ino), old_identity)
        self.assertEqual((stage_stat.st_dev, stage_stat.st_ino), stage_identity)
        self.assertEqual(read_at(self.final_fd, "checkpoint.bin"), b"authoritative-existing-generation")
        self.assertEqual(read_at(self.stage_fd, stage_name), payload)
        os.lseek(old_fd, 0, os.SEEK_SET)
        self.assertEqual(os.read(old_fd, 4096), b"authoritative-existing-generation")

    def test_success_creates_two_names_then_syncs_final_before_stage_cleanup(self) -> None:
        old_fd, _ = self.create_existing_final()
        stage_name, final_name = ".checkpoint.stage.link-publish", "checkpoint.next.bin"
        payload = b"new-generation-published-by-hard-link"
        stage_fd, identity = create_stage(self.stage_dir, self.stage_fd, stage_name, payload)
        try:
            os.fsync(self.stage_fd)
            link_name_no_replace(self.stage_fd, stage_name, self.final_fd, final_name)
            stage_stat = os.stat(stage_name, dir_fd=self.stage_fd, follow_symlinks=False)
            final_stat = os.stat(final_name, dir_fd=self.final_fd, follow_symlinks=False)
            self.assertEqual((stage_stat.st_dev, stage_stat.st_ino), identity)
            self.assertEqual((final_stat.st_dev, final_stat.st_ino), identity)
            self.assertEqual(stage_stat.st_nlink, 2)
            self.assertEqual(read_at(self.stage_fd, stage_name), payload)
            self.assertEqual(read_at(self.final_fd, final_name), payload)
            os.fsync(self.final_fd)
            self.assertEqual(os.stat(final_name, dir_fd=self.final_fd).st_nlink, 2)
            os.unlink(stage_name, dir_fd=self.stage_fd)
            os.fsync(self.stage_fd)
            final_after = os.stat(final_name, dir_fd=self.final_fd, follow_symlinks=False)
            self.assertEqual((final_after.st_dev, final_after.st_ino), identity)
            self.assertEqual(final_after.st_nlink, 1)
            self.assertEqual(read_at(self.final_fd, final_name), payload)
            os.lseek(old_fd, 0, os.SEEK_SET)
            self.assertEqual(os.read(old_fd, 4096), b"authoritative-existing-generation")
            with self.assertRaises(FileNotFoundError):
                os.stat(stage_name, dir_fd=self.stage_fd, follow_symlinks=False)
        finally:
            os.close(stage_fd)

    def test_two_publishers_link_race_has_one_final_winner_and_both_stages_survive(self) -> None:
        names = [".stage.publisher-A", ".stage.publisher-B"]
        payloads = {names[0]: b"publisher-A-hardlink-payload",
                    names[1]: b"publisher-B-hardlink-payload"}
        stages: dict[str, tuple[int, tuple[int, int]]] = {}
        for name in names:
            stages[name] = create_stage(self.stage_dir, self.stage_fd, name, payloads[name])
            self.addCleanup(os.close, stages[name][0])
        os.fsync(self.stage_fd)
        barrier = threading.Barrier(2)

        def attempt(name: str):
            barrier.wait(timeout=5)
            try:
                link_name_no_replace(self.stage_fd, name, self.final_fd, "checkpoint.bin")
                return name, None
            except OSError as exc:
                return name, exc.errno

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, names))
        winners = [name for name, error in results if error is None]
        losers = [name for name, error in results if error == errno.EEXIST]
        unexpected = [(name, error) for name, error in results
                      if error not in (None, errno.EEXIST)]
        self.assertEqual(len(winners), 1, results)
        self.assertEqual(len(losers), 1, results)
        self.assertEqual(unexpected, [], results)
        winner, loser = winners[0], losers[0]
        final_stat = os.stat("checkpoint.bin", dir_fd=self.final_fd, follow_symlinks=False)
        self.assertEqual((final_stat.st_dev, final_stat.st_ino), stages[winner][1])
        self.assertEqual(read_at(self.final_fd, "checkpoint.bin"), payloads[winner])
        for name in names:
            st = os.stat(name, dir_fd=self.stage_fd, follow_symlinks=False)
            self.assertEqual((st.st_dev, st.st_ino), stages[name][1])
            self.assertEqual(read_at(self.stage_fd, name), payloads[name])
        self.assertEqual(os.stat(winner, dir_fd=self.stage_fd).st_nlink, 2)
        self.assertEqual(os.stat(loser, dir_fd=self.stage_fd).st_nlink, 1)
        os.fsync(self.final_fd)
        os.unlink(winner, dir_fd=self.stage_fd)
        os.fsync(self.stage_fd)
        self.assertEqual(os.stat("checkpoint.bin", dir_fd=self.final_fd).st_nlink, 1)
        self.assertTrue(os.path.exists(os.path.join(self.stage_dir, loser)))
        self.assertEqual(read_at(self.final_fd, "checkpoint.bin"), payloads[winner])


if __name__ == "__main__":
    unittest.main(verbosity=2)
