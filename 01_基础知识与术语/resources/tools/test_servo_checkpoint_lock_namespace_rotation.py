#!/usr/bin/env python3
"""Coordinate lock-directory generation rotation with a stable namespace flock."""
from __future__ import annotations

import errno
import fcntl
import json
import os
import stat
import tempfile
import unittest

O_CLOEXEC = getattr(os, "O_CLOEXEC", 0)
O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
O_DIRECTORY = getattr(os, "O_DIRECTORY", 0)
ACTIVE_NAME = "active-lock-generation.json"
GUARD_NAME = "lock-namespace.guard"
LOCK_NAME = "checkpoint.lock"


def identity(fd: int) -> tuple[int, int]:
    st = os.fstat(fd)
    return st.st_dev, st.st_ino


def write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        count = os.write(fd, view)
        if count <= 0:
            raise OSError("short write")
        view = view[count:]


def read_all(fd: int) -> bytes:
    os.lseek(fd, 0, os.SEEK_SET)
    chunks = []
    while True:
        part = os.read(fd, 65536)
        if not part:
            return b"".join(chunks)
        chunks.append(part)


def read_manifest(rootfd: int) -> dict[str, object]:
    fd = os.open(ACTIVE_NAME, os.O_RDONLY | O_NOFOLLOW | O_CLOEXEC, dir_fd=rootfd)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise ValueError("active generation record is not a regular file")
        return json.loads(read_all(fd))
    finally:
        os.close(fd)


def write_manifest_atomically(rootfd: int, manifest: dict[str, object]) -> None:
    temporary = f".{ACTIVE_NAME}.next-{manifest['generation']}"
    payload = json.dumps(manifest, sort_keys=True).encode("utf-8")
    fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY | O_CLOEXEC,
                 0o600, dir_fd=rootfd)
    try:
        write_all(fd, payload)
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(temporary, ACTIVE_NAME, src_dir_fd=rootfd, dst_dir_fd=rootfd)
    os.fsync(rootfd)


def create_generation(rootfd: int, generation: int, *, publish: bool) -> dict[str, object]:
    dirname = f"lock-generation-{generation:08d}"
    os.mkdir(dirname, 0o700, dir_fd=rootfd)
    dirfd = os.open(dirname, os.O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC,
                    dir_fd=rootfd)
    try:
        lockfd = os.open(LOCK_NAME, os.O_CREAT | os.O_EXCL | os.O_RDWR | O_NOFOLLOW | O_CLOEXEC,
                         0o600, dir_fd=dirfd)
        try:
            write_all(lockfd, f"checkpoint-lock-generation={generation}\n".encode())
            os.fsync(lockfd)
            lock_identity = identity(lockfd)
        finally:
            os.close(lockfd)
        os.fsync(dirfd)
        dir_identity = identity(dirfd)
    finally:
        os.close(dirfd)
    os.fsync(rootfd)
    manifest = {
        "version": 1,
        "generation": generation,
        "directory": dirname,
        "dir_dev": dir_identity[0],
        "dir_ino": dir_identity[1],
        "lock_dev": lock_identity[0],
        "lock_ino": lock_identity[1],
    }
    if publish:
        write_manifest_atomically(rootfd, manifest)
    return manifest


def bootstrap_namespace(rootfd: int) -> tuple[int, int]:
    fd = os.open(GUARD_NAME, os.O_CREAT | os.O_EXCL | os.O_RDWR | O_NOFOLLOW | O_CLOEXEC,
                 0o600, dir_fd=rootfd)
    try:
        write_all(fd, b"robot-servo-lock-namespace-v1\n")
        os.fsync(fd)
        return identity(fd)
    finally:
        os.close(fd)


def open_guard(rootfd: int, expected_guard: tuple[int, int], operation: int) -> int:
    fd = os.open(GUARD_NAME, os.O_RDWR | O_NOFOLLOW | O_CLOEXEC, dir_fd=rootfd)
    st = os.fstat(fd)
    if not stat.S_ISREG(st.st_mode) or (st.st_dev, st.st_ino) != expected_guard:
        os.close(fd)
        raise PermissionError("lock namespace guard identity mismatch")
    fcntl.flock(fd, operation)
    return fd


class WorkerLease:
    def __init__(self, guardfd: int, dirfd: int, lockfd: int,
                 manifest: dict[str, object]):
        self.guardfd = guardfd
        self.dirfd = dirfd
        self.lockfd = lockfd
        self.manifest = manifest

    def close(self) -> None:
        for fd in (self.lockfd, self.dirfd, self.guardfd):
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)
        self.lockfd = self.dirfd = self.guardfd = -1

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()


