import os
import stat
import tempfile
import unittest
from pathlib import Path


def create_staging_with_umask(path, mask, payload=b"checkpoint-backup"):
    previous = os.umask(mask)
    try:
        descriptor = os.open(
            os.fspath(path),
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o666,
        )
    finally:
        os.umask(previous)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    return stat.S_IMODE(Path(path).lstat().st_mode)


def file_mode(path):
    return stat.S_IMODE(Path(path).lstat().st_mode)


@unittest.skipUnless(os.name == "posix", "requires POSIX permission semantics")
class PublisherPermissionBoundaryTests(unittest.TestCase):
    def test_umask_matrix_controls_staging_and_published_mode(self):
        cases = (
            (0o077, 0o600),
            (0o027, 0o640),
            (0o002, 0o664),
        )
        for mask, expected_mode in cases:
            with self.subTest(umask=oct(mask)), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                staging = root / "backup.part"
                target = root / "checkpoint.bin"
                target.write_bytes(b"previous-complete-checkpoint")
                target.chmod(0o600)

                observed_staging_mode = create_staging_with_umask(staging, mask)
                self.assertEqual(observed_staging_mode, expected_mode)

                os.replace(staging, target)
                self.assertEqual(file_mode(target), expected_mode)
                self.assertEqual(target.read_bytes(), b"checkpoint-backup")
                self.assertFalse(staging.exists())

    def test_replace_uses_staging_mode_not_previous_target_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            staging = root / "backup.part"
            target = root / "checkpoint.bin"
            target.write_bytes(b"old")
            target.chmod(0o600)
            staging.write_bytes(b"new")
            staging.chmod(0o644)

            os.replace(staging, target)

            self.assertEqual(file_mode(target), 0o644)
            self.assertEqual(target.read_bytes(), b"new")

    @unittest.skipUnless(
        hasattr(os, "geteuid") and os.geteuid() != 0,
        "permission-denial assertions require an unprivileged POSIX user",
    )
    def test_parent_without_write_permission_rejects_replace(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            receiver = root / "receiver"
            receiver.mkdir()
            staging = receiver / "backup.part"
            target = receiver / "checkpoint.bin"
            staging.write_bytes(b"new")
            target.write_bytes(b"old")

            receiver.chmod(0o500)
            try:
                with self.assertRaises(PermissionError):
                    os.replace(staging, target)
            finally:
                receiver.chmod(0o700)

            self.assertEqual(staging.read_bytes(), b"new")
            self.assertEqual(target.read_bytes(), b"old")

    @unittest.skipUnless(
        hasattr(os, "geteuid") and os.geteuid() != 0,
        "permission-denial assertions require an unprivileged POSIX user",
    )
    def test_parent_without_execute_permission_rejects_replace(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            receiver = root / "receiver"
            receiver.mkdir()
            staging = receiver / "backup.part"
            target = receiver / "checkpoint.bin"
            staging.write_bytes(b"new")
            target.write_bytes(b"old")

            receiver.chmod(0o600)
            try:
                with self.assertRaises(PermissionError):
                    os.replace(staging, target)
            finally:
                receiver.chmod(0o700)

            self.assertEqual(staging.read_bytes(), b"new")
            self.assertEqual(target.read_bytes(), b"old")

    @unittest.skipUnless(
        hasattr(os, "geteuid") and os.geteuid() != 0,
        "directory permission assertions require an unprivileged POSIX user",
    )
    def test_write_execute_without_read_permission_allows_known_name_replace(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            receiver = root / "receiver"
            receiver.mkdir()
            staging = receiver / "backup.part"
            target = receiver / "checkpoint.bin"
            staging.write_bytes(b"new-complete-backup")
            target.write_bytes(b"old")

            receiver.chmod(0o300)
            try:
                os.replace(staging, target)
            finally:
                receiver.chmod(0o700)

            self.assertEqual(target.read_bytes(), b"new-complete-backup")
            self.assertFalse(staging.exists())


if __name__ == "__main__":
    unittest.main()
