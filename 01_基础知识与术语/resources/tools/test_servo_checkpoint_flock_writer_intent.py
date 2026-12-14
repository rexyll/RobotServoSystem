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

FLOCK_CHILD = r'''import fcntl, os, sys
path, mode = sys.argv[1], sys.argv[2]
fd = os.open(path, os.O_RDWR)
print("REQUEST", flush=True)
fcntl.flock(fd, fcntl.LOCK_SH if mode == "SH" else fcntl.LOCK_EX)
print("ACQUIRED", flush=True)
sys.stdin.readline()
os.close(fd)
print("RELEASED", flush=True)
'''

GATE_CHILD = r'''import fcntl, os, sys
role, gate_path, data_path = sys.argv[1:]
gate_fd = os.open(gate_path, os.O_RDWR)
data_fd = os.open(data_path, os.O_RDWR)
print("REQUEST", flush=True)
fcntl.flock(gate_fd, fcntl.LOCK_SH if role == "reader" else fcntl.LOCK_EX)
print("GATE", flush=True)
fcntl.flock(data_fd, fcntl.LOCK_SH if role == "reader" else fcntl.LOCK_EX)
print("DATA", flush=True)
if role == "reader":
    fcntl.flock(gate_fd, fcntl.LOCK_UN)
    os.close(gate_fd)
print("ADMITTED", flush=True)
sys.stdin.readline()
os.close(data_fd)
if role == "writer":
    fcntl.flock(gate_fd, fcntl.LOCK_UN)
    os.close(gate_fd)
print("DONE", flush=True)
'''


