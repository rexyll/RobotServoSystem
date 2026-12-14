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
ACL_USER = 0x02
ACL_MASK = 0x10

@unittest.skipUnless(os.name == "posix" and os.geteuid() == 0 and hasattr(os, "setxattr"),
                     "requires Linux/POSIX ACL xattrs and root to drop publisher UID")
class PublisherAclStickyBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.publisher = pwd.getpwnam("nobody")
            cls.foreign = pwd.getpwnam("daemon")
        except KeyError as exc:
            raise unittest.SkipTest(f"required account unavailable: {exc}")
        if cls.publisher.pw_uid == cls.foreign.pw_uid or 0 in (cls.publisher.pw_uid, cls.foreign.pw_uid):
            raise unittest.SkipTest("requires two distinct non-root identities")

    def set_acl(self, directory, named_perm=0b111, mask_perm=0b111):
        entries = [(0x01, 0b111, 0xFFFFFFFF), (ACL_USER, named_perm, self.publisher.pw_uid),
                   (0x04, 0, 0xFFFFFFFF), (ACL_MASK, mask_perm, 0xFFFFFFFF),
                   (0x20, 0, 0xFFFFFFFF)]
        payload = struct.pack("<I", ACL_VERSION) + b"".join(
            struct.pack("<HHI", tag, perm, qualifier) for tag, perm, qualifier in entries)
        os.setxattr(directory, "system.posix_acl_access", payload)
        parsed = self.read_acl(directory)
        self.assertEqual(parsed[ACL_USER][self.publisher.pw_uid], named_perm)
        self.assertEqual(parsed[ACL_MASK][None], mask_perm)

    def read_acl(self, directory):
        raw = os.getxattr(directory, "system.posix_acl_access")
        self.assertEqual(struct.unpack_from("<I", raw, 0)[0], ACL_VERSION)
        parsed = {ACL_USER: {}, ACL_MASK: {}}
        for offset in range(4, len(raw), 8):
            tag, perm, qualifier = struct.unpack_from("<HHI", raw, offset)
            if tag == ACL_USER:
                parsed[ACL_USER][qualifier] = perm
            elif tag == ACL_MASK:
                parsed[ACL_MASK][None] = perm
        return parsed

    def make_dir(self, path, sticky=False, mask_perm=0b111):
        path.mkdir(mode=0o700)
        path.chmod(0o1770 if sticky else 0o770)
        self.set_acl(path, 0b111, mask_perm)
        mode = stat.S_IMODE(os.stat(path, follow_symlinks=False).st_mode)
        self.assertEqual(bool(mode & stat.S_ISVTX), sticky)

    def make_file(self, path, owner, payload):
        path.write_bytes(payload)
        path.chmod(0o600)
        os.chown(path, owner.pw_uid, owner.pw_gid)
        st = os.stat(path, follow_symlinks=False)
        return (st.st_dev, st.st_ino, st.st_uid, st.st_gid)

    def rename_as_publisher(self, source, target, expected_errno=None):
        script = """import os, sys
try:
    os.replace(sys.argv[1], sys.argv[2])
except OSError as exc:
    if exc.errno == int(sys.argv[3]):
        raise SystemExit(0)
    print(f"unexpected errno={exc.errno}: {exc}", file=sys.stderr)
    raise SystemExit(2)
if sys.argv[3] != "0":
    raise SystemExit(3)
"""
        result = subprocess.run(
            [sys.executable, "-c", script, str(source), str(target),
             str(expected_errno if expected_errno is not None else 0)],
            check=False, user=self.publisher.pw_uid, group=self.publisher.pw_gid,
            extra_groups=[], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, msg=result.stderr)

    def setup_dirs(self, root, source_sticky=False, receiver_sticky=False,
                   source_mask=0b111, receiver_mask=0b111):
        root.chmod(0o755)
        srcdir, dstdir = root / "source", root / "receiver"
        self.make_dir(srcdir, source_sticky, source_mask)
        self.make_dir(dstdir, receiver_sticky, receiver_mask)
        return srcdir, dstdir

    def assert_unchanged(self, source, target, source_id, target_id):
        self.assertEqual(source.read_bytes(), b"staging")
        self.assertEqual(target.read_bytes(), b"old-target")
        a, b = os.stat(source, follow_symlinks=False), os.stat(target, follow_symlinks=False)
        self.assertEqual((a.st_dev, a.st_ino, a.st_uid, a.st_gid), source_id)
        self.assertEqual((b.st_dev, b.st_ino, b.st_uid, b.st_gid), target_id)

    def test_source_acl_mask_without_execute_rejects_even_when_named_acl_contains_execute(self):
        with tempfile.TemporaryDirectory(prefix="servo-acl-no-source-x-") as tmp:
            root = Path(tmp)
            srcdir, dstdir = self.setup_dirs(root, source_mask=0b110)
            self.assertEqual(self.read_acl(srcdir)[ACL_USER][self.publisher.pw_uid], 0b111)
            source, target = srcdir / "backup.part", dstdir / "checkpoint.json"
            sid = self.make_file(source, self.publisher, b"staging")
            tid = self.make_file(target, self.publisher, b"old-target")
            self.rename_as_publisher(source, target, errno.EACCES)
            self.assert_unchanged(source, target, sid, tid)

    def test_receiver_acl_mask_without_execute_rejects_even_when_named_acl_contains_execute(self):
        with tempfile.TemporaryDirectory(prefix="servo-acl-no-dest-x-") as tmp:
            root = Path(tmp)
            srcdir, dstdir = self.setup_dirs(root, receiver_mask=0b110)
            self.assertEqual(self.read_acl(dstdir)[ACL_USER][self.publisher.pw_uid], 0b111)
            source, target = srcdir / "backup.part", dstdir / "checkpoint.json"
            sid = self.make_file(source, self.publisher, b"staging")
            tid = self.make_file(target, self.publisher, b"old-target")
            self.rename_as_publisher(source, target, errno.EACCES)
            self.assert_unchanged(source, target, sid, tid)

    def test_source_sticky_denies_foreign_staging_despite_full_acl_access(self):
        with tempfile.TemporaryDirectory(prefix="servo-acl-source-sticky-") as tmp:
            root = Path(tmp)
            srcdir, dstdir = self.setup_dirs(root, source_sticky=True)
            source, target = srcdir / "backup.part", dstdir / "checkpoint.json"
            sid = self.make_file(source, self.foreign, b"staging")
            self.assertFalse(target.exists())
            self.rename_as_publisher(source, target, errno.EPERM)
            current = os.stat(source, follow_symlinks=False)
            self.assertEqual(source.read_bytes(), b"staging")
            self.assertEqual((current.st_dev, current.st_ino, current.st_uid, current.st_gid), sid)
            self.assertFalse(target.exists())

    def test_receiver_sticky_denies_foreign_target_despite_full_acl_access(self):
        with tempfile.TemporaryDirectory(prefix="servo-acl-destination-sticky-") as tmp:
            root = Path(tmp)
            srcdir, dstdir = self.setup_dirs(root, receiver_sticky=True)
            source, target = srcdir / "backup.part", dstdir / "checkpoint.json"
            sid = self.make_file(source, self.publisher, b"staging")
            tid = self.make_file(target, self.foreign, b"old-target")
            self.rename_as_publisher(source, target, errno.EPERM)
            self.assert_unchanged(source, target, sid, tid)

    def test_full_acl_and_sticky_owner_conditions_allow_atomic_replace(self):
        with tempfile.TemporaryDirectory(prefix="servo-acl-sticky-allow-") as tmp:
            root = Path(tmp)
            srcdir, dstdir = self.setup_dirs(root, source_sticky=True, receiver_sticky=True)
            source, target = srcdir / "backup.part", dstdir / "checkpoint.json"
            sid = self.make_file(source, self.publisher, b"staging")
            self.make_file(target, self.publisher, b"old-target")
            self.rename_as_publisher(source, target)
            self.assertEqual(target.read_bytes(), b"staging")
            published = os.stat(target, follow_symlinks=False)
            self.assertEqual((published.st_dev, published.st_ino, published.st_uid, published.st_gid), sid)
            self.assertFalse(source.exists())

if __name__ == "__main__":
    unittest.main(verbosity=2)
