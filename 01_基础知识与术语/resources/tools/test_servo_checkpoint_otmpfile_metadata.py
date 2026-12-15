#!/usr/bin/env python3
"""Linux O_TMPFILE creation-time mode, umask, POSIX ACL and setgid tests."""
from __future__ import annotations

import ctypes
import errno
import os
import stat
import struct
import sys
import tempfile
import unittest

ACL_XATTR_VERSION = 0x0002
ACL_USER_OBJ = 0x01
ACL_USER = 0x02
ACL_GROUP_OBJ = 0x04
ACL_GROUP = 0x08
ACL_MASK = 0x10
ACL_OTHER = 0x20
ACL_UNDEFINED_ID = 0xFFFFFFFF
AT_FDCWD = -100
AT_SYMLINK_FOLLOW = 0x400

_LIBC = ctypes.CDLL(None, use_errno=True)
_LINKAT = _LIBC.linkat
_LINKAT.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
_LINKAT.restype = ctypes.c_int


def encode_acl(entries: list[tuple[int, int, int]]) -> bytes:
    """Encode Linux system.posix_acl_{access,default} xattr format."""
    return struct.pack("<I", ACL_XATTR_VERSION) + b"".join(
        struct.pack("<HHI", tag, perm, ident) for tag, perm, ident in entries
    )


def decode_acl(raw: bytes) -> list[tuple[int, int, int]]:
    if len(raw) < 4 or (len(raw) - 4) % 8:
        raise ValueError("malformed POSIX ACL xattr")
    (version,) = struct.unpack_from("<I", raw, 0)
    if version != ACL_XATTR_VERSION:
        raise ValueError(f"unsupported POSIX ACL xattr version: {version}")
    return [struct.unpack_from("<HHI", raw, off) for off in range(4, len(raw), 8)]


def link_fd_via_procfs(source_fd: int, target_dir_fd: int, target_name: str) -> None:
    old_path = os.fsencode(f"/proc/self/fd/{source_fd}")
    new_path = os.fsencode(target_name)
    ctypes.set_errno(0)
    rc = _LINKAT(AT_FDCWD, old_path, target_dir_fd, new_path, AT_SYMLINK_FOLLOW)
    if rc != 0:
        error_number = ctypes.get_errno()
        raise OSError(error_number, os.strerror(error_number), target_name)


class OTmpfileMetadataInheritanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux O_TMPFILE is required")
        if not hasattr(os, "O_TMPFILE"):
            raise unittest.SkipTest("Python does not expose O_TMPFILE")
        if os.geteuid() != 0:
            raise unittest.SkipTest("root is required for controlled setgid test directories")

        cls.probe_dir = tempfile.TemporaryDirectory(prefix="servo-otmpfile-metadata-probe-")
        try:
            fd = os.open(cls.probe_dir.name, os.O_TMPFILE | os.O_RDWR, 0o600)
        except OSError as exc:
            cls.probe_dir.cleanup()
            if exc.errno in (
                errno.EOPNOTSUPP, errno.ENOTSUP, errno.EINVAL,
                errno.EISDIR, errno.ENOSYS,
            ):
                raise unittest.SkipTest(
                    f"temporary filesystem does not support O_TMPFILE: {exc}"
                )
            raise
        else:
            os.close(fd)

        if not os.path.isdir("/proc/self/fd"):
            raise unittest.SkipTest("/proc/self/fd is required for linkat publication")
        if not hasattr(os, "setxattr") or not hasattr(os, "getxattr"):
            raise unittest.SkipTest("Python xattr APIs are required for POSIX ACL tests")

    @classmethod
    def tearDownClass(cls) -> None:
        probe_dir = getattr(cls, "probe_dir", None)
        if probe_dir is not None:
            probe_dir.cleanup()

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-otmpfile-metadata-")
        self.addCleanup(self.temp.cleanup)
        self.root = self.temp.name

    def make_setgid_dir(self, name: str, gid: int) -> str:
        path = os.path.join(self.root, name)
        os.mkdir(path, 0o700)
        os.chown(path, 0, gid)
        os.chmod(path, 0o2770)
        return path

    def set_default_acl(
        self, directory: str, entries: list[tuple[int, int, int]]
    ) -> None:
        try:
            os.setxattr(
                directory, "system.posix_acl_default", encode_acl(entries)
            )
        except OSError as exc:
            if exc.errno in (
                errno.EOPNOTSUPP, errno.ENOTSUP, errno.EPERM, errno.ENOSYS
            ):
                self.skipTest(
                    f"filesystem does not support POSIX default ACL xattrs: {exc}"
                )
            raise

    def get_access_acl(self, path_or_fd: str | int) -> list[tuple[int, int, int]]:
        try:
            raw = os.getxattr(path_or_fd, "system.posix_acl_access")
        except OSError as exc:
            if exc.errno == getattr(errno, "ENODATA", -1):
                self.fail("expected an extended access ACL but none was present")
            raise
        return decode_acl(raw)

    @staticmethod
    def open_tmpfile(directory: str, mode: int) -> int:
        return os.open(
            directory,
            os.O_TMPFILE | os.O_RDWR | getattr(os, "O_CLOEXEC", 0),
            mode,
        )

    def test_without_default_acl_umask_and_setgid_parent_apply_to_otmpfile(self) -> None:
        parent_gid = 12345
        directory = self.make_setgid_dir("no-default-acl", parent_gid)
        old_umask = os.umask(0o027)
        try:
            fd = self.open_tmpfile(directory, 0o666)
            try:
                st = os.fstat(fd)
                self.assertEqual(stat.S_IMODE(st.st_mode), 0o640)
                self.assertEqual(st.st_uid, os.geteuid())
                self.assertEqual(st.st_gid, parent_gid)
                self.assertEqual(st.st_nlink, 0)
            finally:
                os.close(fd)

            control_path = os.path.join(directory, "ocreat-control")
            control_fd = os.open(
                control_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o666
            )
            try:
                control_st = os.fstat(control_fd)
                self.assertEqual(stat.S_IMODE(control_st.st_mode), 0o640)
                self.assertEqual(control_st.st_gid, parent_gid)
            finally:
                os.close(control_fd)
        finally:
            os.umask(old_umask)

    def test_default_acl_inheritance_overrides_umask_but_mode_caps_acl(self) -> None:
        directory = self.make_setgid_dir("default-acl-source", 12345)
        default_acl = [
            (ACL_USER_OBJ, 0o7, ACL_UNDEFINED_ID),
            (ACL_USER, 0o7, 42424),
            (ACL_GROUP_OBJ, 0o7, ACL_UNDEFINED_ID),
            (ACL_GROUP, 0o5, 55555),
            (ACL_MASK, 0o7, ACL_UNDEFINED_ID),
            (ACL_OTHER, 0o7, ACL_UNDEFINED_ID),
        ]
        self.set_default_acl(directory, default_acl)
        old_umask = os.umask(0o077)
        try:
            fd = self.open_tmpfile(directory, 0o660)
            try:
                st = os.fstat(fd)
                self.assertEqual(stat.S_IMODE(st.st_mode), 0o660)
                self.assertEqual(st.st_gid, 12345)
                acl = self.get_access_acl(fd)
                acl_map = {tag: (perm, ident) for tag, perm, ident in acl}
                self.assertEqual(acl_map[ACL_USER_OBJ][0], 0o6)
                self.assertEqual(acl_map[ACL_USER], (0o7, 42424))
                self.assertEqual(acl_map[ACL_GROUP_OBJ][0], 0o7)
                self.assertEqual(acl_map[ACL_GROUP], (0o5, 55555))
                self.assertEqual(acl_map[ACL_MASK][0], 0o6)
                self.assertEqual(acl_map[ACL_OTHER][0], 0o0)
            finally:
                os.close(fd)

            control_path = os.path.join(directory, "acl-control")
            control_fd = os.open(
                control_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o660
            )
            try:
                control_st = os.fstat(control_fd)
                self.assertEqual(stat.S_IMODE(control_st.st_mode), 0o660)
                self.assertEqual(self.get_access_acl(control_path), acl)
            finally:
                os.close(control_fd)
        finally:
            os.umask(old_umask)

    def test_linkat_preserves_creation_directory_metadata_not_destination_defaults(self) -> None:
        source_gid = 12345
        destination_gid = 23456
        source = self.make_setgid_dir("source-dir", source_gid)
        destination = self.make_setgid_dir("destination-dir", destination_gid)
        source_default_acl = [
            (ACL_USER_OBJ, 0o7, ACL_UNDEFINED_ID),
            (ACL_USER, 0o7, 42424),
            (ACL_GROUP_OBJ, 0o7, ACL_UNDEFINED_ID),
            (ACL_GROUP, 0o5, 55555),
            (ACL_MASK, 0o7, ACL_UNDEFINED_ID),
            (ACL_OTHER, 0o0, ACL_UNDEFINED_ID),
        ]
        destination_default_acl = [
            (ACL_USER_OBJ, 0o7, ACL_UNDEFINED_ID),
            (ACL_USER, 0o4, 52525),
            (ACL_GROUP_OBJ, 0o4, ACL_UNDEFINED_ID),
            (ACL_GROUP, 0o4, destination_gid),
            (ACL_MASK, 0o4, ACL_UNDEFINED_ID),
            (ACL_OTHER, 0o0, ACL_UNDEFINED_ID),
        ]
        self.set_default_acl(source, source_default_acl)
        self.set_default_acl(destination, destination_default_acl)

        old_umask = os.umask(0o077)
        tmp_fd = -1
        destination_fd = -1
        try:
            tmp_fd = self.open_tmpfile(source, 0o660)
            os.write(tmp_fd, b"prepared-using-source-metadata")
            os.fsync(tmp_fd)
            before = os.fstat(tmp_fd)
            before_acl = self.get_access_acl(tmp_fd)
            self.assertEqual(before.st_gid, source_gid)
            self.assertEqual(stat.S_IMODE(before.st_mode), 0o660)
            self.assertEqual(before.st_nlink, 0)

            destination_fd = os.open(
                destination, os.O_RDONLY | os.O_DIRECTORY
            )
            link_fd_via_procfs(tmp_fd, destination_fd, "published.bin")

            target_path = os.path.join(destination, "published.bin")
            after = os.stat(target_path, follow_symlinks=False)
            after_acl = self.get_access_acl(target_path)
            self.assertEqual(
                (after.st_dev, after.st_ino), (before.st_dev, before.st_ino)
            )
            self.assertEqual(after.st_uid, before.st_uid)
            self.assertEqual(after.st_gid, source_gid)
            self.assertNotEqual(after.st_gid, destination_gid)
            self.assertEqual(stat.S_IMODE(after.st_mode), 0o660)
            self.assertEqual(after.st_nlink, 1)
            self.assertEqual(after_acl, before_acl)
            with open(target_path, "rb") as stream:
                self.assertEqual(stream.read(), b"prepared-using-source-metadata")
        finally:
            if destination_fd >= 0:
                os.close(destination_fd)
            if tmp_fd >= 0:
                os.close(tmp_fd)
            os.umask(old_umask)


if __name__ == "__main__":
    unittest.main(verbosity=2)
