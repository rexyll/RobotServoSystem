#!/usr/bin/env python3
"""Linux fs.protected_hardlinks policy tests.

Run as root (sudo python -m unittest ...). The test reads, but never changes,
the host sysctl. Unprivileged attempts run in a child dropped to nobody.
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

CHILD_LINK = r"""
import json
import os
import sys
source, destination_name, destination_fd, uid, gid = sys.argv[1:]
destination_fd = int(destination_fd)
uid = int(uid)
gid = int(gid)
try:
    os.setgroups([])
    os.setgid(gid)
    os.setuid(uid)
    os.link(source, destination_name, dst_dir_fd=destination_fd)
except OSError as exc:
    print(json.dumps({
        "outcome": "error",
        "errno": exc.errno,
        "message": str(exc),
        "ruid": os.getuid(),
        "euid": os.geteuid(),
        "rgid": os.getgid(),
    }, sort_keys=True))
else:
    print(json.dumps({
        "outcome": "linked",
        "ruid": os.getuid(),
        "euid": os.geteuid(),
        "rgid": os.getgid(),
    }, sort_keys=True))
"""

class ProtectedHardlinksPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux fs.protected_hardlinks is required")
        if os.geteuid() != 0:
            raise unittest.SkipTest("root harness required; workflow invokes sudo")
        sysctl = Path("/proc/sys/fs/protected_hardlinks")
        if not sysctl.exists():
            raise unittest.SkipTest("fs.protected_hardlinks sysctl unavailable")
        cls.sysctl_value = int(sysctl.read_text(encoding="ascii").strip())
        if cls.sysctl_value != 1:
            raise unittest.SkipTest(
                f"fs.protected_hardlinks={cls.sysctl_value}; only enabled mode is tested"
            )
        try:
            cls.nobody = pwd.getpwnam("nobody")
        except KeyError:
            raise unittest.SkipTest("nobody account unavailable")
        if os.link not in os.supports_dir_fd:
            raise unittest.SkipTest("os.link dst_dir_fd support unavailable")
        status = Path("/proc/self/status").read_text(encoding="ascii")
        cap_line = next(
            (line for line in status.splitlines() if line.startswith("CapEff:")),
            None,
        )
        if cap_line is None:
            raise unittest.SkipTest("cannot inspect effective capabilities")
        cls.cap_eff = int(cap_line.split()[1], 16)
        cls.has_cap_fowner = bool(cls.cap_eff & (1 << 3))

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-protected-hardlinks-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        os.chmod(self.root, 0o711)

    def _make_source(self, name: str, mode: int, owner=None) -> Path:
        path = self.root / name
        path.write_bytes(b"protected-hardlink-fixture")
        if owner is not None:
            os.chown(path, owner[0], owner[1])
        os.chmod(path, mode)
        return path

    def _make_destination(self, name: str, uid: int, gid: int):
        path = self.root / name
        path.mkdir()
        os.chown(path, uid, gid)
        os.chmod(path, 0o777)
        return path, os.open(path, os.O_RDONLY | os.O_DIRECTORY)

    def _unprivileged_link(self, source: Path, destination_name: str):
        destination_dir, destination_fd = self._make_destination(
            "dest-" + destination_name, self.nobody.pw_uid, self.nobody.pw_gid
        )
        try:
            completed = subprocess.run(
                [
                    sys.executable, "-c", CHILD_LINK, str(source), destination_name,
                    str(destination_fd), str(self.nobody.pw_uid),
                    str(self.nobody.pw_gid),
                ],
                pass_fds=(destination_fd,),
                check=False,
                capture_output=True,
                text=True,
                timeout=10,
            )
        finally:
            os.close(destination_fd)
        self.assertEqual(
            completed.returncode, 0,
            msg=f"child failed: stdout={completed.stdout!r} stderr={completed.stderr!r}",
        )
        result = json.loads(completed.stdout.strip())
        self.assertEqual(result["euid"], self.nobody.pw_uid)
        self.assertEqual(result["ruid"], self.nobody.pw_uid)
        return result, destination_dir / destination_name

    def _assert_linked_to_same_inode(self, source: Path, alias: Path) -> None:
        self.assertTrue(alias.exists(), f"expected hardlink {alias}")
        source_stat = os.stat(source, follow_symlinks=False)
        alias_stat = os.stat(alias, follow_symlinks=False)
        self.assertEqual(
            (alias_stat.st_dev, alias_stat.st_ino),
            (source_stat.st_dev, source_stat.st_ino),
        )

    def test_nonowner_requires_both_read_and_write_access(self):
        readonly = self._make_source("readonly.txt", 0o644)
        result, alias = self._unprivileged_link(readonly, "readonly-link")
        self.assertEqual(result["outcome"], "error")
        self.assertEqual(result["errno"], errno.EPERM)
        self.assertFalse(alias.exists())

        readwrite = self._make_source("readwrite.txt", 0o666)
        result, alias = self._unprivileged_link(readwrite, "readwrite-link")
        self.assertEqual(result["outcome"], "linked")
        self._assert_linked_to_same_inode(readwrite, alias)

    def test_owner_match_allows_link_without_other_users_access(self):
        owned = self._make_source(
            "nobody-owned.txt", 0o600,
            (self.nobody.pw_uid, self.nobody.pw_gid),
        )
        result, alias = self._unprivileged_link(owned, "owner-link")
        self.assertEqual(result["outcome"], "linked")
        self._assert_linked_to_same_inode(owned, alias)

    def test_nonowner_readwrite_is_not_enough_for_setid_targets(self):
        setuid_file = self._make_source("setuid.txt", 0o4777)
        setgid_exec_file = self._make_source("setgid-exec.txt", 0o2777)
        self.assertTrue(os.stat(setuid_file).st_mode & 0o4000)
        self.assertEqual(os.stat(setgid_exec_file).st_mode & 0o3000, 0o2000)
        for source, alias_name in (
            (setuid_file, "setuid-denied"),
            (setgid_exec_file, "setgid-exec-denied"),
        ):
            with self.subTest(source=source.name):
                result, alias = self._unprivileged_link(source, alias_name)
                self.assertEqual(result["outcome"], "error", result)
                self.assertEqual(result["errno"], errno.EPERM)
                self.assertFalse(alias.exists())

    def test_cap_fowner_bypasses_protected_hardlinks_restriction(self):
        if not self.has_cap_fowner:
            self.skipTest("root harness lacks effective CAP_FOWNER")
        protected = self._make_source("cap-fowner-setuid.txt", 0o4777)
        destination_dir, destination_fd = self._make_destination(
            "root-destination", os.getuid(), os.getgid()
        )
        try:
            os.link(str(protected), "cap-fowner-link", dst_dir_fd=destination_fd)
        finally:
            os.close(destination_fd)
        self._assert_linked_to_same_inode(
            protected, destination_dir / "cap-fowner-link"
        )

if __name__ == "__main__":
    unittest.main(verbosity=2)
