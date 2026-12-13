import os
import stat
import tempfile
import unittest
from pathlib import Path


def publish_by_path(staging, target, after_validation=lambda: None):
    staging, target = Path(staging), Path(target)
    info = staging.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("unsafe staging")
    with staging.open("rb") as stream:
        os.fsync(stream.fileno())
    after_validation()
    os.replace(staging, target)


def publish_by_pinned_directory(directory, staging_name, target_name, after_validation=lambda: None):
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    directory_fd = os.open(directory, flags)
    try:
        staging_fd = os.open(staging_name, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=directory_fd)
        try:
            info = os.fstat(staging_fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("unsafe staging")
            os.fsync(staging_fd)
        finally:
            os.close(staging_fd)
        after_validation()
        os.replace(staging_name, target_name, src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
    finally:
        os.close(directory_fd)


@unittest.skipUnless(os.name == "posix" and os.replace in os.supports_dir_fd,
                     "requires POSIX dir_fd-relative replace")
class ParentDirectoryRaceTests(unittest.TestCase):
    def test_path_based_publish_can_be_redirected_after_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent = root / "receiver"
            held = root / "receiver-held"
            parent.mkdir()
            (parent / "stage.part").write_bytes(b"validated-original-payload")
            (parent / "target.bin").write_bytes(b"old-target")
            def swap_parent():
                parent.rename(held)
                parent.mkdir()
                (parent / "stage.part").write_bytes(b"untrusted-replacement-payload")
                (parent / "target.bin").write_bytes(b"replacement-directory-target")
            publish_by_path(parent / "stage.part", parent / "target.bin", swap_parent)
            self.assertEqual((parent / "target.bin").read_bytes(), b"untrusted-replacement-payload")
            self.assertEqual((held / "stage.part").read_bytes(), b"validated-original-payload")
            self.assertEqual((held / "target.bin").read_bytes(), b"old-target")

    def test_pinned_directory_fd_keeps_publication_in_original_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent = root / "receiver"
            held = root / "receiver-held"
            parent.mkdir()
            (parent / "stage.part").write_bytes(b"validated-original-payload")
            (parent / "target.bin").write_bytes(b"old-target")
            def swap_parent():
                parent.rename(held)
                parent.mkdir()
                (parent / "stage.part").write_bytes(b"untrusted-replacement-payload")
                (parent / "target.bin").write_bytes(b"replacement-directory-target")
            publish_by_pinned_directory(parent, "stage.part", "target.bin", swap_parent)
            self.assertEqual((held / "target.bin").read_bytes(), b"validated-original-payload")
            self.assertFalse((held / "stage.part").exists())
            self.assertEqual((parent / "target.bin").read_bytes(), b"replacement-directory-target")
            self.assertEqual((parent / "stage.part").read_bytes(), b"untrusted-replacement-payload")


if __name__ == "__main__":
    unittest.main()
