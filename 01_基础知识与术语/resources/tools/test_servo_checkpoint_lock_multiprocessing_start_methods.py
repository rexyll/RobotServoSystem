"""Linux multiprocessing start-method tests for flock OFD inheritance."""
from __future__ import annotations

import fcntl
import multiprocessing as mp
import os
import sys
import tempfile
import unittest
from pathlib import Path


def _multiprocessing_lock_probe(
    lock_fd: int,
    expected_dev: int,
    expected_ino: int,
    control: object,
) -> None:
    try:
        st = os.fstat(lock_fd)
        retained = st.st_dev == expected_dev and st.st_ino == expected_ino
    except OSError:
        retained = False

    control.send(retained)
    control.recv()
    if retained:
        os.close(lock_fd)
    control.close()


class MultiprocessingFlockStartMethodTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("this test requires Linux multiprocessing and flock")
        if not hasattr(fcntl, "flock"):
            raise unittest.SkipTest("flock is unavailable")
        methods = mp.get_all_start_methods()
        for required in ("fork", "spawn", "forkserver"):
            if required not in methods:
                raise unittest.SkipTest(f"multiprocessing start method {required!r} unavailable")

    @staticmethod
    def _probe_exclusive_lock(path: Path) -> bool:
        probe_fd = os.open(path, os.O_RDWR)
        try:
            try:
                fcntl.flock(probe_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return False
            else:
                fcntl.flock(probe_fd, fcntl.LOCK_UN)
                return True
        finally:
            os.close(probe_fd)

    def _exercise(self, method: str, expected_child_reference: bool) -> None:
        context = mp.get_context(method)
        with tempfile.TemporaryDirectory(prefix=f"servo-mp-flock-{method}-") as directory:
            lock_path = Path(directory) / "shared.lock"
            lock_fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
            parent_fd_open = True
            parent_control, child_control = context.Pipe(duplex=True)
            process: mp.Process | None = None
            try:
                identity = os.fstat(lock_fd)
                fcntl.flock(lock_fd, fcntl.LOCK_EX)
                # PEP 446 default is deliberately kept: fork ignores CLOEXEC,
                # while spawn/forkserver should not inherit this unrelated fd.
                os.set_inheritable(lock_fd, False)
                self.assertFalse(os.get_inheritable(lock_fd))

                process = context.Process(
                    target=_multiprocessing_lock_probe,
                    args=(
                        lock_fd,
                        identity.st_dev,
                        identity.st_ino,
                        child_control,
                    ),
                )
                process.start()
                child_control.close()

                self.assertTrue(
                    parent_control.poll(10.0),
                    f"{method} child did not report inherited fd identity",
                )
                child_retained = parent_control.recv()
                self.assertEqual(
                    child_retained,
                    expected_child_reference,
                    f"unexpected lock fd inheritance for multiprocessing {method}",
                )

                os.close(lock_fd)
                parent_fd_open = False
                acquired_while_child_alive = self._probe_exclusive_lock(lock_path)
                self.assertEqual(
                    acquired_while_child_alive,
                    not expected_child_reference,
                    f"unexpected flock state while {method} child remains alive",
                )

                parent_control.send("release")
                process.join(timeout=10.0)
                self.assertFalse(process.is_alive(), f"{method} child did not exit")
                self.assertEqual(process.exitcode, 0)
                self.assertTrue(
                    self._probe_exclusive_lock(lock_path),
                    f"flock must be acquirable after {method} child exits",
                )
            finally:
                if process is not None and process.is_alive():
                    try:
                        parent_control.send("release")
                    except (BrokenPipeError, EOFError, OSError):
                        pass
                    process.terminate()
                    process.join(timeout=3.0)
                try:
                    parent_control.close()
                except OSError:
                    pass
                try:
                    child_control.close()
                except OSError:
                    pass
                if parent_fd_open:
                    os.close(lock_fd)

    def test_fork_context_inherits_noninheritable_flock_fd(self) -> None:
        self._exercise("fork", expected_child_reference=True)

    def test_spawn_context_does_not_inherit_unrelated_flock_fd(self) -> None:
        self._exercise("spawn", expected_child_reference=False)

    def test_forkserver_context_does_not_inherit_unrelated_flock_fd(self) -> None:
        self._exercise("forkserver", expected_child_reference=False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
