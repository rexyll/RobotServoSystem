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
ACL_USER_OBJ, ACL_USER, ACL_GROUP_OBJ, ACL_MASK, ACL_OTHER = 0x01, 0x02, 0x04, 0x10, 0x20
ACL_TAG_ORDER = {ACL_USER_OBJ: 0, ACL_USER: 1, ACL_GROUP_OBJ: 2, ACL_MASK: 4, ACL_OTHER: 5}


@unittest.skipUnless(
    sys.platform.startswith("linux") and os.geteuid() == 0
    and hasattr(os, "setxattr") and hasattr(os, "getxattr"),
    "requires Linux POSIX ACL xattrs and root to create setgid directories and drop UIDs",
)
class PublisherSetgidAclTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.publisher = pwd.getpwnam("nobody")
            cls.reader = pwd.getpwnam("daemon")
        except KeyError as exc:
            raise unittest.SkipTest(f"required system account unavailable: {exc}")
        if cls.publisher.pw_uid == cls.reader.pw_uid or cls.publisher.pw_gid == cls.reader.pw_gid:
            raise unittest.SkipTest("requires distinct publisher and reader identities/groups")

    @staticmethod
    def acl_payload(entries):
        entries = sorted(entries, key=lambda item: (
            ACL_TAG_ORDER[item[0]], item[2] if item[0] == ACL_USER else -1
        ))
        return struct.pack("<I", ACL_VERSION) + b"".join(
            struct.pack("<HHI", tag, perm, qualifier) for tag, perm, qualifier in entries
        )

    def set_directory_access_acl(self, path, group_gid):
        access = [
            (ACL_USER_OBJ, 0b111, 0xFFFFFFFF),
            (ACL_USER, 0b111, self.publisher.pw_uid),
            (ACL_GROUP_OBJ, 0b111, 0xFFFFFFFF),
            (ACL_MASK, 0b111, 0xFFFFFFFF),
            (ACL_OTHER, 0, 0xFFFFFFFF),
        ]
        os.setxattr(path, "system.posix_acl_access", self.acl_payload(access))
        st = os.stat(path, follow_symlinks=False)
        self.assertEqual(st.st_gid, group_gid)
        self.assertTrue(st.st_mode & stat.S_ISGID)
        self.assertEqual(stat.S_IMODE(st.st_mode), 0o2770)

    def set_default_file_acl(self, path):
        default = [
            (ACL_USER_OBJ, 0b110, 0xFFFFFFFF),
            (ACL_GROUP_OBJ, 0b110, 0xFFFFFFFF),
            (ACL_MASK, 0b110, 0xFFFFFFFF),
            (ACL_OTHER, 0, 0xFFFFFFFF),
        ]
        os.setxattr(path, "system.posix_acl_default", self.acl_payload(default))

    def make_setgid_directory(self, path, group_gid, with_default_acl=True):
        path.mkdir(mode=0o770)
        os.chown(path, 0, group_gid)
        os.chmod(path, 0o2770)
        self.set_directory_access_acl(path, group_gid)
        if with_default_acl:
            self.set_default_file_acl(path)

    def make_layout(self, root, receiver_gid=None):
        root.chmod(0o755)
        receiver = root / "receiver"
        self.make_setgid_directory(
            receiver,
            self.reader.pw_gid if receiver_gid is None else receiver_gid,
            with_default_acl=True,
        )
        return receiver

    def run_as(self, account, script, *args):
        result = subprocess.run(
            [sys.executable, "-c", script, *(str(arg) for arg in args)],
            check=False, user=account.pw_uid, group=account.pw_gid, extra_groups=[],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, msg=f"stdout={result.stdout}\nstderr={result.stderr}")

    def create_as(self, account, path, mode, umask):
        script = """import os, sys
path, mode, mask = sys.argv[1], int(sys.argv[2], 8), int(sys.argv[3], 8)
os.umask(mask)
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
os.write(fd, b'checkpoint-staging')
os.close(fd)
"""
        self.run_as(account, script, path, f"{mode:04o}", f"{umask:04o}")

    def replace_as_publisher(self, source, target):
        self.run_as(self.publisher, "import os, sys; os.replace(sys.argv[1], sys.argv[2])", source, target)

    def read_acl(self, path, name="system.posix_acl_access"):
        raw = os.getxattr(path, name)
        self.assertGreaterEqual(len(raw), 4)
        self.assertEqual(struct.unpack_from("<I", raw, 0)[0], ACL_VERSION)
        entries = {}
        for offset in range(4, len(raw), 8):
            tag, perm, qualifier = struct.unpack_from("<HHI", raw, offset)
            entries[(tag, qualifier)] = perm
        return entries

    def assert_acl_mask(self, path, mask):
        entries = self.read_acl(path)
        self.assertEqual(entries[(ACL_GROUP_OBJ, 0xFFFFFFFF)], 0b110)
        self.assertEqual(entries[(ACL_MASK, 0xFFFFFFFF)], mask)

    def assert_access(self, account, path, mode, expected_errno=None):
        operation = (
            "fd = os.open(path, os.O_RDONLY); os.close(fd)" if mode == "read"
            else "fd = os.open(path, os.O_WRONLY); os.close(fd)"
        )
        script = f"""import os, sys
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
        self.run_as(account, script, path, expected_errno or 0)

    def assert_no_access_acl(self, path):
        with self.assertRaises(OSError) as caught:
            os.getxattr(path, "system.posix_acl_access")
        self.assertIn(caught.exception.errno, (errno.ENODATA, errno.EOPNOTSUPP))

    def test_internal_staging_inherits_receiver_setgid_gid_and_default_acl(self):
        with tempfile.TemporaryDirectory(prefix="servo-setgid-internal-") as tmp:
            receiver = self.make_layout(Path(tmp))
            staging = receiver / ".checkpoint.part"
            self.create_as(self.publisher, staging, 0o666, 0o777)
            created = os.stat(staging, follow_symlinks=False)
            self.assertEqual((created.st_uid, created.st_gid), (self.publisher.pw_uid, self.reader.pw_gid))
            self.assertEqual(stat.S_IMODE(created.st_mode), 0o660)
            self.assert_acl_mask(staging, 0b110)
            self.assert_access(self.reader, staging, "read")
            self.assert_access(self.reader, staging, "write")

            target = receiver / "checkpoint.json"
            self.create_as(self.publisher, target, 0o600, 0o000)
            self.replace_as_publisher(staging, target)
            published = os.stat(target, follow_symlinks=False)
            self.assertEqual(
                (published.st_dev, published.st_ino, published.st_uid, published.st_gid),
                (created.st_dev, created.st_ino, created.st_uid, created.st_gid),
            )
            self.assert_acl_mask(target, 0b110)
            self.assert_access(self.reader, target, "read")

    def test_creation_mode_can_mask_group_acl_even_when_setgid_gid_is_inherited(self):
        with tempfile.TemporaryDirectory(prefix="servo-setgid-private-") as tmp:
            receiver = self.make_layout(Path(tmp))
            staging = receiver / ".private.part"
            self.create_as(self.publisher, staging, 0o600, 0o000)
            created = os.stat(staging, follow_symlinks=False)
            self.assertEqual(created.st_gid, self.reader.pw_gid)
            self.assertEqual(stat.S_IMODE(created.st_mode), 0o600)
            self.assert_acl_mask(staging, 0b000)
            self.assert_access(self.reader, staging, "read", errno.EACCES)

    def test_external_staging_gid_and_acl_survive_replacement_not_receiver_defaults(self):
        with tempfile.TemporaryDirectory(prefix="servo-setgid-external-") as tmp:
            root = Path(tmp)
            receiver = self.make_layout(root)
            source_dir = root / "external-source"
            source_dir.mkdir(mode=0o700)
            os.chown(source_dir, self.publisher.pw_uid, self.publisher.pw_gid)
            os.chmod(source_dir, 0o700)

            target = receiver / "checkpoint.json"
            self.create_as(pwd.getpwuid(0), target, 0o660, 0o000)
            old = os.stat(target, follow_symlinks=False)
            self.assertEqual(old.st_gid, self.reader.pw_gid)
            self.assert_acl_mask(target, 0b110)
            self.assert_access(self.reader, target, "read")

            staging = source_dir / ".checkpoint.part"
            self.create_as(self.publisher, staging, 0o660, 0o000)
            source = os.stat(staging, follow_symlinks=False)
            self.assertEqual(source.st_gid, self.publisher.pw_gid)
            self.assertEqual(stat.S_IMODE(source.st_mode), 0o660)
            self.assert_no_access_acl(staging)

            self.replace_as_publisher(staging, target)
            published = os.stat(target, follow_symlinks=False)
            self.assertEqual(
                (published.st_dev, published.st_ino, published.st_uid, published.st_gid),
                (source.st_dev, source.st_ino, source.st_uid, source.st_gid),
            )
            self.assertEqual(published.st_gid, self.publisher.pw_gid)
            self.assertNotEqual(published.st_gid, self.reader.pw_gid)
            self.assertEqual(stat.S_IMODE(published.st_mode), 0o660)
            self.assert_no_access_acl(target)
            self.assert_access(self.reader, target, "read", errno.EACCES)

    def test_source_setgid_directory_group_is_retained_over_receiver_setgid_group(self):
        with tempfile.TemporaryDirectory(prefix="servo-setgid-source-group-") as tmp:
            root = Path(tmp)
            receiver = self.make_layout(root, receiver_gid=self.publisher.pw_gid)
            source_dir = root / "source-setgid"
            self.make_setgid_directory(source_dir, self.reader.pw_gid, with_default_acl=False)
            staging = source_dir / ".checkpoint.part"
            self.create_as(self.publisher, staging, 0o660, 0o000)
            source = os.stat(staging, follow_symlinks=False)
            self.assertEqual(source.st_gid, self.reader.pw_gid)

            target = receiver / "checkpoint.json"
            self.create_as(pwd.getpwuid(0), target, 0o600, 0o000)
            old = os.stat(target, follow_symlinks=False)
            self.assertEqual(old.st_gid, self.publisher.pw_gid)

            self.replace_as_publisher(staging, target)
            published = os.stat(target, follow_symlinks=False)
            self.assertEqual(
                (published.st_dev, published.st_ino, published.st_uid, published.st_gid),
                (source.st_dev, source.st_ino, source.st_uid, source.st_gid),
            )
            self.assertEqual(published.st_gid, self.reader.pw_gid)
            self.assertNotEqual(published.st_gid, receiver.stat().st_gid)


if __name__ == "__main__":
    unittest.main(verbosity=2)
