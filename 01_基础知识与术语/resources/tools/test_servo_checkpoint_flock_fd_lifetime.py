import fcntl
import os
import select
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(
    sys.platform.startswith("linux") and hasattr(os, "fork") and hasattr(fcntl, "flock"),
    "requires Linux flock and fork semantics",
)
class AdvisoryFlockDescriptorLifetimeTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.path = Path(self.tempdir.name) / "checkpoint.bin"
        self.path.write_bytes(b"checkpoint-generation-56.351")

    def tearDown(self):
        self.tempdir.cleanup()

    def _open(self):
        return os.open(self.path, os.O_RDWR)

    def _assert_exclusive_lock_is_busy(self):
        probe = self._open()
        try:
            with self.assertRaises(BlockingIOError):
                fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
        finally:
            os.close(probe)

    def _assert_exclusive_lock_is_available(self):
        probe = self._open()
        try:
            fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(probe, fcntl.LOCK_UN)
        finally:
            os.close(probe)

    def test_dup_descriptor_keeps_lock_until_last_duplicate_closes(self):
        owner = self._open()
        fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
        duplicate = os.dup(owner)
        os.close(owner)
        try:
            self._assert_exclusive_lock_is_busy()
        finally:
            os.close(duplicate)
        self._assert_exclusive_lock_is_available()

    def test_independent_open_in_same_process_has_distinct_lock_description(self):
        first = self._open()
        second = self._open()
        try:
            fcntl.flock(first, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(BlockingIOError):
                fcntl.flock(second, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(first, fcntl.LOCK_UN)
            fcntl.flock(second, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(second, fcntl.LOCK_UN)
        finally:
            os.close(first)
            os.close(second)

    def test_fork_inherits_non_inheritable_descriptor_and_holds_lock_after_parent_close(self):
        owner = self._open()
        fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.assertFalse(os.get_inheritable(owner))
        ready_r, ready_w = os.pipe()
        release_r, release_w = os.pipe()
        child_pid = os.fork()
        if child_pid == 0:
            try:
                os.close(ready_r)
                os.close(release_w)
                os.write(ready_w, b"R")
                os.close(ready_w)
                token = os.read(release_r, 1)
                os.close(release_r)
                os.close(owner)
                os._exit(0 if token == b"X" else 17)
            except BaseException:
                os._exit(18)

        reaped = False
        try:
            os.close(ready_w)
            ready_w = -1
            os.close(release_r)
            release_r = -1
            readable, _, _ = select.select([ready_r], [], [], 5.0)
            self.assertTrue(readable, "forked child did not report inherited descriptor")
            self.assertEqual(os.read(ready_r, 1), b"R")

            os.close(owner)
            owner = -1
            self._assert_exclusive_lock_is_busy()

            os.write(release_w, b"X")
            os.close(release_w)
            release_w = -1
            waited_pid, status = os.waitpid(child_pid, 0)
            reaped = True
            self.assertEqual(waited_pid, child_pid)
            self.assertTrue(os.WIFEXITED(status), status)
            self.assertEqual(os.WEXITSTATUS(status), 0)
            self._assert_exclusive_lock_is_available()
        finally:
            for fd in (ready_r, ready_w, release_r, release_w, owner):
                if fd >= 0:
                    try:
                        os.close(fd)
                    except OSError:
                        pass
            if not reaped:
                try:
                    os.kill(child_pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                try:
                    os.waitpid(child_pid, 0)
                except ChildProcessError:
                    pass

    def test_exec_closes_non_inheritable_lock_descriptor(self):
        owner = self._open()
        fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.assertFalse(os.get_inheritable(owner))
        child_script = (
            "import errno, os, sys; fd=int(sys.argv[1]); "
            "\ntry: os.fstat(fd)\n"
            "except OSError as exc: print('CLOSED' if exc.errno == errno.EBADF else 'ERROR')\n"
            "else: print('OPEN')\n"
        )
        try:
            child = subprocess.run(
                [sys.executable, "-c", child_script, str(owner)],
                close_fds=False, capture_output=True, text=True, timeout=5,
            )
            self.assertEqual(child.returncode, 0, child.stderr)
            self.assertEqual(child.stdout.strip(), "CLOSED")
            self._assert_exclusive_lock_is_busy()
        finally:
            os.close(owner)
        self._assert_exclusive_lock_is_available()

    def test_owner_process_os_exit_releases_lock_when_no_descriptor_is_inherited(self):
        child_script = (
            "import fcntl, os, sys; fd=os.open(sys.argv[1], os.O_RDWR); "
            "fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB); "
            "print('LOCK_HELD', flush=True); os._exit(41)"
        )
        child = subprocess.Popen(
            [sys.executable, "-c", child_script, str(self.path)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self.assertEqual(child.stdout.readline().strip(), "LOCK_HELD")
        _, stderr = child.communicate(timeout=5)
        self.assertEqual(child.returncode, 41, stderr)
        self._assert_exclusive_lock_is_available()


if __name__ == "__main__":
    unittest.main(verbosity=2)
