"""Linux/CPython regression test for forkserver preload fd inheritance."""
from __future__ import annotations

import fcntl
import multiprocessing as mp
import os
import signal
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


def _forkserver_child_target(control) -> None:
    # The module is preloaded inside forkserver; this worker inherits its
    # module globals and any still-open descriptors through os.fork().
    import forkserver_preload_lock_probe as probe

    try:
        st = os.fstat(probe.LOCK_FD)
        retained = (st.st_dev, st.st_ino) == (probe.LOCK_ST_DEV, probe.LOCK_ST_INO)
    except OSError:
        retained = False

    control.send((retained, probe.LOCK_FD))
    command = control.recv()
    if command == "release" and retained:
        os.close(probe.LOCK_FD)
    control.send("closed")
    control.close()


def _acquire_nonblocking(path: Path) -> bool:
    fd = os.open(path, os.O_RDWR)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        else:
            fcntl.flock(fd, fcntl.LOCK_UN)
            return True
    finally:
        os.close(fd)


def _forkserver_helper(directory: str, mode: str) -> int:
    """Run in a fresh interpreter so the forkserver singleton is isolated."""
    from multiprocessing import forkserver

    root = Path(directory)
    lock_path = root / "forkserver-preload.lock"
    seed_fd = os.open(lock_path, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
    os.close(seed_fd)
    os.environ["SERVO_FLOCK_PRELOAD_LOCK_PATH"] = str(lock_path)
    os.environ["SERVO_FLOCK_PRELOAD_MODE"] = mode
    sys.path.insert(0, str(root))

    server = forkserver._forkserver
    process = None
    parent_control = None
    child_control = None
    server_pid = None
    try:
        mp.set_forkserver_preload(["forkserver_preload_lock_probe"])
        context = mp.get_context("forkserver")
        parent_control, child_control = context.Pipe(duplex=True)
        process = context.Process(target=_forkserver_child_target, args=(child_control,))
        process.start()
        child_control.close()

        if not parent_control.poll(10.0):
            raise RuntimeError("forkserver worker did not report its preloaded fd")
        retained, child_fd = parent_control.recv()
        expected_retained = mode == "retain"
        if retained != expected_retained:
            raise AssertionError(
                f"unexpected child fd state for mode={mode}: retained={retained}"
            )

        server_pid = server._forkserver_pid
        if not server_pid:
            raise AssertionError("forkserver PID was not recorded")
        # Kill only the forkserver: the already-forked worker must remain alive.
        os.kill(server_pid, signal.SIGKILL)
        os.waitpid(server_pid, 0)
        server._forkserver_pid = None
        alive_fd = server._forkserver_alive_fd
        if alive_fd is not None:
            os.close(alive_fd)
            server._forkserver_alive_fd = None

        acquired_after_server_exit = _acquire_nonblocking(lock_path)
        if acquired_after_server_exit == expected_retained:
            raise AssertionError(
                f"unexpected lock state after forkserver exit for mode={mode}: "
                f"acquired={acquired_after_server_exit}"
            )

        parent_control.send("release")
        if not parent_control.poll(10.0):
            raise RuntimeError("worker did not acknowledge its release command")
        if parent_control.recv() != "closed":
            raise AssertionError("unexpected worker close acknowledgement")

        if not _acquire_nonblocking(lock_path):
            raise AssertionError("lock remained busy after worker release")
        print(
            f"PASS: forkserver preload mode={mode}; child_fd={child_fd}; "
            f"retained={retained}; lock available after child release"
        )
        return 0
    finally:
        if process is not None and process.is_alive():
            try:
                if parent_control is not None:
                    parent_control.send("release")
            except (BrokenPipeError, EOFError, OSError):
                pass
            process.terminate()
            process.join(timeout=3.0)
        if server_pid is None:
            server_pid = server._forkserver_pid
        if server_pid:
            try:
                os.kill(server_pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                os.waitpid(server_pid, 0)
            except ChildProcessError:
                pass
            server._forkserver_pid = None
        alive_fd = server._forkserver_alive_fd
        if alive_fd is not None:
            try:
                os.close(alive_fd)
            except OSError:
                pass
            server._forkserver_alive_fd = None
        if parent_control is not None:
            parent_control.close()
        if child_control is not None:
            child_control.close()


class ForkserverPreloadFlockInheritanceTests(unittest.TestCase):
    def test_preloaded_module_fd_inheritance_and_at_fork_cleanup(self) -> None:
        if not sys.platform.startswith("linux") or not hasattr(fcntl, "flock"):
            self.skipTest("requires Linux POSIX flock")
        if "forkserver" not in mp.get_all_start_methods():
            self.skipTest("forkserver start method is unavailable")

        with tempfile.TemporaryDirectory(prefix="servo-forkserver-preload-") as directory:
            module = Path(directory) / "forkserver_preload_lock_probe.py"
            module.write_text(
                textwrap.dedent(
                    '''\
                    import fcntl
                    import os

                    LOCK_FD = os.open(os.environ["SERVO_FLOCK_PRELOAD_LOCK_PATH"], os.O_RDWR)
                    fcntl.flock(LOCK_FD, fcntl.LOCK_EX)
                    os.set_inheritable(LOCK_FD, False)
                    _st = os.fstat(LOCK_FD)
                    LOCK_ST_DEV = _st.st_dev
                    LOCK_ST_INO = _st.st_ino

                    if os.environ.get("SERVO_FLOCK_PRELOAD_MODE") == "close_in_child":
                        def _close_lock_after_fork():
                            try:
                                os.close(LOCK_FD)
                            except OSError:
                                pass
                        os.register_at_fork(after_in_child=_close_lock_after_fork)
                    '''
                ),
                encoding="utf-8",
            )
            env = os.environ.copy()
            env["PYTHONPATH"] = os.pathsep.join(
                filter(None, [directory, env.get("PYTHONPATH", "")])
            )
            for mode in ("retain", "close_in_child"):
                case_dir = Path(directory) / mode
                case_dir.mkdir()
                completed = subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).resolve()),
                        "--forkserver-helper",
                        str(case_dir),
                        mode,
                    ],
                    env=env,
                    text=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=25.0,
                    check=False,
                )
                self.assertEqual(
                    completed.returncode,
                    0,
                    msg=(
                        f"helper mode={mode} failed\nstdout:\n{completed.stdout}\n"
                        f"stderr:\n{completed.stderr}"
                    ),
                )
                self.assertIn(f"mode={mode}", completed.stdout)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--forkserver-helper":
        raise SystemExit(_forkserver_helper(sys.argv[2], sys.argv[3]))
    unittest.main(verbosity=2)
