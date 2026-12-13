import os
import stat
import tempfile
import unittest
from pathlib import Path


def publish_dirfd_without_name_recheck(directory, staging_name, target_name, after_open=lambda: None):
    directory_fd = os.open(directory, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        staging_fd = os.open(staging_name, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=directory_fd)
        try:
            opened = os.fstat(staging_fd)
            if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1:
                raise ValueError("unsafe staging")
            os.fsync(staging_fd)
        finally:
            os.close(staging_fd)
        after_open()
        os.replace(staging_name, target_name, src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
    finally:
        os.close(directory_fd)


def publish_dirfd_with_name_identity_check(directory, staging_name, target_name, after_open=lambda: None):
    directory_fd = os.open(directory, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        staging_fd = os.open(staging_name, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=directory_fd)
        try:
            opened = os.fstat(staging_fd)
            if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1:
                raise ValueError("unsafe staging")
            os.fsync(staging_fd)
            after_open()
            named = os.stat(staging_name, dir_fd=directory_fd, follow_symlinks=False)
            if (named.st_dev, named.st_ino) != (opened.st_dev, opened.st_ino):
                raise ValueError("staging directory entry identity changed")
            if not stat.S_ISREG(named.st_mode) or named.st_nlink != 1:
                raise ValueError("unsafe staging directory entry")
            os.replace(staging_name, target_name, src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
        finally:
            os.close(staging_fd)
    finally:
        os.close(directory_fd)


@unittest.skipUnless(os.name == "posix" and os.replace in os.supports_dir_fd and os.stat in os.supports_dir_fd,
                     "requires POSIX dir_fd-relative file operations")
class StagingNameRaceTests(unittest.TestCase):
    def prepare(self, root):
        parent = root / "receiver"
        parent.mkdir()
        stage = parent / "stage.part"
        target = parent / "target.bin"
        stage.write_bytes(b"original-validated-payload")
        target.write_bytes(b"old-target")
        return parent, stage, target

    def substitute_staging_name(self, stage):
        stage.unlink()
        stage.write_bytes(b"attacker-substituted-payload")

    def test_dirfd_does_not_pin_staging_basename(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent, stage, target = self.prepare(root)
            publish_dirfd_without_name_recheck(
                parent, "stage.part", "target.bin",
                after_open=lambda: self.substitute_staging_name(stage),
            )
            self.assertEqual(target.read_bytes(), b"attacker-substituted-payload")
            self.assertFalse(stage.exists())

    def test_opened_inode_comparison_detects_prior_basename_substitution(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent, stage, target = self.prepare(root)
            with self.assertRaisesRegex(ValueError, "identity changed"):
                publish_dirfd_with_name_identity_check(
                    parent, "stage.part", "target.bin",
                    after_open=lambda: self.substitute_staging_name(stage),
                )
            self.assertEqual(target.read_bytes(), b"old-target")
            self.assertEqual(stage.read_bytes(), b"attacker-substituted-payload")


if __name__ == "__main__":
    unittest.main()
