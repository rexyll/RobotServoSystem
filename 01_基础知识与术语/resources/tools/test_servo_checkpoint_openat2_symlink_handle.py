#!/usr/bin/env python3
"""Linux openat2 O_PATH|O_NOFOLLOW final symlink-handle tests."""

from __future__ import annotations

import ctypes
import errno
import os
import platform
import stat
import sys
import tempfile
import unittest

SYS_OPENAT2_X86_64 = 437
AT_FDCWD = -100
RESOLVE_NO_MAGICLINKS = 0x02
RESOLVE_NO_SYMLINKS = 0x04


class OpenHow(ctypes.Structure):
    _fields_ = [
        ("flags", ctypes.c_uint64),
        ("mode", ctypes.c_uint64),
        ("resolve", ctypes.c_uint64),
    ]


_LIBC = ctypes.CDLL(None, use_errno=True)
_SYSCALL = _LIBC.syscall
_SYSCALL.restype = ctypes.c_long
_READLINKAT = _LIBC.readlinkat
_READLINKAT.argtypes = [
    ctypes.c_int,
    ctypes.c_char_p,
    ctypes.c_void_p,
    ctypes.c_size_t,
]
_READLINKAT.restype = ctypes.c_ssize_t


def openat2(dirfd: int, path: str, flags: int, resolve: int) -> int:
    how = OpenHow()
    how.flags = flags
    how.mode = 0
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


def readlinkat_empty_path(link_fd: int, buffer_size: int = 4096) -> str:
    """Read the symlink referenced by an O_PATH|O_NOFOLLOW descriptor."""
    buffer = ctypes.create_string_buffer(buffer_size)
    ctypes.set_errno(0)
    result = _READLINKAT(
        ctypes.c_int(link_fd),
        ctypes.c_char_p(b""),
        ctypes.cast(buffer, ctypes.c_void_p),
        ctypes.c_size_t(buffer_size),
    )
    if result < 0:
        error_number = ctypes.get_errno()
        raise OSError(error_number, os.strerror(error_number))
    if result == buffer_size:
        raise ValueError("readlinkat buffer may have truncated the link target")
    return bytes(buffer.raw[:result]).decode(errors="surrogateescape")


