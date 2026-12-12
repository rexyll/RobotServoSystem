#!/usr/bin/env python3
"""Standalone POSIX dir_fd checkpoint prototype tests; never touches production code."""
from __future__ import annotations

import errno
import inspect
import multiprocessing
import sys
import os
import stat
import tempfile
import time
import unittest

try:
    import fcntl
except ImportError:  # pragma: no cover - POSIX workflow only
    fcntl = None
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




def _validate_sidecar_parent_at(dir_fd, expected_uid=None):
    """Require the already-open parent directory to be owned and not group/world writable."""
    import stat

    info = os.fstat(dir_fd)
    if not stat.S_ISDIR(info.st_mode):
        raise RuntimeError("checkpoint sidecar parent is not a directory")
    if expected_uid is None:
        expected_uid = os.geteuid()
    if info.st_uid != expected_uid:
        raise RuntimeError("checkpoint sidecar parent is not owned by the effective user")
    if info.st_mode & 0o022:
        raise RuntimeError("checkpoint sidecar parent is group/world writable")
    return info


def _verify_sidecar_at(dir_fd, lock_name, fd):
    """Require a regular, singly-linked sidecar still named by the same directory entry."""
    import stat

    descriptor_info = os.fstat(fd)
    try:
        path_info = os.stat(
            lock_name, dir_fd=dir_fd, follow_symlinks=False
        )
    except OSError as exc:
        raise RuntimeError("sidecar path disappeared or became inaccessible") from exc

    if not stat.S_ISREG(descriptor_info.st_mode):
        raise RuntimeError("opened sidecar descriptor is not a regular file")
    if not stat.S_ISREG(path_info.st_mode):
        raise RuntimeError("sidecar path is not a regular file")
    if descriptor_info.st_nlink != 1 or path_info.st_nlink != 1:
        raise RuntimeError("sidecar must have exactly one hard link")
    if (descriptor_info.st_dev, descriptor_info.st_ino) != (
        path_info.st_dev, path_info.st_ino
    ):
        raise RuntimeError("sidecar directory entry no longer names opened file")


def _open_verified_sidecar_at(
    dir_fd, lock_name, *, after_open=None, after_lock=None, before_return=None
):
    """POSIX-only research helper; return an exclusively flock-locked sidecar FD."""
    import fcntl

    if not hasattr(os, "O_NOFOLLOW"):
        raise NotImplementedError("O_NOFOLLOW is required by this prototype")
    _validate_sidecar_parent_at(dir_fd)
    flags = os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    fd = os.open(lock_name, flags, 0o600, dir_fd=dir_fd)
    locked = False
    try:
        if after_open is not None:
            after_open()
        _validate_sidecar_parent_at(dir_fd)
        _verify_sidecar_at(dir_fd, lock_name, fd)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        locked = True
        if after_lock is not None:
            after_lock()
        _validate_sidecar_parent_at(dir_fd)
        _verify_sidecar_at(dir_fd, lock_name, fd)
        if before_return is not None:
            before_return()
        return fd
    except BaseException:
        try:
            if locked:
                fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)
        raise


