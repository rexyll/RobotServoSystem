#!/usr/bin/env python3
"""Standalone POSIX dir_fd checkpoint prototype tests; never touches production code."""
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


def _atomic_save_at(
    dir_fd: int,
    target_name: str,
    payload: bytes,
    *,
    open_fn=None,
    write_fn=None,
    fsync_fn=None,
    close_fn=None,
    replace_fn=None,
    unlink_fn=None,
) -> None:
    """Prototype save sequence anchored to one already-open parent directory.

    Cleanup errors intentionally remain visible and may supersede the operation
    error; Python's exception context retains the earlier failure. A file fd is
    relinquished before close is called, so close is never blindly retried.
    """
    open_fn = os.open if open_fn is None else open_fn
    write_fn = os.write if write_fn is None else write_fn
    fsync_fn = os.fsync if fsync_fn is None else fsync_fn
    close_fn = os.close if close_fn is None else close_fn
    replace_fn = os.replace if replace_fn is None else replace_fn
    unlink_fn = os.unlink if unlink_fn is None else unlink_fn

    temp_name = f".{target_name}.prototype.tmp"
    fd = None
    temp_created = False
    try:
        fd = open_fn(
            temp_name,
            os.O_CREAT | os.O_EXCL | os.O_WRONLY,
            0o600,
            dir_fd=dir_fd,
        )
        temp_created = True

        remaining = memoryview(payload)
        while remaining:
            written = write_fn(fd, remaining)
            if written is None or written <= 0:
                raise OSError("prototype checkpoint write made no forward progress")
            remaining = remaining[written:]

        fsync_fn(fd)

        closing_fd, fd = fd, None
        close_fn(closing_fd)

        replace_fn(
            temp_name,
            target_name,
            src_dir_fd=dir_fd,
            dst_dir_fd=dir_fd,
        )
        temp_created = False
    except BaseException:
        try:
            if fd is not None:
                closing_fd, fd = fd, None
                close_fn(closing_fd)
        finally:
            if temp_created:
                unlink_fn(temp_name, dir_fd=dir_fd)
        raise


