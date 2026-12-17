from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path


def _state_of_fd(fd: int) -> bytes:
    try:
        os.fstat(fd)
        return b"open"
    except OSError:
        return b"closed"


def _unsafe_helper(directory: str) -> int:
    root = Path(directory)
    original = root / "original"
    replacement = root / "replacement"
    original.write_bytes(b"old")
    replacement.write_bytes(b"new-resource")
    owner = {"fd": os.open(original, os.O_RDONLY)}
    old_fd = owner["fd"]
    report_r, report_w = os.pipe()
    replacement_ref: dict[str, int] = {}
    replacement_ready = threading.Event()
    fork_finished = threading.Event()
    errors: list[BaseException] = []

    def stale_after_child() -> None:
        os.close(owner["fd"])

    os.register_at_fork(after_in_child=stale_after_child)

    def mutate() -> None:
        try:
            os.close(owner["fd"])
            replacement_fd = os.open(replacement, os.O_RDONLY)
            if replacement_fd != old_fd:
                raise AssertionError(f"expected fd reuse {old_fd}, got {replacement_fd}")
            replacement_ref["fd"] = replacement_fd
            # Pause after fd reuse but before publishing the new owner state.
            replacement_ready.set()
            if not fork_finished.wait(10):
                raise TimeoutError("fork did not finish")
            owner["fd"] = replacement_fd
        except BaseException as exc:
            errors.append(exc)
            replacement_ready.set()
            fork_finished.set()

    mutator = threading.Thread(target=mutate, name="fd-mutator")
    mutator.start()
    if not replacement_ready.wait(10):
        raise TimeoutError("replacement was not opened")

    # os.fork is deliberately called by the main thread; another thread is
    # paused in the owner transition to expose the stale-integer window.
    pid = os.fork()
    if pid == 0:
        state = _state_of_fd(replacement_ref["fd"])
        os.write(report_w, state)
        os._exit(0)
    _, status = os.waitpid(pid, 0)
    fork_finished.set()
    mutator.join(10)
    if mutator.is_alive():
        raise TimeoutError("mutator did not finish")
    if errors:
        raise errors[0]
    if status != 0:
        raise RuntimeError(f"child status={status}")

    os.close(report_w)
    child_state = os.read(report_r, 100)
    os.close(report_r)
    replacement_fd = replacement_ref["fd"]
    parent_state = _state_of_fd(replacement_fd)
    if child_state != b"closed" or parent_state != b"open":
        raise AssertionError(f"unsafe scenario: child={child_state}, parent={parent_state}")
    os.close(replacement_fd)
    print("PASS: unsynchronized main-thread fork observed stale fd transition and closed child replacement")
    return 0


def _safe_helper(directory: str) -> int:
    root = Path(directory)
    original = root / "original"
    replacement = root / "replacement"
    original.write_bytes(b"old")
    replacement.write_bytes(b"new-resource")
    owner = {"fd": os.open(original, os.O_RDONLY)}
    old_fd = owner["fd"]
    report_r, report_w = os.pipe()
    owner_lock = threading.Lock()
    replacement_ready = threading.Event()
    allow_publish = threading.Event()
    before_fork_entered = threading.Event()
    errors: list[BaseException] = []

    def before_fork() -> None:
        before_fork_entered.set()
        owner_lock.acquire()

    def after_parent() -> None:
        owner_lock.release()

    def after_child() -> None:
        try:
            fd = owner["fd"]
            owner["fd"] = -1
            if fd >= 0:
                os.close(fd)
        finally:
            owner_lock.release()

    os.register_at_fork(before=before_fork, after_in_parent=after_parent, after_in_child=after_child)

    replacement_ref: dict[str, int] = {}

    def mutate_under_owner_lock() -> None:
        try:
            with owner_lock:
                old = owner["fd"]
                owner["fd"] = -1
                os.close(old)
                replacement_fd = os.open(replacement, os.O_RDONLY)
                if replacement_fd != old_fd:
                    raise AssertionError(f"expected fd reuse {old_fd}, got {replacement_fd}")
                replacement_ref["fd"] = replacement_fd
                replacement_ready.set()
                if not allow_publish.wait(10):
                    raise TimeoutError("test did not release mutation")
                owner["fd"] = replacement_fd
        except BaseException as exc:
            errors.append(exc)
            replacement_ready.set()
            allow_publish.set()

    def release_mutation_after_before_callback() -> None:
        if not before_fork_entered.wait(10):
            errors.append(TimeoutError("at-fork before callback did not run"))
            allow_publish.set()
            return
        allow_publish.set()

    mutator = threading.Thread(target=mutate_under_owner_lock, name="fd-owner-mutator")
    coordinator = threading.Thread(target=release_mutation_after_before_callback, name="fork-coordinator")
    mutator.start()
    if not replacement_ready.wait(10):
        raise TimeoutError("mutation did not prepare replacement")
    coordinator.start()

    # The main thread executes fork. before_fork signals the coordinator and
    # waits for the owner lock; the mutator then publishes a consistent fd.
    pid = os.fork()
    if pid == 0:
        state = _state_of_fd(replacement_ref["fd"])
        os.write(report_w, state)
        os._exit(0)
    _, status = os.waitpid(pid, 0)
    mutator.join(10)
    coordinator.join(10)
    if mutator.is_alive() or coordinator.is_alive():
        raise TimeoutError("safe threaded owner transition did not finish")
    if errors:
        raise errors[0]
    if status != 0:
        raise RuntimeError(f"child status={status}")

    os.close(report_w)
    child_state = os.read(report_r, 100)
    os.close(report_r)\n    replacement_fd = replacement_ref["fd"]
    parent_state = _state_of_fd(replacement_fd)
    if child_state != b"closed" or parent_state != b"open":
        raise AssertionError(f"safe scenario: child={child_state}, parent={parent_state}")
    os.close(replacement_fd)
    print("PASS: at-fork lock serialized owner update; child closed current owned fd; parent retained fd")
    return 0


class ThreadedAtForkFdRaceTests(unittest.TestCase):
    def _run_helper(self, mode: str) -> str:
        with tempfile.TemporaryDirectory(prefix=f"servo-atfork-threaded-{mode}-") as directory:
            result = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--helper", mode, directory],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
        self.assertEqual(result.returncode, 0, f"stdout={result.stdout}\nstderr={result.stderr}")
        return result.stdout

    def test_unsynchronized_fork_can_observe_stale_fd_transition_self) -> None:
        if not sys.platform.startswith("linux"):
            self.skipTest("requires Linux os.fork and lowest-available fd reuse")
        self.assertIn("observed stale fd transition and closed child replacement", self._run_helper("unsafe"))

    def test_atfork_lock_serializes_owner_fd_transition(self) -> None:
        if not sys.platform.startswith("linux"):
            self.skipTest("requires Linux os.fork and lowest-available fd reuse")
        self.assertIn("child closed current owned fd", self._run_helper(safe"))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--helper":
        raise SystemExit(_unsafe_helper(sys.argv[3]) if sys.argv[2] == "unsafe" else _safe_helper(sys.argv[3]))
    unittest.main(verbosity=2)
