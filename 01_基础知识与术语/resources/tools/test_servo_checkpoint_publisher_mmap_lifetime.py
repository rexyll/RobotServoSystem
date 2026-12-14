#!/usr/bin/env python3
"""Linux mmap lifetime probes for an atomically replaced checkpoint inode.

These tests are independent test-side filesystem models. They do not invoke or
claim to validate a production checkpoint publisher or reader.
"""
from __future__ import annotations

import hashlib
import mmap
import os
import sys
import tempfile
import unittest
from pathlib import Path


LINUX_PROCFS_AVAILABLE = (
    sys.platform == "linux"
    and os.path.isdir("/proc/self/fd")
)


def write_synced(path: Path, payload: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())


def deterministic_payload(seed: bytes, length: int = 256 * 1024) -> bytes:
    block = hashlib.sha256(seed).digest()
    return (block * ((length + len(block) - 1) // len(block)))[:length]


@unittest.skipUnless(
    LINUX_PROCFS_AVAILABLE,
    "Linux with mounted /proc/self/fd is required for this lifetime probe",
)
class CheckpointPublisherMmapLifetimeTests(unittest.TestCase):
    def test_mapping_survives_replace_and_original_fd_close(self) -> None:
        with tempfile.TemporaryDirectory(prefix="servo-mmap-lifetime-") as temp:
            root = Path(temp)
            target = root / "checkpoint.bin"
            staging = root / "checkpoint.stage"
            old_payload = deterministic_payload(b"old-generation-56.347")
            new_payload = deterministic_payload(b"new-generation-56.347")
            write_synced(target, old_payload)
            write_synced(staging, new_payload)

            old_fd = os.open(target, os.O_RDONLY)
            fd_path = f"/proc/self/fd/{old_fd}"
            mapping = None
            try:
                old_stat = os.fstat(old_fd)
                mapping = mmap.mmap(old_fd, len(old_payload), access=mmap.ACCESS_READ)
                self.assertEqual(mapping[:], old_payload)
                self.assertEqual(hashlib.sha256(mapping[:]).digest(),
                                 hashlib.sha256(old_payload).digest())

                os.replace(staging, target)

                unlinked_stat = os.fstat(old_fd)
                self.assertEqual(unlinked_stat.st_dev, old_stat.st_dev)
                self.assertEqual(unlinked_stat.st_ino, old_stat.st_ino)
                self.assertEqual(unlinked_stat.st_nlink, 0)
                self.assertIn("(deleted)", os.readlink(fd_path))
                self.assertEqual(mapping[:], old_payload)

                with target.open("rb") as current:
                    self.assertEqual(current.read(), new_payload)
                new_stat = target.stat()
                self.assertNotEqual(
                    (new_stat.st_dev, new_stat.st_ino),
                    (old_stat.st_dev, old_stat.st_ino),
                )

                os.close(old_fd)
                old_fd = -1
                self.assertFalse(os.path.lexists(fd_path))

                # The mapping, unlike the descriptor path, remains a live
                # reference to the old inode and continues to expose its bytes.
                self.assertEqual(mapping[:], old_payload)
                self.assertEqual(
                    hashlib.sha256(mapping[:]).digest(),
                    hashlib.sha256(old_payload).digest(),
                )
            finally:
                if old_fd >= 0:
                    os.close(old_fd)
                if mapping is not None and not mapping.closed:
                    mapping.close()

            self.assertTrue(mapping.closed)
            with self.assertRaises(ValueError):
                _ = mapping[0]

    def test_last_of_two_mappings_can_be_closed_independently(self) -> None:
        with tempfile.TemporaryDirectory(prefix="servo-mmap-multiple-") as temp:
            root = Path(temp)
            target = root / "checkpoint.bin"
            staging = root / "checkpoint.stage"
            old_payload = deterministic_payload(b"shared-old-generation-56.347")
            new_payload = deterministic_payload(b"replacement-56.347")
            write_synced(target, old_payload)
            write_synced(staging, new_payload)

            fd_a = os.open(target, os.O_RDONLY)
            fd_b = os.open(target, os.O_RDONLY)
            map_a = None
            map_b = None
            try:
                map_a = mmap.mmap(fd_a, len(old_payload), access=mmap.ACCESS_READ)
                map_b = mmap.mmap(fd_b, len(old_payload), access=mmap.ACCESS_READ)
                self.assertEqual(map_a[:], old_payload)
                self.assertEqual(map_b[:], old_payload)

                os.replace(staging, target)
                self.assertEqual(os.fstat(fd_a).st_nlink, 0)
                self.assertEqual(os.fstat(fd_b).st_nlink, 0)

                os.close(fd_a)
                fd_a = -1
                os.close(fd_b)
                fd_b = -1

                self.assertEqual(map_a[:], old_payload)
                self.assertEqual(map_b[:], old_payload)

                map_a.close()
                self.assertTrue(map_a.closed)
                self.assertEqual(map_b[:], old_payload)

                map_b.close()
                self.assertTrue(map_b.closed)
                with self.assertRaises(ValueError):
                    _ = map_b[0]
            finally:
                if fd_a >= 0:
                    os.close(fd_a)
                if fd_b >= 0:
                    os.close(fd_b)
                if map_a is not None and not map_a.closed:
                    map_a.close()
                if map_b is not None and not map_b.closed:
                    map_b.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
