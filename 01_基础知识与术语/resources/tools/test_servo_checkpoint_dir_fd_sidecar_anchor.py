import fcntl
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


CHILD_PROBE = r'''import fcntl, os, sys
directory_fd = int(sys.argv[1])
basename = sys.argv[2]
fd = os.open(basename, os.O_RDWR, dir_fd=directory_fd)
try:
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("BLOCKED", flush=True)
    else:
        print("ACQUIRED", flush=True)
        fcntl.flock(fd, fcntl.LOCK_UN)
finally:
    os.close(fd)
'''


REQUIRED_DIR_FD_SUPPORT = (
    os.open in os.supports_dir_fd
    and os.unlink in os.supports_dir_fd
    and os.rename in os.supports_dir_fd
    and os.link in os.supports_dir_fd
)


@unittest.skipUnless(
    sys.platform.startswith("linux")
    and hasattr(os, "O_DIRECTORY")
    and REQUIRED_DIR_FD_SUPPORT
    and hasattr(fcntl, "flock"),
    "requires Linux flock, O_DIRECTORY and dir_fd support",
)
class DirectoryFdSidecarAnchoringTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        self.open_fds = []

    def tearDown(self):
        for fd in self.open_fds:
            try:
                os.close(fd)
            except OSError:
                pass
        self.tempdir.cleanup()

    def _open_dir(self, path):
        fd = os.open(
            path,
            os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_CLOEXEC", 0),
        )
        self.open_fds.append(fd)
        return fd

    def _open_at(self, directory_fd, basename="intent.lock", create=False):
        flags = os.O_RDWR | getattr(os, "O_CLOEXEC", 0)
        if create:
            flags |= os.O_CREAT | os.O_EXCL
        fd = os.open(basename, flags, 0o600, dir_fd=directory_fd)
        self.open_fds.append(fd)
        return fd

    def _inode(self, fd):
        st = os.fstat(fd)
        return (st.st_dev, st.st_ino)

    def _path_inode(self, path):
        st = os.stat(path, follow_symlinks=True)
        return (st.st_dev, st.st_ino)

    def _try_exclusive_fd(self, fd):
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        else:
            fcntl.flock(fd, fcntl.LOCK_UN)
            return True

    def _try_exclusive_at(self, directory_fd, basename="intent.lock"):
        fd = self._open_at(directory_fd, basename)
        return self._try_exclusive_fd(fd)

    def _try_exclusive_path(self, path):
        fd = os.open(path, os.O_RDWR | getattr(os, "O_CLOEXEC", 0))
        self.open_fds.append(fd)
        return self._try_exclusive_fd(fd)

    def _child_probe(self, directory_fd, basename="intent.lock"):
        child = subprocess.run(
            [sys.executable, "-c", CHILD_PROBE, str(directory_fd), basename],
            pass_fds=(directory_fd,),
            close_fds=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
        self.assertEqual(child.returncode, 0, child.stderr)
        return child.stdout.strip()

    def test_directory_fd_survives_parent_directory_rename_and_child_uses_same_sidecar(self):
        active = self.root / "active"
        moved = self.root / "moved"
        active.mkdir()
        (active / "intent.lock").write_bytes(b"generation-A")
        parent_fd = self._open_dir(self.root)
        directory_fd = self._open_dir(active)
        directory_inode = self._inode(directory_fd)
        holder_fd = self._open_at(directory_fd)
        fcntl.flock(holder_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        held_inode = self._inode(holder_fd)

        os.rename(
            "active",
            "moved",
            src_dir_fd=parent_fd,
            dst_dir_fd=parent_fd,
        )

        self.assertEqual(self._inode(directory_fd), directory_inode)
        self.assertEqual(self._path_inode(moved), directory_inode)
        self.assertEqual(self._path_inode(moved / "intent.lock"), held_inode)
        self.assertFalse(self._try_exclusive_at(directory_fd))
        self.assertFalse(self._try_exclusive_path(moved / "intent.lock"))
        self.assertEqual(self._child_probe(directory_fd), "BLOCKED")

    def test_pinned_dirfd_ignores_old_path_symlink_redirection_and_absolute_path_ignores_dirfd(self):
        active = self.root / "active"
        moved = self.root / "moved"
        decoy = self.root / "decoy"
        active.mkdir()
        decoy.mkdir()
        (active / "intent.lock").write_bytes(b"original-sidecar")
        (decoy / "intent.lock").write_bytes(b"decoy-sidecar")

        directory_fd = self._open_dir(active)
        holder_fd = self._open_at(directory_fd)
        fcntl.flock(holder_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        held_inode = self._inode(holder_fd)
        decoy_inode = self._path_inode(decoy / "intent.lock")

        os.rename(active, moved)
        active.symlink_to(decoy, target_is_directory=True)

        self.assertEqual(self._path_inode(moved / "intent.lock"), held_inode)
        self.assertEqual(self._path_inode(active / "intent.lock"), decoy_inode)
        self.assertFalse(self._try_exclusive_at(directory_fd))
        self.assertTrue(self._try_exclusive_path(active / "intent.lock"))
        self.assertEqual(self._child_probe(directory_fd), "BLOCKED")

        # Linux openat() ignores dirfd when path is absolute.
        absolute_fd = os.open(
            str(decoy / "intent.lock"),
            os.O_RDWR,
            dir_fd=directory_fd,
        )
        self.open_fds.append(absolute_fd)
        self.assertTrue(self._try_exclusive_fd(absolute_fd))

    def test_directory_fd_does_not_pin_sidecar_inode_after_unlink_and_recreate(self):
        active = self.root / "active"
        active.mkdir()
        (active / "intent.lock").write_bytes(b"old-generation")
        directory_fd = self._open_dir(active)
        holder_fd = self._open_at(directory_fd)
        fcntl.flock(holder_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        old_inode = self._inode(holder_fd)

        os.link(
            "intent.lock",
            "old-inode.alias",
            src_dir_fd=directory_fd,
            dst_dir_fd=directory_fd,
        )
        os.unlink("intent.lock", dir_fd=directory_fd)
        new_fd = self._open_at(directory_fd, create=True)
        os.write(new_fd, b"new-generation")
        new_inode = self._inode(new_fd)

        self.assertNotEqual(new_inode, old_inode)
        self.assertEqual(self._path_inode(active / "old-inode.alias"), old_inode)
        self.assertEqual(self._path_inode(active / "intent.lock"), new_inode)
        self.assertFalse(self._try_exclusive_at(directory_fd, "old-inode.alias"))
        self.assertTrue(
            self._try_exclusive_at(directory_fd, "intent.lock"),
            "directory anchoring does not preserve the unlinked sidecar inode",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