def _hold_sidecar_lock_until_terminated(lock_path, ready_sender):
    """Child-process helper: hold one exclusive advisory lock until killed."""
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        ready_sender.send("locked")
        ready_sender.close()
        while True:
            time.sleep(60)
    finally:
        os.close(fd)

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

    def test_parent_rename_during_dirfd_save_keeps_replace_in_original_directory_object(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            parent = root / "checkpoint-dir"
            displaced = root / "displaced-checkpoint-dir"
            parent.mkdir()
            (parent / "checkpoint.json").write_bytes(b"old checkpoint")
            dir_fd = self._open_dir(parent)
            renamed = {"value": False}

            def rename_parent_after_temp_sync(fd):
                result = os.fsync(fd)
                if stat.S_ISREG(os.fstat(fd).st_mode) and not renamed["value"]:
                    os.rename(parent, displaced)
                    parent.mkdir()
                    renamed["value"] = True
                return result

            try:
                _atomic_save_at(
                    dir_fd,
                    "checkpoint.json",
                    b"new checkpoint",
                    fsync_fn=rename_parent_after_temp_sync,
                )
                self.assertTrue(renamed["value"])
                self.assertEqual(
                    (displaced / "checkpoint.json").read_bytes(),
                    b"new checkpoint",
                )
                self.assertFalse(
                    list(displaced.glob(".checkpoint.json.*.tmp")),
                    "dirfd replace must consume the temp entry in the pinned directory",
                )
                self.assertEqual(
                    list(parent.iterdir()), [],
                    "the replacement pathname must not receive files from the pinned directory",
                )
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


    @unittest.skipUnless(fcntl is not None, "requires POSIX flock support")
    def test_stable_sidecar_lock_serializes_cooperators_and_releases_on_process_exit(self):
        with tempfile.TemporaryDirectory() as root:
            lock_path = str(Path(root) / "checkpoint.lock")
            ctx = multiprocessing.get_context("spawn")
            ready_receiver, ready_sender = ctx.Pipe(duplex=False)
            holder = ctx.Process(
                target=_hold_sidecar_lock_until_terminated,
                args=(lock_path, ready_sender),
            )
            holder.start()
            ready_sender.close()
            contender_fd = None
            try:
                self.assertTrue(ready_receiver.poll(15), "lock holder did not become ready")
                self.assertEqual(ready_receiver.recv(), "locked")
                contender_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
                with self.assertRaises(OSError) as caught:
                    fcntl.flock(contender_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.assertIn(caught.exception.errno, (errno.EACCES, errno.EAGAIN))
                self.assertTrue(Path(lock_path).exists(), "lock sidecar must remain present")

                # Terminating the owner closes its kernel handle; the persistent
                # sidecar remains, but the kernel lock is released.
                holder.terminate()
                holder.join(15)
                self.assertIsNotNone(holder.exitcode)
                fcntl.flock(contender_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                try:
                    parent_fd = self._open_dir(Path(root))
                    try:
                        (Path(root) / "checkpoint.json").write_bytes(b"old checkpoint")
                        expected = os.stat(
                            "checkpoint.json", dir_fd=parent_fd, follow_symlinks=False
                        )
                        self._write_at(
                            parent_fd, ".checkpoint.json.cooperative.tmp", b"new checkpoint"
                        )
                        current = os.stat(
                            "checkpoint.json", dir_fd=parent_fd, follow_symlinks=False
                        )
                        self.assertEqual(
                            (expected.st_dev, expected.st_ino),
                            (current.st_dev, current.st_ino),
                        )
                        os.replace(
                            ".checkpoint.json.cooperative.tmp",
                            "checkpoint.json",
                            src_dir_fd=parent_fd,
                            dst_dir_fd=parent_fd,
                        )
                        self.assertEqual(
                            self._read_at(parent_fd, "checkpoint.json"), b"new checkpoint"
                        )
                    finally:
                        os.close(parent_fd)
                finally:
                    fcntl.flock(contender_fd, fcntl.LOCK_UN)
                self.assertTrue(Path(lock_path).exists())
            finally:
                if holder.is_alive():
                    holder.terminate()
                    holder.join(15)
                if contender_fd is not None:
                    os.close(contender_fd)
                ready_receiver.close()

    @unittest.skipUnless(fcntl is not None, "requires POSIX flock support")
    def test_unlinking_and_recreating_sidecar_splits_lock_identity(self):
        with tempfile.TemporaryDirectory() as root:
            lock_path = Path(root) / "checkpoint.lock"
            first_fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
            second_fd = None
            try:
                fcntl.flock(first_fd, fcntl.LOCK_EX)
                first_identity = os.fstat(first_fd)
                lock_path.unlink()

                second_fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
                second_identity = os.fstat(second_fd)
                self.assertNotEqual(
                    (first_identity.st_dev, first_identity.st_ino),
                    (second_identity.st_dev, second_identity.st_ino),
                )

                # The new pathname resolves to a different inode, so its lock
                # does not conflict with the still-held lock on the unlinked inode.
                fcntl.flock(second_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(second_fd, fcntl.LOCK_UN)
                self.assertTrue(lock_path.exists())
            finally:
                if second_fd is not None:
                    os.close(second_fd)
                os.close(first_fd)

    @unittest.skipUnless(fcntl is not None, "requires POSIX flock support")
    def test_noncooperating_writer_can_replace_target_while_sidecar_is_locked(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            target = parent / "checkpoint.json"
            target.write_bytes(b"managed checkpoint")
            dir_fd = self._open_dir(parent)
            lock_fd = os.open(
                parent / "checkpoint.lock", os.O_CREAT | os.O_RDWR, 0o600
            )
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_EX)
                before = os.stat("checkpoint.json", dir_fd=dir_fd, follow_symlinks=False)

                # This writer intentionally ignores checkpoint.lock.
                self._write_at(dir_fd, ".uncooperative-writer.tmp", b"unmanaged replacement")
                os.replace(
                    ".uncooperative-writer.tmp",
                    "checkpoint.json",
                    src_dir_fd=dir_fd,
                    dst_dir_fd=dir_fd,
                )

                after = os.stat("checkpoint.json", dir_fd=dir_fd, follow_symlinks=False)
                self.assertNotEqual((before.st_dev, before.st_ino), (after.st_dev, after.st_ino))
                self.assertEqual(
                    self._read_at(dir_fd, "checkpoint.json"), b"unmanaged replacement"
                )
                # flock is advisory: it only coordinates writers that acquire
                # the same lock object and honor the protocol.
            finally:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
                os.close(lock_fd)
                os.close(dir_fd)


    @unittest.skipUnless(
        _has_posix_dirfd_support() and hasattr(os, "O_NOFOLLOW"),
        "requires POSIX dir_fd and O_NOFOLLOW",
    )
    def test_sidecar_symlink_is_rejected_without_touching_target(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            target = parent / "sensitive-data.bin"
            target.write_bytes(b"preserve this file")
            os.symlink(target.name, parent / "checkpoint.lock")
            dir_fd = self._open_dir(parent)
            try:
                with self.assertRaises(OSError):
                    _open_verified_sidecar_at(dir_fd, "checkpoint.lock")
                self.assertEqual(target.read_bytes(), b"preserve this file")
                self.assertTrue((parent / "checkpoint.lock").is_symlink())
            finally:
                os.close(dir_fd)

    @unittest.skipUnless(
        _has_posix_dirfd_support() and hasattr(os, "O_NOFOLLOW"),
        "requires POSIX dir_fd and O_NOFOLLOW",
    )
    def test_hardlinked_sidecar_alias_would_be_mutated_without_nlink_guard(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            original = parent / "unrelated-user-file.bin"
            original.write_bytes(b"valuable unrelated bytes")
            os.link(original, parent / "checkpoint.lock")
            dir_fd = self._open_dir(parent)
            fd = None
            try:
                # Reproduce the current production checks: O_NOFOLLOW, regular-file
                # type, and FD/path inode equality. Those checks do not reject links.
                flags = os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW
                fd = os.open("checkpoint.lock", flags, 0o600, dir_fd=dir_fd)
                info = os.fstat(fd)
                path_info = os.stat(
                    "checkpoint.lock", dir_fd=dir_fd, follow_symlinks=False
                )
                import stat
                self.assertTrue(stat.S_ISREG(info.st_mode))
                self.assertEqual(
                    (info.st_dev, info.st_ino), (path_info.st_dev, path_info.st_ino)
                )
                self.assertEqual(info.st_nlink, 2)

                os.ftruncate(fd, 0)
                os.write(fd, b"checkpoint lock metadata")
                os.fsync(fd)
                self.assertEqual(original.read_bytes(), b"checkpoint lock metadata")
            finally:
                if fd is not None:
                    os.close(fd)
                os.close(dir_fd)

    @unittest.skipUnless(
        _has_posix_dirfd_support() and hasattr(os, "O_NOFOLLOW"),
        "requires POSIX dir_fd and O_NOFOLLOW",
    )
    def test_verified_sidecar_rejects_hardlink_before_any_content_mutation(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            original = parent / "unrelated-user-file.bin"
            original.write_bytes(b"keep exact original bytes")
            os.link(original, parent / "checkpoint.lock")
            dir_fd = self._open_dir(parent)
            try:
                with self.assertRaisesRegex(RuntimeError, "exactly one hard link"):
                    _open_verified_sidecar_at(dir_fd, "checkpoint.lock")
                self.assertEqual(original.read_bytes(), b"keep exact original bytes")
            finally:
                os.close(dir_fd)

    @unittest.skipUnless(
        _has_posix_dirfd_support() and hasattr(os, "O_NOFOLLOW"),
        "requires POSIX dir_fd and O_NOFOLLOW",
    )
    def test_verified_sidecar_rejects_path_replacement_after_open(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            (parent / "checkpoint.lock").write_bytes(b"original sidecar")
            dir_fd = self._open_dir(parent)

            def replace_sidecar():
                os.rename(
                    "checkpoint.lock", "checkpoint.displaced.lock",
                    src_dir_fd=dir_fd, dst_dir_fd=dir_fd,
                )
                self._write_at(dir_fd, "checkpoint.lock", b"replacement sidecar")

            try:
                with self.assertRaisesRegex(RuntimeError, "no longer names opened file"):
                    _open_verified_sidecar_at(
                        dir_fd, "checkpoint.lock", after_open=replace_sidecar
                    )
                self.assertEqual(
                    self._read_at(dir_fd, "checkpoint.displaced.lock"), b"original sidecar"
                )
                self.assertEqual(
                    self._read_at(dir_fd, "checkpoint.lock"), b"replacement sidecar"
                )
            finally:
                os.close(dir_fd)

    @unittest.skipUnless(
        _has_posix_dirfd_support() and hasattr(os, "O_NOFOLLOW"),
        "requires POSIX dir_fd and O_NOFOLLOW",
    )
    def test_verified_sidecar_rechecks_identity_after_lock_acquisition(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            (parent / "checkpoint.lock").write_bytes(b"original sidecar")
            dir_fd = self._open_dir(parent)

            def replace_sidecar():
                os.rename(
                    "checkpoint.lock", "checkpoint.displaced.lock",
                    src_dir_fd=dir_fd, dst_dir_fd=dir_fd,
                )
                self._write_at(dir_fd, "checkpoint.lock", b"replacement sidecar")

            try:
                with self.assertRaisesRegex(RuntimeError, "no longer names opened file"):
                    _open_verified_sidecar_at(
                        dir_fd, "checkpoint.lock", after_lock=replace_sidecar
                    )
                # Failed acquisition must release the lock and close its FD.
                displaced_fd = os.open(
                    "checkpoint.displaced.lock", os.O_RDWR, dir_fd=dir_fd
                )
                try:
                    import fcntl
                    fcntl.flock(displaced_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    fcntl.flock(displaced_fd, fcntl.LOCK_UN)
                finally:
                    os.close(displaced_fd)
            finally:
                os.close(dir_fd)

    @unittest.skipUnless(
        _has_posix_dirfd_support() and hasattr(os, "O_NOFOLLOW"),
        "requires POSIX dir_fd and O_NOFOLLOW",
    )
    def test_directory_fd_keeps_sidecar_in_original_directory_after_symlink_retarget(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            first, second, alias = root / "first", root / "second", root / "parent-link"
            first.mkdir()
            second.mkdir()
            alias.symlink_to(first, target_is_directory=True)
            dir_fd = self._open_dir(alias)
            try:
                alias.unlink()
                alias.symlink_to(second, target_is_directory=True)
                fd = _open_verified_sidecar_at(dir_fd, "checkpoint.lock")
                try:
                    os.write(fd, b"sidecar anchored to original directory")
                finally:
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_UN)
                    os.close(fd)
                self.assertTrue((first / "checkpoint.lock").exists())
                self.assertFalse((second / "checkpoint.lock").exists())
            finally:
                os.close(dir_fd)


    @unittest.skipUnless(
        sys.platform == "darwin" and hasattr(os, "O_UNIQUE"),
        "requires macOS O_UNIQUE exposed by Python",
    )
    def test_macos_o_unique_refuses_hardlinked_sidecar(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            original = parent / "unrelated-user-file.bin"
            original.write_bytes(b"do not modify")
            os.link(original, parent / "checkpoint.lock")
            dir_fd = self._open_dir(parent)
            try:
                with self.assertRaises(OSError):
                    os.open(
                        "checkpoint.lock",
                        os.O_RDWR | os.O_NOFOLLOW | os.O_UNIQUE,
                        dir_fd=dir_fd,
                    )
                self.assertEqual(original.read_bytes(), b"do not modify")
            finally:
                os.close(dir_fd)

    @unittest.skipUnless(
        sys.platform == "darwin" and hasattr(os, "O_NOFOLLOW_ANY"),
        "requires macOS O_NOFOLLOW_ANY exposed by Python",
    )
    def test_macos_o_nofollow_any_rejects_symlink_in_parent_path(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            real_dir = parent / "real"
            alias_dir = parent / "alias"
            real_dir.mkdir()
            (real_dir / "checkpoint.lock").write_bytes(b"safe data")
            alias_dir.symlink_to(real_dir, target_is_directory=True)
            with self.assertRaises(OSError):
                os.open(
                    str(alias_dir / "checkpoint.lock"),
                    os.O_RDONLY | os.O_NOFOLLOW_ANY,
                )
            self.assertEqual((real_dir / "checkpoint.lock").read_bytes(), b"safe data")


    @unittest.skipUnless(
        _has_posix_dirfd_support() and hasattr(os, "O_NOFOLLOW"),
        "requires POSIX dir_fd and O_NOFOLLOW",
    )
    def test_path_can_change_after_last_identity_check_and_split_lock_domains(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            (parent / "checkpoint.lock").write_bytes(b"original sidecar")
            dir_fd = self._open_dir(parent)

            def replace_sidecar_after_final_check():
                os.rename(
                    "checkpoint.lock", "checkpoint.displaced.lock",
                    src_dir_fd=dir_fd, dst_dir_fd=dir_fd,
                )
                self._write_at(dir_fd, "checkpoint.lock", b"replacement sidecar")

            first_fd = None
            second_fd = None
            try:
                # The hook runs after the helper's final identity check but before
                # it returns the still-locked FD to its caller.
                first_fd = _open_verified_sidecar_at(
                    dir_fd,
                    "checkpoint.lock",
                    before_return=replace_sidecar_after_final_check,
                )
                # A second process now opens the new path inode and can acquire
                # an exclusive lock even while first_fd still locks the displaced inode.
                second_fd = _open_verified_sidecar_at(dir_fd, "checkpoint.lock")
                first_info = os.fstat(first_fd)
                second_info = os.fstat(second_fd)
                self.assertNotEqual(
                    (first_info.st_dev, first_info.st_ino),
                    (second_info.st_dev, second_info.st_ino),
                )
            finally:
                import fcntl
                for fd in (second_fd, first_fd):
                    if fd is not None:
                        fcntl.flock(fd, fcntl.LOCK_UN)
                        os.close(fd)
                os.close(dir_fd)


    @unittest.skipUnless(
        _has_posix_dirfd_support() and hasattr(os, "O_NOFOLLOW"),
        "requires POSIX dir_fd and O_NOFOLLOW",
    )
    def test_parent_directory_without_write_permission_rejects_new_sidecar(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            dir_fd = self._open_dir(parent)
            try:
                os.chmod(parent, 0o500)
                try:
                    with self.assertRaises(PermissionError):
                        _open_verified_sidecar_at(dir_fd, "checkpoint.lock")
                    self.assertFalse((parent / "checkpoint.lock").exists())
                finally:
                    os.chmod(parent, 0o700)
            finally:
                os.close(dir_fd)

    @unittest.skipUnless(
        _has_posix_dirfd_support() and hasattr(os, "O_NOFOLLOW"),
        "requires POSIX dir_fd and O_NOFOLLOW",
    )
    def test_parent_directory_without_write_permission_blocks_sidecar_rename(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            (parent / "checkpoint.lock").write_bytes(b"persistent lock object")
            dir_fd = self._open_dir(parent)
            try:
                os.chmod(parent, 0o500)
                try:
                    fd = _open_verified_sidecar_at(dir_fd, "checkpoint.lock")
                    try:
                        import fcntl
                        with self.assertRaises(PermissionError):
                            os.rename(
                                "checkpoint.lock", "checkpoint.moved.lock",
                                src_dir_fd=dir_fd, dst_dir_fd=dir_fd,
                            )
                        self.assertTrue((parent / "checkpoint.lock").exists())
                        self.assertFalse((parent / "checkpoint.moved.lock").exists())
                        self.assertEqual(os.fstat(fd).st_nlink, 1)
                    finally:
                        import fcntl
                        fcntl.flock(fd, fcntl.LOCK_UN)
                        os.close(fd)
                finally:
                    os.chmod(parent, 0o700)
            finally:
                os.close(dir_fd)


    @unittest.skipUnless(
        _has_posix_dirfd_support() and hasattr(os, "O_NOFOLLOW"),
        "requires POSIX dir_fd and O_NOFOLLOW",
    )
    def test_candidate_parent_guard_accepts_effective_user_owned_non_writable_directory(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            os.chmod(parent, 0o755)
            dir_fd = self._open_dir(parent)
            try:
                info = _validate_sidecar_parent_at(dir_fd)
                self.assertEqual(info.st_uid, os.geteuid())
                self.assertFalse(info.st_mode & 0o022)
            finally:
                os.close(dir_fd)

    @unittest.skipUnless(
        _has_posix_dirfd_support() and hasattr(os, "O_NOFOLLOW"),
        "requires POSIX dir_fd and O_NOFOLLOW",
    )
    def test_candidate_parent_guard_rejects_group_or_world_writable_directory(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            os.chmod(parent, 0o777)
            dir_fd = self._open_dir(parent)
            try:
                with self.assertRaisesRegex(RuntimeError, "group/world writable"):
                    _open_verified_sidecar_at(dir_fd, "checkpoint.lock")
                self.assertFalse((parent / "checkpoint.lock").exists())
            finally:
                os.close(dir_fd)
                os.chmod(parent, 0o700)

    @unittest.skipUnless(
        _has_posix_dirfd_support() and hasattr(os, "O_NOFOLLOW"),
        "requires POSIX dir_fd and O_NOFOLLOW",
    )
    def test_same_uid_actor_can_add_hardlink_after_final_check(self):
        with tempfile.TemporaryDirectory() as root:
            parent = Path(root)
            dir_fd = self._open_dir(parent)
            fd = None
            try:
                def add_alias_after_final_check():
                    os.link(
                        "checkpoint.lock",
                        "unrelated-user-file.bin",
                        src_dir_fd=dir_fd,
                        dst_dir_fd=dir_fd,
                        follow_symlinks=False,
                    )

                fd = _open_verified_sidecar_at(
                    dir_fd, "checkpoint.lock",
                    before_return=add_alias_after_final_check,
                )
                self.assertEqual(os.fstat(fd).st_nlink, 2)
                os.ftruncate(fd, 0)
                os.write(fd, b"lock metadata after final check")
                self.assertEqual(
                    self._read_at(dir_fd, "unrelated-user-file.bin"),
                    b"lock metadata after final check",
                )
            finally:
                if fd is not None:
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_UN)
                    os.close(fd)
                os.close(dir_fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
