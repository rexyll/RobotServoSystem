#!/usr/bin/env python3
"""Linux O_TMPFILE linkat behavior across bind mounts of one filesystem."""
from __future__ import annotations

import ctypes
import errno
import os
import subprocess
import sys
import tempfile
import unittest

AT_FDCWD = -100
AT_SYMLINK_FOLLOW = 0x400
CLONE_NEWNS = 0x00020000
MS_BIND = 4096
MS_REC = 16384
MS_PRIVATE = 1 << 18
MNT_DETACH = 2

_LIBC = ctypes.CDLL(None, use_errno=True)
_UNSHARE = _LIBC.unshare
_UNSHARE.argtypes = [ctypes.c_int]
_UNSHARE.restype = ctypes.c_int
_MOUNT = _LIBC.mount
_MOUNT.argtypes = [
    ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p,
    ctypes.c_ulong, ctypes.c_void_p,
]
_MOUNT.restype = ctypes.c_int
_UMOUNT2 = _LIBC.umount2
_UMOUNT2.argtypes = [ctypes.c_char_p, ctypes.c_int]
_UMOUNT2.restype = ctypes.c_int
_LINKAT = _LIBC.linkat
_LINKAT.argtypes = [
    ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
]
_LINKAT.restype = ctypes.c_int


def _raise_errno(path: str) -> OSError:
    error_number = ctypes.get_errno()
    return OSError(error_number, os.strerror(error_number), path)


def _mount(source: str | None, target: str, flags: int) -> None:
    ctypes.set_errno(0)
    rc = _MOUNT(
        None if source is None else os.fsencode(source),
        os.fsencode(target),
        None,
        flags,
        None,
    )
    if rc != 0:
        raise _raise_errno(target)


def _mount_id(fd: int) -> int:
    with open(f"/proc/self/fdinfo/{fd}", "r", encoding="ascii") as stream:
        for line in stream:
            if line.startswith("mnt_id:"):
                return int(line.split(":", 1)[1].strip())
    raise RuntimeError(f"mnt_id missing for fd {fd}")


def _linkat_procfs(source_fd: int, destination_dir_fd: int, name: str) -> None:
    ctypes.set_errno(0)
    rc = _LINKAT(
        AT_FDCWD,
        os.fsencode(f"/proc/self/fd/{source_fd}"),
        destination_dir_fd,
        os.fsencode(name),
        AT_SYMLINK_FOLLOW,
    )
    if rc != 0:
        raise _raise_errno(name)


