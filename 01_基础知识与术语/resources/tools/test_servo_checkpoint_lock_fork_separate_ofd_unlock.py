"""Negative control: LOCK_UN on a separately opened OFD does not unlock the parent's flock."""
from __future__ import annotations
import fcntl, json, os, tempfile, time, unittest
from pathlib import Path

def write_marker(path: Path, value: dict[str, object]) -> None:
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True); stream.write("\n")
        stream.flush(); os.fsync(stream.fileno())
    os.replace(temporary, path)

def wait_marker(path: Path, timeout: float = 10.0) -> dict[str, object]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.exists():
            with path.open("r", encoding="utf-8") as stream: return json.load(stream)
        time.sleep(0.01)
    raise TimeoutError(f"marker was not created: {path}")

def pid_alive(pid: int) -> bool:
    try: os.kill(pid, 0); return True
    except ProcessLookupError: return False
    except PermissionError: return True

class ForkSeparateOFDUnlockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.name != "posix" or not hasattr(os, "fork"):
            raise unittest.SkipTest("fork/flock integration test requires POSIX fork")

    def test_child_lock_un_on_separate_open_description_does_not_release_parent_lock(self):
        with tempfile.TemporaryDirectory(prefix="servo-separate-ofd-unlock-") as directory:
            root=Path(directory); lock_path=root/"shared.lock"
            child_ready=root/"child-ready.json"; release_child=root/"release-child"
            parent_fd=os.open(lock_path, os.O_RDWR|os.O_CREAT, 0o600); child_pid=None
            try:
                parent_identity=os.fstat(parent_fd)
                fcntl.flock(parent_fd, fcntl.LOCK_EX)
                self.assertFalse(os.get_inheritable(parent_fd))
                child_pid=os.fork()
                if child_pid==0:
                    for std_fd in (0,1,2):
                        try: os.close(std_fd)
                        except OSError: pass
                    try:
                        child_fd=os.open(lock_path, os.O_RDWR)
                        child_identity=os.fstat(child_fd)
                        same_inode=(child_identity.st_dev==parent_identity.st_dev and
                                    child_identity.st_ino==parent_identity.st_ino)
                        try:
                            fcntl.flock(child_fd, fcntl.LOCK_EX|fcntl.LOCK_NB)
                            blocked=False
                        except BlockingIOError: blocked=True
                        fcntl.flock(child_fd, fcntl.LOCK_UN)
                        write_marker(child_ready,{
                            "child_pid":os.getpid(),"parent_pid":os.getppid(),
                            "same_inode":same_inode,"distinct_fd":child_fd!=parent_fd,
                            "fd_open":True,"lock_acquire_blocked":blocked,
                            "action":"LOCK_UN_on_unlocked_separate_OFD"})
                        deadline=time.monotonic()+15.0
                        while not release_child.exists() and time.monotonic()<deadline:
                            time.sleep(0.01)
                        os._exit(0)
                    except BaseException as exc:
                        try: write_marker(child_ready,{"child_pid":os.getpid(),"error":repr(exc)})
                        finally: os._exit(2)
                marker=wait_marker(child_ready)
                self.assertNotIn("error",marker)
                self.assertEqual(marker["child_pid"],child_pid)
                self.assertTrue(marker["same_inode"]); self.assertTrue(marker["distinct_fd"])
                self.assertTrue(marker["fd_open"]); self.assertTrue(marker["lock_acquire_blocked"])
                self.assertEqual(marker["action"],"LOCK_UN_on_unlocked_separate_OFD")
                self.assertTrue(pid_alive(child_pid))
                probe_fd=os.open(lock_path,os.O_RDWR)
                try:
                    with self.assertRaises(BlockingIOError):
                        fcntl.flock(probe_fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                finally: os.close(probe_fd)
                fcntl.flock(parent_fd,fcntl.LOCK_UN)
                self.assertTrue(pid_alive(child_pid))
                probe_fd=os.open(lock_path,os.O_RDWR)
                try:
                    fcntl.flock(probe_fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    fcntl.flock(probe_fd,fcntl.LOCK_UN)
                finally: os.close(probe_fd)
            finally:
                if child_pid is not None:
                    release_child.touch()
                    waited,status=os.waitpid(child_pid,0)
                    self.assertEqual(waited,child_pid)
                    self.assertTrue(os.WIFEXITED(status),f"child wait status={status}")
                    self.assertEqual(os.WEXITSTATUS(status),0)
                try: fcntl.flock(parent_fd,fcntl.LOCK_UN)
                except OSError: pass
                os.close(parent_fd)

if __name__=="__main__": unittest.main(verbosity=2)
