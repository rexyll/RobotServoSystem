#!/usr/bin/env python3
"""Safe retirement and idempotent recovery of immutable lock generations."""
from __future__ import annotations
import ctypes
import errno
import fcntl
import json
import os
import stat
import sys
import tempfile
import unittest

O_CLOEXEC = getattr(os, "O_CLOEXEC", 0)
O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
O_DIRECTORY = getattr(os, "O_DIRECTORY", 0)
RENAME_NOREPLACE = 1
ACTIVE_NAME = "active-lock-generation.json"
GUARD_NAME = "lock-namespace.guard"
LOCK_NAME = "checkpoint.lock"
QUARANTINE_NAME = ".lock-generation-quarantine"

LIBC = ctypes.CDLL(None, use_errno=True)
RENAMEAT2 = getattr(LIBC, "renameat2", None)
if RENAMEAT2 is not None:
    RENAMEAT2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                          ctypes.c_char_p, ctypes.c_uint]
    RENAMEAT2.restype = ctypes.c_int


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
            raise ValueError("active manifest is not a regular file")
        return json.loads(read_all(fd))
    finally:
        os.close(fd)


def write_manifest(rootfd: int, manifest: dict[str, object]) -> None:
    temp_name = f".{ACTIVE_NAME}.next-{manifest['generation']}"
    payload = json.dumps(manifest, sort_keys=True).encode()
    fd = os.open(temp_name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | O_CLOEXEC,
                 0o600, dir_fd=rootfd)
    try:
        write_all(fd, payload)
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(temp_name, ACTIVE_NAME, src_dir_fd=rootfd, dst_dir_fd=rootfd)
    os.fsync(rootfd)


def create_generation(rootfd: int, generation: int, *, publish: bool) -> dict[str, object]:
    dirname = f"lock-generation-{generation:08d}"
    os.mkdir(dirname, 0o700, dir_fd=rootfd)
    dirfd = os.open(dirname, os.O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC,
                    dir_fd=rootfd)
    try:
        lockfd = os.open(LOCK_NAME, os.O_CREAT | os.O_EXCL | os.O_RDWR |
                         O_NOFOLLOW | O_CLOEXEC, 0o600, dir_fd=dirfd)
        try:
            write_all(lockfd, f"checkpoint-lock-generation={generation}\n".encode())
            os.fsync(lockfd)
            lock_id = identity(lockfd)
        finally:
            os.close(lockfd)
        os.fsync(dirfd)
        dir_id = identity(dirfd)
    finally:
        os.close(dirfd)
    os.fsync(rootfd)
    record = {
        "version": 1, "generation": generation, "directory": dirname,
        "dir_dev": dir_id[0], "dir_ino": dir_id[1],
        "lock_dev": lock_id[0], "lock_ino": lock_id[1],
    }
    if publish:
        write_manifest(rootfd, record)
    return record


def bootstrap(rootfd: int) -> tuple[tuple[int, int], tuple[int, int]]:
    guardfd = os.open(GUARD_NAME, os.O_CREAT | os.O_EXCL | os.O_RDWR |
                      O_NOFOLLOW | O_CLOEXEC, 0o600, dir_fd=rootfd)
    try:
        write_all(guardfd, b"robot-servo-lock-namespace-v1\n")
        os.fsync(guardfd)
        guard_id = identity(guardfd)
    finally:
        os.close(guardfd)
    os.mkdir(QUARANTINE_NAME, 0o700, dir_fd=rootfd)
    qfd = os.open(QUARANTINE_NAME, os.O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC,
                  dir_fd=rootfd)
    try:
        quarantine_id = identity(qfd)
        os.fsync(qfd)
    finally:
        os.close(qfd)
    os.fsync(rootfd)
    return guard_id, quarantine_id


