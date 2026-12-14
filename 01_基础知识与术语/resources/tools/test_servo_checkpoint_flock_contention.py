import fcntl
import os
import select
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path


CHILD = r'''import fcntl, os, sys, time
path, mode = sys.argv[1], sys.argv[2]
fd = os.open(path, os.O_RDWR)
print("WAITING", flush=True)
time.sleep(0.05)
fcntl.flock(fd, fcntl.LOCK_SH if mode == "SH" else fcntl.LOCK_EX)
print("ACQUIRED", flush=True)
sys.stdin.readline()
os.close(fd)
'''


@unittest.skipUnless(
    sys.platform.startswith("linux") and hasattr(fcntl, "flock") and Path("/proc/locks").exists(),
    "requires Linux flock and /proc/locks",
)
class FlockConcurrentReaderPublisherTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        self.path = self.root / "checkpoint.bin"
        self.path.write_bytes(b"checkpoint-concurrency-56.352")
        self.children = []

    def tearDown(self):
        for child in self.children:
            if child.poll() is None:
                child.kill()
                try:
                    child.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    pass
            for stream in (child.stdin, child.stdout, child.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
        self.tempdir.cleanup()

    def _spawn(self, path, mode):
        proc = subprocess.Popen(
            [sys.executable, "-u", "-c", CHILD, str(path), mode],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
            close_fds=True,
        )
        self.children.append(proc)
        return proc

    def _line(self, proc, timeout=5):
        deadline = time.monotonic() + timeout
        data = bytearray()
        fd = proc.stdout.fileno()
        while time.monotonic() < deadline:
            readable, _, _ = select.select(
                [fd], [], [], max(0.0, deadline - time.monotonic())
            )
            self.assertTrue(
                readable, f"timeout waiting for pid={proc.pid}; rc={proc.poll()}"
            )
            chunk = os.read(fd, 1)
            self.assertTrue(
                chunk, f"unexpected EOF from pid={proc.pid}; rc={proc.poll()}"
            )
            if chunk == b"\n":
                return data.decode("utf-8").strip()
            data.extend(chunk)
        self.fail(f"timeout waiting for line from pid={proc.pid}")

    def _start_and_waiting(self, path, mode):
        proc = self._spawn(path, mode)
        self.assertEqual(self._line(proc), "WAITING")
        return proc

    def _acquired(self, proc):
        self.assertEqual(self._line(proc), "ACQUIRED")

    def _release(self, proc):
        if proc.poll() is None:
            proc.stdin.write(b"release\n")
            proc.stdin.flush()
            proc.wait(timeout=5)
        error = proc.stderr.read().decode("utf-8", errors="replace")
        self.assertEqual(proc.returncode, 0, error)

    def _try_lock(self, mode):
        fd = os.open(self.path, os.O_RDWR)
        try:
            operation = fcntl.LOCK_EX if mode == "EX" else fcntl.LOCK_SH
            try:
                fcntl.flock(fd, operation | fcntl.LOCK_NB)
            except BlockingIOError:
                return False
            else:
                fcntl.flock(fd, fcntl.LOCK_UN)
                return True
        finally:
            os.close(fd)

    def _wait_kernel_blocked(self, pid, mode, timeout=0.75):
        deadline = time.monotonic() + timeout
        wanted = "WRITE" if mode == "EX" else "READ"
        while time.monotonic() < deadline:
            try:
                lines = Path("/proc/locks").read_text(encoding="ascii").splitlines()
            except OSError as exc:
                self.fail(f"cannot inspect /proc/locks to confirm waiter queued: {exc}")
            for line in lines:
                fields = line.replace("->", " ").split()
                if (
                    len(fields) >= 5
                    and fields[1:4] == ["FLOCK", "ADVISORY", wanted]
                    and fields[4] == str(pid)
                    and "->" in line
                ):
                    return
            time.sleep(0.01)
        self.fail(f"pid {pid} did not appear as blocked FLOCK {wanted} in /proc/locks")

    def _next_acquirer(self, procs, timeout=5):
        deadline = time.monotonic() + timeout
        by_fd = {p.stdout.fileno(): p for p in procs}
        while time.monotonic() < deadline:
            remaining = max(0.0, deadline - time.monotonic())
            readable, _, _ = select.select(list(by_fd), [], [], remaining)
            if not readable:
                break
            for fd in readable:
                proc = by_fd[fd]
                line = self._line(proc, timeout=remaining)
                self.assertEqual(
                    line, "ACQUIRED", f"unexpected line from {proc.pid}: {line!r}"
                )
                return proc
        self.fail("no queued lock requester acquired within timeout")

    def test_multiple_shared_readers_coexist_and_writer_waits_for_last_release(self):
        readers = []
        for _ in range(3):
            reader = self._start_and_waiting(self.path, "SH")
            self._acquired(reader)
            readers.append(reader)
        self.assertFalse(
            self._try_lock("EX"), "exclusive probe must conflict with active readers"
        )

        writer = self._start_and_waiting(self.path, "EX")
        self._wait_kernel_blocked(writer.pid, "EX")
        for index, reader in enumerate(readers):
            self._release(reader)
            if index < len(readers) - 1:
                self.assertFalse(
                    self._try_lock("EX"),
                    "publisher must wait until final shared reader releases",
                )
        self._acquired(writer)
        self._release(writer)
        self.assertTrue(
            self._try_lock("EX"), "exclusive lock should be available after writer release"
        )

    def test_late_reader_and_queued_writer_order_is_observed_without_fairness_assertion(self):
        observations = []
        for round_index in range(5):
            path = self.root / f"round-{round_index}.bin"
            path.write_bytes(b"round")
            first_reader = self._start_and_waiting(path, "SH")
            self._acquired(first_reader)
            writer = self._start_and_waiting(path, "EX")
            self._wait_kernel_blocked(writer.pid, "EX")
            late_reader = self._start_and_waiting(path, "SH")
            # Record the actual order; do not assert FIFO or a starvation bound.
            time.sleep(0.05)
            self._release(first_reader)
            first = self._next_acquirer([writer, late_reader])
            order = ["writer" if first is writer else "late_reader"]
            self._release(first)
            second = self._next_acquirer([writer, late_reader])
            order.append("writer" if second is writer else "late_reader")
            self._release(second)
            self.assertEqual(set(order), {"writer", "late_reader"})
            observations.append(">".join(order))
        print("observed_waiter_order_rounds=" + ",".join(observations), flush=True)

    def test_killing_blocked_writer_does_not_poison_reader_progress(self):
        reader_a = self._start_and_waiting(self.path, "SH")
        self._acquired(reader_a)
        writer = self._start_and_waiting(self.path, "EX")
        self._wait_kernel_blocked(writer.pid, "EX")
        writer.kill()
        writer.wait(timeout=5)
        self.assertEqual(writer.returncode, -signal.SIGKILL)

        reader_b = self._start_and_waiting(self.path, "SH")
        self._acquired(reader_b)
        self._release(reader_a)
        self._release(reader_b)
        self.assertTrue(
            self._try_lock("EX"),
            "lock should be reusable after queued writer is killed and readers exit",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
