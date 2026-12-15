#!/usr/bin/env python3
"""Recover lock namespace generation manifest rotation across SIGKILL windows."""
from __future__ import annotations

import errno
import fcntl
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

O_CLOEXEC = getattr(os, "O_CLOEXEC", 0)
O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
O_DIRECTORY = getattr(os, "O_DIRECTORY", 0)
ACTIVE = "active-lock-generation.json"
GUARD = "lock-namespace.guard"
LOCK_NAME = "checkpoint.lock"


def ident(fd: int) -> tuple[int, int]:
    st = os.fstat(fd)
    return st.st_dev, st.st_ino


def write_all(fd: int, payload: bytes) -> None:
    view = memoryview(payload)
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
    fd = os.open(ACTIVE, os.O_RDONLY | O_NOFOLLOW | O_CLOEXEC, dir_fd=rootfd)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("active manifest is not regular")
        return json.loads(read_all(fd))
    finally:
        os.close(fd)


def write_manifest_temp(rootfd: int, manifest: dict[str, object]) -> str:
    name = f".active.next-{int(manifest['generation'])}"
    payload = json.dumps(manifest, sort_keys=True).encode("utf-8")
    fd = os.open(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | O_CLOEXEC,
                 0o600, dir_fd=rootfd)
    try:
        write_all(fd, payload)
        os.fsync(fd)
    finally:
        os.close(fd)
    return name


def create_generation(rootfd: int, generation: int) -> dict[str, object]:
    name = f"lock-generation-{generation:08d}"
    os.mkdir(name, 0o700, dir_fd=rootfd)
    dirfd = os.open(name, os.O_RDONLY | O_DIRECTORY | O_NOFOLLOW, dir_fd=rootfd)
    try:
        lockfd = os.open(LOCK_NAME, os.O_CREAT | os.O_EXCL | os.O_RDWR | O_NOFOLLOW,
                         0o600, dir_fd=dirfd)
        try:
            write_all(lockfd, f"generation={generation}\n".encode())
            os.fsync(lockfd)
            lock_identity = ident(lockfd)
        finally:
            os.close(lockfd)
        os.fsync(dirfd)
        dir_identity = ident(dirfd)
    finally:
        os.close(dirfd)
    os.fsync(rootfd)
    return {
        "version": 1, "generation": generation, "directory": name,
        "dir_dev": dir_identity[0], "dir_ino": dir_identity[1],
        "lock_dev": lock_identity[0], "lock_ino": lock_identity[1],
    }


def verify_generation(rootfd: int, manifest: dict[str, object]) -> bool:
    try:
        dirfd = os.open(str(manifest["directory"]), os.O_RDONLY | O_DIRECTORY | O_NOFOLLOW,
                        dir_fd=rootfd)
    except OSError:
        return False
    try:
        dst = os.fstat(dirfd)
        if not stat.S_ISDIR(dst.st_mode):
            return False
        if (dst.st_dev, dst.st_ino) != (manifest["dir_dev"], manifest["dir_ino"]):
            return False
        try:
            lockfd = os.open(LOCK_NAME, os.O_RDONLY | O_NOFOLLOW, dir_fd=dirfd)
        except OSError:
            return False
        try:
            lst = os.fstat(lockfd)
            return (stat.S_ISREG(lst.st_mode)
                    and (lst.st_dev, lst.st_ino) == (manifest["lock_dev"], manifest["lock_ino"]))
        finally:
            os.close(lockfd)
    finally:
        os.close(dirfd)


def bootstrap(rootfd: int) -> tuple[int, int]:
    fd = os.open(GUARD, os.O_CREAT | os.O_EXCL | os.O_RDWR | O_NOFOLLOW,
                 0o600, dir_fd=rootfd)
    try:
        write_all(fd, b"namespace-guard\n")
        os.fsync(fd)
        return ident(fd)
    finally:
        os.close(fd)


def open_guard(rootfd: int, expected: tuple[int, int]) -> int:
    fd = os.open(GUARD, os.O_RDWR | O_NOFOLLOW, dir_fd=rootfd)
    if ident(fd) != expected:
        os.close(fd)
        raise PermissionError("namespace guard identity mismatch")
    fcntl.flock(fd, fcntl.LOCK_EX)
    return fd


def recover_active_generation(rootfd: int, expected_guard: tuple[int, int]) -> str:
    guardfd = open_guard(rootfd, expected_guard)
    try:
        manifest = read_manifest(rootfd)
        if not verify_generation(rootfd, manifest):
            return "ACTIVE_MANIFEST_TARGET_MISMATCH_PRESERVE"
        os.fsync(rootfd)
        return f"ACTIVE_GENERATION_{manifest['generation']}_SYNCED"
    finally:
        fcntl.flock(guardfd, fcntl.LOCK_UN)
        os.close(guardfd)


