#!/usr/bin/env python3
"""Linux openat2 RESOLVE_* path-resolution confinement experiments."""

from __future__ import annotations

import ctypes
import errno
import os
import platform
import sys
import tempfile
import unittest

SYS_OPENAT2_X86_64 = 437
AT_FDCWD = -100

RESOLVE_NO_XDEV = 0x01
RESOLVE_NO_MAGICLINKS = 0x02
RESOLVE_NO_SYMLINKS = 0x04
RESOLVE_BENEATH = 0x08
RESOLVE_IN_ROOT = 0x10


class OpenHow(ctypes.Structure):
    _fields_ = [
        ("flags", ctypes.c_uint64),
        ("mode", ctypes.c_uint64),
        ("resolve", ctypes.c_uint64),
    ]


_LIBC = ctypes.CDLL(None, use_errno=True)
_SYSCALL = _LIBC.syscall
_SYSCALL.restype = ctypes.c_long


def openat2(
    dirfd: int,
    path: str,
    *,
    flags: int = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0),
    mode: int = 0,
    resolve: int = 0,
) -> int:
    """Call Linux openat2(2) through libc syscall()."""
    how = OpenHow()  # zero-filled before setting known fields
    how.flags = flags
    how.mode = mode
    how.resolve = resolve
    ctypes.set_errno(0)
    result = _SYSCALL(
        ctypes.c_long(SYS_OPENAT2_X86_64),
        ctypes.c_int(dirfd),
        ctypes.c_char_p(os.fsencode(path)),
        ctypes.byref(how),
        ctypes.c_size_t(ctypes.sizeof(how)),
    )
    if result < 0:
        error_number = ctypes.get_errno()
        raise OSError(error_number, os.strerror(error_number), path)
    return int(result)