def _run_isolated_bind_mount_probe() -> int:
    """Exit 77 means the runner lacks mount capability; 0 means verified."""
    if not sys.platform.startswith("linux") or not hasattr(os, "O_TMPFILE"):
        print("SKIP: Linux O_TMPFILE is required")
        return 77
    if os.geteuid() != 0:
        print("SKIP: root is required to create a bind mount")
        return 77
    if not os.path.isdir("/proc/self/fdinfo") or not os.path.isdir("/proc/self/fd"):
        print("SKIP: procfs fd/fdinfo is required")
        return 77

    ctypes.set_errno(0)
    if _UNSHARE(CLONE_NEWNS) != 0:
        exc = _raise_errno("unshare(CLONE_NEWNS)")
        if exc.errno in (errno.EPERM, errno.EINVAL, errno.ENOSYS):
            print(f"SKIP: private mount namespace unavailable: {exc}")
            return 77
        raise exc

    try:
        # Prevent mount/unmount events from propagating outside this namespace.
        _mount(None, "/", MS_REC | MS_PRIVATE)
    except OSError as exc:
        if exc.errno in (errno.EPERM, errno.EINVAL, errno.ENOSYS):
            print(f"SKIP: cannot privatize mount namespace: {exc}")
            return 77
        raise

    temp_root = tempfile.mkdtemp(prefix="servo-otmpfile-bindmount-")
    source_dir = os.path.join(temp_root, "source")
    bind_target = os.path.join(temp_root, "bind-target")
    os.mkdir(source_dir, 0o700)
    os.mkdir(bind_target, 0o700)
    mounted = False
    source_fd = source_dir_fd = bind_dir_fd = -1
    try:
        try:
            _mount(source_dir, bind_target, MS_BIND)
        except OSError as exc:
            if exc.errno in (errno.EPERM, errno.EACCES, errno.EINVAL, errno.ENOSYS):
                print(f"SKIP: bind mount unavailable in isolated namespace: {exc}")
                return 77
            raise
        mounted = True

        source_dir_fd = os.open(source_dir, os.O_RDONLY | os.O_DIRECTORY)
        bind_dir_fd = os.open(bind_target, os.O_RDONLY | os.O_DIRECTORY)
        source_stat = os.fstat(source_dir_fd)
        bind_stat = os.fstat(bind_dir_fd)
        source_mnt_id = _mount_id(source_dir_fd)
        bind_mnt_id = _mount_id(bind_dir_fd)
        if source_stat.st_dev != bind_stat.st_dev:
            raise AssertionError("bind mount unexpectedly changed st_dev")
        if source_mnt_id == bind_mnt_id:
            raise AssertionError("bind mount did not create a distinct mount ID")

        try:
            source_fd = os.open(
                source_dir,
                os.O_TMPFILE | os.O_RDWR | getattr(os, "O_CLOEXEC", 0),
                0o600,
            )
        except OSError as exc:
            if exc.errno in (
                errno.EOPNOTSUPP, errno.ENOTSUP, errno.EINVAL,
                errno.EISDIR, errno.ENOSYS,
            ):
                print(f"SKIP: source filesystem lacks O_TMPFILE: {exc}")
                return 77
            raise

        payload = b"same-st_dev-distinct-mount-id-must-return-EXDEV"
        os.write(source_fd, payload)
        before = os.fstat(source_fd)
        if before.st_nlink != 0:
            raise AssertionError("anonymous inode unexpectedly has a link")

        try:
            _linkat_procfs(source_fd, bind_dir_fd, "unexpected.bin")
        except OSError as exc:
            if exc.errno != errno.EXDEV:
                raise AssertionError(f"expected EXDEV, got {exc!r}") from exc
        else:
            raise AssertionError("linkat unexpectedly crossed distinct bind mounts")

        after = os.fstat(source_fd)
        if (after.st_dev, after.st_ino, after.st_nlink) != (
            before.st_dev, before.st_ino, 0
        ):
            raise AssertionError("EXDEV changed inode identity or link count")
        if os.listdir(source_dir) or os.listdir(bind_target):
            raise AssertionError("failed linkat left a directory entry")
        os.lseek(source_fd, 0, os.SEEK_SET)
        if os.read(source_fd, len(payload)) != payload:
            raise AssertionError("anonymous inode payload changed after EXDEV")

        print(
            "PASS: same st_dev, different mnt_id, linkat returned EXDEV; "
            f"st_dev={source_stat.st_dev}, source_mnt_id={source_mnt_id}, "
            f"bind_mnt_id={bind_mnt_id}, st_nlink remained 0"
        )
        return 0
    finally:
        for fd in (source_fd, source_dir_fd, bind_dir_fd):
            if fd >= 0:
                os.close(fd)
        if mounted:
            ctypes.set_errno(0)
            if _UMOUNT2(os.fsencode(bind_target), MNT_DETACH) != 0:
                print(
                    f"WARNING: umount2 failed: {_raise_errno(bind_target)}",
                    file=sys.stderr,
                )
        # This child exits immediately; cleanup is best-effort inside its namespace.
        try:
            os.rmdir(bind_target)
            os.rmdir(source_dir)
            os.rmdir(temp_root)
        except OSError:
            pass


class OTmpfileBindMountTests(unittest.TestCase):
    def test_same_device_distinct_bind_mounts_reject_linkat_with_exdev(self) -> None:
        completed = subprocess.run(
            [sys.executable, os.path.abspath(__file__), "--bind-mount-child"],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        if completed.returncode == 77:
            self.skipTest(completed.stdout.strip() or "bind-mount test unavailable")
        self.assertEqual(completed.returncode, 0, completed.stdout)
        self.assertIn("PASS: same st_dev, different mnt_id", completed.stdout)


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--bind-mount-child":
        raise SystemExit(_run_isolated_bind_mount_probe())
    unittest.main(verbosity=2)
