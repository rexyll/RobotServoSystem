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
class PublisherStickyDirectoryEntryRuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.publisher = pwd.getpwnam("nobody")
            cls.foreign = pwd.getpwnam("daemon")
        except KeyError as exc:
            raise unittest.SkipTest(f"required system account is unavailable: {exc}")
        if cls.publisher.pw_uid == cls.foreign.pw_uid or 0 in (cls.publisher.pw_uid, cls.foreign.pw_uid):
            raise unittest.SkipTest("requires two distinct non-root identities")

    def create_file(self, path, payload, owner):
        path.write_bytes(payload)
        path.chmod(0o600)
        os.chown(path, owner.pw_uid, owner.pw_gid)
        st = os.stat(path, follow_symlinks=False)
        return (st.st_dev, st.st_ino, st.st_uid, st.st_gid, stat.S_IMODE(st.st_mode))

    def replace_as_publisher(self, source, target, expected_errno=None):
        script = (
            "import os, sys\n"
            "try:\n"
            "    os.replace(sys.argv[1], sys.argv[2])\n"
            "except OSError as exc:\n"
            "    if exc.errno == int(sys.argv[3]): raise SystemExit(0)\n"
            "    print(f'unexpected errno={exc.errno}: {exc}', file=sys.stderr)\n"
            "    raise SystemExit(2)\n"
            "if sys.argv[3] != '0': raise SystemExit(3)\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", script, str(source), str(target),
             str(expected_errno if expected_errno is not None else 0)],
            check=False,
            user=self.publisher.pw_uid,
            group=self.publisher.pw_gid,
            extra_groups=[],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr)

    def make_sticky_receiver(self, root):
        receiver = root / "receiver"
        receiver.mkdir(mode=0o1777)
        receiver.chmod(0o1777)
        st = os.stat(receiver, follow_symlinks=False)
        self.assertTrue(st.st_mode & stat.S_ISVTX)
        self.assertEqual(st.st_uid, 0)
        return receiver

    def test_owning_target_does_not_authorize_removing_foreign_staging(self):
        with tempfile.TemporaryDirectory(prefix="servo-sticky-source-check-") as tmp:
            root = Path(tmp)
            root.chmod(0o755)
            receiver = self.make_sticky_receiver(root)
            source = receiver / "foreign-backup.part"
            target = receiver / "publisher-target.json"
            source_identity = self.create_file(source, b"foreign-staging", self.foreign)
            target_identity = self.create_file(target, b"publisher-old-target", self.publisher)

            self.replace_as_publisher(source, target, expected_errno=errno.EPERM)

            self.assertEqual(source.read_bytes(), b"foreign-staging")
            self.assertEqual(target.read_bytes(), b"publisher-old-target")
            self.assertEqual(os.stat(source, follow_symlinks=False).st_ino, source_identity[1])
            self.assertEqual(os.stat(target, follow_symlinks=False).st_ino, target_identity[1])

    def test_foreign_staging_cannot_be_moved_to_a_missing_target_name(self):
        with tempfile.TemporaryDirectory(prefix="servo-sticky-source-missing-target-") as tmp:
            root = Path(tmp)
            root.chmod(0o755)
            receiver = self.make_sticky_receiver(root)
            source = receiver / "foreign-backup.part"
            target = receiver / "new-checkpoint.json"
            source_identity = self.create_file(source, b"foreign-staging", self.foreign)
            self.assertFalse(target.exists())

            self.replace_as_publisher(source, target, expected_errno=errno.EPERM)

            self.assertEqual(source.read_bytes(), b"foreign-staging")
            self.assertFalse(target.exists())
            current = os.stat(source, follow_symlinks=False)
            self.assertEqual((current.st_dev, current.st_ino, current.st_uid),
                             source_identity[:3])

    def test_owner_of_staging_can_publish_to_a_missing_target_name(self):
        with tempfile.TemporaryDirectory(prefix="servo-sticky-own-source-new-target-") as tmp:
            root = Path(tmp)
            root.chmod(0o755)
            receiver = self.make_sticky_receiver(root)
            source = receiver / "publisher-backup.part"
            target = receiver / "new-checkpoint.json"
            source_identity = self.create_file(source, b"publisher-staging", self.publisher)
            self.assertFalse(target.exists())

            self.replace_as_publisher(source, target)

            self.assertEqual(target.read_bytes(), b"publisher-staging")
            published = os.stat(target, follow_symlinks=False)
            self.assertEqual((published.st_dev, published.st_ino, published.st_uid),
                             source_identity[:3])
            self.assertFalse(source.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
