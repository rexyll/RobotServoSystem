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
                     "requires root to construct restrictive directory modes and drop UID")
class PublisherDirectoryAccessBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.publisher = pwd.getpwnam("nobody")
        except KeyError as exc:
            raise unittest.SkipTest(f"required account unavailable: {exc}")
        if cls.publisher.pw_uid == 0:
            raise unittest.SkipTest("publisher must be non-root")

    def make_dir(self, path, mode):
        path.mkdir(mode=mode)
        path.chmod(mode)

    def make_file(self, path, payload):
        path.write_bytes(payload)
        path.chmod(0o600)
        os.chown(path, self.publisher.pw_uid, self.publisher.pw_gid)
        st = os.stat(path, follow_symlinks=False)
        return (st.st_dev, st.st_ino, st.st_uid, st.st_gid)

    def rename_as_publisher(self, source, target, expected_errno=None):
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

    def setup_case(self, root, source_mode=0o777, receiver_mode=0o777):
        root.chmod(0o755)
        source_dir = root / "source"
        receiver_dir = root / "receiver"
        self.make_dir(source_dir, source_mode)
        self.make_dir(receiver_dir, receiver_mode)
        source = source_dir / "backup.part"
        target = receiver_dir / "checkpoint.json"
        source_identity = self.make_file(source, b"new-staging")
        target_identity = self.make_file(target, b"old-target")
        return source, target, source_identity, target_identity

    def assert_denied_without_mutation(self, source, target, source_id, target_id):
        self.assertEqual(source.read_bytes(), b"new-staging")
        self.assertEqual(target.read_bytes(), b"old-target")
        a = os.stat(source, follow_symlinks=False)
        b = os.stat(target, follow_symlinks=False)
        self.assertEqual((a.st_dev, a.st_ino, a.st_uid, a.st_gid), source_id)
        self.assertEqual((b.st_dev, b.st_ino, b.st_uid, b.st_gid), target_id)

    def test_source_directory_without_write_permission_rejects_rename(self):
        with tempfile.TemporaryDirectory(prefix="servo-dir-no-source-write-") as tmp:
            root = Path(tmp)
            source, target, source_id, target_id = self.setup_case(root, source_mode=0o555)
            self.rename_as_publisher(source, target, expected_errno=errno.EACCES)
            self.assert_denied_without_mutation(source, target, source_id, target_id)

    def test_source_directory_without_execute_permission_rejects_rename(self):
        with tempfile.TemporaryDirectory(prefix="servo-dir-no-source-exec-") as tmp:
            root = Path(tmp)
            source, target, source_id, target_id = self.setup_case(root, source_mode=0o666)
            self.rename_as_publisher(source, target, expected_errno=errno.EACCES)
            self.assert_denied_without_mutation(source, target, source_id, target_id)

    def test_receiver_directory_without_write_permission_rejects_rename(self):
        with tempfile.TemporaryDirectory(prefix="servo-dir-no-receiver-write-") as tmp:
            root = Path(tmp)
            source, target, source_id, target_id = self.setup_case(root, receiver_mode=0o555)
            self.rename_as_publisher(source, target, expected_errno=errno.EACCES)
            self.assert_denied_without_mutation(source, target, source_id, target_id)

    def test_receiver_directory_without_execute_permission_rejects_rename(self):
        with tempfile.TemporaryDirectory(prefix="servo-dir-no-receiver-exec-") as tmp:
            root = Path(tmp)
            source, target, source_id, target_id = self.setup_case(root, receiver_mode=0o666)
            self.rename_as_publisher(source, target, expected_errno=errno.EACCES)
            self.assert_denied_without_mutation(source, target, source_id, target_id)

    def test_sticky_source_and_receiver_without_read_permission_allow_known_name_rename(self):
        with tempfile.TemporaryDirectory(prefix="servo-dir-sticky-no-read-") as tmp:
            root = Path(tmp)
            root.chmod(0o755)
            source_dir = root / "source"
            receiver_dir = root / "receiver"
            self.make_dir(source_dir, 0o1333)
            self.make_dir(receiver_dir, 0o1333)
            source = source_dir / "backup.part"
            target = receiver_dir / "checkpoint.json"
            source_id = self.make_file(source, b"new-staging")
            self.make_file(target, b"old-target")
            read_mask = stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH
            self.assertFalse(stat.S_IMODE(os.stat(source_dir).st_mode) & read_mask)
            self.assertFalse(stat.S_IMODE(os.stat(receiver_dir).st_mode) & read_mask)

            self.rename_as_publisher(source, target)

            self.assertEqual(target.read_bytes(), b"new-staging")
            published = os.stat(target, follow_symlinks=False)
            self.assertEqual((published.st_dev, published.st_ino, published.st_uid, published.st_gid), source_id)
            self.assertFalse(source.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
