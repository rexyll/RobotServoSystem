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
ACL_ORDER = {ACL_USER_OBJ: 0, ACL_USER: 1, ACL_GROUP_OBJ: 2, ACL_MASK: 4, ACL_OTHER: 5}


@unittest.skipUnless(
    os.name == "posix" and os.geteuid() == 0 and hasattr(os, "setxattr"),
    "requires root on POSIX with ACL xattrs to drop identities",
)
class PublisherMetadataRepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.publisher = pwd.getpwnam("nobody")
            cls.foreign = pwd.getpwnam("daemon")
        except KeyError as exc:
            raise unittest.SkipTest(f"required system account unavailable: {exc}")
        if cls.publisher.pw_uid in (0, cls.foreign.pw_uid) or cls.foreign.pw_gid == cls.publisher.pw_gid:
            raise unittest.SkipTest("requires distinct nobody and daemon identities/groups")

    def acl_payload(self, entries):
        entries = sorted(entries, key=lambda item: (
            ACL_ORDER[item[0]], item[2] if item[0] == ACL_USER else -1
        ))
        return struct.pack("<I", ACL_VERSION) + b"".join(
            struct.pack("<HHI", tag, perm, qualifier) for tag, perm, qualifier in entries
        )

    def named_daemon_acl(self, mask):
        return self.acl_payload([
            (ACL_USER_OBJ, 0b110, 0xFFFFFFFF),
            (ACL_USER, 0b111, self.foreign.pw_uid),
            (ACL_GROUP_OBJ, 0, 0xFFFFFFFF),
            (ACL_MASK, mask, 0xFFFFFFFF),
            (ACL_OTHER, 0, 0xFFFFFFFF),
        ])

    def make_dirs(self, root):
        root.chmod(0o755)
        source_dir, receiver = root / "source", root / "receiver"
        source_dir.mkdir()
        receiver.mkdir()
        for directory in (source_dir, receiver):
            os.chown(directory, self.publisher.pw_uid, self.publisher.pw_gid)
            os.chmod(directory, 0o711)
        return source_dir, receiver

    def make_file(self, path, owner, group, mode, payload):
        path.write_bytes(payload)
        os.chown(path, owner, group)
        os.chmod(path, mode)
        st = os.stat(path, follow_symlinks=False)
        return (st.st_dev, st.st_ino, st.st_uid, st.st_gid, stat.S_IMODE(st.st_mode))

    def run_as(self, account, script, *args):
        result = subprocess.run(
            [sys.executable, "-c", script, *(str(arg) for arg in args)],
            check=False, user=account.pw_uid, group=account.pw_gid, extra_groups=[],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, msg=f"stdout={result.stdout}\nstderr={result.stderr}")

    def run_fchgrp(self, account, path, group, after_replace=False, target=None):
        script = """import errno, os, sys
source, target, gid, after = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4] == '1'
if after:
    os.replace(source, target)
fd = os.open(target if after else source, os.O_RDONLY)
try:
    os.fchown(fd, -1, gid)
except OSError as exc:
    if exc.errno != errno.EPERM:
        print(f'unexpected errno={exc.errno}: {exc}', file=sys.stderr)
        raise SystemExit(2)
else:
    print('fchown unexpectedly succeeded', file=sys.stderr)
    raise SystemExit(3)
finally:
    os.close(fd)
"""
        self.run_as(account, script, path, target or "", group, int(after_replace))

    def acl_entries(self, path):
        raw = os.getxattr(path, "system.posix_acl_access")
        self.assertEqual(struct.unpack_from("<I", raw, 0)[0], ACL_VERSION)
        return {
            (tag, qualifier): perm
            for offset in range(4, len(raw), 8)
            for tag, perm, qualifier in [struct.unpack_from("<HHI", raw, offset)]
        }

    def assert_no_access_acl(self, path):
        with self.assertRaises(OSError) as caught:
            os.getxattr(path, "system.posix_acl_access")
        self.assertIn(caught.exception.errno, (errno.ENODATA, errno.EOPNOTSUPP))

    def assert_reader_access(self, path, mode, expected_errno=None):
        op = "os.O_RDONLY" if mode == "read" else "os.O_WRONLY"
        script = f"""import os, sys
try:
    fd = os.open(sys.argv[1], {op})
    os.close(fd)
except OSError as exc:
    if exc.errno == int(sys.argv[2]):
        raise SystemExit(0)
    print(f'unexpected errno={{exc.errno}}: {{exc}}', file=sys.stderr)
    raise SystemExit(2)
if int(sys.argv[2]) != 0:
    raise SystemExit(3)
"""
        result = subprocess.run(
            [sys.executable, "-c", script, str(path), str(expected_errno or 0)],
            check=False, user=self.foreign.pw_uid, group=self.foreign.pw_gid,
            extra_groups=[], capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr)

    def test_pre_rename_fchgrp_failure_preserves_old_target_and_staging(self):
        with tempfile.TemporaryDirectory(prefix="servo-metadata-pre-chgrp-") as tmp:
            source_dir, receiver = self.make_dirs(Path(tmp))
            stage, target = source_dir / "stage.part", receiver / "checkpoint.json"
            stage_id = self.make_file(stage, self.publisher.pw_uid, self.publisher.pw_gid, 0o600, b"new-stage")
            target_id = self.make_file(target, 0, 0, 0o600, b"old-target")
            self.run_fchgrp(self.publisher, stage, self.foreign.pw_gid)
            self.assertEqual(stage.read_bytes(), b"new-stage")
            self.assertEqual(target.read_bytes(), b"old-target")
            current_stage = os.stat(stage, follow_symlinks=False)
            current_target = os.stat(target, follow_symlinks=False)
            self.assertEqual(
                (current_stage.st_dev, current_stage.st_ino, current_stage.st_uid,
                 current_stage.st_gid, stat.S_IMODE(current_stage.st_mode)),
                stage_id,
            )
            self.assertEqual(
                (current_target.st_dev, current_target.st_ino, current_target.st_uid,
                 current_target.st_gid, stat.S_IMODE(current_target.st_mode)),
                target_id,
            )

    def test_post_rename_fchgrp_failure_leaves_new_inode_published(self):
        with tempfile.TemporaryDirectory(prefix="servo-metadata-post-chgrp-") as tmp:
            source_dir, receiver = self.make_dirs(Path(tmp))
            stage, target = source_dir / "stage.part", receiver / "checkpoint.json"
            stage_id = self.make_file(stage, self.publisher.pw_uid, self.publisher.pw_gid, 0o600, b"new-stage")
            old_target_id = self.make_file(target, 0, 0, 0o600, b"old-target")
            self.run_fchgrp(self.publisher, stage, self.foreign.pw_gid, after_replace=True, target=target)
            self.assertFalse(stage.exists())
            self.assertEqual(target.read_bytes(), b"new-stage")
            published = os.stat(target, follow_symlinks=False)
            self.assertEqual(
                (published.st_dev, published.st_ino, published.st_uid, published.st_gid),
                stage_id[:4],
            )
            self.assertNotEqual((published.st_dev, published.st_ino), old_target_id[:2])

    def run_acl_repair(self, stage, target, after_replace):
        script = """import errno, os, sys
source, target, after = sys.argv[1], sys.argv[2], sys.argv[3] == '1'
if after:
    os.replace(source, target)
try:
    os.setxattr(target if after else source, 'system.posix_acl_access', bytes.fromhex(sys.argv[4]))
except OSError as exc:
    if exc.errno != errno.EPERM:
        print(f'unexpected errno={exc.errno}: {exc}', file=sys.stderr)
        raise SystemExit(2)
else:
    print('setxattr unexpectedly succeeded', file=sys.stderr)
    raise SystemExit(3)
"""
        self.run_as(
            self.publisher, script, stage, target, int(after_replace),
            self.named_daemon_acl(0b100).hex(),
        )

    def test_pre_rename_acl_repair_failure_keeps_old_target(self):
        with tempfile.TemporaryDirectory(prefix="servo-metadata-pre-acl-") as tmp:
            source_dir, receiver = self.make_dirs(Path(tmp))
            stage, target = source_dir / "stage.part", receiver / "checkpoint.json"
            stage_id = self.make_file(stage, self.foreign.pw_uid, self.foreign.pw_gid, 0o600, b"new-stage")
            target_id = self.make_file(target, 0, 0, 0o600, b"old-target")
            self.run_acl_repair(stage, target, False)
            self.assertEqual(stage.read_bytes(), b"new-stage")
            self.assertEqual(target.read_bytes(), b"old-target")
            current_stage, current_target = os.stat(stage), os.stat(target)
            self.assertEqual(
                (current_stage.st_dev, current_stage.st_ino, current_stage.st_uid, current_stage.st_gid),
                stage_id[:4],
            )
            self.assertEqual(
                (current_target.st_dev, current_target.st_ino, current_target.st_uid, current_target.st_gid),
                target_id[:4],
            )

    def test_post_rename_acl_repair_failure_leaves_new_inode_published(self):
        with tempfile.TemporaryDirectory(prefix="servo-metadata-post-acl-") as tmp:
            source_dir, receiver = self.make_dirs(Path(tmp))
            stage, target = source_dir / "stage.part", receiver / "checkpoint.json"
            stage_id = self.make_file(stage, self.foreign.pw_uid, self.foreign.pw_gid, 0o600, b"new-stage")
            old_target_id = self.make_file(target, 0, 0, 0o600, b"old-target")
            self.run_acl_repair(stage, target, True)
            self.assertFalse(stage.exists())
            self.assertEqual(target.read_bytes(), b"new-stage")
            published = os.stat(target, follow_symlinks=False)
            self.assertEqual(
                (published.st_dev, published.st_ino, published.st_uid, published.st_gid),
                stage_id[:4],
            )
            self.assertNotEqual((published.st_dev, published.st_ino), old_target_id[:2])
            self.assert_no_access_acl(target)

    def test_pre_rename_metadata_normalization_publishes_already_normalized_inode(self):
        with tempfile.TemporaryDirectory(prefix="servo-metadata-pre-success-") as tmp:
            source_dir, receiver = self.make_dirs(Path(tmp))
            stage, target = source_dir / "stage.part", receiver / "checkpoint.json"
            self.make_file(stage, self.publisher.pw_uid, self.publisher.pw_gid, 0o600, b"new-stage")
            self.make_file(target, 0, 0, 0o600, b"old-target")
            fd = os.open(stage, os.O_RDONLY)
            try:
                os.fchown(fd, self.publisher.pw_uid, self.foreign.pw_gid)
                os.fchmod(fd, 0o640)
                os.setxattr(stage, "system.posix_acl_access", self.named_daemon_acl(0b100))
            finally:
                os.close(fd)
            stage_stat = os.stat(stage, follow_symlinks=False)
            self.assertEqual(
                (stage_stat.st_uid, stage_stat.st_gid, stat.S_IMODE(stage_stat.st_mode)),
                (self.publisher.pw_uid, self.foreign.pw_gid, 0o640),
            )
            self.assertEqual(self.acl_entries(stage)[(ACL_MASK, 0xFFFFFFFF)], 0b100)
            self.run_as(
                self.publisher, "import os, sys; os.replace(sys.argv[1], sys.argv[2])",
                stage, target,
            )
            published = os.stat(target, follow_symlinks=False)
            self.assertEqual(
                (published.st_dev, published.st_ino, published.st_uid, published.st_gid,
                 stat.S_IMODE(published.st_mode)),
                (stage_stat.st_dev, stage_stat.st_ino, stage_stat.st_uid,
                 stage_stat.st_gid, 0o640),
            )
            self.assertEqual(self.acl_entries(target)[(ACL_MASK, 0xFFFFFFFF)], 0b100)
            self.assert_reader_access(target, "read")
            self.assert_reader_access(target, "write", errno.EACCES)

    def test_chown_clears_setgid_and_chmod_changes_acl_mask(self):
        with tempfile.TemporaryDirectory(prefix="servo-metadata-order-") as tmp:
            Path(tmp).chmod(0o711)
            path = Path(tmp) / "staging.part"
            self.make_file(path, self.publisher.pw_uid, self.publisher.pw_gid, 0o600, b"meta")
            fd = os.open(path, os.O_RDONLY)
            try:
                os.fchmod(fd, 0o2750)
                self.assertTrue(os.fstat(fd).st_mode & stat.S_ISGID)
                os.fchown(fd, self.publisher.pw_uid, self.foreign.pw_gid)
                self.assertFalse(os.fstat(fd).st_mode & stat.S_ISGID)
                os.fchmod(fd, 0o2750)
                self.assertTrue(os.fstat(fd).st_mode & stat.S_ISGID)
                os.setxattr(path, "system.posix_acl_access", self.named_daemon_acl(0b111))
                os.fchmod(fd, 0o2640)
                st = os.fstat(fd)
                self.assertEqual(stat.S_IMODE(st.st_mode), 0o2640)
                self.assertTrue(st.st_mode & stat.S_ISGID)
                self.assertEqual(self.acl_entries(path)[(ACL_MASK, 0xFFFFFFFF)], 0b100)
                self.assert_reader_access(path, "read")
                self.assert_reader_access(path, "write", errno.EACCES)
                os.fchmod(fd, 0o2600)
                self.assertEqual(self.acl_entries(path)[(ACL_MASK, 0xFFFFFFFF)], 0b000)
                self.assert_reader_access(path, "read", errno.EACCES)
            finally:
                os.close(fd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
