"""Linux fork+exec tests for flock descriptor lifetime and FD_CLOEXEC."""
from __future__ import annotations

import fcntl
import os
import select
import signal
import sys
import tempfile
import time
import unittest
from pathlib import Path


_CHILD_PROGRAM = r"""
import os
import sys

lock_fd = int(sys.argv[1])
status_fd = int(sys.argv[2])
release_fd = int(sys.argv[3])
expected_dev = int(sys.argv[4])
expected_ino = int(sys.argv[5])

try:
    stat_result = os.fstat(lock_fd)
    retained_lock_fd = (
        stat_result.st_dev == expected_dev
        and stat_result.st_ino == expected_ino
    )
except OSError:
    retained_lock_fd = False

os.write(status_fd, b"1" if retained_lock_fd else b"0")
os.read(release_fd, 1)
if retained_lock_fd:
    os.close(lock_fd)
os._exit(0)
"""


class ForkExecCloexecFlockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if os.name != "posix" or not hasattr(os, "fork"):
            raise unittest.SkipTest("fork/exec/flock lifecycle test requires POSIX fork")
        if not hasattr(fcntl, "FD_CLOEXEC"):
            raise unittest.SkipTest("FD_CLOEXEC is unavailable on this platform")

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

    @staticmethod
    def _wait_for_child(pid: int, timeout: float = 8.0) -> int:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            waited, status = os.waitpid(pid, os.WNOHANG)
            if waited == pid:
                return status
            time.sleep(0.01)
        raise TimeoutError(f"exec child {pid} did not exit within {timeout}s")

    def _exercise_exec_inheritance(self, lock_fd_inheritable: bool) -> None:
        with tempfile.TemporaryDirectory(prefix="servo-flock-fork-exec-") as directory:
            root = Path(directory)
            lock_path = root / "shared.lock"
            lock_fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
            original_fd_open = True
            status_read, status_write = os.pipe()
            release_read, release_write = os.pipe()
            pid: int | None = None

            try:
                identity = os.fstat(lock_fd)
                fcntl.flock(lock_fd, fcntl.LOCK_EX)
                os.set_inheritable(lock_fd, lock_fd_inheritable)
                descriptor_flags = fcntl.fcntl(lock_fd, fcntl.F_GETFD)
                self.assertEqual(
                    bool(descriptor_flags & fcntl.FD_CLOEXEC),
                    not lock_fd_inheritable,
                )
                self.assertEqual(os.get_inheritable(lock_fd), lock_fd_inheritable)

                pid = os.fork()
                if pid == 0:
                    try:
                        os.close(status_read)
                        os.close(release_write)
                        # Keep only the two control descriptors across exec.
                        os.set_inheritable(status_write, True)
                        os.set_inheritable(release_read, True)
                        os.execv(
                            sys.executable,
                            [
                                sys.executable,
                                "-S",
                                "-c",
                                _CHILD_PROGRAM,
                                str(lock_fd),
                                str(status_write),
                                str(release_read),
                                str(identity.st_dev),
                                str(identity.st_ino),
                            ],
                        )
                    except BaseException:
                        os._exit(127)

                os.close(status_write)
                status_write = -1
                os.close(release_read)
                release_read = -1

                readable, _, _ = select.select([status_read], [], [], 8.0)
                self.assertTrue(readable, "exec child did not report its lock-fd state")
                child_state = os.read(status_read, 1)
                self.assertEqual(
                    child_state,
                    b"1" if lock_fd_inheritable else b"0",
                    "the exec'd process must report whether it still references the lock inode",
                )
                os.close(status_read)
                status_read = -1
                os.kill(pid, 0)

                # Closing the parent's descriptor is deliberately not LOCK_UN.
                # The lock survives only if the exec'd child retained the OFD.
                os.close(lock_fd)
                original_fd_open = False

                acquired_while_child_alive = self._probe_exclusive_lock(lock_path)
                self.assertEqual(
                    acquired_while_child_alive,
                    not lock_fd_inheritable,
                    "FD_CLOEXEC should drop the child's reference; an inheritable fd should retain it",
                )

                os.write(release_write, b"x")
                os.close(release_write)
                release_write = -1
                child_status = self._wait_for_child(pid)
                pid = None
                self.assertTrue(os.WIFEXITED(child_status))
                self.assertEqual(os.WEXITSTATUS(child_status), 0)
                self.assertTrue(
                    self._probe_exclusive_lock(lock_path),
                    "lock must be acquirable after the exec'd child exits/closes its reference",
                )
            finally:
                if pid is not None:
                    if release_write >= 0:
                        try:
                            os.write(release_write, b"x")
                        except OSError:
                            pass
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    try:
                        os.waitpid(pid, 0)
                    except ChildProcessError:
                        pass
                for fd in (status_read, status_write, release_read, release_write):
                    if fd >= 0:
                        try:
                            os.close(fd)
                        except OSError:
                            pass
                if original_fd_open:
                    os.close(lock_fd)

    def test_exec_cloexec_drops_forked_child_lock_reference(self) -> None:
        self._exercise_exec_inheritance(lock_fd_inheritable=False)

    def test_exec_inheritable_fd_keeps_flock_until_child_closes(self) -> None:
        self._exercise_exec_inheritance(lock_fd_inheritable=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
