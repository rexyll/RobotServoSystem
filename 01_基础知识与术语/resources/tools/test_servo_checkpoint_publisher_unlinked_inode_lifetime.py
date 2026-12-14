import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(
    os.name == "posix" and sys.platform.startswith("linux") and Path("/proc/self/fd").exists(),
    "requires Linux procfs descriptor view",
)
class UnlinkedOpenInodeLifetimeTests(unittest.TestCase):
    def make_file(self, path, data, mode=0o600):
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
        try:
            view = memoryview(data)
            while view:
                written = os.write(fd, view)
                view = view[written:]
            os.fchmod(fd, mode)
            os.fsync(fd)
        finally:
            os.close(fd)
        st = os.stat(path, follow_symlinks=False)
        return (
            st.st_dev, st.st_ino, st.st_uid, st.st_gid,
            stat.S_IMODE(st.st_mode), st.st_blocks,
        )

    @staticmethod
    def identity(st):
        return (
            st.st_dev, st.st_ino, st.st_uid, st.st_gid,
            stat.S_IMODE(st.st_mode), st.st_blocks,
        )

    @staticmethod
    def proc_fd_path(fd):
        return Path("/proc/self/fd") / str(fd)

    def assert_fd_deleted_link(self, fd):
        link = os.readlink(self.proc_fd_path(fd))
        self.assertIn(" (deleted)", link, link)

    def assert_proc_fd_gone(self, fd):
        self.assertFalse(self.proc_fd_path(fd).exists())

    def test_replaced_old_target_remains_readable_and_allocated_while_fd_open(self):
        with tempfile.TemporaryDirectory(prefix="servo-unlinked-open-fd-") as tmp:
            root = Path(tmp)
            target, stage = root / "checkpoint.bin", root / ".stage.next"
            old_data = b"O" * (1024 * 1024)
            new_data = b"N" * (256 * 1024)
            old_id = self.make_file(target, old_data)
            old_fd = os.open(target, os.O_RDONLY)
            try:
                new_id = self.make_file(stage, new_data)
                os.replace(stage, target)

                old_after = os.fstat(old_fd)
                self.assertEqual(self.identity(old_after), old_id)
                self.assertEqual(old_after.st_nlink, 0)
                self.assertEqual(old_after.st_blocks, old_id[5])
                self.assertEqual(os.pread(old_fd, len(old_data), 0), old_data)
                self.assert_fd_deleted_link(old_fd)

                new_stat = os.stat(target, follow_symlinks=False)
                self.assertEqual(self.identity(new_stat), new_id)
                self.assertEqual(new_stat.st_nlink, 1)
                self.assertEqual(target.read_bytes(), new_data)
            finally:
                os.close(old_fd)
            self.assert_proc_fd_gone(old_fd)
            self.assertEqual(target.read_bytes(), new_data)

    def test_hardlink_backup_and_open_fd_release_inode_in_two_distinct_stages(self):
        with tempfile.TemporaryDirectory(prefix="servo-hardlink-fd-cleanup-") as tmp:
            root = Path(tmp)
            target, backup, stage = root / "checkpoint.bin", root / ".checkpoint.backup", root / ".stage.next"
            old_data, new_data = b"old-generation" * 4096, b"new-generation" * 4096
            old_id = self.make_file(target, old_data)
            os.link(target, backup)
            old_fd = os.open(target, os.O_RDONLY)
            try:
                self.assertEqual(os.fstat(old_fd).st_nlink, 2)
                self.assertEqual(os.stat(backup).st_ino, old_id[1])
                new_id = self.make_file(stage, new_data)
                os.replace(stage, target)

                after_replace = os.fstat(old_fd)
                self.assertEqual(after_replace.st_nlink, 1)
                self.assertEqual((after_replace.st_dev, after_replace.st_ino), old_id[:2])
                self.assertEqual(os.stat(backup).st_ino, old_id[1])
                self.assertEqual(os.stat(target).st_ino, new_id[1])

                os.unlink(backup)
                after_cleanup = os.fstat(old_fd)
                self.assertEqual(after_cleanup.st_nlink, 0)
                self.assertEqual(self.identity(after_cleanup), old_id)
                self.assertEqual(os.pread(old_fd, len(old_data), 0), old_data)
                self.assert_fd_deleted_link(old_fd)
                self.assertFalse(backup.exists())
            finally:
                os.close(old_fd)
            self.assert_proc_fd_gone(old_fd)
            self.assertEqual(target.read_bytes(), new_data)

    def test_two_delayed_readers_keep_old_inode_until_last_descriptor_closes(self):
        with tempfile.TemporaryDirectory(prefix="servo-delayed-readers-") as tmp:
            root = Path(tmp)
            target, stage = root / "checkpoint.bin", root / ".stage.next"
            old_data, new_data = b"stable-old-checkpoint" * 8192, b"published-new-checkpoint"
            old_id = self.make_file(target, old_data)
            fd1, fd2 = os.open(target, os.O_RDONLY), os.open(target, os.O_RDONLY)
            new_id = self.make_file(stage, new_data)
            try:
                os.replace(stage, target)
                self.assertEqual(os.fstat(fd1).st_nlink, 0)
                self.assertEqual(os.fstat(fd2).st_nlink, 0)
                os.close(fd1)
                fd1 = -1

                held = os.fstat(fd2)
                self.assertEqual(self.identity(held), old_id)
                self.assertEqual(os.pread(fd2, len(old_data), 0), old_data)
                self.assert_fd_deleted_link(fd2)
                self.assertEqual(os.stat(target).st_ino, new_id[1])
            finally:
                if fd1 >= 0:
                    os.close(fd1)
                os.close(fd2)
            self.assert_proc_fd_gone(fd2)
            self.assertEqual(target.read_bytes(), new_data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