@unittest.skipUnless(_has_posix_dirfd_support(), "requires POSIX dir_fd operations")
class CheckpointDirectoryFdPrototypeTests(unittest.TestCase):
    def _open_dir(self, path):
        return os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))

    def _write_at(self, dir_fd, name, payload):
        fd = os.open(
            name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=dir_fd
        )
        try:
            os.write(fd, payload)
            os.fsync(fd)
        finally:
            os.close(fd)

    def _read_at(self, dir_fd, name):
        fd = os.open(name, os.O_RDONLY, dir_fd=dir_fd)
        try:
            return os.read(fd, 4096)
        finally:
            os.close(fd)

    def _assert_missing_at(self, dir_fd, name):
        with self.assertRaises(FileNotFoundError):
            os.stat(name, dir_fd=dir_fd)

    def test_parent_rename_cleanup_stays_anchored_to_original_directory(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            parent, displaced = root / "checkpoint-dir", root / "displaced-dir"
            parent.mkdir()
            (parent / "checkpoint.json").write_bytes(b"old checkpoint")
            dir_fd = self._open_dir(parent)
            try:
                self._write_at(dir_fd, ".checkpoint.json.prototype.tmp", b"new snapshot")
                os.rename(parent, displaced)
                parent.mkdir()
                os.unlink(".checkpoint.json.prototype.tmp", dir_fd=dir_fd)
                self.assertEqual(
                    (displaced / "checkpoint.json").read_bytes(), b"old checkpoint"
                )
                self.assertFalse(
                    (displaced / ".checkpoint.json.prototype.tmp").exists()
                )
                self.assertEqual(list(parent.iterdir()), [])
            finally:
                os.close(dir_fd)

    def test_dirfd_replace_does_not_provide_compare_and_swap(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            (parent / "checkpoint.json").write_bytes(b"original checkpoint")
            dir_fd = self._open_dir(parent)
            try:
                self._write_at(dir_fd, ".checkpoint.json.prototype.tmp", b"new snapshot")
                os.rename(
                    "checkpoint.json",
                    "checkpoint.displaced.json",
                    src_dir_fd=dir_fd,
                    dst_dir_fd=dir_fd,
                )
                self._write_at(dir_fd, "checkpoint.json", b"competing writer")
                os.replace(
                    ".checkpoint.json.prototype.tmp",
                    "checkpoint.json",
                    src_dir_fd=dir_fd,
                    dst_dir_fd=dir_fd,
                )
                self.assertEqual(self._read_at(dir_fd, "checkpoint.json"), b"new snapshot")
                self.assertEqual(
                    self._read_at(dir_fd, "checkpoint.displaced.json"),
                    b"original checkpoint",
                )
            finally:
                os.close(dir_fd)

    def test_temp_creation_failure_does_not_attempt_unlink(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            (parent / "checkpoint.json").write_bytes(b"old checkpoint")
            dir_fd = self._open_dir(parent)
            create_error = OSError(28, "injected temp create failure")
            unlink_calls = []

            def fail_create(*args, **kwargs):
                raise create_error

            def record_unlink(*args, **kwargs):
                unlink_calls.append(args[0])
                return os.unlink(*args, **kwargs)

            try:
                with self.assertRaises(OSError) as caught:
                    _atomic_save_at(
                        dir_fd, "checkpoint.json", b"new",
                        open_fn=fail_create, unlink_fn=record_unlink,
                    )
                self.assertIs(caught.exception, create_error)
                self.assertEqual(unlink_calls, [])
                self.assertEqual((parent / "checkpoint.json").read_bytes(), b"old checkpoint")
                self.assertEqual(list(parent.iterdir()), [parent / "checkpoint.json"])
            finally:
                os.close(dir_fd)

    def test_write_failure_closes_descriptor_and_removes_temp(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            (parent / "checkpoint.json").write_bytes(b"old checkpoint")
            dir_fd = self._open_dir(parent)
            write_error = OSError(5, "injected write failure")
            closed = []

            def fail_write(fd, data):
                raise write_error

            def record_close(fd):
                closed.append(fd)
                return os.close(fd)

            try:
                with self.assertRaises(OSError) as caught:
                    _atomic_save_at(
                        dir_fd, "checkpoint.json", b"new",
                        write_fn=fail_write, close_fn=record_close,
                    )
                self.assertIs(caught.exception, write_error)
                self.assertEqual(len(closed), 1)
                self._assert_missing_at(dir_fd, ".checkpoint.json.prototype.tmp")
                self.assertEqual((parent / "checkpoint.json").read_bytes(), b"old checkpoint")
                with self.assertRaises(OSError):
                    os.fstat(closed[0])
            finally:
                os.close(dir_fd)

    def test_temp_file_fsync_failure_closes_descriptor_and_removes_temp(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            (parent / "checkpoint.json").write_bytes(b"old checkpoint")
            dir_fd = self._open_dir(parent)
            sync_error = OSError(5, "injected temp fsync failure")
            closed = []

            def fail_fsync(fd):
                raise sync_error

            def record_close(fd):
                closed.append(fd)
                return os.close(fd)

            try:
                with self.assertRaises(OSError) as caught:
                    _atomic_save_at(
                        dir_fd, "checkpoint.json", b"new",
                        fsync_fn=fail_fsync, close_fn=record_close,
                    )
                self.assertIs(caught.exception, sync_error)
                self.assertEqual(len(closed), 1)
                self._assert_missing_at(dir_fd, ".checkpoint.json.prototype.tmp")
                self.assertEqual((parent / "checkpoint.json").read_bytes(), b"old checkpoint")
            finally:
                os.close(dir_fd)

    def test_replace_failure_removes_temp_and_preserves_old_target(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            (parent / "checkpoint.json").write_bytes(b"old checkpoint")
            dir_fd = self._open_dir(parent)
            replace_error = OSError(5, "injected replace failure")

            def fail_replace(*args, **kwargs):
                raise replace_error

            try:
                with self.assertRaises(OSError) as caught:
                    _atomic_save_at(
                        dir_fd, "checkpoint.json", b"new",
                        replace_fn=fail_replace,
                    )
                self.assertIs(caught.exception, replace_error)
                self._assert_missing_at(dir_fd, ".checkpoint.json.prototype.tmp")
                self.assertEqual((parent / "checkpoint.json").read_bytes(), b"old checkpoint")
            finally:
                os.close(dir_fd)

    def test_unlink_cleanup_failure_is_visible_and_retains_primary_context(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            (parent / "checkpoint.json").write_bytes(b"old checkpoint")
            dir_fd = self._open_dir(parent)
            write_error = OSError(5, "injected write failure")
            unlink_error = OSError(13, "injected temp unlink failure")

            def fail_write(fd, data):
                raise write_error

            def fail_unlink(name, *, dir_fd):
                raise unlink_error

            try:
                with self.assertRaises(OSError) as caught:
                    _atomic_save_at(
                        dir_fd, "checkpoint.json", b"new",
                        write_fn=fail_write, unlink_fn=fail_unlink,
                    )
                self.assertIs(caught.exception, unlink_error)
                self.assertIs(caught.exception.__context__, write_error)
                self.assertEqual(
                    self._read_at(dir_fd, ".checkpoint.json.prototype.tmp"), b""
                )
                self.assertEqual((parent / "checkpoint.json").read_bytes(), b"old checkpoint")
                os.unlink(".checkpoint.json.prototype.tmp", dir_fd=dir_fd)
            finally:
                os.close(dir_fd)

    def test_close_error_is_not_retried_and_temp_is_removed(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            (parent / "checkpoint.json").write_bytes(b"old checkpoint")
            dir_fd = self._open_dir(parent)
            close_error = OSError(5, "injected close error after real close")
            close_calls = []

            def close_then_raise(fd):
                close_calls.append(fd)
                os.close(fd)
                raise close_error

            try:
                with self.assertRaises(OSError) as caught:
                    _atomic_save_at(
                        dir_fd, "checkpoint.json", b"new",
                        close_fn=close_then_raise,
                    )
                self.assertIs(caught.exception, close_error)
                self.assertEqual(len(close_calls), 1)
                with self.assertRaises(OSError):
                    os.fstat(close_calls[0])
                self._assert_missing_at(dir_fd, ".checkpoint.json.prototype.tmp")
                self.assertEqual((parent / "checkpoint.json").read_bytes(), b"old checkpoint")
            finally:
                os.close(dir_fd)

    def test_successful_save_replaces_target_and_leaves_no_temp(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            (parent / "checkpoint.json").write_bytes(b"old checkpoint")
            dir_fd = self._open_dir(parent)
            try:
                _atomic_save_at(dir_fd, "checkpoint.json", b"new checkpoint")
                self.assertEqual(
                    self._read_at(dir_fd, "checkpoint.json"), b"new checkpoint"
                )
                self._assert_missing_at(dir_fd, ".checkpoint.json.prototype.tmp")
            finally:
                os.close(dir_fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
