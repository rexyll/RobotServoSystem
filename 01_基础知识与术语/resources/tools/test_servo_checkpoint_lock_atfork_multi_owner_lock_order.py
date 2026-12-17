from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path


def _safe_order_helper() -> int:
    lock_a = threading.Lock()
    lock_b = threading.Lock()
    allow_worker_b = threading.Event()
    worker_a_held = threading.Event()
    report_r, report_w = os.pipe()
    errors: list[BaseException] = []

    def before_a() -> None:
        # Normal code takes A then B. Signal the worker before waiting for A,
        # allowing it to finish A->B while B is still free.
        allow_worker_b.set()
        lock_a.acquire()

    def after_a() -> None:
        lock_a.release()

    def before_b() -> None:
        lock_b.acquire()

    def after_b() -> None:
        lock_b.release()

    # before callbacks execute in reverse registration order: A then B.
    # after callbacks execute in registration order: B then A (LIFO release).
    os.register_at_fork(before=before_b, after_in_parent=after_b, after_in_child=after_b)
    os.register_at_fork(before=before_a, after_in_parent=after_a, after_in_child=after_a)

    def normal_operation() -> None:
        try:
            with lock_a:
                worker_a_held.set()
                if not allow_worker_b.wait(10):
                    raise TimeoutError("fork callback did not release normal worker")
                with lock_b:
                    pass
        except BaseException as exc:
            errors.append(exc)

    worker = threading.Thread(target=normal_operation, name="normal-A-then-B")
    worker.start()
    if not worker_a_held.wait(10):
        raise TimeoutError("normal worker did not acquire lock A")

    pid = os.fork()
    if pid == 0:
        ok = lock_a.acquire(blocking=False)
        if ok:
            lock_a.release()
        ok_b = lock_b.acquire(blocking=False)
        if ok_b:
            lock_b.release()
        os.write(report_w, b"ok" if ok and ok_b else b"locked")
        os._exit(0)

    _, status = os.waitpid(pid, 0)
    worker.join(10)
    if worker.is_alive():
        raise TimeoutError("normal worker did not finish after fork")
    if errors:
        raise errors[0]
    if status != 0:
        raise RuntimeError(f"child status={status}")
    os.close(report_w)
    result = os.read(report_r, 100)
    os.close(report_r)
    if result != b"ok":
        raise AssertionError(f"child lock state after at-fork cleanup: {result!r}")
    print("PASS: reverse-registered before callbacks acquired A then B; after callbacks released B then A")
    return 0


def _wrong_order_helper() -> int:
    lock_a = threading.Lock()
    lock_b = threading.Lock()
    allow_worker_b = threading.Event()
    worker_a_held = threading.Event()

    def before_a() -> None:
        allow_worker_b.set()
        lock_a.acquire()

    def after_a() -> None:
        lock_a.release()

    def before_b() -> None:
        lock_b.acquire()
        allow_worker_b.set()

    def after_b() -> None:
        lock_b.release()

    # Wrong order: before callbacks acquire B then A while ordinary work uses A then B.
    os.register_at_fork(before=before_a, after_in_parent=after_a, after_in_child=after_a)
    os.register_at_fork(before=before_b, after_in_parent=after_b, after_in_child=after_b)

    def normal_operation() -> None:
        with lock_a:
            worker_a_held.set()
            allow_worker_b.wait(10)
            with lock_b:
                pass

    worker = threading.Thread(target=normal_operation, name="normal-A-then-B")
    worker.start()
    if not worker_a_held.wait(10):
        raise TimeoutError("normal worker did not acquire lock A")
    # before_b takes B and signals the worker, which then waits for B while
    # still holding A; before_a then waits for A: deterministic lock inversion.
    os.fork()
    raise AssertionError("wrong lock registration order unexpectedly returned from fork")


class AtForkOwnerLockOrderTests(unittest.TestCase):
    def _run_helper(self, mode: str) -> str:
        with tempfile.TemporaryDirectory(prefix=f"servo-atfork-lock-order-{mode}-") as directory:
            return subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--helper", mode],
                capture_output=True,
                text=True,
                timeout=10,
                check=True,
            ).stdout

    def test_reverse_registration_matches_normal_a_then_b_lock_order(self) -> None:
        if not sys.platform.startswith("linux"):
            self.skipTest("requires Linux os.fork and threading locks")
        self.assertIn("acquired A then B", self._run_helper("safe"))

    def test_inverted_registration_order_deadlocks_and_is_detected_by_timeout(self) -> None:
        if not sys.platform.startswith("linux"):
            self.skipTest("requires Linux os.fork and threading locks")
        with tempfile.TemporaryDirectory(prefix="servo-atfork-lock-order-wrong-") as directory:
            with self.assertRaises(subprocess.TimeoutExpired):
                subprocess.run(
                    [sys.executable, str(Path(__file__).resolve()), "--helper", "wrong"],
                    capture_output=True,
                    text=True,
                    timeout=1.5,
                    check=False,
                )


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--helper":
        raise SystemExit(_safe_order_helper() if sys.argv[2] == "safe" else _wrong_order_helper())
    unittest.main(verbosity=2)
