#!/usr/bin/env python3
"""Registry rollback detection with an external monotonic revision witness model."""
from __future__ import annotations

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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_servo_checkpoint_lock_generation_registry import (
    L,
    G, R, create_gen, read_registry, seal, temp_registry, validate, verify, bootstrap
)

C = getattr(os, "O_CLOEXEC", 0)
N = getattr(os, "O_NOFOLLOW", 0)
D = getattr(os, "O_DIRECTORY", 0)
WITNESS = "monotonic-revision.witness"


class FileBackedWitnessModel:
    """Test double only; unlike a TPM NV counter, this file is rollbackable."""
    def __init__(self, directory: str, create_value: int = 1):
        self.path = os.path.join(directory, WITNESS)
        fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_RDWR | C | N, 0o600)
        try:
            os.write(fd, create_value.to_bytes(8, "big"))
            os.fsync(fd)
        finally:
            os.close(fd)
        dfd = os.open(directory, os.O_RDONLY | D | C)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)

    def open(self) -> int:
        fd = os.open(self.path, os.O_RDWR | N | C)
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) != 0o600 or st.st_nlink != 1:
            os.close(fd)
            raise PermissionError("witness file identity/mode mismatch")
        return fd

    @staticmethod
    def read(fd: int) -> int:
        data = os.pread(fd, 8, 0)
        if len(data) != 8:
            raise ValueError("witness must contain exactly eight bytes")
        return int.from_bytes(data, "big")

    @staticmethod
    def increment(fd: int, expected: int) -> int:
        current = FileBackedWitnessModel.read(fd)
        if current != expected:
            raise RuntimeError("witness compare-and-increment mismatch")
        new_value = current + 1
        raw = new_value.to_bytes(8, "big")
        written = os.pwrite(fd, raw, 0)
        if written != len(raw):
            raise OSError("short witness write")
        os.fsync(fd)
        return new_value


def build_next_snapshot(rootfd: int) -> tuple[str, dict]:
    current = read_registry(rootfd)
    new_row = create_gen(rootfd, current["active_generation"] + 1)
    rows = [dict(row, state="retained" if row["state"] == "active" else row["state"])
            for row in current["generations"]] + [new_row]
    snapshot = seal({
        "version": current["version"],
        "revision": current["revision"] + 1,
        "guard_dev": current["guard_dev"],
        "guard_ino": current["guard_ino"],
        "active_generation": current["active_generation"] + 1,
        "generations": rows,
    })
    temp_name = temp_registry(rootfd, snapshot)
    os.fsync(rootfd)
    return temp_name, snapshot


def validate_exact_next(current: dict, candidate: dict) -> dict:
    if candidate["version"] != current["version"] or candidate["revision"] != current["revision"] + 1:
        raise ValueError("candidate is not exactly the next revision")
    if (candidate["guard_dev"], candidate["guard_ino"]) != (current["guard_dev"], current["guard_ino"]):
        raise ValueError("candidate guard mismatch")
    expected_active = current["active_generation"] + 1
    if candidate["active_generation"] != expected_active:
        raise ValueError("candidate active generation mismatch")
    old_rows = [dict(row, state="retained" if row["state"] == "active" else row["state"])
                for row in current["generations"]]
    new_rows = [row for row in candidate["generations"] if row["generation"] == expected_active]
    if len(new_rows) != 1 or new_rows[0]["state"] != "active" or candidate["generations"] != old_rows + new_rows:
        raise ValueError("candidate inventory is not an exact extension")
    return new_rows[0]


def acquire_guard(rootfd: int) -> int:
    fd = os.open(G, os.O_RDWR | N | C, dir_fd=rootfd)
    current = read_registry(rootfd)
    st = os.fstat(fd)
    if (st.st_dev, st.st_ino) != (current["guard_dev"], current["guard_ino"]):
        os.close(fd)
        raise PermissionError("namespace guard identity mismatch")
    fcntl.flock(fd, fcntl.LOCK_EX)
    # Re-read the authority only after holding the pinned guard inode.
    locked = read_registry(rootfd)
    locked_guard = os.fstat(fd)
    if (locked_guard.st_dev, locked_guard.st_ino) != (locked["guard_dev"], locked["guard_ino"]):
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)
        raise PermissionError("namespace guard changed while acquiring LOCK_EX")
    return fd


