#!/usr/bin/env python3
"""Linux protected_regular / protected_fifos behavior through openat(dir_fd).

Run as root (sudo python -m unittest ...). The test reads, but never changes,
the host sysctls. Existing FIFO readers prevent O_NONBLOCK writer opens from
failing with ENXIO for reasons unrelated to protected_fifos.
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
name, directory_fd, flags, mode, uid, gid = sys.argv[1:]
directory_fd = int(directory_fd)
flags = int(flags)
mode = int(mode)
uid = int(uid)
gid = int(gid)
try:
    os.setgroups([])
    os.setgid(gid)
    os.setuid(uid)
    fd = os.open(name, flags, mode, dir_fd=directory_fd)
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
        "ruid": os.getuid(),
        "euid": os.geteuid(),
    }, sort_keys=True))
"""

class ProtectedRegularFifosPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("Linux protected_regular/protected_fifos required")
        if os.geteuid() != 0:
            raise unittest.SkipTest("root harness required; workflow invokes sudo")
        try:
            cls.nobody = pwd.getpwnam("nobody")
            cls.daemon = pwd.getpwnam("daemon")
        except KeyError as exc:
            raise unittest.SkipTest(f"required system account unavailable: {exc}")

        cls.protected_regular = cls._read_sysctl("protected_regular")
        cls.protected_fifos = cls._read_sysctl("protected_fifos")
        if cls.protected_regular not in (0, 1, 2):
            raise unittest.SkipTest(f"unexpected protected_regular value: {cls.protected_regular}")
        if cls.protected_fifos not in (0, 1, 2):
            raise unittest.SkipTest(f"unexpected protected_fifos value: {cls.protected_fifos}")

    @staticmethod
    def _read_sysctl(name: str) -> int:
        path = Path("/proc/sys/fs") / name
        if not path.exists():
            raise unittest.SkipTest(f"{name} sysctl unavailable")
        return int(path.read_text(encoding="ascii").strip())

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="servo-protected-open-create-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        os.chmod(self.root, 0o711)

    def _make_dir(self, name: str, mode: int, gid: int | None = None):
        path = self.root / name
        path.mkdir()
        os.chown(path, os.getuid(), os.getgid() if gid is None else gid)
        os.chmod(path, mode)
        return path, os.open(path, os.O_RDONLY | os.O_DIRECTORY)

    def _make_regular(self, directory: Path, name: str, owner, mode: int = 0o666) -> Path:
        path = directory / name
        path.write_bytes(b"regular-fixture")
        os.chown(path, owner.pw_uid, owner.pw_gid)
        os.chmod(path, mode)
        return path

    def _make_fifo(self, directory: Path, name: str, owner, mode: int = 0o666) -> Path:
        path = directory / name
        os.mkfifo(path, mode)
        os.chown(path, owner.pw_uid, owner.pw_gid)
        os.chmod(path, mode)
        return path

    def _open_as_nobody(self, directory_fd: int, name: str, flags: int, mode: int = 0o666):
        completed = subprocess.run(
            [
                sys.executable, "-c", CHILD_OPEN, name, str(directory_fd),
                str(flags), str(mode), str(self.nobody.pw_uid),
                str(self.nobody.pw_gid),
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
        self.assertEqual(result["euid"], self.nobody.pw_uid)
        self.assertEqual(result["ruid"], self.nobody.pw_uid)
        return result

    def _expected_protected_errno(self, sysctl_value: int, directory_mode: int):
        if sysctl_value == 0:
            return None
        if directory_mode & 0o1000 and (
            directory_mode & 0o0002 or (sysctl_value == 2 and directory_mode & 0o0020)
        ):
            return errno.EACCES
        return None

    def _assert_expected(self, result: dict, expected_errno):
        if expected_errno is None:
            self.assertEqual(result["outcome"], "opened", result)
        else:
            self.assertEqual(result["outcome"], "error", result)
            self.assertEqual(result["errno"], expected_errno)

    def test_protected_regular_world_sticky_owner_rules_and_o_creat_scope(self):
        directory, directory_fd = self._make_dir("regular-world-sticky", 0o1777)
        try:
            foreign = self._make_regular(directory, "foreign.reg", self.daemon)
            directory_owner = self._make_regular(
                directory, "directory-owner.reg", pwd.getpwuid(os.getuid())
            )
            caller_owner = self._make_regular(
                directory, "caller-owner.reg", self.nobody, 0o600
            )
            self.assertNotEqual(os.stat(foreign).st_uid, os.stat(directory).st_uid)
            self.assertNotEqual(os.stat(foreign).st_uid, self.nobody.pw_uid)

            with_create = self._open_as_nobody(
                directory_fd, foreign.name, os.O_WRONLY | os.O_CREAT
            )
            self._assert_expected(
                with_create, self._expected_protected_errno(self.protected_regular, 0o1777)
            )

            without_create = self._open_as_nobody(
                directory_fd, foreign.name, os.O_WRONLY
            )
            self.assertEqual(without_create["outcome"], "opened")

            owner_dir_result = self._open_as_nobody(
                directory_fd, directory_owner.name, os.O_WRONLY | os.O_CREAT
            )
            self.assertEqual(owner_dir_result["outcome"], "opened")

            owner_file_result = self._open_as_nobody(
                directory_fd, caller_owner.name, os.O_WRONLY | os.O_CREAT
            )
            self.assertEqual(owner_file_result["outcome"], "opened")

            # Existing path + O_CREAT|O_EXCL must report standard EEXIST.
            exclusive_existing = self._open_as_nobody(
                directory_fd,
                foreign.name,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            )
            self.assertEqual(exclusive_existing["outcome"], "error")
            self.assertEqual(exclusive_existing["errno"], errno.EEXIST)

            # O_CREAT|O_EXCL still creates a genuinely new pathname.
            fresh = self._open_as_nobody(
                directory_fd,
                "fresh-created.reg",
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            )
            self.assertEqual(fresh["outcome"], "opened")
            fresh_stat = os.stat(directory / "fresh-created.reg")
            self.assertEqual(fresh_stat.st_uid, self.nobody.pw_uid)
        finally:
            os.close(directory_fd)

    def test_protected_regular_group_writable_sticky_mode_two_extension(self):
        directory, directory_fd = self._make_dir(
            "regular-group-sticky", 0o1770, self.nobody.pw_gid
        )
        try:
            foreign = self._make_regular(
                directory, "foreign.reg", self.daemon
            )
            result = self._open_as_nobody(
                directory_fd, foreign.name, os.O_WRONLY | os.O_CREAT
            )
            expected = (
                errno.EACCES
                if self.protected_regular == 2
                else None
            )
            self._assert_expected(result, expected)
        finally:
            os.close(directory_fd)

    def test_protected_fifos_world_sticky_owner_rules_and_o_creat_scope(self):
        directory, directory_fd = self._make_dir("fifo-world-sticky", 0o1777)
        readers = []
        try:
            foreign = self._make_fifo(directory, "foreign.fifo", self.daemon)
            directory_owner = self._make_fifo(
                directory, "directory-owner.fifo", pwd.getpwuid(os.getuid())
            )
            caller_owner = self._make_fifo(
                directory, "caller-owner.fifo", self.nobody
            )
            # Keep readers open so successful nonblocking writer opens do not
            # fail with ENXIO. Each FIFO has its own reader descriptor.
            for path in (foreign, directory_owner, caller_owner):
                readers.append(os.open(path, os.O_RDONLY | os.O_NONBLOCK))

            with_create = self._open_as_nobody(
                directory_fd,
                foreign.name,
                os.O_WRONLY | os.O_NONBLOCK | os.O_CREAT,
            )
            self._assert_expected(
                with_create, self._expected_protected_errno(self.protected_fifos, 0o1777)
            )

            without_create = self._open_as_nobody(
                directory_fd, foreign.name, os.O_WRONLY | os.O_NONBLOCK
            )
            self.assertEqual(without_create["outcome"], "opened")

            owner_dir_result = self._open_as_nobody(
                directory_fd,
                directory_owner.name,
                os.O_WRONLY | os.O_NONBLOCK | os.O_CREAT,
            )
            self.assertEqual(owner_dir_result["outcome"], "opened")

            owner_file_result = self._open_as_nobody(
                directory_fd,
                caller_owner.name,
                os.O_WRONLY | os.O_NONBLOCK | os.O_CREAT,
            )
            self.assertEqual(owner_file_result["outcome"], "opened")

            exclusive_existing = self._open_as_nobody(
                directory_fd,
                foreign.name,
                os.O_WRONLY | os.O_NONBLOCK | os.O_CREAT | os.O_EXCL,
            )
            self.assertEqual(exclusive_existing["outcome"], "error")
            self.assertEqual(exclusive_existing["errno"], errno.EEXIST)
        finally:
            for fd in readers:
                os.close(fd)
            os.close(directory_fd)

    def test_protected_fifos_group_writable_sticky_mode_two_extension(self):
        directory, directory_fd = self._make_dir(
            "fifo-group-sticky", 0o1770, self.nobody.pw_gid
        )
        reader_fd = -1
        try:
            foreign = self._make_fifo(directory, "foreign.fifo", self.daemon)
            reader_fd = os.open(foreign, os.O_RDONLY | os.O_NONBLOCK)
            result = self._open_as_nobody(
                directory_fd,
                foreign.name,
                os.O_WRONLY | os.O_NONBLOCK | os.O_CREAT,
            )
            expected = errno.EACCES if self.protected_fifos == 2 else None
            self._assert_expected(result, expected)
        finally:
            if reader_fd >= 0:
                os.close(reader_fd)
            os.close(directory_fd)

    def test_protected_regular_and_fifo_require_sticky_plus_writable_directory(self):
        for name, directory_mode in (
            ("nonsticky-world-write", 0o777),
            ("sticky-not-writable", 0o1755),
        ):
            with self.subTest(directory=name, mode=oct(directory_mode)):
                directory, directory_fd = self._make_dir(name, directory_mode)
                readers = []
                try:
                    foreign_reg = self._make_regular(
                        directory, "foreign.reg", self.daemon
                    )
                    foreign_fifo = self._make_fifo(
                        directory, "foreign.fifo", self.daemon
                    )
                    readers.append(os.open(foreign_fifo, os.O_RDONLY | os.O_NONBLOCK))
                    reg_result = self._open_as_nobody(
                        directory_fd, foreign_reg.name, os.O_WRONLY | os.O_CREAT
                    )
                    fifo_result = self._open_as_nobody(
                        directory_fd,
                        foreign_fifo.name,
                        os.O_WRONLY | os.O_NONBLOCK | os.O_CREAT,
                    )
                    self.assertEqual(reg_result["outcome"], "opened")
                    self.assertEqual(fifo_result["outcome"], "opened")
                finally:
                    for fd in readers:
                        os.close(fd)
                    os.close(directory_fd)

if __name__ == "__main__":
    unittest.main(verbosity=2)
