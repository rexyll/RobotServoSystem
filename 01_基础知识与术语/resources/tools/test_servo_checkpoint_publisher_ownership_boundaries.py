import os
import pwd
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(os.name == "posix", "requires POSIX inode ownership semantics")
class PublisherOwnershipBoundaryTests(unittest.TestCase):
    def test_replace_preserves_staging_inode_owner_group_and_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_dir = root / "source"
            receiver_dir = root / "receiver"
            source_dir.mkdir()
            receiver_dir.mkdir()
            staging = source_dir / "backup.part"
            target = receiver_dir / "checkpoint.bin"
            staging.write_bytes(b"complete-backup-payload")
            staging.chmod(0o600)
            target.write_bytes(b"previous-target")
            target.chmod(0o640)
            staging_before = os.stat(staging, follow_symlinks=False)
            target_before = os.stat(target, follow_symlinks=False)

            os.replace(staging, target)

            published = os.stat(target, follow_symlinks=False)
            self.assertEqual(target.read_bytes(), b"complete-backup-payload")
            self.assertEqual((published.st_dev, published.st_ino), (staging_before.st_dev, staging_before.st_ino))
            self.assertEqual((published.st_uid, published.st_gid), (staging_before.st_uid, staging_before.st_gid))
            self.assertEqual(stat.S_IMODE(published.st_mode), 0o600)
            self.assertNotEqual(
                (published.st_uid, published.st_gid, stat.S_IMODE(published.st_mode)),
                (target_before.st_uid, target_before.st_gid, stat.S_IMODE(target_before.st_mode)),
            )
            self.assertFalse(staging.exists())

    @unittest.skipUnless(os.name == "posix" and os.geteuid() == 0,
                         "requires root to set a distinct setgid directory group")
    def test_setgid_destination_does_not_rewrite_staging_group_on_rename(self):
        try:
            target_group = pwd.getpwnam("nobody").pw_gid
        except KeyError:
            self.skipTest("nobody group is unavailable")
        if target_group == os.getegid():
            self.skipTest("target group must differ from staging file group")

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_dir = root / "source"
            receiver_dir = root / "receiver"
            source_dir.mkdir()
            receiver_dir.mkdir()
            os.chown(receiver_dir, -1, target_group)
            receiver_dir.chmod(0o2770)
            staging = source_dir / "backup.part"
            target = receiver_dir / "checkpoint.bin"
            staging.write_bytes(b"source-group-owned-payload")
            source_gid = os.stat(staging, follow_symlinks=False).st_gid
            receiver_gid = os.stat(receiver_dir, follow_symlinks=False).st_gid
            self.assertNotEqual(source_gid, receiver_gid)

            os.replace(staging, target)

            published = os.stat(target, follow_symlinks=False)
            self.assertEqual(published.st_gid, source_gid)
            self.assertNotEqual(published.st_gid, receiver_gid)
            self.assertEqual(target.read_bytes(), b"source-group-owned-payload")

    @unittest.skipUnless(os.name == "posix" and os.geteuid() == 0,
                         "requires root to model two distinct service identities")
    def test_private_published_staging_is_unreadable_to_different_service_uid(self):
        try:
            owner = pwd.getpwnam("nobody")
            reader = pwd.getpwnam("daemon")
        except KeyError:
            self.skipTest("nobody/daemon accounts are unavailable")
        if owner.pw_uid == reader.pw_uid or owner.pw_uid == 0 or reader.pw_uid == 0:
            self.skipTest("requires two distinct non-root identities")

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            root.chmod(0o755)
            receiver = root / "receiver"
            receiver.mkdir(mode=0o755)
            staging = receiver / "backup.part"
            target = receiver / "checkpoint.bin"
            staging.write_bytes(b"private-backup-payload")
            staging.chmod(0o600)
            os.chown(staging, owner.pw_uid, owner.pw_gid)
            target.write_bytes(b"previous-service-owned-target")
            target.chmod(0o600)
            os.chown(target, reader.pw_uid, reader.pw_gid)
            previous_target = os.stat(target, follow_symlinks=False)

            os.replace(staging, target)
            published = os.stat(target, follow_symlinks=False)
            self.assertEqual((published.st_uid, published.st_gid), (owner.pw_uid, owner.pw_gid))
            self.assertEqual(stat.S_IMODE(published.st_mode), 0o600)
            self.assertNotEqual(
                (published.st_uid, published.st_gid),
                (previous_target.st_uid, previous_target.st_gid),
            )

            probe = (
                "from pathlib import Path\n"
                "import sys\n"
                "try:\n"
                "    with Path(sys.argv[1]).open('rb') as stream: stream.read(1)\n"
                "except PermissionError:\n"
                "    raise SystemExit(0)\n"
                "raise SystemExit(1)\n"
            )
            result = subprocess.run(
                [sys.executable, "-c", probe, str(target)],
                check=False,
                user=reader.pw_uid,
                group=reader.pw_gid,
                extra_groups=[],
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, msg=result.stderr)


if __name__ == "__main__":
    unittest.main()