def recover_with_witness(rootfd: int, witness_fd: int) -> str:
    guard = acquire_guard(rootfd)
    try:
        current = read_registry(rootfd)
        counter = FileBackedWitnessModel.read(witness_fd)
        revision = current["revision"]
        if counter == revision:
            for row in current["generations"]:
                verify(rootfd, row)
            next_temp = f".{R}.next-{revision + 1}"
            if next_temp in os.listdir(rootfd):
                return "CURRENT_WITH_UNCOMMITTED_PREPARED_ORPHAN"
            return "CONSISTENT"
        if counter < revision:
            return "REGISTRY_AHEAD_OF_WITNESS_FAIL_CLOSED"
        if counter > revision + 1:
            return "WITNESS_GAP_FAIL_CLOSED"

        # The witness is exactly one revision ahead: the witness increment is
        # the commit authorization point. Complete only the matching prepared snapshot.
        candidate_name = f".{R}.next-{counter}"
        try:
            tempfd = os.open(candidate_name, os.O_RDONLY | N | C, dir_fd=rootfd)
        except FileNotFoundError:
            return "WITNESS_AHEAD_PREPARED_MISSING_FAIL_CLOSED"
        try:
            st = os.fstat(tempfd)
            if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) != 0o600 or st.st_nlink != 1:
                return "PREPARED_SNAPSHOT_METADATA_FAIL_CLOSED"
            raw = bytearray()
            while True:
                part = os.read(tempfd, 65536)
                if not part:
                    break
                raw.extend(part)
                if len(raw) > 1024 * 1024:
                    return "PREPARED_SNAPSHOT_TOO_LARGE_FAIL_CLOSED"
            candidate = validate(json.loads(bytes(raw)))
            if bytes(raw) != json.dumps(candidate, sort_keys=True, separators=(",", ":")).encode():
                return "PREPARED_SNAPSHOT_NONCANONICAL_FAIL_CLOSED"
        except (ValueError, json.JSONDecodeError, OSError):
            return "PREPARED_SNAPSHOT_INVALID_FAIL_CLOSED"
        finally:
            os.close(tempfd)

        try:
            new_row = validate_exact_next(current, candidate)
            verify(rootfd, new_row)
        except (ValueError, PermissionError, OSError):
            return "PREPARED_SNAPSHOT_IDENTITY_FAIL_CLOSED"
        os.replace(candidate_name, R, src_dir_fd=rootfd, dst_dir_fd=rootfd)
        os.fsync(rootfd)
        committed = read_registry(rootfd)
        if committed["revision"] != counter:
            return "POST_RECOVERY_REVISION_MISMATCH"
        return "COMMITTED_SNAPSHOT_COMPLETED"
    finally:
        fcntl.flock(guard, fcntl.LOCK_UN)
        os.close(guard)


def child_advance_witness_and_wait(root_path: str, witness_path: str, phase: str) -> int:
    rootfd = os.open(root_path, os.O_RDONLY | D | C)
    witnessfd = os.open(witness_path, os.O_RDWR | N | C)
    guard = os.open(G, os.O_RDWR | N | C, dir_fd=rootfd)
    try:
        fcntl.flock(guard, fcntl.LOCK_EX)
        current = read_registry(rootfd)
        temp_name, _ = build_next_snapshot(rootfd)
        if phase == "before-witness":
            print(json.dumps({"phase": phase, "temp": temp_name, "witness": FileBackedWitnessModel.read(witnessfd)}), flush=True)
        elif phase == "after-witness":
            new_value = FileBackedWitnessModel.increment(witnessfd, current["revision"])
            print(json.dumps({"phase": phase, "temp": temp_name, "witness": new_value}), flush=True)
        else:
            raise ValueError("unknown child phase")
        while True:
            time.sleep(60)
    finally:
        fcntl.flock(guard, fcntl.LOCK_UN)
        os.close(guard)
        os.close(witnessfd)
        os.close(rootfd)


class RegistryRollbackWitnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux required")

    def setUp(self) -> None:
        self.root_tmp = tempfile.TemporaryDirectory(prefix="servo-registry-witness-root-")
        self.witness_tmp = tempfile.TemporaryDirectory(prefix="servo-registry-witness-anchor-")
        self.addCleanup(self.root_tmp.cleanup)
        self.addCleanup(self.witness_tmp.cleanup)
        self.root = os.open(self.root_tmp.name, os.O_RDONLY | D | C)
        self.addCleanup(os.close, self.root)
        bootstrap(self.root)
        self.witness = FileBackedWitnessModel(self.witness_tmp.name, create_value=1)
        self.witness_fd = self.witness.open()
        self.addCleanup(os.close, self.witness_fd)

    def kill_child_at(self, phase: str, expected_counter: int) -> None:
        command = [sys.executable, os.path.abspath(__file__), "--child", self.root_tmp.name,
                   self.witness.path, phase]
        proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, close_fds=True)
        try:
            ready, _, _ = select.select([proc.stdout], [], [], 10.0)
            self.assertTrue(ready, "transaction child did not reach the injection point")
            line = proc.stdout.readline()
            self.assertTrue(line)
            report = json.loads(line)
            self.assertEqual(report["witness"], expected_counter)
            self.assertIsNone(proc.poll(), "child must still hold the namespace LOCK_EX")
            proc.send_signal(signal.SIGKILL)
            self.assertEqual(proc.wait(timeout=5), -signal.SIGKILL)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            for stream in (proc.stdout, proc.stderr):
                if stream is not None and not stream.closed:
                    stream.close()

    def commit_revision_two(self) -> bytes:
        current = read_registry(self.root)
        temp_name, _ = build_next_snapshot(self.root)
        old_registry_fd = os.open(R, os.O_RDONLY | N | C, dir_fd=self.root)
        try:
            old_bytes = os.read(old_registry_fd, 1024 * 1024)
        finally:
            os.close(old_registry_fd)
        FileBackedWitnessModel.increment(self.witness_fd, current["revision"])
        os.replace(temp_name, R, src_dir_fd=self.root, dst_dir_fd=self.root)
        os.fsync(self.root)
        return old_bytes

    def test_normal_witness_first_commit_reaches_consistent_revision(self) -> None:
        old = read_registry(self.root)
        temp_name, _ = build_next_snapshot(self.root)
        self.assertEqual(FileBackedWitnessModel.read(self.witness_fd), old["revision"])
        FileBackedWitnessModel.increment(self.witness_fd, old["revision"])
        os.replace(temp_name, R, src_dir_fd=self.root, dst_dir_fd=self.root)
        os.fsync(self.root)
        self.assertEqual(recover_with_witness(self.root, self.witness_fd), "CONSISTENT")
        self.assertEqual(read_registry(self.root)["revision"], 2)

    def test_sigkill_before_witness_increment_keeps_old_revision_authoritative(self) -> None:
        self.kill_child_at("before-witness", expected_counter=1)
        self.assertEqual(recover_with_witness(self.root, self.witness_fd), "CURRENT_WITH_UNCOMMITTED_PREPARED_ORPHAN")
        self.assertEqual(read_registry(self.root)["active_generation"], 1)
        self.assertEqual(FileBackedWitnessModel.read(self.witness_fd), 1)

    def test_sigkill_after_witness_increment_completes_matching_prepared_snapshot(self) -> None:
        self.kill_child_at("after-witness", expected_counter=2)
        self.assertEqual(read_registry(self.root)["revision"], 1)
        self.assertEqual(recover_with_witness(self.root, self.witness_fd), "COMMITTED_SNAPSHOT_COMPLETED")
        self.assertEqual(read_registry(self.root)["revision"], 2)
        self.assertEqual(FileBackedWitnessModel.read(self.witness_fd), 2)

    def test_valid_old_registry_rollback_is_detected_by_external_witness(self) -> None:
        old_bytes = self.commit_revision_two()
        self.assertEqual(FileBackedWitnessModel.read(self.witness_fd), 2)
        fd = os.open(R, os.O_WRONLY | os.O_TRUNC | N | C, dir_fd=self.root)
        try:
            view = memoryview(old_bytes)
            while view:
                n = os.write(fd, view)
                view = view[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
        os.fsync(self.root)
        # The old registry is internally valid and its SHA-256 still verifies.
        self.assertEqual(read_registry(self.root)["revision"], 1)
        self.assertEqual(recover_with_witness(self.root, self.witness_fd), "WITNESS_AHEAD_PREPARED_MISSING_FAIL_CLOSED")
        self.assertEqual(read_registry(self.root)["revision"], 1)

    def test_witness_behind_registry_fails_closed(self) -> None:
        self.commit_revision_two()
        os.pwrite(self.witness_fd, (1).to_bytes(8, "big"), 0)
        os.fsync(self.witness_fd)
        self.assertEqual(recover_with_witness(self.root, self.witness_fd), "REGISTRY_AHEAD_OF_WITNESS_FAIL_CLOSED")

    def test_witness_gap_without_exact_next_snapshot_fails_closed(self) -> None:
        os.pwrite(self.witness_fd, (3).to_bytes(8, "big"), 0)
        os.fsync(self.witness_fd)
        self.assertEqual(recover_with_witness(self.root, self.witness_fd), "WITNESS_GAP_FAIL_CLOSED")

    def test_malformed_witness_fails_closed(self) -> None:
        os.ftruncate(self.witness_fd, 2)
        os.pwrite(self.witness_fd, b"\x00\x01", 0)
        os.fsync(self.witness_fd)
        with self.assertRaises(ValueError):
            recover_with_witness(self.root, self.witness_fd)

    def test_witness_does_not_authenticate_same_revision_generation_content(self) -> None:
        current = read_registry(self.root)
        row = current["generations"][0]
        dfd = os.open(row["directory"], os.O_RDONLY | D, dir_fd=self.root)
        try:
            sidecar = os.open(L, os.O_WRONLY | N | C, dir_fd=dfd)
            try:
                payload = b"same-revision-content-rewritten\n"
                os.ftruncate(sidecar, 0)
                os.write(sidecar, payload)
                os.fsync(sidecar)
            finally:
                os.close(sidecar)
        finally:
            os.close(dfd)
        # The registry revision and inode identities did not change. A monotonic
        # revision witness therefore sees no rollback; content authentication needs
        # an independent MAC/signature and a payload digest in the registry.
        self.assertEqual(FileBackedWitnessModel.read(self.witness_fd), current["revision"])
        self.assertEqual(recover_with_witness(self.root, self.witness_fd), "CONSISTENT")

    def test_corrupt_prepared_snapshot_after_witness_increment_fails_closed(self) -> None:
        temp_name, _ = build_next_snapshot(self.root)
        FileBackedWitnessModel.increment(self.witness_fd, 1)
        fd = os.open(temp_name, os.O_WRONLY | os.O_TRUNC | N | C, dir_fd=self.root)
        try:
            os.write(fd, b'{"invalid":true}')
            os.fsync(fd)
        finally:
            os.close(fd)
        self.assertEqual(recover_with_witness(self.root, self.witness_fd), "PREPARED_SNAPSHOT_INVALID_FAIL_CLOSED")
        self.assertEqual(read_registry(self.root)["revision"], 1)
        self.assertEqual(FileBackedWitnessModel.read(self.witness_fd), 2)


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--child":
        raise SystemExit(child_advance_witness_and_wait(sys.argv[2], sys.argv[3], sys.argv[4]))
    unittest.main(verbosity=2)