def open_guard(rootfd: int, expected: tuple[int, int], operation: int) -> int:
    fd = os.open(GUARD_NAME, os.O_RDWR | O_NOFOLLOW | O_CLOEXEC, dir_fd=rootfd)
    st = os.fstat(fd)
    if not stat.S_ISREG(st.st_mode) or (st.st_dev, st.st_ino) != expected:
        os.close(fd)
        raise PermissionError("namespace guard identity mismatch")
    fcntl.flock(fd, operation)
    return fd


def open_quarantine(rootfd: int, expected: tuple[int, int]) -> int:
    fd = os.open(QUARANTINE_NAME, os.O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC,
                 dir_fd=rootfd)
    st = os.fstat(fd)
    if not stat.S_ISDIR(st.st_mode) or (st.st_dev, st.st_ino) != expected:
        os.close(fd)
        raise PermissionError("quarantine directory identity mismatch")
    return fd


def rotate(rootfd: int, guard_id: tuple[int, int], generation: int) -> dict[str, object]:
    guardfd = open_guard(rootfd, guard_id, fcntl.LOCK_EX)
    try:
        current = read_manifest(rootfd)
        if generation <= int(current["generation"]):
            raise ValueError("generation must increase")
        record = create_generation(rootfd, generation, publish=False)
        write_manifest(rootfd, record)
        return record
    finally:
        fcntl.flock(guardfd, fcntl.LOCK_UN)
        os.close(guardfd)


def quarantine_name(record: dict[str, object]) -> str:
    return f"retired-{int(record['generation']):08d}-{int(record['dir_dev'])}-{int(record['dir_ino'])}"


