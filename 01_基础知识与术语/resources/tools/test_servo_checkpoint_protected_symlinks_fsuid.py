#!/usr/bin/env python3
"""Linux protected_symlinks compares filesystem UID, not effective UID.

Run as root (sudo python -m unittest ...). Children keep EUID=daemon while
switching FSUID between nobody and daemon, then follow the same symlink via
an inherited directory fd. The host sysctl is only read, never changed.
"""
from __future__ import annotations

import ctypes
import errno
import json
import os
import pwd
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHILD_OPEN_WITH_FSUID = r"""
import ctypes
import json
import os
import sys

link_name, directory_fd, real_uid, effective_uid, saved_uid, real_gid, effective_gid, saved_gid, requested_fsuid = sys.argv[1:]
directory_fd = int(directory_fd)
real_uid = int(real_uid)
effective_uid = int(effective_uid)
saved_uid = int(saved_uid)
real_gid = int(real_gid)
effective_gid = int(effective_gid)
saved_gid = int(saved_gid)
requested_fsuid = int(requested_fsuid)

os.setgroups([])
os.setresgid(real_gid, effective_gid, saved_gid)
os.setresuid(real_uid, effective_uid, saved_uid)

libc = ctypes.CDLL(None, use_errno=True)
setfsuid = libc.setfsuid
setfsuid.argtypes = [ctypes.c_uint]
setfsuid.restype = ctypes.c_int
setfsuid(ctypes.c_uint(requested_fsuid))

# Read kernel-reported credentials: real, effective, saved, filesystem UID.
with open("/proc/self/status", "r", encoding="ascii") as stream:
    uid_line = next(line for line in stream if line.startswith("Uid:"))
uid_values = [int(value) for value in uid_line.split()[1:]]
fsuid = uid_values[3]

try:
    fd = os.open(
        link_name,
        os.O_RDONLY | getattr(os, "O_CLOEXEC", 0),
        dir_fd=directory_fd,
    )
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
        "fsuid": fsuid,
    }, sort_keys=True))
else:
    print(json.dumps({
        "outcome": "opened",
        "content": content,
        "ruid": os.getuid(),
        "euid": os.geteuid(),
        "fsuid": fsuid,
    }, sort_keys=True))
"""

class ProtectedSymlinksFilesystemUidTests(unittest.TestCase):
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
        try:
            getattr(ctypes.CDLL(None), "setfsuid")
        except AttributeError:
            raise unittest.SkipTest("libc setfsuid wrapper unavailable")
        if not (hasattr(os, "setresuid") and hasattr(os, "setresgid")):
            raise unittest.SkipTest("setresuid/setresgid unavailable")

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-protected-symlinks-fsuid-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        os.chmod(self.root, 0o711)
        self.target = self.root / "target.txt"
        self.target.write_text("fsuid-protected-symlink-target", encoding="utf-8")
        os.chmod(self.target, 0o644)

    def _make_fixture(self):
        directory = self.root / "sticky"
        directory.mkdir()
        os.chown(directory, os.getuid(), os.getgid())
        os.chmod(directory, 0o1777)
        link = directory / "target-link"
        os.symlink(str(self.target), link)
        os.chown(
            link,
            self.nobody.pw_uid,
            self.nobody.pw_gid,
            follow_symlinks=False,
        )
        self.assertEqual(os.lstat(link).st_uid, self.nobody.pw_uid)
        self.assertEqual(os.stat(directory).st_uid, os.getuid())
        directory_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        return directory_fd

    def _open_with_fsuid(self, directory_fd: int, requested_fsuid: int) -> dict:
        completed = subprocess.run(
            [
                sys.executable, "-c", CHILD_OPEN_WITH_FSUID,
                "target-link", str(directory_fd),
                str(self.nobody.pw_uid), str(self.daemon.pw_uid),
                str(self.nobody.pw_uid),
                str(self.nobody.pw_gid), str(self.daemon.pw_gid),
                str(self.nobody.pw_gid), str(requested_fsuid),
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
        self.assertEqual(result["ruid"], self.nobody.pw_uid)
        self.assertEqual(result["euid"], self.daemon.pw_uid)
        return result

    def test_same_euid_different_fsuid_changes_symlink_follow_decision(self):
        directory_fd = self._make_fixture()
        try:
            # EUID remains daemon in both child processes. Only FSUID changes.
            allowed = self._open_with_fsuid(directory_fd, self.nobody.pw_uid)
            self.assertEqual(allowed["fsuid"], self.nobody.pw_uid)
            self.assertEqual(allowed["outcome"], "opened")
            self.assertEqual(allowed["content"], "fsuid-protected-symlink-target")

            denied = self._open_with_fsuid(directory_fd, self.daemon.pw_uid)
            self.assertEqual(denied["fsuid"], self.daemon.pw_uid)
            self.assertEqual(denied["outcome"], "error", denied)
            self.assertEqual(denied["errno"], errno.EACCES)
        finally:
            os.close(directory_fd)

    def test_fsuid_can_be_diverged_from_euid_without_changing_euid(self):
        directory_fd = self._make_fixture()
        try:
            result = self._open_with_fsuid(directory_fd, self.nobody.pw_uid)
            self.assertNotEqual(result["euid"], result["fsuid"])
            self.assertEqual(result["euid"], self.daemon.pw_uid)
            self.assertEqual(result["fsuid"], self.nobody.pw_uid)
            self.assertEqual(result["outcome"], "opened")
        finally:
            os.close(directory_fd)

if __name__ == "__main__":
    unittest.main(verbosity=2)
