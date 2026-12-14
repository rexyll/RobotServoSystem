import os
import stat
import tempfile
import unittest
from pathlib import Path

REQUIRED_MODE = 0o600


def open_checked_staging(directory, staging_name, desired_mode=REQUIRED_MODE):
    directory_fd = os.open(
        directory,
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0),
    )
    file_fd = None
    try:
        file_fd = os.open(staging_name, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=directory_fd)
        opened = os.fstat(file_fd)
        if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1:
            raise ValueError("staging must be a single-link regular file")
        if stat.S_IMODE(opened.st_mode) != desired_mode:
            raise ValueError("staging mode violates publication policy")
        return directory_fd, file_fd, opened
    except Exception:
        if file_fd is not None:
            os.close(file_fd)
        os.close(directory_fd)
        raise


def publish_without_mode_recheck(directory, staging_name, target_name, after_open_check):
    directory_fd, file_fd, _opened = open_checked_staging(directory, staging_name)
    try:
        after_open_check()
        os.replace(staging_name, target_name, src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
    finally:
        os.close(file_fd)
        os.close(directory_fd)


def publish_with_fd_mode_enforcement(
    directory, staging_name, target_name,
    after_open_check=lambda: None, after_final_check=lambda: None,
):
    directory_fd, file_fd, opened = open_checked_staging(directory, staging_name)
    try:
        after_open_check()
        os.fchmod(file_fd, REQUIRED_MODE)
        current = os.fstat(file_fd)
        named = os.stat(staging_name, dir_fd=directory_fd, follow_symlinks=False)
        if (current.st_dev, current.st_ino) != (opened.st_dev, opened.st_ino):
            raise ValueError("opened staging identity changed")
        if (named.st_dev, named.st_ino) != (current.st_dev, current.st_ino):
            raise ValueError("staging directory entry identity changed")
        if not stat.S_ISREG(named.st_mode) or named.st_nlink != 1:
            raise ValueError("staging directory entry is unsafe")
        if stat.S_IMODE(current.st_mode) != REQUIRED_MODE:
            raise ValueError("opened staging mode violates publication policy")
        if stat.S_IMODE(named.st_mode) != REQUIRED_MODE:
            raise ValueError("staging directory entry mode violates publication policy")
        after_final_check()
        os.replace(staging_name, target_name, src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
    finally:
        os.close(file_fd)
        os.close(directory_fd)


@unittest.skipUnless(
    os.name == "posix" and os.rename in os.supports_dir_fd
    and os.open in os.supports_dir_fd and os.stat in os.supports_dir_fd,
    "requires POSIX dir_fd-relative operations",
)
class PublisherModeRaceTests(unittest.TestCase):
    def prepare(self, root):
        receiver = root / "receiver"
        receiver.mkdir()
        staging = receiver / "backup.part"
        target = receiver / "checkpoint.bin"
        staging.write_bytes(b"verified-backup-payload")
        staging.chmod(REQUIRED_MODE)
        target.write_bytes(b"previous-complete-checkpoint")
        target.chmod(REQUIRED_MODE)
        return receiver, staging, target

    def test_initial_permission_snapshot_goes_stale_before_replace(self):
        with tempfile.TemporaryDirectory() as directory:
            receiver, staging, target = self.prepare(Path(directory))
            def widen_mode():
                staging.chmod(0o644)
            publish_without_mode_recheck(receiver, "backup.part", "checkpoint.bin", widen_mode)
            self.assertEqual(target.read_bytes(), b"verified-backup-payload")
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o644)
            self.assertFalse(staging.exists())

    def test_fchmod_on_open_descriptor_restores_mode_before_final_check(self):
        with tempfile.TemporaryDirectory() as directory:
            receiver, staging, target = self.prepare(Path(directory))
            def widen_mode():
                staging.chmod(0o644)
            publish_with_fd_mode_enforcement(
                receiver, "backup.part", "checkpoint.bin", after_open_check=widen_mode
            )
            self.assertEqual(target.read_bytes(), b"verified-backup-payload")
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), REQUIRED_MODE)
            self.assertFalse(staging.exists())

    def test_mode_can_change_after_last_check_before_replace(self):
        with tempfile.TemporaryDirectory() as directory:
            receiver, staging, target = self.prepare(Path(directory))
            def widen_after_final_check():
                staging.chmod(0o644)
            publish_with_fd_mode_enforcement(
                receiver, "backup.part", "checkpoint.bin",
                after_final_check=widen_after_final_check,
            )
            self.assertEqual(target.read_bytes(), b"verified-backup-payload")
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o644)
            self.assertFalse(staging.exists())


if __name__ == "__main__":
    unittest.main()
