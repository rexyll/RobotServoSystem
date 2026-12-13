import fcntl
import os
import stat
import tempfile
import unittest
from pathlib import Path


def validate_staging(path):
    info = Path(path).lstat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("staging must be a regular file, not a symlink or special file")
    if info.st_nlink != 1:
        raise ValueError("staging must not have additional hard links")
    return info


def publish_regular_staging(staging, target, lock_path):
    staging, target, lock_path = Path(staging), Path(target), Path(lock_path)
    with lock_path.open("a+b") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        validate_staging(staging)
        with staging.open("rb") as stream:
            os.fsync(stream.fileno())
        os.replace(staging, target)
        return target.read_bytes()


@unittest.skipUnless(os.name == "posix", "requires POSIX symlink and hard-link semantics")
class PublisherLinkBoundaryTests(unittest.TestCase):
    def test_symlink_staging_is_rejected_without_touching_referent_or_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            referent, staging, target, lock = root/"outside.bin", root/"stage.part", root/"target.bin", root/"publish.lock"
            referent.write_bytes(b"external-sensitive-content")
            target.write_bytes(b"previous-valid-target")
            staging.symlink_to(referent)
            with self.assertRaisesRegex(ValueError, "regular file"):
                publish_regular_staging(staging, target, lock)
            self.assertTrue(staging.is_symlink())
            self.assertEqual(referent.read_bytes(), b"external-sensitive-content")
            self.assertEqual(target.read_bytes(), b"previous-valid-target")

    def test_hardlinked_staging_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            staging, alias, target, lock = root/"stage.part", root/"alias.bin", root/"target.bin", root/"publish.lock"
            staging.write_bytes(b"shared-inode")
            os.link(staging, alias)
            target.write_bytes(b"previous-valid-target")
            with self.assertRaisesRegex(ValueError, "hard links"):
                publish_regular_staging(staging, target, lock)
            self.assertEqual(staging.read_bytes(), b"shared-inode")
            self.assertEqual(alias.read_bytes(), b"shared-inode")
            self.assertEqual(target.read_bytes(), b"previous-valid-target")

    def test_destination_symlink_is_replaced_not_followed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            external, staging, target, lock = root/"external.bin", root/"stage.part", root/"target.bin", root/"publish.lock"
            external.write_bytes(b"external-file-must-not-change")
            staging.write_bytes(b"new-published-bytes")
            target.symlink_to(external)
            result = publish_regular_staging(staging, target, lock)
            self.assertEqual(result, b"new-published-bytes")
            self.assertFalse(target.is_symlink())
            self.assertEqual(target.read_bytes(), b"new-published-bytes")
            self.assertEqual(external.read_bytes(), b"external-file-must-not-change")
            self.assertFalse(staging.exists())

    def test_regular_single_link_staging_publishes_atomically(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            staging, target, lock = root/"stage.part", root/"target.bin", root/"publish.lock"
            target.write_bytes(b"old")
            staging.write_bytes(b"new-complete-payload")
            self.assertEqual(publish_regular_staging(staging, target, lock), b"new-complete-payload")
            self.assertEqual(target.read_bytes(), b"new-complete-payload")
            self.assertFalse(staging.exists())


if __name__ == "__main__":
    unittest.main()