def child_rotate(root_path: str, mode: str) -> int:
    rootfd = os.open(root_path, os.O_RDONLY | O_DIRECTORY | O_CLOEXEC)
    guardfd = os.open(GUARD, os.O_RDWR | O_NOFOLLOW, dir_fd=rootfd)
    try:
        fcntl.flock(guardfd, fcntl.LOCK_EX)
        old = read_manifest(rootfd)
        new = create_generation(rootfd, int(old["generation"]) + 1)
        temporary = write_manifest_temp(rootfd, new)
        if mode == "before-manifest-rename":
            print(json.dumps({"phase": mode, "temporary": temporary,
                              "active_generation": old["generation"]}), flush=True)
        elif mode in ("after-manifest-rename", "after-manifest-rename-sync-error"):
            os.replace(temporary, ACTIVE, src_dir_fd=rootfd, dst_dir_fd=rootfd)
            if mode == "after-manifest-rename-sync-error":
                try:
                    raise OSError(errno.EIO, os.strerror(errno.EIO), "active-manifest-directory")
                except OSError as exc:
                    if exc.errno != errno.EIO:
                        raise
            print(json.dumps({"phase": mode, "active_generation": new["generation"],
                              "dir_dev": new["dir_dev"], "dir_ino": new["dir_ino"]}), flush=True)
        else:
            raise ValueError(mode)
        while True:
            time.sleep(60)
    finally:
        os.close(guardfd)
        os.close(rootfd)


class LockNamespaceRotationRecoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-lock-rotation-recovery-")
        self.addCleanup(self.temp.cleanup)
        self.rootfd = os.open(self.temp.name, os.O_RDONLY | O_DIRECTORY | O_CLOEXEC)
        self.addCleanup(os.close, self.rootfd)
        self.guard_identity = bootstrap(self.rootfd)
        first = create_generation(self.rootfd, 1)
        temp_name = write_manifest_temp(self.rootfd, first)
        os.replace(temp_name, ACTIVE, src_dir_fd=self.rootfd, dst_dir_fd=self.rootfd)
        os.fsync(self.rootfd)

    def run_interrupted_rotation(self, mode: str) -> dict[str, object]:
        command = [sys.executable, os.path.abspath(__file__), "--child-rotate", self.temp.name, mode]
        proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, close_fds=True)
        try:
            ready, _, _ = select.select([proc.stdout], [], [], 10.0)
            if not ready:
                raise AssertionError("rotation child did not reach interruption point")
            line = proc.stdout.readline()
            if not line:
                detail = proc.stderr.read() if proc.stderr else ""
                raise AssertionError(f"rotation child exited before ready record: {detail}")
            metadata = json.loads(line)
            proc.send_signal(signal.SIGKILL)
            self.assertEqual(proc.wait(timeout=5), -signal.SIGKILL)
            return metadata
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            for stream in (proc.stdout, proc.stderr):
                if stream is not None and not stream.closed:
                    stream.close()

    def test_sigkill_before_active_manifest_rename_keeps_old_generation_active(self):
        meta = self.run_interrupted_rotation("before-manifest-rename")
        active = read_manifest(self.rootfd)
        self.assertEqual(meta["active_generation"], 1)
        self.assertEqual(active["generation"], 1)
        self.assertTrue(os.path.exists(os.path.join(self.temp.name, meta["temporary"])))
        self.assertTrue(os.path.isdir(os.path.join(self.temp.name, "lock-generation-00000002")))
        self.assertEqual(recover_active_generation(self.rootfd, self.guard_identity),
                         "ACTIVE_GENERATION_1_SYNCED")
        self.assertEqual(read_manifest(self.rootfd)["generation"], 1)

    def test_sigkill_after_manifest_rename_selects_new_generation_and_recovery_syncs_parent(self):
        meta = self.run_interrupted_rotation("after-manifest-rename")
        active = read_manifest(self.rootfd)
        self.assertEqual(meta["active_generation"], 2)
        self.assertEqual(active["generation"], 2)
        self.assertEqual((active["dir_dev"], active["dir_ino"]),
                         (meta["dir_dev"], meta["dir_ino"]))
        self.assertTrue(verify_generation(self.rootfd, active))
        self.assertEqual(recover_active_generation(self.rootfd, self.guard_identity),
                         "ACTIVE_GENERATION_2_SYNCED")

    def test_synthetic_manifest_directory_sync_error_is_recovered_by_validation_and_resync(self):
        meta = self.run_interrupted_rotation("after-manifest-rename-sync-error")
        self.assertEqual(meta["active_generation"], 2)
        self.assertEqual(read_manifest(self.rootfd)["generation"], 2)
        self.assertEqual(recover_active_generation(self.rootfd, self.guard_identity),
                         "ACTIVE_GENERATION_2_SYNCED")

    def test_active_manifest_target_inode_mismatch_fails_closed_without_fallback(self):
        active = read_manifest(self.rootfd)
        dirname = str(active["directory"])
        os.rename(dirname, dirname + ".saved", src_dir_fd=self.rootfd, dst_dir_fd=self.rootfd)
        os.mkdir(dirname, 0o700, dir_fd=self.rootfd)
        decoy = os.open(dirname, os.O_RDONLY | O_DIRECTORY, dir_fd=self.rootfd)
        try:
            lockfd = os.open(LOCK_NAME, os.O_CREAT | os.O_EXCL | os.O_RDWR,
                             0o600, dir_fd=decoy)
            os.close(lockfd)
        finally:
            os.close(decoy)
        self.assertEqual(recover_active_generation(self.rootfd, self.guard_identity),
                         "ACTIVE_MANIFEST_TARGET_MISMATCH_PRESERVE")
        self.assertEqual(read_manifest(self.rootfd), active)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--child-rotate":
        raise SystemExit(child_rotate(sys.argv[2], sys.argv[3]))
    unittest.main(verbosity=2)
