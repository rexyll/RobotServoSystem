"""TPM NV recovery while a forked child retains its parent's flock open-file description.

Linux-only process and swtpm integration tests. They deliberately keep the
inherited lock fd open after the lock-owning parent is SIGKILLed, then release
the final reference and exercise the journal recovery gate.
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
    AmbiguousNotAdvanced,
    COUNTER_INDEX,
    INDEX_AUTH,
    NVWitnessTransaction,
    SwtpmNVSession,
    TOOLS,
    read_json,
)


class ForkInheritedFlockTPMRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import shutil

        if os.name != "posix" or not hasattr(os, "fork"):
            raise unittest.SkipTest("fork/flock integration tests require POSIX fork")
        missing = [tool for tool in TOOLS if shutil.which(tool) is None]
        if missing:
            message = f"TPM fork/flock recovery dependencies unavailable: {', '.join(missing)}"
            if os.environ.get("REQUIRE_SWTPM") == "1":
                raise RuntimeError(message)
            raise unittest.SkipTest(message)

    @staticmethod
    def _worker_code() -> str:
        return r"""
import fcntl
import json
import os
import signal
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
ready_path = Path(sys.argv[4])
parent_marker_path = Path(sys.argv[5])
increment_before_parent_kill = sys.argv[6] == "1"
work = Path.cwd()
env = os.environ.copy()
keeper_pid = None

def write_durable_json(path, value):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())