class Openat2SymlinkHandleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux openat2 is required")
        if platform.machine().lower() not in ("x86_64", "amd64"):
            raise unittest.SkipTest("SYS_openat2 mapping is currently x86_64 only")
        if not hasattr(os, "O_PATH"):
            raise unittest.SkipTest("Python exposes no O_PATH constant on this platform")
        try:
            probe = openat2(
                AT_FDCWD,
                ".",
                os.O_RDONLY | getattr(os, "O_CLOEXEC", 0),
                0,
            )
        except OSError as exc:
            if exc.errno == errno.ENOSYS:
                raise unittest.SkipTest("kernel does not implement openat2 (Linux 5.6+)")
            raise
        else:
            os.close(probe)

    def assert_open_errno(self, expected_errno: int, dirfd: int, path: str,
                          flags: int, resolve: int) -> None:
        try:
            fd = openat2(dirfd, path, flags, resolve)
        except OSError as exc:
            self.assertEqual(exc.errno, expected_errno, msg=f"path={path!r}: {exc}")
        else:
            os.close(fd)
            self.fail(f"openat2 unexpectedly accepted {path!r}")

    def test_final_symlink_fd_pins_link_inode_and_empty_path_readlinkat_survives_replace(self):
        with tempfile.TemporaryDirectory(prefix="servo-openat2-linkfd-") as base:
            root = os.path.join(base, "trusted")
            inside = os.path.join(root, "inside")
            outside = os.path.join(base, "outside")
            os.mkdir(root)
            os.mkdir(inside)
            os.mkdir(outside)
            with open(os.path.join(inside, "marker"), "wb") as stream:
                stream.write(b"inside")
            with open(os.path.join(outside, "marker"), "wb") as stream:
                stream.write(b"outside")

            link_path = os.path.join(root, "pivot")
            original_target = "../outside/marker"
            os.symlink(original_target, link_path)
            root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
            link_fd = -1
            try:
                link_fd = openat2(
                    root_fd,
                    "pivot",
                    os.O_PATH | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0),
                    RESOLVE_NO_SYMLINKS,
                )
                pinned = os.fstat(link_fd)
                self.assertTrue(stat.S_ISLNK(pinned.st_mode))
                self.assertEqual(readlinkat_empty_path(link_fd), original_target)
                self.assertEqual(
                    (pinned.st_dev, pinned.st_ino),
                    (os.lstat(link_path).st_dev, os.lstat(link_path).st_ino),
                )

                replacement = os.path.join(root, ".pivot-replacement")
                new_target = "inside/marker"
                os.symlink(new_target, replacement)
                os.replace(replacement, link_path)

                path_stat = os.lstat(link_path)
                self.assertNotEqual(
                    (pinned.st_dev, pinned.st_ino),
                    (path_stat.st_dev, path_stat.st_ino),
                )
                self.assertEqual(os.readlink(link_path), new_target)
                # The descriptor still refers to the old symlink inode.
                self.assertEqual(
                    (os.fstat(link_fd).st_dev, os.fstat(link_fd).st_ino),
                    (pinned.st_dev, pinned.st_ino),
                )
                self.assertEqual(readlinkat_empty_path(link_fd), original_target)
            finally:
                if link_fd >= 0:
                    os.close(link_fd)
                os.close(root_fd)

    def test_o_path_final_symlink_exception_does_not_allow_intermediate_symlinks(self):
        with tempfile.TemporaryDirectory(prefix="servo-openat2-linkfd-components-") as root:
            real_dir = os.path.join(root, "real")
            os.mkdir(real_dir)
            with open(os.path.join(real_dir, "marker"), "wb") as stream:
                stream.write(b"payload")
            os.symlink("real", os.path.join(root, "dir-link"))
            os.symlink("real/marker", os.path.join(root, "final-link"))

            root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
            try:
                # Final-component symlink is returned as an O_PATH handle.
                final_fd = openat2(
                    root_fd,
                    "final-link",
                    os.O_PATH | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0),
                    RESOLVE_NO_SYMLINKS,
                )
                try:
                    self.assertTrue(stat.S_ISLNK(os.fstat(final_fd).st_mode))
                    self.assertEqual(readlinkat_empty_path(final_fd), "real/marker")
                finally:
                    os.close(final_fd)

                # The exception applies only to the trailing basename.
                self.assert_open_errno(
                    errno.ELOOP,
                    root_fd,
                    "dir-link/marker",
                    os.O_PATH | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0),
                    RESOLVE_NO_SYMLINKS,
                )
                self.assert_open_errno(
                    errno.ELOOP,
                    root_fd,
                    "final-link",
                    os.O_RDONLY | getattr(os, "O_CLOEXEC", 0),
                    RESOLVE_NO_SYMLINKS,
                )
            finally:
                os.close(root_fd)

    def test_no_magiclinks_allows_pinned_handle_to_final_procfs_magic_link(self):
        proc_path = f"/proc/{os.getpid()}/fd"
        if not os.path.isdir(proc_path):
            self.skipTest("procfs fd magic links are unavailable")
        with tempfile.TemporaryDirectory(prefix="servo-openat2-magiclink-handle-") as root:
            target_path = os.path.join(root, "target")
            with open(target_path, "wb") as stream:
                stream.write(b"target-content")
            target_fd = os.open(target_path, os.O_RDONLY)
            magic_path = f"/proc/{os.getpid()}/fd/{target_fd}"
            try:
                self.assert_open_errno(
                    errno.ELOOP,
                    AT_FDCWD,
                    magic_path,
                    os.O_RDONLY | getattr(os, "O_CLOEXEC", 0),
                    RESOLVE_NO_MAGICLINKS,
                )

                # O_PATH|O_NOFOLLOW returns a handle to the final magic link
                # itself rather than traversing it to the target file.
                magic_fd = openat2(
                    AT_FDCWD,
                    magic_path,
                    os.O_PATH | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0),
                    RESOLVE_NO_MAGICLINKS,
                )
                try:
                    self.assertTrue(stat.S_ISLNK(os.fstat(magic_fd).st_mode))
                    self.assertTrue(readlinkat_empty_path(magic_fd))
                finally:
                    os.close(magic_fd)
            finally:
                os.close(target_fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