def validate_generation_at(parentfd: int, name: str,
                           record: dict[str, object]) -> tuple[int, int]:
    dirfd = os.open(name, os.O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC,
                    dir_fd=parentfd)
    try:
        dst = os.fstat(dirfd)
        if not stat.S_ISDIR(dst.st_mode) or (dst.st_dev, dst.st_ino) != (
                record["dir_dev"], record["dir_ino"]):
            raise PermissionError("generation directory identity mismatch")
        lockfd = os.open(LOCK_NAME, os.O_RDONLY | O_NOFOLLOW | O_CLOEXEC, dir_fd=dirfd)
        try:
            lst = os.fstat(lockfd)
            if not stat.S_ISREG(lst.st_mode) or (lst.st_dev, lst.st_ino) != (
                    record["lock_dev"], record["lock_ino"]):
                raise PermissionError("generation sidecar identity mismatch")
            fcntl.flock(lockfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(lockfd, fcntl.LOCK_UN)
        finally:
            os.close(lockfd)
        return dst.st_dev, dst.st_ino
    finally:
        os.close(dirfd)


def remove_quarantined_generation(qfd: int, name: str,
                                  record: dict[str, object]) -> str:
    try:
        dirfd = os.open(name, os.O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC,
                        dir_fd=qfd)
    except FileNotFoundError:
        return "ALREADY_CLEANED"
    try:
        dst = os.fstat(dirfd)
        if (dst.st_dev, dst.st_ino) != (record["dir_dev"], record["dir_ino"]):
            return "QUARANTINE_IDENTITY_MISMATCH_PRESERVE"
        if set(os.listdir(dirfd)) != {LOCK_NAME}:
            return "UNEXPECTED_CONTENTS_PRESERVE"
        lockfd = os.open(LOCK_NAME, os.O_RDONLY | O_NOFOLLOW | O_CLOEXEC, dir_fd=dirfd)
        try:
            lst = os.fstat(lockfd)
            if not stat.S_ISREG(lst.st_mode) or (lst.st_dev, lst.st_ino) != (
                    record["lock_dev"], record["lock_ino"]):
                return "SIDECAR_IDENTITY_MISMATCH_PRESERVE"
        finally:
            os.close(lockfd)
        os.unlink(LOCK_NAME, dir_fd=dirfd)
    finally:
        os.close(dirfd)
    os.rmdir(name, dir_fd=qfd)
    os.fsync(qfd)
    return "GENERATION_RETIRED"


def rename_noreplace(old_dirfd: int, old_name: str,
                     new_dirfd: int, new_name: str) -> None:
    if RENAMEAT2 is None:
        raise unittest.SkipTest("libc does not expose renameat2")
    ctypes.set_errno(0)
    result = RENAMEAT2(old_dirfd, os.fsencode(old_name), new_dirfd,
                       os.fsencode(new_name), RENAME_NOREPLACE)
    if result == 0:
        return
    value = ctypes.get_errno()
    error = OSError(value, os.strerror(value), new_name)
    if value in (errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP, errno.ENOTSUP):
        raise unittest.SkipTest(f"RENAME_NOREPLACE unavailable: {error}")
    raise error


def retire_generation(rootfd: int, guard_id: tuple[int, int],
                      quarantine_id: tuple[int, int], record: dict[str, object],
                      *, stop_after_quarantine: bool = False,
                      nonblocking: bool = True) -> str:
    operation = fcntl.LOCK_EX | (fcntl.LOCK_NB if nonblocking else 0)
    try:
        guardfd = open_guard(rootfd, guard_id, operation)
    except BlockingIOError:
        return "BLOCKED_BY_ACTIVE_WORKER"
    try:
        active = read_manifest(rootfd)
        try:
            validate_generation_at(rootfd, str(active["directory"]), active)
        except BlockingIOError:
            return "ACTIVE_GENERATION_LOCK_BUSY"
        active_generation = int(active["generation"])
        target_generation = int(record["generation"])
        if target_generation >= active_generation:
            return "ACTIVE_OR_NEWER_PRESERVE"
        if record["directory"] == active["directory"]:
            return "ACTIVE_GENERATION_PRESERVE"
        try:
            validate_generation_at(rootfd, str(record["directory"]), record)
        except BlockingIOError:
            return "GENERATION_LOCK_BUSY"
        qfd = open_quarantine(rootfd, quarantine_id)
        try:
            qname = quarantine_name(record)
            try:
                os.stat(qname, dir_fd=qfd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                return "QUARANTINE_PENDING_RECOVERY"
            rename_noreplace(rootfd, str(record["directory"]), qfd, qname)
            os.fsync(rootfd)
            os.fsync(qfd)
            if stop_after_quarantine:
                return "QUARANTINED_PENDING_DELETE"
            return remove_quarantined_generation(qfd, qname, record)
        finally:
            os.close(qfd)
    finally:
        fcntl.flock(guardfd, fcntl.LOCK_UN)
        os.close(guardfd)


def recover_quarantined_generation(rootfd: int, guard_id: tuple[int, int],
                                    quarantine_id: tuple[int, int],
                                    record: dict[str, object]) -> str:
    guardfd = open_guard(rootfd, guard_id, fcntl.LOCK_EX)
    try:
        active = read_manifest(rootfd)
        if int(record["generation"]) >= int(active["generation"]):
            return "ACTIVE_OR_NEWER_PRESERVE"
        try:
            validate_generation_at(rootfd, str(active["directory"]), active)
        except BlockingIOError:
            return "ACTIVE_GENERATION_LOCK_BUSY"
        qfd = open_quarantine(rootfd, quarantine_id)
        try:
            qname = quarantine_name(record)
            try:
                os.stat(qname, dir_fd=qfd, follow_symlinks=False)
            except FileNotFoundError:
                try:
                    validate_generation_at(rootfd, str(record["directory"]), record)
                except FileNotFoundError:
                    return "ALREADY_CLEANED"
                except OSError:
                    return "GENERATION_IDENTITY_MISMATCH_PRESERVE"
                return "NOT_QUARANTINED"
            return remove_quarantined_generation(qfd, qname, record)
        finally:
            os.close(qfd)
    finally:
        fcntl.flock(guardfd, fcntl.LOCK_UN)
        os.close(guardfd)


def make_test_root(test: unittest.TestCase):
    tmp = tempfile.TemporaryDirectory(prefix="servo-lock-generation-gc-")
    test.addCleanup(tmp.cleanup)
    rootfd = os.open(tmp.name, os.O_RDONLY | O_DIRECTORY | O_CLOEXEC)
    test.addCleanup(os.close, rootfd)
    guard_id, quarantine_id = bootstrap(rootfd)
    gen1 = create_generation(rootfd, 1, publish=True)
    gen2 = rotate(rootfd, guard_id, 2)
    qfd = open_quarantine(rootfd, quarantine_id)
    test.addCleanup(os.close, qfd)
    return tmp.name, rootfd, guard_id, quarantine_id, gen1, gen2, qfd


class LockGenerationGarbageCollectionTests(unittest.TestCase):
    def test_old_generation_is_quarantined_then_removed_but_active_is_preserved(self):
        _, rootfd, guard_id, quarantine_id, gen1, gen2, qfd = make_test_root(self)
        self.assertEqual(retire_generation(rootfd, guard_id, quarantine_id, gen1),
                         "GENERATION_RETIRED")
        with self.assertRaises(FileNotFoundError):
            os.stat(str(gen1["directory"]), dir_fd=rootfd, follow_symlinks=False)
        self.assertEqual(read_manifest(rootfd)["generation"], 2)
        validate_generation_at(rootfd, str(gen2["directory"]), gen2)
        self.assertEqual(os.listdir(qfd), [])

    def test_active_generation_and_newer_orphan_are_never_collected(self):
        _, rootfd, guard_id, quarantine_id, gen1, gen2, qfd = make_test_root(self)
        self.assertEqual(retire_generation(rootfd, guard_id, quarantine_id, gen2),
                         "ACTIVE_OR_NEWER_PRESERVE")
        orphan = create_generation(rootfd, 3, publish=False)
        self.assertEqual(retire_generation(rootfd, guard_id, quarantine_id, orphan),
                         "ACTIVE_OR_NEWER_PRESERVE")
        self.assertEqual(os.listdir(qfd), [])
        validate_generation_at(rootfd, str(gen2["directory"]), gen2)
        validate_generation_at(rootfd, str(orphan["directory"]), orphan)

    def test_quarantine_intermediate_state_is_resumable_and_idempotent(self):
        _, rootfd, guard_id, quarantine_id, gen1, _, qfd = make_test_root(self)
        self.assertEqual(retire_generation(rootfd, guard_id, quarantine_id, gen1,
                                           stop_after_quarantine=True),
                         "QUARANTINED_PENDING_DELETE")
        self.assertEqual(os.listdir(qfd), [quarantine_name(gen1)])
        self.assertEqual(recover_quarantined_generation(rootfd, guard_id,
                                                         quarantine_id, gen1),
                         "GENERATION_RETIRED")
        self.assertEqual(recover_quarantined_generation(rootfd, guard_id,
                                                         quarantine_id, gen1),
                         "ALREADY_CLEANED")
        self.assertEqual(os.listdir(qfd), [])

    def test_replaced_generation_path_fails_identity_check_and_is_preserved(self):
        _, rootfd, guard_id, quarantine_id, gen1, _, qfd = make_test_root(self)
        saved_name = str(gen1["directory"]) + ".saved"
        os.rename(str(gen1["directory"]), saved_name, src_dir_fd=rootfd, dst_dir_fd=rootfd)
        os.mkdir(str(gen1["directory"]), 0o700, dir_fd=rootfd)
        decoyfd = os.open(str(gen1["directory"]), os.O_RDONLY | O_DIRECTORY,
                          dir_fd=rootfd)
        try:
            lockfd = os.open(LOCK_NAME, os.O_CREAT | os.O_EXCL | os.O_RDWR,
                             0o600, dir_fd=decoyfd)
            os.close(lockfd)
        finally:
            os.close(decoyfd)
        with self.assertRaises(PermissionError):
            retire_generation(rootfd, guard_id, quarantine_id, gen1)
        self.assertEqual(os.listdir(qfd), [])

    def test_active_worker_shared_guard_blocks_collection_without_mutation(self):
        _, rootfd, guard_id, quarantine_id, gen1, _, qfd = make_test_root(self)
        worker_guard = open_guard(rootfd, guard_id, fcntl.LOCK_SH)
        try:
            self.assertEqual(retire_generation(rootfd, guard_id, quarantine_id, gen1),
                             "BLOCKED_BY_ACTIVE_WORKER")
            self.assertEqual(os.listdir(qfd), [])
            validate_generation_at(rootfd, str(gen1["directory"]), gen1)
        finally:
            fcntl.flock(worker_guard, fcntl.LOCK_UN)
            os.close(worker_guard)

    def test_unexpected_symlink_content_is_quarantined_but_not_followed_or_deleted(self):
        _, rootfd, guard_id, quarantine_id, gen1, _, qfd = make_test_root(self)
        genfd = os.open(str(gen1["directory"]), os.O_RDONLY | O_DIRECTORY | O_NOFOLLOW,
                        dir_fd=rootfd)
        try:
            os.symlink("/etc/passwd", "unexpected-link", dir_fd=genfd)
        finally:
            os.close(genfd)
        self.assertEqual(retire_generation(rootfd, guard_id, quarantine_id, gen1),
                         "UNEXPECTED_CONTENTS_PRESERVE")
        qfd_generation = os.open(quarantine_name(gen1), os.O_RDONLY | O_DIRECTORY |
                                 O_NOFOLLOW, dir_fd=qfd)
        try:
            st = os.stat("unexpected-link", dir_fd=qfd_generation, follow_symlinks=False)
            self.assertTrue(stat.S_ISLNK(st.st_mode))
        finally:
            os.close(qfd_generation)

    def test_quarantine_directory_path_replacement_is_rejected(self):
        _, rootfd, guard_id, quarantine_id, gen1, _, qfd = make_test_root(self)
        os.rename(QUARANTINE_NAME, QUARANTINE_NAME + ".saved",
                  src_dir_fd=rootfd, dst_dir_fd=rootfd)
        os.mkdir(QUARANTINE_NAME, 0o700, dir_fd=rootfd)
        decoy = os.open(QUARANTINE_NAME, os.O_RDONLY | O_DIRECTORY, dir_fd=rootfd)
        try:
            self.assertNotEqual(identity(decoy), quarantine_id)
        finally:
            os.close(decoy)
        with self.assertRaises(PermissionError):
            retire_generation(rootfd, guard_id, quarantine_id, gen1)
        validate_generation_at(rootfd, str(gen1["directory"]), gen1)
        self.assertEqual(os.listdir(qfd), [])

    def test_generation_sidecar_lock_busy_prevents_retirement(self):
        _, rootfd, guard_id, quarantine_id, gen1, _, qfd = make_test_root(self)
        genfd = os.open(str(gen1["directory"]), os.O_RDONLY | O_DIRECTORY,
                        dir_fd=rootfd)
        try:
            lockfd = os.open(LOCK_NAME, os.O_RDONLY, dir_fd=genfd)
        finally:
            os.close(genfd)
        try:
            fcntl.flock(lockfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertEqual(retire_generation(rootfd, guard_id, quarantine_id, gen1),
                             "GENERATION_LOCK_BUSY")
            self.assertEqual(os.listdir(qfd), [])
        finally:
            fcntl.flock(lockfd, fcntl.LOCK_UN)
            os.close(lockfd)
        validate_generation_at(rootfd, str(gen1["directory"]), gen1)

    def test_active_manifest_directory_identity_mismatch_blocks_collection(self):
        _, rootfd, guard_id, quarantine_id, gen1, gen2, qfd = make_test_root(self)
        dirname = str(gen2["directory"])
        os.rename(dirname, dirname + ".saved", src_dir_fd=rootfd, dst_dir_fd=rootfd)
        os.mkdir(dirname, 0o700, dir_fd=rootfd)
        with self.assertRaises(PermissionError):
            retire_generation(rootfd, guard_id, quarantine_id, gen1)
        validate_generation_at(rootfd, dirname + ".saved", gen2)
        self.assertEqual(os.listdir(qfd), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
