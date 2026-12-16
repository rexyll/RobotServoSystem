"""Forked child LOCK_UN releases the parent's shared OFD flock and exposes TPM writer conflict.

Linux-only integration tests. The first case proves the lock-only OFD behavior.
The second case deliberately lets writer B complete while writer A still has
the inherited lock fd open and believes its critical section is protected.
"""
from __future__ import annotations

import fcntl
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from test_servo_checkpoint_lock_generation_tpm_nv_counter_recovery import (
    NVWitnessTransaction,
    RecoveryError,
    SwtpmNVSession,
    TOOLS,
    read_json,
)


def write_json_durable(path: Path, value: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    directory_fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


def wait_for_json(path: Path, timeout: float = 20.0) -> dict[str, object]:
    deadline = time.monotonic() + timeout
    last_error: BaseException | None = None
    while time.monotonic() < deadline:
        if path.exists():
            try:
                with path.open("r", encoding="utf-8") as stream:
                    value = json.load(stream)
                if isinstance(value, dict):
                    return value
            except (OSError, json.JSONDecodeError) as exc:
                last_error = exc
        time.sleep(0.01)
    raise TimeoutError(f"timed out waiting for marker {path}; last_error={last_error!r}")


def assert_pid_alive(test: unittest.TestCase, pid: int) -> None:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        test.fail(f"expected process {pid} to remain alive")
    except PermissionError:
        pass


class ForkUnlockFlockTPMConflictTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import shutil

        if os.name != "posix" or not hasattr(os, "fork"):
            raise unittest.SkipTest("fork/flock tests require POSIX fork")
        missing = [tool for tool in TOOLS if shutil.which(tool) is None]
        if missing:
            message = f"TPM fork/unlock dependencies unavailable: {', '.join(missing)}"
            if os.environ.get("REQUIRE_SWTPM") == "1":
                raise RuntimeError(message)
            raise unittest.SkipTest(message)

    def test_child_lock_un_releases_parent_flock_while_both_processes_and_fd_remain(self) -> None:
        with tempfile.TemporaryDirectory(prefix="servo-flock-unlock-ofd-") as directory:
            root = Path(directory)
            lock_path = root / "shared.lock"
            unlocked = root / "child-unlocked.json"
            release_child = root / "release-child"
            child_exited = root / "child-exited.json"

            with lock_path.open("a+b") as lock_stream:
                lock_fd = lock_stream.fileno()
                fcntl.flock(lock_fd, fcntl.LOCK_EX)
                self.assertFalse(os.get_inheritable(lock_fd))

                child_pid = os.fork()
                if child_pid == 0:
                    for std_fd in (0, 1, 2):
                        try:
                            os.close(std_fd)
                        except OSError:
                            pass
                    try:
                        # This changes the lock state of the shared OFD. It does
                        # not close the inherited fd or terminate this child.
                        fcntl.flock(lock_fd, fcntl.LOCK_UN)
                        write_json_durable(
                            unlocked,
                            {
                                "child_pid": os.getpid(),
                                "fd_open": True,
                                "fd_inheritable": os.get_inheritable(lock_fd),
                                "action": "LOCK_UN",
                            },
                        )
                        deadline = time.monotonic() + 15.0
                        while not release_child.exists() and time.monotonic() < deadline:
                            time.sleep(0.01)
                        write_json_durable(child_exited, {"child_pid": os.getpid()})
                        os._exit(0)
                    except BaseException as exc:
                        try:
                            write_json_durable(
                                unlocked,
                                {"child_pid": os.getpid(), "error": repr(exc)},
                            )
                        finally:
                            os._exit(2)

                try:
                    marker = wait_for_json(unlocked)
                    self.assertNotIn("error", marker)
                    self.assertEqual(marker["child_pid"], child_pid)
                    self.assertTrue(marker["fd_open"])
                    self.assertFalse(marker["fd_inheritable"])
                    assert_pid_alive(self, child_pid)
                    # The parent is still executing and its original fd remains open.
                    os.fstat(lock_fd)

                    probe_fd = os.open(lock_path, os.O_RDWR)
                    try:
                        fcntl.flock(probe_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    finally:
                        fcntl.flock(probe_fd, fcntl.LOCK_UN)
                        os.close(probe_fd)

                    # The child is still alive and still has its descriptor. The
                    # independent acquisition above can only succeed because
                    # explicit LOCK_UN removed the shared OFD lock.
                    assert_pid_alive(self, child_pid)
                    os.fstat(lock_fd)
                finally:
                    release_child.touch()
                    waited_pid, status = os.waitpid(child_pid, 0)
                    self.assertEqual(waited_pid, child_pid)
                    self.assertTrue(os.WIFEXITED(status), f"child status={status}")
                    self.assertEqual(os.WEXITSTATUS(status), 0)
                    self.assertTrue(child_exited.exists())

    @staticmethod
    def worker_code() -> str:
        return r"""
import fcntl
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from test_servo_checkpoint_lock_generation_tpm_nv_counter_recovery import (
    COUNTER_INDEX, INDEX_AUTH, NVWitnessTransaction,
)

lock_path = Path(sys.argv[1])
txn_root = Path(sys.argv[2])
operation_id = sys.argv[3]
unlock_marker = Path(sys.argv[4])
parent_waiting_marker = Path(sys.argv[5])
continue_parent = Path(sys.argv[6])
release_keeper = Path(sys.argv[7])
keeper_exited = Path(sys.argv[8])
work = Path.cwd()
env = os.environ.copy()

def write_marker(path, value):
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    directory_fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)

class TpmClient:
    def run(self, *args):
        result = subprocess.run(
            list(args), cwd=work, env=env, capture_output=True,
            text=True, timeout=20,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"TPM command failed: {args!r}; "
                f"stdout={result.stdout!r}; stderr={result.stderr!r}"
            )
        return result

    def read_counter(self, name="counter.bin"):
        output = txn_root / name
        self.run(
            "tpm2_nvread", "-C", COUNTER_INDEX, "-P", INDEX_AUTH,
            "-s", "8", "-o", str(output), COUNTER_INDEX,
        )
        raw = output.read_bytes()
        if len(raw) != 8:
            raise RuntimeError(f"invalid NV counter size: {len(raw)}")
        return int.from_bytes(raw, "big", signed=False)

    def increment(self):
        return self.run(
            "tpm2_nvincrement", "-C", COUNTER_INDEX, "-P", INDEX_AUTH,
            COUNTER_INDEX,
        )

with lock_path.open("a+b") as lock_stream:
    lock_fd = lock_stream.fileno()
    fcntl.flock(lock_fd, fcntl.LOCK_EX)
    if os.get_inheritable(lock_fd):
        raise RuntimeError("lock descriptor unexpectedly inheritable across exec")

    client = TpmClient()
    tx_a = NVWitnessTransaction(txn_root, client)
    tx_a.prepare(operation_id)
    tx_a.mark_dispatching()

    keeper_pid = os.fork()
    if keeper_pid == 0:
        for std_fd in (0, 1, 2):
            try:
                os.close(std_fd)
            except OSError:
                pass
        try:
            # The child explicitly unlocks the exact OFD used by its parent.
            # It deliberately retains the fd and remains alive after LOCK_UN.
            fcntl.flock(lock_fd, fcntl.LOCK_UN)
            write_marker(
                unlock_marker,
                {
                    "keeper_pid": os.getpid(),
                    "parent_pid": os.getppid(),
                    "fd_open": True,
                    "fd_inheritable": os.get_inheritable(lock_fd),
                    "action": "LOCK_UN",
                },
            )
            deadline = time.monotonic() + 30.0
            while not release_keeper.exists() and time.monotonic() < deadline:
                time.sleep(0.01)
            write_marker(keeper_exited, {"keeper_pid": os.getpid()})
            os._exit(0)
        except BaseException as exc:
            try:
                write_marker(unlock_marker, {"keeper_pid": os.getpid(), "error": repr(exc)})
            finally:
                os._exit(2)

    write_marker(
        parent_waiting_marker,
        {
            "parent_pid": os.getpid(),
            "keeper_pid": keeper_pid,
            "lock_fd_open": True,
            "lock_fd_inheritable": os.get_inheritable(lock_fd),
            "phase": "dispatching-parent-waits",
        },
    )
    deadline = time.monotonic() + 30.0
    while not continue_parent.exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    if not continue_parent.exists():
        raise TimeoutError("controller did not release parent increment failpoint")

    # Intentionally do not re-acquire flock: this represents a caller that
    # still believes the parent-held lock survived the child's LOCK_UN.
    client.increment()
    after = client.read_counter("writer-a-after-counter.bin")
    write_marker(
        txn_root / "writer-a-completed-increment.json",
        {
            "parent_pid": os.getpid(),
            "keeper_pid": keeper_pid,
            "counter_after": after,
            "lock_fd_still_open": True,
            "phase": "increment-complete-without-reacquiring-flock",
        },
    )
"""

    def test_child_unlock_allows_writer_b_then_writer_a_increments_under_b_lock_and_fails_closed(self) -> None:
        with SwtpmNVSession() as tpm, tempfile.TemporaryDirectory(
            prefix="servo-flock-unlock-tpm-conflict-"
        ) as directory:
            root = Path(directory)
            tpm.define_counter()
            tpm.increment()
            before = tpm.read_counter(name="before-unlock-conflict.bin")

            lock_path = root / "shared-writer.lock"
            txn_a_root = root / "writer-a"
            txn_b_root = root / "writer-b"
            unlock_marker = root / "child-unlocked.json"
            parent_waiting = root / "parent-waiting.json"
            continue_parent = root / "continue-parent"
            release_keeper = root / "release-keeper"
            keeper_exited = root / "keeper-exited.json"
            tx_a = NVWitnessTransaction(txn_a_root, tpm)
            tx_b = NVWitnessTransaction(txn_b_root, tpm)

            child_env = dict(tpm.env)
            tools_dir = str(Path(__file__).resolve().parent)
            old_pythonpath = child_env.get("PYTHONPATH", "")
            child_env["PYTHONPATH"] = (
                tools_dir + os.pathsep + old_pythonpath
                if old_pythonpath else tools_dir
            )
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-c",
                    self.worker_code(),
                    str(lock_path),
                    str(txn_a_root),
                    "op-writer-a-child-lock-un",
                    str(unlock_marker),
                    str(parent_waiting),
                    str(continue_parent),
                    str(release_keeper),
                    str(keeper_exited),
                ],
                cwd=tpm.work,
                env=child_env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                close_fds=True,
            )
            probe_fd: int | None = None
            keeper_pid: int | None = None
            try:
                unlocked = wait_for_json(unlock_marker)
                parent = wait_for_json(parent_waiting)
                self.assertNotIn("error", unlocked)
                self.assertEqual(unlocked["action"], "LOCK_UN")
                self.assertTrue(unlocked["fd_open"])
                self.assertFalse(unlocked["fd_inheritable"])
                self.assertEqual(parent["parent_pid"], process.pid)
                self.assertTrue(parent["lock_fd_open"])
                self.assertFalse(parent["lock_fd_inheritable"])
                keeper_pid = int(unlocked["keeper_pid"])
                self.assertEqual(unlocked["parent_pid"], process.pid)
                assert_pid_alive(self, process.pid)
                assert_pid_alive(self, keeper_pid)

                # Parent and child both live; each still has the inherited fd.
                # A fresh independent open nevertheless obtains LOCK_EX.
                probe_fd = os.open(lock_path, os.O_RDWR)
                fcntl.flock(probe_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

                tx_b.prepare("op-writer-b-after-child-lock-un")
                tx_b.mark_dispatching()
                tpm.increment()
                registry_b = tx_b.recover()
                self.assertEqual(registry_b["revision"], before + 1)
                self.assertEqual(
                    registry_b["last_operation_id"],
                    "op-writer-b-after-child-lock-un",
                )
                self.assertEqual(read_json(tx_b.journal_path)["phase"], "completed")
                self.assertEqual(tpm.read_counter(name="after-writer-b.bin"), before + 1)

                # Writer A proceeds while B's independent fd still owns LOCK_EX.
                # flock is advisory; it cannot fence a caller that does not
                # re-check/re-acquire after the shared OFD was explicitly unlocked.
                continue_parent.touch()
                parent_done = wait_for_json(
                    txn_a_root / "writer-a-completed-increment.json"
                )
                self.assertEqual(parent_done["counter_after"], before + 2)
                self.assertEqual(
                    parent_done["phase"],
                    "increment-complete-without-reacquiring-flock",
                )
                assert_pid_alive(self, keeper_pid)
                assert_pid_alive(self, process.pid)
                self.assertEqual(tpm.read_counter(name="after-writer-a-under-b-lock.bin"), before + 2)

                competitor_fd = os.open(lock_path, os.O_RDWR)
                try:
                    with self.assertRaises(BlockingIOError):
                        fcntl.flock(
                            competitor_fd, fcntl.LOCK_EX | fcntl.LOCK_NB
                        )
                finally:
                    os.close(competitor_fd)

                stdout, stderr = process.communicate(timeout=10)
                self.assertEqual(
                    process.returncode, 0,
                    f"writer A worker failed; stdout={stdout}; stderr={stderr}",
                )
            finally:
                continue_parent.touch()
                if probe_fd is not None:
                    try:
                        fcntl.flock(probe_fd, fcntl.LOCK_UN)
                    finally:
                        os.close(probe_fd)
                release_keeper.touch()
                if process.poll() is None:
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.communicate(timeout=5)
                if keeper_pid is not None:
                    deadline = time.monotonic() + 5.0
                    while not keeper_exited.exists() and time.monotonic() < deadline:
                        time.sleep(0.01)

            self.assertTrue(keeper_exited.exists(), "fork keeper did not exit cleanly")
            lock_fd = os.open(lock_path, os.O_RDWR)
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                with self.assertRaises(RecoveryError):
                    tx_a.recover()
                self.assertEqual(
                    tpm.read_counter(name="after-writer-a-recovery-refusal.bin"),
                    before + 2,
                )
                self.assertEqual(read_json(tx_a.journal_path)["phase"], "dispatching")
                registry_a = read_json(tx_a.registry_path)
                self.assertEqual(registry_a["revision"], before)
                self.assertIsNone(registry_a["last_operation_id"])
                self.assertEqual(read_json(tx_b.journal_path)["phase"], "completed")
                self.assertEqual(read_json(tx_b.registry_path)["revision"], before + 1)
            finally:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
                os.close(lock_fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