@unittest.skipUnless(
    sys.platform.startswith("linux") and Path("/proc/locks").exists() and hasattr(fcntl, "flock"),
    "requires Linux flock and /proc/locks",
)
class FlockWriterIntentTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        self.processes = []
        self.buffers = {}

    def tearDown(self):
        for proc in self.processes:
            if proc.poll() is None:
                proc.kill()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    pass
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
        self.tempdir.cleanup()

    def _spawn(self, args):
        proc = subprocess.Popen(
            [sys.executable, "-u", "-c", args[0], *args[1:]],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
            close_fds=True,
        )
        self.processes.append(proc)
        self.buffers[proc.pid] = bytearray()
        return proc

    def _start_data(self, path, mode):
        proc = self._spawn((FLOCK_CHILD, str(path), mode))
        self.assertEqual(self._read_line(proc, 5), "REQUEST")
        return proc

    def _start_gate(self, role, gate, data):
        proc = self._spawn((GATE_CHILD, role, str(gate), str(data)))
        self.assertEqual(self._read_line(proc, 5), "REQUEST")
        return proc

    def _read_line(self, proc, timeout):
        buf = self.buffers[proc.pid]
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            newline = buf.find(b"\n")
            if newline >= 0:
                line = bytes(buf[:newline])
                del buf[:newline + 1]
                return line.decode("utf-8", errors="replace").strip()
            fd = proc.stdout.fileno()
            readable, _, _ = select.select([fd], [], [], max(0.0, deadline - time.monotonic()))
            if not readable:
                return None
            chunk = os.read(fd, 4096)
            if not chunk:
                return None
            buf.extend(chunk)
        return None

    def _expect_line(self, proc, expected, timeout=5):
        actual = self._read_line(proc, timeout)
        self.assertEqual(actual, expected, f"pid={proc.pid}, rc={proc.poll()}, expected={expected}, actual={actual}")

    def _inode_key(self, path):
        st = path.stat()
        return f"{os.major(st.st_dev):02x}:{os.minor(st.st_dev):02x}:{st.st_ino}"

    def _is_blocked(self, proc, mode, path):
        key = self._inode_key(path)
        try:
            lines = Path("/proc/locks").read_text(encoding="ascii").splitlines()
        except OSError:
            return False
        for line in lines:
            fields = line.split()
            blocked = "->" in fields
            fields = [field for field in fields if field != "->"]
            if (
                blocked
                and len(fields) >= 6
                and fields[1:4] == ["FLOCK", "ADVISORY", mode]
                and fields[4] == str(proc.pid)
                and fields[5] == key
            ):
                return True
        return False

    def _wait_blocked(self, proc, mode, path, timeout=3):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self._is_blocked(proc, mode, path):
                return
            time.sleep(0.01)
        self.fail(f"pid={proc.pid} was not observed as blocked FLOCK {mode} on {path}")

    def _release(self, proc):
        if proc.poll() is None:
            proc.stdin.write(b"release\n")
            proc.stdin.flush()
            proc.wait(timeout=5)
        stderr = proc.stderr.read().decode("utf-8", errors="replace")
        self.assertEqual(proc.returncode, 0, stderr)

    def _release_many(self, procs):
        for proc in procs:
            self._release(proc)

    def _try_exclusive(self, path):
        fd = os.open(path, os.O_RDWR)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return False
            else:
                fcntl.flock(fd, fcntl.LOCK_UN)
                return True
        finally:
            os.close(fd)

    def _next_acquired(self, waiters, timeout=8):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            pending = [p for p in waiters if p.poll() is None]
            if not pending:
                break
            fds = [p.stdout.fileno() for p in pending]
            readable, _, _ = select.select(fds, [], [], max(0.0, deadline - time.monotonic()))
            if not readable:
                break
            for proc in pending:
                if proc.stdout.fileno() in readable:
                    line = self._read_line(proc, 0.2)
                    if line is not None:
                        self.assertEqual(line, "ACQUIRED", f"unexpected line from pid={proc.pid}: {line}")
                        return proc
        self.fail("no queued reader or writer acquired the lock before timeout")

    def test_continuous_late_reader_arrivals_and_writer_wait_are_measured(self):
        data = self.root / "checkpoint.bin"
        data.write_bytes(b"generation")
        initial = self._start_data(data, "SH")
        self._expect_line(initial, "ACQUIRED")
        writer = self._start_data(data, "EX")
        self._wait_blocked(writer, "WRITE", data)
        writer_queued_at = time.monotonic()

        early = []
        pending = []
        arrivals = 8
        for index in range(arrivals):
            reader = self._start_data(data, "SH")
            line = self._read_line(reader, 0.12)
            if line == "ACQUIRED":
                early.append(reader)
            else:
                self._wait_blocked(reader, "READ", data)
                pending.append(reader)
            time.sleep(0.05)

        # Readers admitted while the original reader is still active are held
        # until the initial reader is released, then all observations are drained.
        self._release(initial)
        for reader in early:
            self._release(reader)

        waiters = [writer, *pending]
        order = []
        writer_queue_to_acquire_ms = None
        while waiters:
            proc = self._next_acquired(waiters)
            now = time.monotonic()
            role = "publisher" if proc is writer else f"reader-{proc.pid}"
            order.append(role)
            if proc is writer:
                writer_queue_to_acquire_ms = round((now - writer_queued_at) * 1000.0, 2)
            self._release(proc)
            waiters.remove(proc)

        self.assertEqual(len(order), len(pending) + 1)
        self.assertIn("publisher", order)
        early_count = len(early)
        print(
            "late_reader_pressure="
            + f"arrivals:{arrivals},admitted_before_initial_release:{early_count},"
            + "queued_reader_count:" + str(len(pending))
            + ",publisher_queue_to_acquire_ms:" + str(writer_queue_to_acquire_ms)
            + ",drain_order:" + ">".join(order),
            flush=True,
        )
        # Do not assert a particular barging rate or FIFO order; report actual observation.

    def test_writer_intent_gate_closes_reader_admission_while_writer_waits(self):
        gate = self.root / "intent.lock"
        data = self.root / "checkpoint.bin"
        gate.write_bytes(b"gate")
        data.write_bytes(b"data")

        initial_reader = self._start_gate("reader", gate, data)
        self._expect_line(initial_reader, "GATE")
        self._expect_line(initial_reader, "DATA")
        self._expect_line(initial_reader, "ADMITTED")

        writer = self._start_gate("writer", gate, data)
        self._expect_line(writer, "GATE")
        self._wait_blocked(writer, "WRITE", data)

        late_readers = [self._start_gate("reader", gate, data) for _ in range(5)]
        for reader in late_readers:
            self._wait_blocked(reader, "READ", gate)

        self._release(initial_reader)
        self._expect_line(writer, "DATA")
        self._expect_line(writer, "ADMITTED")

        # Writer keeps the exclusive intent gate for its full data-lock hold.
        for reader in late_readers:
            self._wait_blocked(reader, "READ", gate)
            self.assertIsNone(self._read_line(reader, 0.05), "late reader must not enter while writer owns intent gate")

        self._release(writer)
        for reader in late_readers:
            self._expect_line(reader, "GATE")
            self._expect_line(reader, "DATA")
            self._expect_line(reader, "ADMITTED")
        self._release_many(late_readers)

    def test_killed_writer_releases_intent_gate_and_allows_reader_admission(self):
        gate = self.root / "intent-crash.lock"
        data = self.root / "checkpoint-crash.bin"
        gate.write_bytes(b"gate")
        data.write_bytes(b"data")

        initial_reader = self._start_gate("reader", gate, data)
        self._expect_line(initial_reader, "GATE")
        self._expect_line(initial_reader, "DATA")
        self._expect_line(initial_reader, "ADMITTED")

        writer = self._start_gate("writer", gate, data)
        self._expect_line(writer, "GATE")
        self._wait_blocked(writer, "WRITE", data)
        writer.kill()
        writer.wait(timeout=5)
        self.assertEqual(writer.returncode, -signal.SIGKILL)

        late_reader = self._start_gate("reader", gate, data)
        self._expect_line(late_reader, "GATE")
        self._expect_line(late_reader, "DATA")
        self._expect_line(late_reader, "ADMITTED")
        self._release(initial_reader)
        self._release(late_reader)
        self.assertTrue(self._try_exclusive(data))
        self.assertTrue(self._try_exclusive(gate))


if __name__ == "__main__":
    unittest.main(verbosity=2)
