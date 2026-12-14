import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path


USER_A = "65534"
USER_B = "65533"


def require_acl_tools():
    missing = [name for name in ("setfacl", "getfacl") if shutil.which(name) is None]
    if missing:
        raise RuntimeError("missing POSIX ACL utilities: " + ", ".join(missing))


def set_acl(path, expression):
    subprocess.run(
        ["setfacl", "-m", expression, os.fspath(path)],
        check=True,
        capture_output=True,
        text=True,
    )


def acl_entries(path):
    result = subprocess.run(
        ["getfacl", "-cpn", os.fspath(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    access_users = {}
    default_users = {}
    access_mask = None
    default_mask = None
    for raw in result.stdout.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        is_default = line.startswith("default:")
        entry = line[len("default:"):] if is_default else line
        parts = entry.split(":")
        if len(parts) != 3:
            continue
        kind, identity, permissions = parts
        if kind == "user" and identity:
            (default_users if is_default else access_users)[identity] = permissions
        elif kind == "mask":
            if is_default:
                default_mask = permissions
            else:
                access_mask = permissions
    return {
        "access_users": access_users,
        "default_users": default_users,
        "access_mask": access_mask,
        "default_mask": default_mask,
        "raw": result.stdout,
    }


def set_receiver_default_acl(directory):
    expression = (
        f"d:u::rwx,d:u:{USER_A}:rw-,d:u:{USER_B}:rw-,"
        "d:g::r-x,d:m::rwx,d:o::---"
    )
    set_acl(directory, expression)


@unittest.skipUnless(os.name == "posix", "requires POSIX ACL semantics")
class PublisherAclBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        require_acl_tools()

    def test_external_staging_keeps_source_acl_not_receiver_default_acl(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            receiver = root / "receiver"
            source.mkdir()
            receiver.mkdir()
            set_receiver_default_acl(receiver)

            staging = source / "backup.part"
            target = receiver / "checkpoint.bin"
            staging.write_bytes(b"external-source-acl-payload")
            staging.chmod(0o640)
            set_acl(staging, f"u:{USER_A}:r--,m::r--")

            target.write_bytes(b"old-target-with-receiver-default-acl")
            target.chmod(0o640)
            before_source = os.stat(staging, follow_symlinks=False)
            old_target_acl = acl_entries(target)
            self.assertIn(USER_A, old_target_acl["access_users"])
            self.assertIn(USER_B, old_target_acl["access_users"])

            os.replace(staging, target)

            published = os.stat(target, follow_symlinks=False)
            actual_acl = acl_entries(target)
            self.assertEqual(target.read_bytes(), b"external-source-acl-payload")
            self.assertEqual((published.st_dev, published.st_ino), (before_source.st_dev, before_source.st_ino))
            self.assertEqual(actual_acl["access_users"], {USER_A: "r--"})
            self.assertEqual(actual_acl["access_mask"], "r--")
            self.assertNotIn(USER_B, actual_acl["access_users"])
            self.assertFalse(staging.exists())

    def test_staging_created_inside_receiver_inherits_default_acl_and_mask(self):
        with tempfile.TemporaryDirectory() as directory:
            receiver = Path(directory) / "receiver"
            receiver.mkdir()
            set_receiver_default_acl(receiver)

            staging = receiver / "backup.part"
            target = receiver / "checkpoint.bin"
            descriptor = os.open(staging, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640)
            try:
                os.write(descriptor, b"receiver-staging-with-inherited-acl")
            finally:
                os.close(descriptor)

            before = acl_entries(staging)
            self.assertEqual(before["access_users"], {USER_A: "rw-", USER_B: "rw-"})
            self.assertEqual(before["access_mask"], "r--")
            self.assertEqual(stat.S_IMODE(staging.stat().st_mode), 0o640)

            os.replace(staging, target)

            after = acl_entries(target)
            self.assertEqual(after["access_users"], before["access_users"])
            self.assertEqual(after["access_mask"], "r--")
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o640)
            self.assertFalse(staging.exists())

    def test_chmod_expands_and_restricts_inherited_acl_mask(self):
        with tempfile.TemporaryDirectory() as directory:
            receiver = Path(directory) / "receiver"
            receiver.mkdir()
            set_receiver_default_acl(receiver)

            staging = receiver / "backup.part"
            descriptor = os.open(staging, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640)
            os.close(descriptor)

            initial = acl_entries(staging)
            self.assertEqual(initial["access_mask"], "r--")
            self.assertEqual(initial["access_users"], {USER_A: "rw-", USER_B: "rw-"})

            os.chmod(staging, 0o660)
            expanded = acl_entries(staging)
            self.assertEqual(expanded["access_mask"], "rw-")
            self.assertEqual(stat.S_IMODE(staging.stat().st_mode), 0o660)

            os.chmod(staging, 0o600)
            restricted = acl_entries(staging)
            self.assertEqual(restricted["access_mask"], "---")
            self.assertEqual(stat.S_IMODE(staging.stat().st_mode), 0o600)
            self.assertEqual(restricted["access_users"], {USER_A: "rw-", USER_B: "rw-"})


if __name__ == "__main__":
    unittest.main()
