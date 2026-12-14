#!/usr/bin/env python3
"""Linux flock/advisory-lock probes for mmap reader and checkpoint publisher."""
from __future__ import annotations
import fcntl, mmap, os, select, signal, subprocess, sys, tempfile, unittest
from pathlib import Path
IS_LINUX = sys.platform == "linux"

def read_line_with_timeout(stream, timeout=4.0):
    ready, _, _ = select.select([stream], [], [], timeout)
    if not ready:
        raise AssertionError(f"child produced no status line within {timeout}s")
    line = stream.readline()
    if not line:
        raise AssertionError("child exited before producing its status line")
    return line.strip()

@unittest.skipUnless(IS_LINUX, "Linux flock and mmap semantics are required")
class MmapAdvisoryLockTests(unittest.TestCase):
    def test_shared_reader_lock_blocks_cooperating_truncator_until_unmap(self):
        page = mmap.PAGESIZE
        payload = b"R" * (2 * page)
        child = r"""
import fcntl, os, sys
path, new_size = sys.argv[1], int(sys.argv[2])
fd = os.open(path, os.O_RDWR)
try:
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("exclusive-lock-blocked", flush=True)
    else:
        print("unexpected-exclusive-lock", flush=True)
        sys.exit(92)
    fcntl.flock(fd, fcntl.LOCK_EX)
    os.ftruncate(fd, new_size)
    print("exclusive-lock-acquired-and-truncated", flush=True)
finally:
    os.close(fd)
"""
        with tempfile.TemporaryDirectory(prefix="servo-mmap-flock-cooperate-") as temp:
            path = Path(temp) / "checkpoint.bin"
            path.write_bytes(payload)
            reader_fd = os.open(path, os.O_RDWR)
            mapping = proc = None
            try:
                fcntl.flock(reader_fd, fcntl.LOCK_SH)
                mapping = mmap.mmap(reader_fd, len(payload), access=mmap.ACCESS_READ)
                proc = subprocess.Popen([sys.executable, "-c", child, str(path), str(page)],
                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    text=True, bufsize=1)
                self.assertEqual(read_line_with_timeout(proc.stdout), "exclusive-lock-blocked")
                self.assertEqual(os.fstat(reader_fd).st_size, 2 * page)
                self.assertEqual(mapping[:], payload)
                self.assertIsNone(proc.poll(), "publisher exited while shared lock was held")
                mapping.close()
                mapping = None
                fcntl.flock(reader_fd, fcntl.LOCK_UN)
                stdout, stderr = proc.communicate(timeout=4)
                self.assertEqual(proc.returncode, 0, msg=f"stdout={stdout!r}, stderr={stderr!r}")
                self.assertIn("exclusive-lock-acquired-and-truncated", stdout)
                self.assertEqual(path.stat().st_size, page)
            finally:
                if proc is not None and proc.poll() is None:
                    proc.kill()
                    proc.communicate(timeout=2)
                if mapping is not None:
                    mapping.close()
                try:
                    fcntl.flock(reader_fd, fcntl.LOCK_UN)
                finally:
                    os.close(reader_fd)

    def test_writer_ignoring_advisory_lock_can_truncate_mapped_inode(self):
        page = mmap.PAGESIZE
        payload = b"U" * (2 * page)
        reader = r"""
import fcntl, mmap, os, sys
path = sys.argv[1]
page = mmap.PAGESIZE
fd = os.open(path, os.O_RDWR)
fcntl.flock(fd, fcntl.LOCK_SH)
mapping = mmap.mmap(fd, 2 * page, access=mmap.ACCESS_READ)
print("reader-shared-lock-and-map-ready", flush=True)
sys.stdin.readline()
mapping[page]
print("unexpected-mapping-access-survived", flush=True)
sys.exit(93)
"""
        with tempfile.TemporaryDirectory(prefix="servo-mmap-flock-bypass-") as temp:
            path = Path(temp) / "checkpoint.bin"
            path.write_bytes(payload)
            proc = subprocess.Popen([sys.executable, "-c", reader, str(path)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, bufsize=1)
            try:
                self.assertEqual(read_line_with_timeout(proc.stdout), "reader-shared-lock-and-map-ready")
                writer_fd = os.open(path, os.O_RDWR)
                try:
                    # No flock call: advisory lock is not mandatory enforcement.
                    os.ftruncate(writer_fd, page)
                    self.assertEqual(os.fstat(writer_fd).st_size, page)
                finally:
                    os.close(writer_fd)
                proc.stdin.write("access-now\n")
                proc.stdin.flush()
                stdout, stderr = proc.communicate(timeout=4)
                self.assertEqual(proc.returncode, -signal.SIGBUS,
                    msg=f"expected child SIGBUS ({signal.SIGBUS}); returncode={proc.returncode}, stdout={stdout!r}, stderr={stderr!r}")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.communicate(timeout=2)

    def test_flock_state_is_per_inode_across_atomic_path_replacement(self):
        page = mmap.PAGESIZE
        old_payload, new_payload = b"O" * (2 * page), b"N" * (2 * page)
        with tempfile.TemporaryDirectory(prefix="servo-mmap-flock-inode-") as temp:
            root = Path(temp)
            target, old_alias, stage = root/"checkpoint.bin", root/"old-inode.alias", root/"checkpoint.stage"
            target.write_bytes(old_payload)
            os.link(target, old_alias)
            stage.write_bytes(new_payload)
            reader_fd = os.open(target, os.O_RDWR)
            old_probe_fd = new_fd = None
            try:
                fcntl.flock(reader_fd, fcntl.LOCK_SH)
                old_probe_fd = os.open(old_alias, os.O_RDWR)
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(old_probe_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                os.replace(stage, target)
                new_fd = os.open(target, os.O_RDWR)
                old_identity = (os.fstat(reader_fd).st_dev, os.fstat(reader_fd).st_ino)
                new_identity = (os.fstat(new_fd).st_dev, os.fstat(new_fd).st_ino)
                self.assertNotEqual(old_identity, new_identity)
                # The new pathname resolves to a distinct inode and lock domain.
                fcntl.flock(new_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.assertEqual(target.read_bytes(), new_payload)
                self.assertEqual(os.fstat(reader_fd).st_size, 2 * page)
            finally:
                for fd in (new_fd, old_probe_fd, reader_fd):
                    if fd is not None:
                        try:
                            fcntl.flock(fd, fcntl.LOCK_UN)
                        except OSError:
                            pass
                        os.close(fd)

if __name__ == "__main__":
    unittest.main(verbosity=2)
