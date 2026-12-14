import os
import stat
import tempfile
import threading
import unittest
from pathlib import Path


class SeparatePathLookupRaceTests(unittest.TestCase):
    def make_file(self, path, data, mode):
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
        try:
            view = memoryview(data)
            while view:
                written = os.write(fd, view)
                view = view[written:]
            os.fchmod(fd, mode)
        finally:
            os.close(fd)
        st = os.stat(path, follow_symlinks=False)
        return (st.st_dev, st.st_ino, stat.S_IMODE(st.st_mode))

    @staticmethod
    def identity(st):
        return (st.st_dev, st.st_ino, stat.S_IMODE(st.st_mode))

    def test_stat_before_replace_and_open_after_replace_mix_inode_metadata_and_content(self):
        with tempfile.TemporaryDirectory(prefix="servo-stat-open-before-") as tmp:
            root = Path(tmp)
            target, stage = root / "checkpoint.json", root / ".checkpoint.next"
            old_id = self.make_file(target, b"old-generation", 0o640)
            new_id = self.make_file(stage, b"new-generation", 0o600)
            stat_done = threading.Event()
            allow_open = threading.Event()
            result, errors = {}, []

            def reader():
                try:
                    result["path_stat"] = os.stat(target, follow_symlinks=False)
                    stat_done.set()
                    if not allow_open.wait(5):
                        raise TimeoutError("publisher did not release reader")
                    fd = os.open(target, os.O_RDONLY)
                    try:
                        result["fd_stat"] = os.fstat(fd)
                        result["content"] = os.read(fd, 4096)
                    finally:
                        os.close(fd)
                except BaseException as exc:
                    errors.append(repr(exc))

            thread = threading.Thread(target=reader)
            thread.start()
            self.assertTrue(stat_done.wait(5), "reader did not finish stat(path)")
            os.replace(stage, target)
            allow_open.set()
            thread.join(5)
            self.assertFalse(thread.is_alive(), "reader thread did not terminate")
            self.assertFalse(errors, errors)
            self.assertEqual(self.identity(result["path_stat"]), old_id)
            self.assertEqual(self.identity(result["fd_stat"]), new_id)
            self.assertEqual(result["content"], b"new-generation")
            self.assertNotEqual(self.identity(result["path_stat"]), self.identity(result["fd_stat"]))

    def test_open_before_replace_and_stat_after_replace_mix_fd_and_path_metadata(self):
        with tempfile.TemporaryDirectory(prefix="servo-open-stat-after-") as tmp:
            root = Path(tmp)
            target, stage = root / "checkpoint.json", root / ".checkpoint.next"
            old_id = self.make_file(target, b"old-generation", 0o640)
            new_id = self.make_file(stage, b"new-generation", 0o600)
            fd_ready = threading.Event()
            allow_path_stat = threading.Event()
            result, errors = {}, []

            def reader():
                try:
                    fd = os.open(target, os.O_RDONLY)
                    try:
                        result["fd_stat"] = os.fstat(fd)
                        fd_ready.set()
                        if not allow_path_stat.wait(5):
                            raise TimeoutError("publisher did not release reader")
                        result["path_stat"] = os.stat(target, follow_symlinks=False)
                        result["content"] = os.read(fd, 4096)
                    finally:
                        os.close(fd)
                except BaseException as exc:
                    errors.append(repr(exc))

            thread = threading.Thread(target=reader)
            thread.start()
            self.assertTrue(fd_ready.wait(5), "reader did not finish open(target)")
            os.replace(stage, target)
            allow_path_stat.set()
            thread.join(5)
            self.assertFalse(thread.is_alive(), "reader thread did not terminate")
            self.assertFalse(errors, errors)
            self.assertEqual(self.identity(result["fd_stat"]), old_id)
            self.assertEqual(self.identity(result["path_stat"]), new_id)
            self.assertEqual(result["content"], b"old-generation")
            self.assertNotEqual(self.identity(result["fd_stat"]), self.identity(result["path_stat"]))

    def test_single_fd_fstat_read_fstat_remains_one_consistent_snapshot(self):
        with tempfile.TemporaryDirectory(prefix="servo-single-fd-snapshot-") as tmp:
            root = Path(tmp)
            target, stage = root / "checkpoint.json", root / ".checkpoint.next"
            old_id = self.make_file(target, b"old-generation", 0o640)
            new_id = self.make_file(stage, b"new-generation", 0o600)
            fd = os.open(target, os.O_RDONLY)
            try:
                before = os.fstat(fd)
                os.replace(stage, target)
                path_after = os.stat(target, follow_symlinks=False)
                content = os.read(fd, 4096)
                after = os.fstat(fd)
                self.assertEqual(self.identity(before), old_id)
                self.assertEqual(self.identity(after), old_id)
                self.assertEqual(self.identity(path_after), new_id)
                self.assertEqual(content, b"old-generation")
            finally:
                os.close(fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
