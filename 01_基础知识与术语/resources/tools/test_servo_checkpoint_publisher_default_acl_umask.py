import errno
import os
import pwd
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ACL_VERSION = 0x0002
ACL_USER_OBJ = 0x01
ACL_USER = 0x02
ACL_GROUP_OBJ = 0x04
ACL_MASK = 0x10
ACL_OTHER = 0x20


@unittest.skipUnless(
    sys.platform.startswith("linux") and os.geteuid() == 0
    and hasattr(os, "setxattr") and hasattr(os, "getxattr"),
    "requires Linux POSIX ACL xattrs and root to run distinct publisher/reader UIDs",
)
class PublisherDefaultAclUmaskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.publisher = pwd.getpwnam("nobody")
            cls.reader = pwd.getpwnam("daemon")
        except KeyError as exc:
            raise unittest.SkipTest(f"required system account unavailable: {exc}")
        if cls.publisher.pw_uid == cls.reader.pw_uid or 0 in (cls.publisher.pw_uid, cls.reader.pw_uid):
            raise unittest.SkipTest("requires two distinct non-root identities")

    @staticmethod
    def acl_payload(entries):
        ordered = sorted(entries, key=lambda entry: (entry[0], entry[2] if entry[0] == ACL_USER else -1))
        return struct.pack("<I", ACL_VERSION) + b"".join(
            struct.pack("<HHI", tag, perm, qualifier) for tag, perm, qualifier in ordered
        )

    def set_receiver_acls(self, receiver):
        access = [
            (ACL_USER_OBJ, 0b111, 0xFFFFFFFF),
            (ACL_USER, 0b101, self.reader.pw_uid),
            (ACL_USER, 0b111, self.publisher.pw_uid),
            (ACL_GROUP_OBJ, 0b000, 0xFFFFFFFF),
            (ACL_MASK, 0b111, 0xFFFFFFFF),
            (ACL_OTHER, 0b000, 0xFFFFFFFF),
        ]
        default = [
            (ACL_USER_OBJ, 0b111, 0xFFFFFFFF),
            (ACL_USER, 0b111, self.reader.pw_uid),
            (ACL_GROUP_OBJ, 0b000, 0xFFFFFFFF),
            (ACL_MASK, 0b111, 0xFFFFFFFF),
            (ACL_OTHER, 0b000, 0xFFFFFFFF),
        ]
        os.setxattr(receiver, "system.posix_acl_access", self.acl_payload(access))
        os.setxattr(receiver, "system.posix_acl_default", self.acl_payload(default))
        self.assertEqual(stat.S_IMODE(os.stat(receiver).st_mode), 0o770)

    def acl_entries(self, path, name="system.posix_acl_access"):
        raw = os.getxattr(path, name)
        self.assertGreaterEqual(len(raw), 4)
        self.assertEqual(struct.unpack_from("<I", raw, 0)[0], ACL_VERSION)
        entries = {}
        for offset in range(4, len(raw), 8):
            tag, perm, qualifier = struct.unpack_from("<HHI", raw, offset)
            entries[(tag, qualifier)] = perm
        return entries

    def make_layout(self, root):
        root.chmod(0o755)
        receiver = root / "receiver"
        receiver.mkdir(mode=0o770)
        self.set_receiver_acls(receiver)
        return receiver

    def run_as(self, account, script, *args, expected_returncode=0):
        result = subprocess.run(
            [sys.executable, "-c", script, *(str(arg) for arg in args)],
            check=False,
            user=account.pw_uid,
            group=account.pw_gid,
            extra_groups=[],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, expected_returncode,
                         msg=f"stdout={result.stdout}\nstderr={result.stderr}")
        return result

    def create_as_publisher(self, path, mode, umask):
        script = """import os, sys
path, mode, mask = sys.argv[1], int(sys.argv[2], 8), int(sys.argv[3], 8)
os.umask(mask)
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
os.write(fd, b'staging-checkpoint')
os.close(fd)
"""
        self.run_as(self.publisher, script, path, f"{mode:04o}", f"{umask:04o}")

    def replace_as_publisher(self, source, target):
        self.run_as(self.publisher, "import os, sys; os.replace(sys.argv[1], sys.argv[2])", source, target)

    def assert_reader_access(self, path, access, expected_errno=None):
        if access == "read":
            operation = "fd = os.open(path, os.O_RDONLY); os.close(fd)"
        elif access == "write":
            operation = "fd = os.open(path, os.O_WRONLY); os.close(fd)"
        else:
            self.fail(f"unsupported access check: {access}")
        script = f"""import errno, os, sys
path = sys.argv[1]
try:
    {operation}
except OSError as exc:
    if exc.errno == int(sys.argv[2]):
        raise SystemExit(0)
    print(f'unexpected errno={{exc.errno}}: {{exc}}', file=sys.stderr)
    raise SystemExit(2)
if int(sys.argv[2]) != 0:
    raise SystemExit(3)
"""
        self.run_as(self.reader, script, path, expected_errno or 0)

    def assert_default_acl_file(self, path, expected_mask):
        entries = self.acl_entries(path)
        self.assertEqual(entries[(ACL_USER, self.reader.pw_uid)], 0b111)
        self.assertEqual(entries[(ACL_MASK, 0xFFFFFFFF)], expected_mask)

    def test_default_acl_inheritance_is_not_restricted_by_process_umask(self):
        with tempfile.TemporaryDirectory(prefix="servo-default-acl-umask-") as tmp:
            receiver = self.make_layout(Path(tmp))
            staging = receiver / "staging.part"
            self.create_as_publisher(staging, 0o666, 0o777)

            # Linux applies the directory default ACL instead of applying this umask.
            self.assertEqual(stat.S_IMODE(os.stat(staging).st_mode), 0o660)
            self.assert_default_acl_file(staging, 0b110)
            self.assert_reader_access(staging, "read")
            self.assert_reader_access(staging, "write")

    def test_creation_mode_caps_default_acl_mask_for_read_only_and_private_files(self):
        with tempfile.TemporaryDirectory(prefix="servo-default-acl-mode-cap-") as tmp:
            receiver = self.make_layout(Path(tmp))
            read_only = receiver / "read-only.part"
            private = receiver / "private.part"
            self.create_as_publisher(read_only, 0o640, 0o000)
            self.create_as_publisher(private, 0o600, 0o000)

            self.assertEqual(stat.S_IMODE(os.stat(read_only).st_mode), 0o640)
            self.assert_default_acl_file(read_only, 0b100)
            self.assert_reader_access(read_only, "read")
            self.assert_reader_access(read_only, "write", errno.EACCES)

            self.assertEqual(stat.S_IMODE(os.stat(private).st_mode), 0o600)
            self.assert_default_acl_file(private, 0b000)
            self.assert_reader_access(private, "read", errno.EACCES)

    def test_staging_created_inside_receiver_keeps_inherited_acl_after_replace(self):
        with tempfile.TemporaryDirectory(prefix="servo-default-acl-internal-") as tmp:
            receiver = self.make_layout(Path(tmp))
            staging, target = receiver / ".checkpoint.part", receiver / "checkpoint.json"
            self.create_as_publisher(staging, 0o666, 0o777)
            staging_stat = os.stat(staging, follow_symlinks=False)
            self.assert_default_acl_file(staging, 0b110)

            # An old target is also created under the receiver default ACL.
            self.create_as_publisher(target, 0o600, 0o000)
            self.replace_as_publisher(staging, target)

            published = os.stat(target, follow_symlinks=False)
            self.assertEqual((published.st_dev, published.st_ino),
                             (staging_stat.st_dev, staging_stat.st_ino))
            self.assertFalse(staging.exists())
            self.assert_default_acl_file(target, 0b110)
            self.assert_reader_access(target, "read")

    def test_external_staging_does_not_inherit_receiver_default_acl_on_replace(self):
        with tempfile.TemporaryDirectory(prefix="servo-default-acl-external-") as tmp:
            root = Path(tmp)
            receiver = self.make_layout(root)
            source_dir = root / "external-source"
            source_dir.mkdir(mode=0o700)
            os.chown(source_dir, self.publisher.pw_uid, self.publisher.pw_gid)
            os.chmod(source_dir, 0o700)

            target, staging = receiver / "checkpoint.json", source_dir / "checkpoint.part"
            self.create_as_publisher(target, 0o666, 0o777)
            self.assertEqual(stat.S_IMODE(os.stat(target).st_mode), 0o660)
            self.assert_reader_access(target, "read")

            # No default ACL exists on source_dir, so umask 0777 yields mode 000.
            self.create_as_publisher(staging, 0o666, 0o777)
            staging_stat = os.stat(staging, follow_symlinks=False)
            self.assertEqual(stat.S_IMODE(staging_stat.st_mode), 0o000)
            with self.assertRaises(OSError) as no_source_acl:
                os.getxattr(staging, "system.posix_acl_access")
            self.assertIn(no_source_acl.exception.errno, (errno.ENODATA, errno.EOPNOTSUPP))

            self.replace_as_publisher(staging, target)
            published = os.stat(target, follow_symlinks=False)
            self.assertEqual((published.st_dev, published.st_ino),
                             (staging_stat.st_dev, staging_stat.st_ino))
            self.assertEqual(stat.S_IMODE(published.st_mode), 0o000)
            with self.assertRaises(OSError) as no_published_acl:
                os.getxattr(target, "system.posix_acl_access")
            self.assertIn(no_published_acl.exception.errno, (errno.ENODATA, errno.EOPNOTSUPP))
            self.assert_reader_access(target, "read", errno.EACCES)


if __name__ == "__main__":
    unittest.main(verbosity=2)