class Openat2ResolveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux openat2 is required")
        if platform.machine().lower() not in ("x86_64", "amd64"):
            raise unittest.SkipTest("SYS_openat2 mapping is currently x86_64 only")
        try:
            probe = openat2(
                AT_FDCWD,
                ".",
                flags=os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_CLOEXEC", 0),
            )
        except OSError as exc:
            if exc.errno == errno.ENOSYS:
                raise unittest.SkipTest("kernel does not implement openat2 (Linux 5.6+)")
            raise
        else:
            os.close(probe)

    def assert_open_errno(
        self, expected_errno: int, dirfd: int, path: str, resolve: int,
        flags: int | None = None,
    ) -> None:
        open_flags = flags if flags is not None else (
            os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
        )
        try:
            fd = openat2(dirfd, path, flags=open_flags, resolve=resolve)
        except OSError as exc:
            self.assertEqual(exc.errno, expected_errno, msg=f"path={path!r}: {exc}")
        else:
            os.close(fd)
            self.fail(
                f"openat2 unexpectedly accepted path={path!r}, resolve=0x{resolve:x}"
            )

    @staticmethod
    def read_fd(fd: int) -> bytes:
        try:
            return os.read(fd, 4096)
        finally:
            os.close(fd)

    def test_resolve_beneath_rejects_dotdot_absolute_paths_and_escape_symlinks(self):
        with tempfile.TemporaryDirectory(prefix="servo-openat2-beneath-") as base:
            root = os.path.join(base, "trusted")
            outside = os.path.join(base, "outside")
            os.mkdir(root)
            os.mkdir(outside)
            os.mkdir(os.path.join(root, "sub"))
            with open(os.path.join(root, "sub", "inside.txt"), "wb") as stream:
                stream.write(b"inside-root")
            with open(os.path.join(outside, "secret.txt"), "wb") as stream:
                stream.write(b"outside-root")
            os.symlink("../outside", os.path.join(root, "escape-dir"))
            os.symlink(
                os.path.join(outside, "secret.txt"),
                os.path.join(root, "escape-absolute"),
            )

            root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
            try:
                fd = openat2(root_fd, "sub/inside.txt", resolve=RESOLVE_BENEATH)
                self.assertEqual(self.read_fd(fd), b"inside-root")
                self.assert_open_errno(
                    errno.EXDEV, root_fd, "../outside/secret.txt", RESOLVE_BENEATH
                )
                self.assert_open_errno(
                    errno.EXDEV,
                    root_fd,
                    os.path.join(outside, "secret.txt"),
                    RESOLVE_BENEATH,
                )
                self.assert_open_errno(
                    errno.EXDEV, root_fd, "escape-dir/secret.txt", RESOLVE_BENEATH
                )
                self.assert_open_errno(
                    errno.EXDEV, root_fd, "escape-absolute", RESOLVE_BENEATH
                )
            finally:
                os.close(root_fd)

    def test_resolve_in_root_rebases_absolute_paths_and_clamps_dotdot(self):
        with tempfile.TemporaryDirectory(prefix="servo-openat2-in-root-") as base:
            root = os.path.join(base, "sandbox")
            os.mkdir(root)
            os.mkdir(os.path.join(root, "sub"))
            with open(os.path.join(root, "sub", "inside.txt"), "wb") as stream:
                stream.write(b"sandbox-sub")
            with open(os.path.join(root, "rooted.txt"), "wb") as stream:
                stream.write(b"sandbox-root")
            os.symlink("/sub/inside.txt", os.path.join(root, "absolute-link"))

            root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
            try:
                fd = openat2(root_fd, "/sub/inside.txt", resolve=RESOLVE_IN_ROOT)
                self.assertEqual(self.read_fd(fd), b"sandbox-sub")
                fd = openat2(root_fd, "absolute-link", resolve=RESOLVE_IN_ROOT)
                self.assertEqual(self.read_fd(fd), b"sandbox-sub")
                fd = openat2(root_fd, "../../rooted.txt", resolve=RESOLVE_IN_ROOT)
                self.assertEqual(self.read_fd(fd), b"sandbox-root")
            finally:
                os.close(root_fd)

    def test_no_symlinks_covers_intermediate_components_while_o_nofollow_does_not(self):
        with tempfile.TemporaryDirectory(prefix="servo-openat2-no-symlinks-") as root:
            real_dir = os.path.join(root, "real")
            os.mkdir(real_dir)
            with open(os.path.join(real_dir, "data.txt"), "wb") as stream:
                stream.write(b"through-intermediate-link")
            os.symlink("real", os.path.join(root, "dir-link"))
            os.symlink("real/data.txt", os.path.join(root, "final-link"))

            root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
            try:
                fd = openat2(
                    root_fd,
                    "dir-link/data.txt",
                    flags=os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0),
                )
                self.assertEqual(self.read_fd(fd), b"through-intermediate-link")
                self.assert_open_errno(
                    errno.ELOOP, root_fd, "dir-link/data.txt", RESOLVE_NO_SYMLINKS
                )
                self.assert_open_errno(
                    errno.ELOOP, root_fd, "final-link", RESOLVE_NO_SYMLINKS
                )
                self.assert_open_errno(
                    errno.ELOOP,
                    root_fd,
                    "final-link",
                    0,
                    flags=os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0),
                )
            finally:
                os.close(root_fd)

    def test_no_magiclinks_rejects_proc_fd_magic_link(self):
        if not os.path.isdir("/proc/self/fd"):
            self.skipTest("procfs fd magic links are unavailable")
        with tempfile.TemporaryDirectory(prefix="servo-openat2-magiclink-") as root:
            target_path = os.path.join(root, "target.txt")
            with open(target_path, "wb") as stream:
                stream.write(b"magic-link-target")
            root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
            target_fd = os.open(target_path, os.O_RDONLY)
            try:
                os.symlink(
                    f"/proc/self/fd/{target_fd}",
                    os.path.join(root, "proc-fd-link"),
                )
                fd = openat2(root_fd, "proc-fd-link")
                self.assertEqual(self.read_fd(fd), b"magic-link-target")
                self.assert_open_errno(
                    errno.ELOOP, root_fd, "proc-fd-link", RESOLVE_NO_MAGICLINKS
                )
            finally:
                os.close(target_fd)
                os.close(root_fd)

    def test_no_xdev_rejects_procfs_mount_traversal(self):
        if not os.path.exists("/proc/self/status"):
            self.skipTest("procfs is unavailable")
        with tempfile.TemporaryDirectory(prefix="servo-openat2-no-xdev-") as root:
            root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.symlink("/proc/self/status", os.path.join(root, "proc-status"))
                fd = openat2(root_fd, "proc-status")
                self.assertIn(b"Name:", self.read_fd(fd))
                if os.stat("/proc").st_dev == os.fstat(root_fd).st_dev:
                    self.skipTest(
                        "/proc and test directory report the same st_dev; "
                        "no reliable mount-crossing fixture"
                    )
                self.assert_open_errno(
                    errno.EXDEV, root_fd, "proc-status", RESOLVE_NO_XDEV
                )
            finally:
                os.close(root_fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
