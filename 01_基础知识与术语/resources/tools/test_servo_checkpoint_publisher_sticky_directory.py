import errno
import os
import pwd
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(os.name == "posix" and os.geteuid() == 0,
                     "requires root to create distinct non-root ownership identities")
class PublisherStickyDirectoryBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.publisher = pwd.getpwnam("nobody")
            cls.other = pwd.getpwnam("daemon")
        except KeyError as exc:
            raise unittest.SkipTest(f"required system account is unavailable: {exc}")
        if cls.publisher.pw_uid == cls.other.pw_uid or 0 in (cls.publisher.pw_uid, cls.other.pw_uid):
            raise unittest.SkipTest("requires two distinct non-root identities")

    def make_file(self, path, payload, account):
        path.write_bytes(payload)
        path.chmod(0o600)
        os.chown(path, account.pw_uid, account.pw_gid)
        return os.stat(path, follow_symlinks=False)

    def run_as_publisher(self, source, target, expected_errno=None):
        child = (
            "import os, sys\n"
            "try:\n"
            "    os.replace(sys.argv[1], sys.argv[2])\n"
            "except OSError as exc:\n"
            "    if exc.errno == int(sys.argv[3]): raise SystemExit(0)\n"
            "    print(f'unexpected OSError: errno={exc.errno} {exc}', file=sys.stderr)\n"
            "    raise SystemExit(2)\n"
            "if sys.argv[3] != '0':\n"
            "    raise SystemExit(3)\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", child, str(source), str(target),
             str(expected_errno if expected_errno is not None else 0)],
            check=False,
            user=self.publisher.pw_uid,
            group=self.publisher.pw_gid,
            extra_groups=[],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr)

    def test_sticky_directory_rejects_replacing_target_owned_by_another_user(self):
        with tempfile.TemporaryDirectory(prefix="servo-sticky-deny-") as directory:
            root = Path(directory)
            root.chmod(0o755)
            receiver = root / "receiver"
            receiver.mkdir(mode=0o1777)
            receiver.chmod(0o1777)
            source = receiver / "backup.part"
            target = receiver / "checkpoint.json"
            source_before = self.make_file(source, b"publisher-staging", self.publisher)
            target_before = self.make_file(target, b"other-service-target", self.other)
            dir_stat = os.stat(receiver, follow_symlinks=False)
            self.assertTrue(bool(dir_stat.st_mode & stat.S_ISVTX))
            self.assertEqual(dir_stat.st_uid, 0)

            self.run_as_publisher(source, target, expected_errno=errno.EPERM)

            source_after = os.stat(source, follow_symlinks=False)
            target_after = os.stat(target, follow_symlinks=False)
            self.assertEqual(source.read_bytes(), b"publisher-staging")
            self.assertEqual(target.read_bytes(), b"other-service-target")
            self.assertEqual(
                (source_after.st_dev, source_after.st_ino),
                (source_before.st_dev, source_before.st_ino),
            )
            self.assertEqual(
                (target_after.st_dev, target_after.st_ino),
                (target_before.st_dev, target_before.st_ino),
            )
            self.assertEqual(source_after.st_uid, self.publisher.pw_uid)
            self.assertEqual(target_after.st_uid, self.other.pw_uid)

    def test_sticky_directory_allows_publisher_who_owns_existing_target(self):
        with tempfile.TemporaryDirectory(prefix="servo-sticky-target-owner-") as directory:
            root = Path(directory)
            root.chmod(0o755)
            receiver = root / "receiver"
            receiver.mkdir(mode=0o1777)
            receiver.chmod(0o1777)
            source = receiver / "backup.part"
            target = receiver / "checkpoint.json"
            source_before = self.make_file(source, b"publisher-staging", self.publisher)
            self.make_file(target, b"publisher-old-target", self.publisher)

            self.run_as_publisher(source, target)

            published = os.stat(target, follow_symlinks=False)
            self.assertEqual(target.read_bytes(), b"publisher-staging")
            self.assertEqual(
                (published.st_dev, published.st_ino),
                (source_before.st_dev, source_before.st_ino),
            )
            self.assertEqual(published.st_uid, self.publisher.pw_uid)
            self.assertFalse(source.exists())

    def test_sticky_directory_allows_directory_owner_to_replace_other_users_target(self):
        with tempfile.TemporaryDirectory(prefix="servo-sticky-dir-owner-") as directory:
            root = Path(directory)
            root.chmod(0o755)
            receiver = root / "receiver"
            receiver.mkdir(mode=0o700)
            os.chown(receiver, self.publisher.pw_uid, self.publisher.pw_gid)
            receiver.chmod(0o1777)
            source = receiver / "backup.part"
            target = receiver / "checkpoint.json"
            source_before = self.make_file(source, b"other-owned-staging", self.other)
            self.make_file(target, b"other-owned-target", self.other)
            dir_stat = os.stat(receiver, follow_symlinks=False)
            self.assertTrue(bool(dir_stat.st_mode & stat.S_ISVTX))
            self.assertEqual(dir_stat.st_uid, self.publisher.pw_uid)

            self.run_as_publisher(source, target)

            published = os.stat(target, follow_symlinks=False)
            self.assertEqual(target.read_bytes(), b"other-owned-staging")
            self.assertEqual(
                (published.st_dev, published.st_ino),
                (source_before.st_dev, source_before.st_ino),
            )
            self.assertEqual(published.st_uid, self.other.pw_uid)
            self.assertFalse(source.exists())


if __name__ == "__main__":
    unittest.main()
