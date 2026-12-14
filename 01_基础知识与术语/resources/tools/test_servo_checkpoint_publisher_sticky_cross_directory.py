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
class PublisherStickyCrossDirectoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.publisher = pwd.getpwnam("nobody")
            cls.foreign = pwd.getpwnam("daemon")
        except KeyError as exc:
            raise unittest.SkipTest(f"required system account is unavailable: {exc}")
        if cls.publisher.pw_uid == cls.foreign.pw_uid or 0 in (cls.publisher.pw_uid, cls.foreign.pw_uid):
            raise unittest.SkipTest("requires two distinct non-root identities")

    def make_directory(self, path, mode, owner=None):
        path.mkdir(mode=mode)
        if owner is not None:
            os.chown(path, owner.pw_uid, owner.pw_gid)
        path.chmod(mode)
        return os.stat(path, follow_symlinks=False)

    def make_file(self, path, owner, payload):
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

    def assert_sticky(self, directory, owner_uid):
        st = os.stat(directory, follow_symlinks=False)
        self.assertTrue(st.st_mode & stat.S_ISVTX)
        self.assertEqual(st.st_uid, owner_uid)

    def test_source_sticky_directory_rejects_moving_foreign_staging_to_nonsticky_receiver(self):
        with tempfile.TemporaryDirectory(prefix="servo-sticky-source-dir-") as tmp:
            root = Path(tmp)
            root.chmod(0o755)
            source_dir = root / "source"
            receiver_dir = root / "receiver"
            self.make_directory(source_dir, 0o1777)
            self.make_directory(receiver_dir, 0o0777)
            self.assert_sticky(source_dir, 0)
            source = source_dir / "backup.part"
            target = receiver_dir / "checkpoint.json"
            source_identity = self.make_file(source, self.foreign, b"foreign-staging")
            self.assertFalse(target.exists())

            self.replace_as_publisher(source, target, expected_errno=errno.EPERM)

            current = os.stat(source, follow_symlinks=False)
            self.assertEqual(source.read_bytes(), b"foreign-staging")
            self.assertFalse(target.exists())
            self.assertEqual((current.st_dev, current.st_ino, current.st_uid), source_identity[:3])

    def test_destination_sticky_directory_rejects_replacing_foreign_existing_target(self):
        with tempfile.TemporaryDirectory(prefix="servo-sticky-destination-dir-") as tmp:
            root = Path(tmp)
            root.chmod(0o755)
            source_dir = root / "source"
            receiver_dir = root / "receiver"
            self.make_directory(source_dir, 0o0777)
            self.make_directory(receiver_dir, 0o1777)
            self.assert_sticky(receiver_dir, 0)
            source = source_dir / "backup.part"
            target = receiver_dir / "checkpoint.json"
            source_identity = self.make_file(source, self.publisher, b"new-staging")
            target_identity = self.make_file(target, self.foreign, b"old-target")

            self.replace_as_publisher(source, target, expected_errno=errno.EPERM)

            source_after = os.stat(source, follow_symlinks=False)
            target_after = os.stat(target, follow_symlinks=False)
            self.assertEqual(source.read_bytes(), b"new-staging")
            self.assertEqual(target.read_bytes(), b"old-target")
            self.assertEqual((source_after.st_dev, source_after.st_ino, source_after.st_uid), source_identity[:3])
            self.assertEqual((target_after.st_dev, target_after.st_ino, target_after.st_uid), target_identity[:3])

    def test_destination_sticky_directory_allows_new_name_when_target_is_absent(self):
        with tempfile.TemporaryDirectory(prefix="servo-sticky-destination-create-") as tmp:
            root = Path(tmp)
            root.chmod(0o755)
            source_dir = root / "source"
            receiver_dir = root / "receiver"
            self.make_directory(source_dir, 0o0777)
            self.make_directory(receiver_dir, 0o1777)
            self.assert_sticky(receiver_dir, 0)
            source = source_dir / "backup.part"
            target = receiver_dir / "checkpoint.json"
            source_identity = self.make_file(source, self.publisher, b"new-checkpoint")
            self.assertFalse(target.exists())

            self.replace_as_publisher(source, target)

            published = os.stat(target, follow_symlinks=False)
            self.assertEqual(target.read_bytes(), b"new-checkpoint")
            self.assertEqual((published.st_dev, published.st_ino, published.st_uid), source_identity[:3])
            self.assertFalse(source.exists())

    def test_source_sticky_directory_owner_can_move_foreign_staging(self):
        with tempfile.TemporaryDirectory(prefix="servo-sticky-source-owner-") as tmp:
            root = Path(tmp)
            root.chmod(0o755)
            source_dir = root / "source"
            receiver_dir = root / "receiver"
            self.make_directory(source_dir, 0o1777, owner=self.publisher)
            self.make_directory(receiver_dir, 0o0777)
            self.assert_sticky(source_dir, self.publisher.pw_uid)
            source = source_dir / "backup.part"
            target = receiver_dir / "checkpoint.json"
            source_identity = self.make_file(source, self.foreign, b"foreign-staging")

            self.replace_as_publisher(source, target)

            published = os.stat(target, follow_symlinks=False)
            self.assertEqual(target.read_bytes(), b"foreign-staging")
            self.assertEqual((published.st_dev, published.st_ino, published.st_uid), source_identity[:3])
            self.assertFalse(source.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
