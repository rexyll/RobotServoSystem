#!/usr/bin/env python3
"""Linux fs.protected_symlinks policy tests through inherited directory fds.

Run as root (sudo python -m unittest ...). The test reads, but never changes,
the host sysctl. Unprivileged lookups run in children dropped to nobody/daemon.
"""
from __future__ import annotations

import errno
import json
import os
import pwd
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHILD_OPEN = r"""
import json
import os
import sys

link_name, directory_fd, uid, gid = sys.argv[1:]
directory_fd = int(directory_fd)
uid = int(uid)
gid = int(gid)

try:
    os.setgroups([])
    os.setgid(gid)
    os.setuid(uid)
    fd = os.open(link_name, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0),
                 dir_fd=directory_fd)
    try:
        content = os.read(fd, 4096).decode("utf-8", errors="replace")
    finally:
        os.close(fd)
except OSError as exc:
    print(json.dumps({
        "outcome": "error",
        "errno": exc.errno,
        "message": str(exc),
        "ruid": os.getuid(),
        "euid": os.geteuid(),
    }, sort_keys=True))
else:
    print(json.dumps({
        "outcome": "opened",
        "content": content,
        "ruid": os.getuid(),
        "euid": os.geteuid(),
    }, sort_keys=True))
"""

class ProtectedSymlinksPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux fs.protected_symlinks is required")
        if os.geteuid() != 0:
            raise unittest.SkipTest("root harness required; workflow invokes sudo")
        sysctl = Path("/proc/sys/fs/protected_symlinks")
        if not sysctl.exists():
            raise unittest.SkipTest("fs.protected_symlinks sysctl unavailable")
        cls.sysctl_value = int(sysctl.read_text(encoding="ascii").strip())
        if cls.sysctl_value != 1:
            raise unittest.SkipTest(
                f"fs.protected_symlinks={cls.sysctl_value}; only enabled mode is tested"
            )
        try:
            cls.nobody = pwd.getpwnam("nobody")
            cls.daemon = pwd.getpwnam("daemon")
        except KeyError as exc:
            raise unittest.SkipTest(f"required system account unavailable: {exc}")

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-protected-symlinks-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        os.chmod(self.root, 0o711)
        self.target = self.root / "target.txt"
        self.target.write_text("protected-symlink-target", encoding="utf-8")
        os.chmod(self.target, 0o644)

    def _make_link_dir(self, name: str, mode: int) -> tuple[Path, int]:
        path = self.root / name
        path.mkdir()
        os.chown(path, os.getuid(), os.getgid())
        os.chmod(path, mode)
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        return path, fd

    def _make_link(self, directory: Path, name: str, owner) -> None:
        link_path = directory / name
        os.symlink(str(self.target), link_path)
        os.chown(
            link_path, owner.pw_uid, owner.pw_gid, follow_symlinks=False
        )
        st = os.lstat(link_path)
        self.assertEqual(st.st_uid, owner.pw_uid)

    def _open_as(self, directory_fd: int, link_name: str, account) -> dict:
        completed = subprocess.run(
            [
                sys.executable, "-c", CHILD_OPEN, link_name, str(directory_fd),
                str(account.pw_uid), str(account.pw_gid),
            ],
            pass_fds=(directory_fd,),
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(
            completed.returncode, 0,
            msg=f"child failed: stdout={completed.stdout!r} stderr={completed.stderr!r}",
        )
        result = json.loads(completed.stdout.strip())
        self.assertEqual(result["euid"], account.pw_uid)
        self.assertEqual(result["ruid"], account.pw_uid)
        return result

    def test_follower_matching_symlink_owner_can_follow_in_sticky_world_writable_dir(self):
        directory, directory_fd = self._make_link_dir("sticky-owned-link", 0o1777)
        try:
            self._make_link(directory, "target-link", self.nobody)
            self.assertNotEqual(os.stat(directory).st_uid, self.nobody.pw_uid)
            result = self._open_as(directory_fd, "target-link", self.nobody)
            self.assertEqual(result["outcome"], "opened")
            self.assertEqual(result["content"], "protected-symlink-target")
        finally:
            os.close(directory_fd)

    def test_symlink_owner_matching_parent_directory_owner_allows_other_follower(self):
        directory, directory_fd = self._make_link_dir("sticky-dir-owner-match", 0o1777)
        try:
            self._make_link(directory, "target-link", pwd.getpwuid(os.getuid()))
            self.assertEqual(
                os.lstat(directory / "target-link").st_uid,
                os.stat(directory).st_uid,
            )
            result = self._open_as(directory_fd, "target-link", self.nobody)
            self.assertEqual(result["outcome"], "opened")
            self.assertEqual(result["content"], "protected-symlink-target")
        finally:
            os.close(directory_fd)

    def test_unrelated_follower_is_denied_in_sticky_world_writable_dir(self):
        directory, directory_fd = self._make_link_dir("sticky-denied", 0o1777)
        try:
            self._make_link(directory, "target-link", self.nobody)
            self.assertNotEqual(os.stat(directory).st_uid, self.nobody.pw_uid)
            self.assertNotEqual(self.daemon.pw_uid, self.nobody.pw_uid)
            result = self._open_as(directory_fd, "target-link", self.daemon)
            self.assertEqual(result["outcome"], "error", result)
            self.assertEqual(result["errno"], errno.EACCES)
        finally:
            os.close(directory_fd)

    def test_protection_does_not_apply_when_directory_is_not_sticky_or_not_world_writable(self):
        for name, mode in (
            ("nonsticky-world-write", 0o777),
            ("sticky-not-world-write", 0o1755),
        ):
            with self.subTest(directory=name, mode=oct(mode)):
                directory, directory_fd = self._make_link_dir(name, mode)
                try:
                    self._make_link(directory, "target-link", self.nobody)
                    result = self._open_as(directory_fd, "target-link", self.daemon)
                    self.assertEqual(result["outcome"], "opened")
                    self.assertEqual(result["content"], "protected-symlink-target")
                finally:
                    os.close(directory_fd)

if __name__ == "__main__":
    unittest.main(verbosity=2)