def acquire_worker(rootfd: int, expected_guard: tuple[int, int]) -> WorkerLease:
    guardfd = open_guard(rootfd, expected_guard, fcntl.LOCK_SH)
    dirfd = lockfd = None
    try:
        # Read active generation only after obtaining namespace shared guard.
        manifest = read_manifest(rootfd)
        dirname = str(manifest["directory"])
        dirfd = os.open(dirname, os.O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC,
                        dir_fd=rootfd)
        dst = os.fstat(dirfd)
        if not stat.S_ISDIR(dst.st_mode) or (dst.st_dev, dst.st_ino) != (
                manifest["dir_dev"], manifest["dir_ino"]):
            raise PermissionError("lock directory identity mismatch")
        lockfd = os.open(LOCK_NAME, os.O_RDWR | O_NOFOLLOW | O_CLOEXEC, dir_fd=dirfd)
        lst = os.fstat(lockfd)
        if (not stat.S_ISREG(lst.st_mode)
                or (lst.st_dev, lst.st_ino) != (manifest["lock_dev"], manifest["lock_ino"])):
            raise PermissionError("sidecar lock identity mismatch")
        fcntl.flock(lockfd, fcntl.LOCK_EX)
        return WorkerLease(guardfd, dirfd, lockfd, manifest)
    except BaseException:
        if lockfd is not None:
            os.close(lockfd)
        if dirfd is not None:
            os.close(dirfd)
        os.close(guardfd)
        raise


def rotate_generation(rootfd: int, expected_guard: tuple[int, int],
                      next_generation: int) -> dict[str, object]:
    guardfd = open_guard(rootfd, expected_guard, fcntl.LOCK_EX)
    try:
        current = read_manifest(rootfd)
        if next_generation <= int(current["generation"]):
            raise ValueError("generation must increase monotonically")
        new_manifest = create_generation(rootfd, next_generation, publish=False)
        # The new directory and lock file have been fsynced before active record switch.
        write_manifest_atomically(rootfd, new_manifest)
        return new_manifest
    finally:
        fcntl.flock(guardfd, fcntl.LOCK_UN)
        os.close(guardfd)


class LockNamespaceRotationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-lock-namespace-rotation-")
        self.addCleanup(self.temp.cleanup)
        self.rootfd = os.open(self.temp.name, os.O_RDONLY | O_DIRECTORY | O_CLOEXEC)
        self.addCleanup(os.close, self.rootfd)
        self.guard_identity = bootstrap_namespace(self.rootfd)
        self.generation1 = create_generation(self.rootfd, 1, publish=True)

    def test_rotation_waits_until_active_worker_releases_shared_guard(self):
        worker = acquire_worker(self.rootfd, self.guard_identity)
        try:
            rotator_guard = open_guard(self.rootfd, self.guard_identity,
                                       fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            pass
        else:
            fcntl.flock(rotator_guard, fcntl.LOCK_UN)
            os.close(rotator_guard)
            self.fail("exclusive rotator lock bypassed active shared worker guard")
        worker.close()
        rotator_guard = open_guard(self.rootfd, self.guard_identity,
                                   fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(rotator_guard, fcntl.LOCK_UN)
        os.close(rotator_guard)

    def test_rotation_publishes_new_immutable_generation_after_guard_exclusive(self):
        old_manifest = read_manifest(self.rootfd)
        new_manifest = rotate_generation(self.rootfd, self.guard_identity, 2)
        self.assertEqual(new_manifest["generation"], 2)
        self.assertEqual(read_manifest(self.rootfd), new_manifest)
        with acquire_worker(self.rootfd, self.guard_identity) as worker:
            self.assertEqual(worker.manifest["generation"], 2)
            self.assertEqual(identity(worker.dirfd),
                             (new_manifest["dir_dev"], new_manifest["dir_ino"]))
        old_dirfd = os.open(old_manifest["directory"], os.O_RDONLY | O_DIRECTORY,
                            dir_fd=self.rootfd)
        try:
            self.assertEqual(identity(old_dirfd),
                             (old_manifest["dir_dev"], old_manifest["dir_ino"]))
        finally:
            os.close(old_dirfd)

    def test_orphan_generation_is_not_selected_without_active_manifest_switch(self):
        orphan = create_generation(self.rootfd, 2, publish=False)
        with acquire_worker(self.rootfd, self.guard_identity) as worker:
            self.assertEqual(worker.manifest["generation"], 1)
            self.assertNotEqual(worker.manifest["dir_ino"], orphan["dir_ino"])
        self.assertEqual(read_manifest(self.rootfd)["generation"], 1)

    def test_manifest_target_directory_replacement_is_rejected(self):
        active = read_manifest(self.rootfd)
        dirname = str(active["directory"])
        os.rename(dirname, dirname + ".saved", src_dir_fd=self.rootfd, dst_dir_fd=self.rootfd)
        os.mkdir(dirname, 0o700, dir_fd=self.rootfd)
        decoy_dirfd = os.open(dirname, os.O_RDONLY | O_DIRECTORY, dir_fd=self.rootfd)
        try:
            decoy_lock = os.open(LOCK_NAME, os.O_CREAT | os.O_EXCL | os.O_RDWR,
                                 0o600, dir_fd=decoy_dirfd)
            os.close(decoy_lock)
            with self.assertRaises(PermissionError):
                acquire_worker(self.rootfd, self.guard_identity)
        finally:
            os.close(decoy_dirfd)
        self.assertEqual(read_manifest(self.rootfd), active)


if __name__ == "__main__":
    unittest.main(verbosity=2)