with lock_path.open("a+b") as lock_stream:
    lock_fd = lock_stream.fileno()
    fcntl.flock(lock_fd, fcntl.LOCK_EX)
    if os.get_inheritable(lock_fd):
        raise RuntimeError("test lock fd unexpectedly inheritable across exec")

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
            output = work / name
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

    client = TpmClient()
    tx = NVWitnessTransaction(txn_root, client)
    tx.prepare(operation_id)
    tx.mark_dispatching()

    keeper_pid = os.fork()
    if keeper_pid == 0:
        # FD_CLOEXEC/non-inheritable does not prevent fork inheritance.
        # Close the coordinator's pipes so the controller can observe the
        # parent SIGKILL without waiting for this intentionally retained fd.
        for std_fd in (0, 1, 2):
            try:
                os.close(std_fd)
            except OSError:
                pass
        write_durable_json(
            ready_path,
            {
                "keeper_pid": os.getpid(),
                "lock_fd_inheritable": os.get_inheritable(lock_fd),
            },
        )
        while True:
            signal.pause()

    try:
        deadline = time.monotonic() + 10.0
        while not ready_path.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        if not ready_path.exists():
            raise TimeoutError("fork keeper did not publish its ready marker")

        if increment_before_parent_kill:
            client.increment()

        write_durable_json(
            parent_marker_path,
            {
                "parent_pid": os.getpid(),
                "keeper_pid": keeper_pid,
                "lock_fd_inheritable": os.get_inheritable(lock_fd),
                "phase": (
                    "increment-succeeded"
                    if increment_before_parent_kill
                    else "dispatching-before-increment"
                ),
            },
        )
        os.kill(os.getpid(), signal.SIGKILL)
    except BaseException:
        if keeper_pid is not None:
            try:
                os.kill(keeper_pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        raise
"""

    def _run_parent_crash_worker(
        self,
        tpm: SwtpmNVSession,
        lock_path: Path,
        txn_root: Path,
        operation_id: str,
        ready_path: Path,
        parent_marker_path: Path,
        *,
        increment_before_parent_kill: bool,
    ) -> tuple[subprocess.CompletedProcess[str], dict[str, object]]:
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
                self._worker_code(),
                str(lock_path),
                str(txn_root),
                operation_id,
                str(ready_path),
                str(parent_marker_path),
                "1" if increment_before_parent_kill else "0",
            ],
            cwd=tpm.work,
            env=child_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            close_fds=True,
        )
        try:
            deadline = time.monotonic() + 30.0
            while not parent_marker_path.exists() and process.poll() is None:
                if time.monotonic() >= deadline:
                    raise TimeoutError("flock parent did not reach SIGKILL failpoint")
                time.sleep(0.02)
            stdout, stderr = process.communicate(timeout=5.0)
            completed = subprocess.CompletedProcess(
                args=process.args,
                returncode=process.returncode,
                stdout=stdout,
                stderr=stderr,
            )
            if not parent_marker_path.exists():
                raise RuntimeError(
                    f"parent exited without marker; rc={process.returncode}; stderr={stderr}"
                )
            marker = json.loads(parent_marker_path.read_text(encoding="utf-8"))
            return completed, marker
        except BaseException:
            if process.poll() is None:
                process.kill()
                process.communicate(timeout=5.0)
            if ready_path.exists():
                try:
                    keeper = json.loads(ready_path.read_text(encoding="utf-8"))["keeper_pid"]
                    os.kill(int(keeper), signal.SIGKILL)
                except (ProcessLookupError, KeyError, ValueError, json.JSONDecodeError):
                    pass
            raise

    def _assert_lock_blocked(self, lock_path: Path) -> None:
        probe_fd = os.open(lock_path, os.O_RDWR)
        try:
            with self.assertRaises(BlockingIOError):
                fcntl.flock(probe_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        finally:
            os.close(probe_fd)

    @staticmethod
    def _kill_keeper(keeper_pid: int) -> None:
        try:
            os.kill(keeper_pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    def _acquire_after_last_fork_reference_closes(self, lock_path: Path) -> int:
        fd = os.open(lock_path, os.O_RDWR)
        deadline = time.monotonic() + 15.0
        try:
            while time.monotonic() < deadline:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return fd
                except BlockingIOError:
                    time.sleep(0.02)
            self.fail("lock stayed busy after fork keeper SIGKILL")
        except BaseException:
            os.close(fd)
            raise
        raise AssertionError("unreachable")

    def test_parent_sigkill_keeps_lock_until_fork_child_exits_before_dispatch(self) -> None:
        with SwtpmNVSession() as tpm, tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tpm.define_counter()
            tpm.increment()
            before = tpm.read_counter(name="before-fork-holder-pre-dispatch.bin")
            lock_path = root / "shared-writer.lock"
            txn_root = root / "fork-holder-before-dispatch"
            ready = root / "keeper-ready.json"
            marker_path = root / "parent-killed.json"
            tx = NVWitnessTransaction(txn_root, tpm)

            completed, marker = self._run_parent_crash_worker(
                tpm, lock_path, txn_root, "op-fork-parent-killed-before-dispatch",
                ready, marker_path, increment_before_parent_kill=False,
            )
            keeper_pid = int(marker["keeper_pid"])
            try:
                self.assertEqual(completed.returncode, -signal.SIGKILL, completed.stderr)
                self.assertEqual(marker["phase"], "dispatching-before-increment")
                self.assertFalse(marker["lock_fd_inheritable"])
                ready_data = json.loads(ready.read_text(encoding="utf-8"))
                self.assertEqual(ready_data["keeper_pid"], keeper_pid)
                self.assertFalse(ready_data["lock_fd_inheritable"])
                self._assert_lock_blocked(lock_path)
                self.assertEqual(
                    tpm.read_counter(name="while-fork-holder-pre-dispatch.bin"),
                    before,
                )
                self.assertEqual(read_json(tx.journal_path)["phase"], "dispatching")
                self.assertEqual(read_json(tx.registry_path)["revision"], before)
            finally:
                self._kill_keeper(keeper_pid)

            lock_fd = self._acquire_after_last_fork_reference_closes(lock_path)
            try:
                with self.assertRaises(AmbiguousNotAdvanced):
                    tx.recover()
                self.assertEqual(
                    tpm.read_counter(name="after-fork-holder-pending-recovery.bin"),
                    before,
                )
                self.assertEqual(read_json(tx.journal_path)["phase"], "dispatching")
                self.assertEqual(read_json(tx.registry_path)["revision"], before)
            finally:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
                os.close(lock_fd)

    def test_parent_sigkill_after_increment_waits_for_fork_child_then_recovers_once(self) -> None:
        with SwtpmNVSession() as tpm, tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tpm.define_counter()
            tpm.increment()
            before = tpm.read_counter(name="before-fork-holder-post-increment.bin")
            lock_path = root / "shared-writer.lock"
            txn_root = root / "fork-holder-after-increment"
            ready = root / "keeper-ready.json"
            marker_path = root / "parent-killed.json"
            tx = NVWitnessTransaction(txn_root, tpm)

            completed, marker = self._run_parent_crash_worker(
                tpm, lock_path, txn_root, "op-fork-parent-killed-after-increment",
                ready, marker_path, increment_before_parent_kill=True,
            )
            keeper_pid = int(marker["keeper_pid"])
            try:
                self.assertEqual(completed.returncode, -signal.SIGKILL, completed.stderr)
                self.assertEqual(marker["phase"], "increment-succeeded")
                self.assertFalse(marker["lock_fd_inheritable"])
                ready_data = json.loads(ready.read_text(encoding="utf-8"))
                self.assertFalse(ready_data["lock_fd_inheritable"])
                self._assert_lock_blocked(lock_path)
                after_command = tpm.read_counter(
                    name="while-fork-holder-post-increment.bin"
                )
                self.assertEqual(after_command, before + 1)
                self.assertEqual(read_json(tx.journal_path)["phase"], "dispatching")
                self.assertEqual(read_json(tx.registry_path)["revision"], before)
            finally:
                self._kill_keeper(keeper_pid)

            lock_fd = self._acquire_after_last_fork_reference_closes(lock_path)
            try:
                registry = tx.recover()
                after_recovery = tpm.read_counter(
                    name="after-fork-holder-increment-recovery.bin"
                )
                self.assertEqual(after_recovery, before + 1)
                self.assertEqual(registry["revision"], before + 1)
                self.assertEqual(
                    registry["last_operation_id"],
                    "op-fork-parent-killed-after-increment",
                )
                self.assertEqual(read_json(tx.journal_path)["phase"], "completed")
            finally:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
                os.close(lock_fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
