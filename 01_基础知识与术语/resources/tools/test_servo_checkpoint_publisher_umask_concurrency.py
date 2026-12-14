import os
import stat
import tempfile
import threading
import unittest
from pathlib import Path


@unittest.skipUnless(os.name == "posix", "requires POSIX process umask semantics")
class ProcessUmaskConcurrencyTests(unittest.TestCase):
    def run_during_temporary_umask(self, mask, callback):
        original_mask = os.umask(0o077)
        changed = threading.Event()
        restore = threading.Event()
        setter_errors = []

        def setter_thread():
            previous_mask = os.umask(mask)
            try:
                changed.set()
                if not restore.wait(5):
                    raise TimeoutError("umask test did not release setter thread")
            except BaseException as exc:
                setter_errors.append(repr(exc))
            finally:
                os.umask(previous_mask)

        thread = threading.Thread(target=setter_thread, name="temporary-umask-setter", daemon=True)
        thread.start()
        try:
            if not changed.wait(5):
                self.fail("setter thread did not change process umask")
            callback()
        finally:
            restore.set()
            thread.join(5)
            os.umask(original_mask)

        self.assertFalse(thread.is_alive(), "setter thread failed to restore process umask")
        self.assertEqual(setter_errors, [])

    def test_relaxed_umask_in_one_thread_changes_other_thread_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shared = root / "shared-created-under-relaxed-umask.bin"
            observed = {}

            def create_while_other_thread_relaxes_umask():
                descriptor = os.open(shared, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
                try:
                    observed["initial_mode"] = stat.S_IMODE(os.fstat(descriptor).st_mode)
                    os.fchmod(descriptor, 0o600)
                    observed["after_fchmod_mode"] = stat.S_IMODE(os.fstat(descriptor).st_mode)
                    os.write(descriptor, b"shared-file-created-during-umask-window")
                finally:
                    os.close(descriptor)

            self.run_during_temporary_umask(0o000, create_while_other_thread_relaxes_umask)
            self.assertEqual(observed["initial_mode"], 0o666)
            self.assertEqual(observed["after_fchmod_mode"], 0o600)
            self.assertEqual(stat.S_IMODE(shared.stat().st_mode), 0o600)

    def test_explicit_private_creation_mode_is_not_widened_by_relaxed_umask(self):
        with tempfile.TemporaryDirectory() as directory:
            private = Path(directory) / "private-staging.part"
            observed = {}

            def create_private_file_while_umask_is_relaxed():
                descriptor = os.open(private, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                try:
                    observed["mode"] = stat.S_IMODE(os.fstat(descriptor).st_mode)
                    os.write(descriptor, b"private-checkpoint-staging")
                finally:
                    os.close(descriptor)

            self.run_during_temporary_umask(0o000, create_private_file_while_umask_is_relaxed)
            self.assertEqual(observed["mode"], 0o600)
            self.assertEqual(stat.S_IMODE(private.stat().st_mode), 0o600)


if __name__ == "__main__":
    unittest.main()
