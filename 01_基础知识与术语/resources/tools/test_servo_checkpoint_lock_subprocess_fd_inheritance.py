"""Linux/POSIX subprocess fd-inheritance tests for flock lifecycle."""
from __future__ import annotations

import fcntl
import os
import select
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


_CHILD_PROGRAM = r"""
import os
import sys

lock_fd = int(sys.argv[1])
expected_dev = int(sys.argv[2])
expected_ino = int(sys.argv[3])

try:
    st = os.fstat(lock_fd)
    retained = st.st_dev == expected_dev and st.st_ino == expected_ino
except OSError:
    retained = False

sys.stdout.buffer.write(b"1" if retained else b"0")
sys.stdout.buffer.flush()
sys.stdin.buffer.read(1)

if retained:
    os.close(lock_fd)
"""


class SubprocessFlockInheritanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("this test requires Linux/POSIX flock semantics")
        if not hasattr(os, "set_inheritable") or not hasattr(fcntl, "flock"):
            raise unittest.SkipTest("fd inheritance or flock APIs are unavailable")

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

    def _exercise(
        self,
        *,
        inheritable: bool,
        popen_options: dict[str, object],
        expected_child_reference: bool,
    ) -> None:
        with tempfile.TemporaryDirectory(prefix="servo-subprocess-flock-") as directory:
            lock_path = Path(directory) / "writer.lock"
            lock_fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
            parent_fd_open = True
            process: subprocess.Popen[bytes] | None = None
            try:
                identity = os.fstat(lock_fd)
                fcntl.flock(lock_fd, fcntl.LOCK_EX)
                os.set_inheritable(lock_fd, inheritable)
                self.assertEqual(os.get_inheritable(lock_fd), inheritable)

                process = subprocess.Popen(
                    [
                        sys.executable,
                        "-S",
                        "-c",
                        _CHILD_PROGRAM,
                        str(lock_fd),
                        str(identity.st_dev),
                        str(identity.st_ino),
                    ],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    **popen_options,
                )

                # pass_fds is implemented by making only the selected fd
                # inheritable in the child; the parent's descriptor flag stays put.
                self.assertEqual(
                    os.get_inheritable(lock_fd),
                    inheritable,
                    "Popen must not mutate the parent's fd inheritable flag",
                )

                readable, _, _ = select.select([process.stdout], [], [], 8.0)
                self.assertTrue(readable, "child did not report its post-exec fd state")
                self.assertEqual(
                    process.stdout.read(1),
                    b"1" if expected_child_reference else b"0",
                )

                # Close the parent's reference without issuing LOCK_UN.
                os.close(lock_fd)
                parent_fd_open = False
                acquired_while_child_alive = self._probe_exclusive_lock(lock_path)
                self.assertEqual(
                    acquired_while_child_alive,
                    not expected_child_reference,
                    "lock lifetime must follow the child's actual OFD reference",
                )

                process.stdin.write(b"x")
                process.stdin.flush()
                stdout_tail, stderr = process.communicate(timeout=8.0)
                self.assertEqual(process.returncode, 0, stderr.decode(errors="replace"))
                self.assertEqual(stdout_tail, b"")
                self.assertEqual(stderr, b"")
                self.assertTrue(
                    self._probe_exclusive_lock(lock_path),
                    "lock must be acquirable after subprocess closes/exits its reference",
                )
            finally:
                if process is not None and process.poll() is None:
                    try:
                        if process.stdin is not None:
                            process.stdin.write(b"x")
                            process.stdin.flush()
                    except (BrokenPipeError, OSError):
                        pass
                    process.kill()
                    process.communicate(timeout=3.0)
                if parent_fd_open:
                    os.close(lock_fd)

    def test_default_close_fds_closes_even_an_inheritable_lock_fd(self) -> None:
        # Omit close_fds to exercise Popen's documented POSIX default (True).
        self._exercise(
            inheritable=True,
            popen_options={},
            expected_child_reference=False,
        )

    def test_close_fds_false_obeys_inheritable_flag_true(self) -> None:
        self._exercise(
            inheritable=True,
            popen_options={"close_fds": False},
            expected_child_reference=True,
        )

    def test_close_fds_false_still_drops_noninheritable_lock_fd(self) -> None:
        self._exercise(
            inheritable=False,
            popen_options={"close_fds": False},
            expected_child_reference=False,
        )

    def test_pass_fds_preserves_noninheritable_lock_fd(self) -> None:
        with tempfile.TemporaryDirectory(prefix="servo-subprocess-flock-pass-fd-") as directory:
            # The common helper cannot express a dynamic pass_fds tuple until
            # the lock fd exists, so this case mirrors it with an explicit setup.
            lock_path = Path(directory) / "writer.lock"
            lock_fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
            parent_fd_open = True
            process: subprocess.Popen[bytes] | None = None
            try:
                identity = os.fstat(lock_fd)
                fcntl.flock(lock_fd, fcntl.LOCK_EX)
                os.set_inheritable(lock_fd, False)
                self.assertFalse(os.get_inheritable(lock_fd))

                process = subprocess.Popen(
                    [
                        sys.executable,
                        "-S",
                        "-c",
                        _CHILD_PROGRAM,
                        str(lock_fd),
                        str(identity.st_dev),
                        str(identity.st_ino),
                    ],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    pass_fds=(lock_fd,),
                )
                self.assertFalse(
                    os.get_inheritable(lock_fd),
                    "pass_fds must not leave the parent's fd inheritable",
                )
                readable, _, _ = select.select([process.stdout], [], [], 8.0)
                self.assertTrue(readable, "child did not report pass_fds descriptor state")
                self.assertEqual(process.stdout.read(1), b"1")

                os.close(lock_fd)
                parent_fd_open = False
                self.assertFalse(
                    self._probe_exclusive_lock(lock_path),
                    "pass_fds child must keep the OFD lock after parent close",
                )

                process.stdin.write(b"x")
                process.stdin.flush()
                stdout_tail, stderr = process.communicate(timeout=8.0)
                self.assertEqual(process.returncode, 0, stderr.decode(errors="replace"))
                self.assertEqual(stdout_tail, b"")
                self.assertEqual(stderr, b"")
                self.assertTrue(self._probe_exclusive_lock(lock_path))
            finally:
                if process is not None and process.poll() is None:
                    try:
                        if process.stdin is not None:
                            process.stdin.write(b"x")
                            process.stdin.flush()
                    except (BrokenPipeError, OSError):
                        pass
                    process.kill()
                    process.communicate(timeout=3.0)
                if parent_fd_open:
                    os.close(lock_fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
