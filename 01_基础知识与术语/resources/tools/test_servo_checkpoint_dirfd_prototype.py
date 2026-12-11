#!/usr/bin/env python3
"""Standalone POSIX dir_fd prototype tests; deliberately does not touch production code."""
from __future__ import annotations
import inspect
import os
import tempfile
import unittest
from pathlib import Path

def _has_posix_dirfd_support() -> bool:
    supported = getattr(os, "supports_dir_fd", set())
    params = inspect.signature(os.replace).parameters
    return os.name == "posix" and all(
        fn in supported for fn in (os.open, os.stat, os.unlink, os.rename)
    ) and "src_dir_fd" in params and "dst_dir_fd" in params

@unittest.skipUnless(_has_posix_dirfd_support(), "requires POSIX dir_fd operations")
class CheckpointDirectoryFdPrototypeTests(unittest.TestCase):
    def _open_dir(self, path):
        return os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))

    def _write_at(self, dfd, name, payload):
        fd = os.open(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=dfd)
        try:
            os.write(fd, payload)
            os.fsync(fd)
        finally:
            os.close(fd)

    def _read_at(self, dfd, name):
        fd = os.open(name, os.O_RDONLY, dir_fd=dfd)
        try:
            return os.read(fd, 4096)
        finally:
            os.close(fd)

    def test_parent_rename_cleanup_stays_anchored_to_original_directory(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            parent, displaced = root / "checkpoint-dir", root / "displaced-dir"
            parent.mkdir()
            (parent / "checkpoint.json").write_bytes(b"old checkpoint")
            dfd = self._open_dir(parent)
            try:
                self._write_at(dfd, ".checkpoint.json.prototype.tmp", b"new snapshot")
                os.rename(parent, displaced)
                parent.mkdir()
                os.unlink(".checkpoint.json.prototype.tmp", dir_fd=dfd)
                self.assertEqual((displaced / "checkpoint.json").read_bytes(), b"old checkpoint")
                self.assertFalse((displaced / ".checkpoint.json.prototype.tmp").exists())
                self.assertEqual(list(parent.iterdir()), [])
            finally:
                os.close(dfd)

    def test_dirfd_replace_does_not_provide_compare_and_swap(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            (parent / "checkpoint.json").write_bytes(b"original checkpoint")
            dfd = self._open_dir(parent)
            try:
                self._write_at(dfd, ".checkpoint.json.prototype.tmp", b"new snapshot")
                os.rename("checkpoint.json", "checkpoint.displaced.json",
                          src_dir_fd=dfd, dst_dir_fd=dfd)
                self._write_at(dfd, "checkpoint.json", b"competing writer")
                os.replace(".checkpoint.json.prototype.tmp", "checkpoint.json",
                           src_dir_fd=dfd, dst_dir_fd=dfd)
                self.assertEqual(self._read_at(dfd, "checkpoint.json"), b"new snapshot")
                self.assertEqual(self._read_at(dfd, "checkpoint.displaced.json"),
                                 b"original checkpoint")
            finally:
                os.close(dfd)

if __name__ == "__main__":
    unittest.main(verbosity=2)
