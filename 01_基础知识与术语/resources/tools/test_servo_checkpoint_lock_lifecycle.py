import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import fcntl
import servo_motor_thermal_profile_bootstrap_precision as production


def _case():
    return {
        "operation": "bootstrap_profile_precision_assessment",
        "case_id": "LOCK-LIFECYCLE-56-308",
        "bootstrap_replicate_schedule": [20, 40],
        "random_seeds": [101, 202],
        "endpoint_stability_tolerance": 0.01,
    }


def _checkpoint(case):
    checkpoint, _ = production._load_or_create_checkpoint(Path("unused.json"), case)
    checkpoint["integrity_sha256"] = production._canonical_sha256(checkpoint)
    return checkpoint


class CheckpointLockLifecycleTests(unittest.TestCase):
    def _prepare(self, directory):
        path = Path(directory) / "checkpoint.json"
        production._save_checkpoint_atomic(path, _checkpoint(_case()))
        path.with_name(path.name + ".lock").touch()
        return path

    def _assert_reacquirable(self, path):
        with production._checkpoint_lock(path, _case()):
            pass

    def test_normal_context_exit_releases_lock_for_next_owner(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._prepare(directory)
            with production._checkpoint_lock(path, _case()):
                with self.assertRaisesRegex(RuntimeError, "already locked"):
                    with production._checkpoint_lock(path, _case()):
                        self.fail("second owner must not enter")
            self._assert_reacquirable(path)

    def test_os_exit_inside_production_lock_context_releases_kernel_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._prepare(directory)
            script = (
                "import os,sys; "
                "import servo_motor_thermal_profile_bootstrap_precision as p; "
                "case=" + repr(_case()) + "; "
                "ctx=p._checkpoint_lock(sys.argv[1],case); "
                "ctx.__enter__(); print('LOCK_HELD',flush=True); os._exit(37)"
            )
            env = dict(os.environ)
            env["PYTHONPATH"] = str(Path(__file__).resolve().parent)
            child = subprocess.Popen(
                [sys.executable, "-c", script, str(path)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, env=env, close_fds=True,
            )
            line = child.stdout.readline().strip()
            self.assertEqual(line, "LOCK_HELD")
            _, stderr = child.communicate(timeout=10)
            self.assertEqual(child.returncode, 37, stderr)
            self._assert_reacquirable(path)

    def test_sigkill_releases_lock_and_next_process_can_acquire(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._prepare(directory)
            script = (
                "import sys,signal; "
                "import servo_motor_thermal_profile_bootstrap_precision as p; "
                "case=" + repr(_case()) + "; "
                "ctx=p._checkpoint_lock(sys.argv[1],case); "
                "ctx.__enter__(); print('LOCK_HELD',flush=True); signal.pause()"
            )
            env = dict(os.environ)
            env["PYTHONPATH"] = str(Path(__file__).resolve().parent)
            child = subprocess.Popen(
                [sys.executable, "-c", script, str(path)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, env=env, close_fds=True,
            )
            self.assertEqual(child.stdout.readline().strip(), "LOCK_HELD")
            child.kill()
            child.communicate(timeout=10)
            self.assertEqual(child.returncode, -signal.SIGKILL)
            self._assert_reacquirable(path)

    def test_production_lock_descriptors_are_non_inheritable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._prepare(directory)
            real_open = os.open
            captured = []

            def capture_open(*args, **kwargs):
                fd = real_open(*args, **kwargs)
                name = args[0]
                if isinstance(name, str) and name.endswith(".lock") and kwargs.get("dir_fd") is not None:
                    captured.append(fd)
                return fd

            with mock.patch.object(production.os, "open", side_effect=capture_open):
                with production._checkpoint_lock(path, _case()):
                    self.assertEqual(len(captured), 1)
                    self.assertFalse(os.get_inheritable(captured[0]))
                    descriptor_flags = fcntl.fcntl(captured[0], fcntl.F_GETFD)
                    if hasattr(fcntl, "FD_CLOEXEC"):
                        self.assertTrue(descriptor_flags & fcntl.FD_CLOEXEC)

    def test_explicit_pass_fds_can_extend_lock_after_holder_exits(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._prepare(directory)
            lock_path = str(path) + ".lock"
            keeper_script = "import time; time.sleep(60)"
            holder_script = (
                "import os,sys,subprocess,fcntl; "
                "fd=os.open(sys.argv[1],os.O_RDWR); "
                "fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB); "
                "p=subprocess.Popen([sys.executable,'-c',sys.argv[2]],"
                "pass_fds=(fd,),stdin=subprocess.DEVNULL,"
                "stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); "
                "print(p.pid,flush=True); os._exit(0)"
            )
            env = dict(os.environ)
            env["PYTHONPATH"] = str(Path(__file__).resolve().parent)
            holder = subprocess.Popen(
                [sys.executable, "-c", holder_script, lock_path, keeper_script],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, env=env, close_fds=True,
            )
            keeper_pid = int(holder.stdout.readline().strip())
            _, stderr = holder.communicate(timeout=10)
            self.assertEqual(holder.returncode, 0, stderr)
            try:
                with self.assertRaisesRegex(RuntimeError, "already locked"):
                    with production._checkpoint_lock(path, _case()):
                        self.fail("explicitly inherited descriptor must retain flock")
            finally:
                os.kill(keeper_pid, signal.SIGKILL)

            deadline = time.monotonic() + 10
            last_error = None
            while time.monotonic() < deadline:
                try:
                    self._assert_reacquirable(path)
                    last_error = None
                    break
                except RuntimeError as exc:
                    last_error = exc
                    time.sleep(0.05)
            self.assertIsNone(last_error, f"lock did not release after inherited fd closed: {last_error}")


if __name__ == "__main__":
    unittest.main()
