import hashlib
import os
import stat
import struct
import tempfile
import threading
import time
import unittest
from pathlib import Path

MAGIC = b"SVCPUB1"


def make_payload(generation, body_size=8192):
    body = bytes([generation % 251]) * body_size
    header = MAGIC + struct.pack(">Q", generation)
    digest = hashlib.sha256(header + body).digest()
    return header + body + digest


def parse_payload(data, body_size=8192):
    expected_length = len(MAGIC) + 8 + body_size + 32
    if len(data) != expected_length:
        raise AssertionError(f"partial or oversized content: {len(data)} != {expected_length}")
    if data[:len(MAGIC)] != MAGIC:
        raise AssertionError("invalid magic")
    generation = struct.unpack(">Q", data[len(MAGIC):len(MAGIC) + 8])[0]
    body = data[len(MAGIC) + 8:-32]
    digest = data[-32:]
    if body != bytes([generation % 251]) * body_size:
        raise AssertionError(f"mixed/torn payload generation={generation}")
    if hashlib.sha256(data[:-32]).digest() != digest:
        raise AssertionError(f"digest mismatch generation={generation}")
    return generation


def read_all(fd):
    chunks = []
    while True:
        chunk = os.read(fd, 65536)
        if not chunk:
            break
        chunks.append(chunk)
    return b"".join(chunks)


