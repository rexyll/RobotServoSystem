import fcntl
import os
import select
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


HOLDER = r'''import fcntl, os, sys
path = sys.argv[1]
fd = os.open(path, os.O_RDWR)
fcntl.flock(fd, fcntl.LOCK_EX)
st = os.fstat(fd)
print("HELD {} {}".format(st.st_dev, st.st_ino), flush=True)
sys.stdin.readline()
os.close(fd)
'''


@unittest.skipUnless(
    sys.platform.startswith("linux") and hasattr(fcntl, "flock"),
    "requires Linux flock semantics",
)
class FlockSidecarInodeLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        self.holders = []
        self.buffers = {}

    def tearDown(self):
        for proc in self.holders:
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

    def _read_line(self, proc, timeout=5):
        buf = self.buffers[proc.pid]
        deadline = __import__("time").monotonic() + timeout
        while __import__("time").monotonic() < deadline:
            newline = buf.find(b"\n")
            if newline >= 0:
                line = bytes(buf[:newline])
                del buf[:newline + 1]
                return line.decode("utf-8", errors="replace").strip()
            readable, _, _ = select.select(
                [proc.stdout.fileno()], [], [],
                max(0.0, deadline - __import__("time").monotonic()),
            )
            if not readable:
                return None
            chunk = os.read(proc.stdout.fileno(), 4096)
            if not chunk:
                return None
            buf.extend(chunk)
        return None

    def _hold_exclusive(self, path):
        proc = subprocess.Popen(
            [sys.executable, "-u", "-c", HOLDER, str(path)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
            close_fds=True,
        )
        self.holders.append(proc)
        self.buffers[proc.pid] = bytearray()
        line = self._read_line(proc)
        self.assertIsNotNone(line, "holder did not announce lock acquisition")
        fields = line.split()
        self.assertEqual(fields[0], "HELD", line)
        return proc, (int(fields[1]), int(fields[2]))

    def _inode(self, path):
        st = path.stat()
        return (st.st_dev, st.st_ino)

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

    def _release(self, proc):
        if proc.poll() is None:
            proc.stdin.write(b"release\n")
            proc.stdin.flush()
            proc.wait(timeout=5)
        stderr = proc.stderr.read().decode("utf-8", errors="replace")
        self.assertEqual(proc.returncode, 0, stderr)

    def test_unlink_and_recreate_same_path_splits_lock_domain(self):
        original = self.root / "intent.lock"
        stable_alias = self.root / "intent-stable.lock"
        original.write_bytes(b"old generation")
        holder, held_inode = self._hold_exclusive(original)
        os.link(original, stable_alias)
        self.assertEqual(self._inode(stable_alias), held_inode)

        original.unlink()
        original.write_bytes(b"new generation")
        self.assertNotEqual(self._inode(original), held_inode)

        self.assertFalse(
            self._try_exclusive(stable_alias),
            "hard-link alias to the old locked inode must remain locked",
        )
        self.assertTrue(
            self._try_exclusive(original),
            "recreated pathname points to a new inode and can be locked independently",
        )
        self._release(holder)

    def test_atomic_replace_of_sidecar_creates_independent_lock_domain(self):
        original = self.root / "intent.lock"
        alias = self.root / "intent-old-inode.lock"
        staging = self.root / "intent.staging"
        original.write_bytes(b"old")
        holder, held_inode = self._hold_exclusive(original)
        os.link(original, alias)
        staging.write_bytes(b"replacement")
        os.replace(staging, original)

        self.assertNotEqual(self._inode(original), held_inode)
        self.assertEqual(self._inode(alias), held_inode)
        self.assertFalse(self._try_exclusive(alias))
        self.assertTrue(self._try_exclusive(original))
        self._release(holder)

    def test_same_filesystem_directory_rename_preserves_inode_but_recreated_old_path_does_not(self):
        active = self.root / "active"
        moved = self.root / "moved"
        active.mkdir()
        sidecar = active / "intent.lock"
        sidecar.write_bytes(b"lock")
        holder, held_inode = self._hold_exclusive(sidecar)

        os.rename(active, moved)
        moved_sidecar = moved / "intent.lock"
        self.assertEqual(self._inode(moved_sidecar), held_inode)
        self.assertFalse(self._try_exclusive(moved_sidecar))

        active.mkdir()
        recreated = active / "intent.lock"
        recreated.write_bytes(b"new lock file at old path")
        self.assertNotEqual(self._inode(recreated), held_inode)
        self.assertTrue(self._try_exclusive(recreated))
        self._release(holder)

    def test_copy_then_unlink_migration_creates_new_inode_and_lock_domain(self):
        old_dir = self.root / "old-location"
        new_dir = self.root / "new-location"
        old_dir.mkdir()
        new_dir.mkdir()
        old_path = old_dir / "intent.lock"
        old_alias = old_dir / "intent-held-inode.lock"
        new_path = new_dir / "intent.lock"
        old_path.write_bytes(b"old lock content")
        holder, held_inode = self._hold_exclusive(old_path)
        os.link(old_path, old_alias)

        shutil.copy2(old_path, new_path)
        old_path.unlink()

        self.assertEqual(self._inode(old_alias), held_inode)
        self.assertNotEqual(self._inode(new_path), held_inode)
        self.assertFalse(self._try_exclusive(old_alias))
        self.assertTrue(
            self._try_exclusive(new_path),
            "copied migration target has a distinct inode and lock domain",
        )
        self._release(holder)


if __name__ == "__main__":
    unittest.main(verbosity=2)