class AtomicReplaceReaderViewTests(unittest.TestCase):
    def make_file(self, path, data, mode):
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
        try:
            written = os.write(fd, data)
            self.assertEqual(written, len(data))
            os.fchmod(fd, mode)
        finally:
            os.close(fd)
        st = os.stat(path, follow_symlinks=False)
        return (st.st_dev, st.st_ino, st.st_uid, st.st_gid, stat.S_IMODE(st.st_mode))

    def test_open_descriptor_keeps_old_inode_while_new_path_sees_staging_inode(self):
        with tempfile.TemporaryDirectory(prefix="servo-reader-old-fd-") as tmp:
            root = Path(tmp)
            target = root / "checkpoint.json"
            stage = root / ".checkpoint.next"
            old_data = b"old-complete-checkpoint"
            new_data = b"new-complete-checkpoint"
            old_id = self.make_file(target, old_data, 0o644)
            old_fd = os.open(target, os.O_RDONLY)
            try:
                self.assertEqual(os.read(old_fd, 4096), old_data)
                new_id = self.make_file(stage, new_data, 0o600)
                os.replace(stage, target)
                pinned = os.fstat(old_fd)
                self.assertEqual(
                    (pinned.st_dev, pinned.st_ino, pinned.st_uid, pinned.st_gid,
                     stat.S_IMODE(pinned.st_mode)),
                    old_id,
                )
                os.lseek(old_fd, 0, os.SEEK_SET)
                self.assertEqual(os.read(old_fd, 4096), old_data)
                current = os.stat(target, follow_symlinks=False)
                self.assertEqual(
                    (current.st_dev, current.st_ino, current.st_uid, current.st_gid,
                     stat.S_IMODE(current.st_mode)),
                    new_id,
                )
                new_fd = os.open(target, os.O_RDONLY)
                try:
                    self.assertEqual(os.read(new_fd, 4096), new_data)
                    new_st = os.fstat(new_fd)
                    self.assertEqual((new_st.st_dev, new_st.st_ino), (new_id[0], new_id[1]))
                finally:
                    os.close(new_fd)
            finally:
                os.close(old_fd)

    def test_open_staging_descriptor_tracks_published_inode_metadata(self):
        with tempfile.TemporaryDirectory(prefix="servo-reader-stage-fd-") as tmp:
            root = Path(tmp)
            target = root / "checkpoint.json"
            stage = root / ".checkpoint.next"
            old_id = self.make_file(target, b"old-generation", 0o644)
            old_fd = os.open(target, os.O_RDONLY)
            new_id = self.make_file(stage, b"new-generation", 0o600)
            stage_fd = os.open(stage, os.O_RDONLY)
            try:
                os.replace(stage, target)
                stage_st = os.fstat(stage_fd)
                path_st = os.stat(target, follow_symlinks=False)
                self.assertEqual((stage_st.st_dev, stage_st.st_ino), (new_id[0], new_id[1]))
                self.assertEqual((path_st.st_dev, path_st.st_ino), (new_id[0], new_id[1]))

                # A descriptor opened on staging remains attached to the published inode.
                os.fchmod(stage_fd, 0o640)
                self.assertEqual(stat.S_IMODE(os.fstat(stage_fd).st_mode), 0o640)
                published = os.stat(target, follow_symlinks=False)
                self.assertEqual(
                    (published.st_dev, published.st_ino, stat.S_IMODE(published.st_mode)),
                    (new_id[0], new_id[1], 0o640),
                )
                old_st = os.fstat(old_fd)
                self.assertEqual(
                    (old_st.st_dev, old_st.st_ino, stat.S_IMODE(old_st.st_mode)),
                    (old_id[0], old_id[1], 0o644),
                )
                os.lseek(stage_fd, 0, os.SEEK_SET)
                os.lseek(old_fd, 0, os.SEEK_SET)
                self.assertEqual(os.read(stage_fd, 4096), b"new-generation")
                self.assertEqual(os.read(old_fd, 4096), b"old-generation")
            finally:
                os.close(stage_fd)
                os.close(old_fd)

    def test_concurrent_readers_observe_only_complete_old_or_new_inode_generations(self):
        with tempfile.TemporaryDirectory(prefix="servo-reader-concurrent-") as tmp:
            root = Path(tmp)
            target = root / "checkpoint.bin"
            versions = {}
            initial = make_payload(0)
            initial_mode = 0o600
            versions[0] = (initial, initial_mode)
            self.make_file(target, initial, initial_mode)

            start = threading.Barrier(5)
            done = threading.Event()
            errors = []
            observations = []
            lock = threading.Lock()

            def read_snapshot():
                fd = os.open(target, os.O_RDONLY)
                try:
                    before = os.fstat(fd)
                    data = read_all(fd)
                    after = os.fstat(fd)
                    identity = lambda s: (
                        s.st_dev, s.st_ino, s.st_uid, s.st_gid, stat.S_IMODE(s.st_mode)
                    )
                    if identity(before) != identity(after):
                        raise AssertionError("opened descriptor metadata changed during read")
                    generation = parse_payload(data)
                    with lock:
                        expected = versions.get(generation)
                    if expected is None or expected[0] != data:
                        raise AssertionError(f"reader got unknown generation {generation}")
                    expected_mode = 0o600 if generation % 2 == 0 else 0o640
                    if stat.S_IMODE(before.st_mode) != expected_mode:
                        raise AssertionError(
                            f"metadata/content mismatch for generation {generation}: "
                            f"{oct(stat.S_IMODE(before.st_mode))}"
                        )
                    with lock:
                        observations.append((
                            generation, before.st_dev, before.st_ino,
                            stat.S_IMODE(before.st_mode)
                        ))
                finally:
                    os.close(fd)

            def reader():
                try:
                    start.wait()
                    while not done.is_set():
                        read_snapshot()
                    read_snapshot()
                except BaseException as exc:
                    with lock:
                        errors.append(repr(exc))
                    done.set()

            readers = [threading.Thread(target=reader) for _ in range(4)]
            for thread in readers:
                thread.start()
            start.wait()
            try:
                for generation in range(1, 101):
                    payload = make_payload(generation)
                    mode = 0o600 if generation % 2 == 0 else 0o640
                    with lock:
                        versions[generation] = (payload, mode)
                    stage = root / f".stage-{generation}"
                    self.make_file(stage, payload, mode)
                    os.replace(stage, target)
                    if generation % 5 == 0:
                        time.sleep(0.0005)
            finally:
                done.set()
                for thread in readers:
                    thread.join(timeout=5)

            self.assertTrue(all(not thread.is_alive() for thread in readers),
                            "reader thread did not terminate")
            self.assertFalse(errors, errors)
            self.assertGreater(len(observations), 0)
            final_fd = os.open(target, os.O_RDONLY)
            try:
                final_data = read_all(final_fd)
                self.assertEqual(parse_payload(final_data), 100)
            finally:
                os.close(final_fd)
            self.assertTrue(all(0 <= item[0] <= 100 for item in observations))


if __name__ == "__main__":
    unittest.main(verbosity=2)
