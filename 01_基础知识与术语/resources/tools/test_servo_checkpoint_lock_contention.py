import errno
import os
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
        "case_id": "LOCK-CONTENTION-56-309",
        "bootstrap_replicate_schedule": [20, 40],
        "random_seeds": [101, 202],
        "endpoint_stability_tolerance": 0.01,
    }


def _checkpoint(path):
    checkpoint, _ = production._load_or_create_checkpoint(Path("unused.json"), _case())
    checkpoint["integrity_sha256"] = production._canonical_sha256(checkpoint)
    production._save_checkpoint_atomic(path, checkpoint)
    Path(str(path) + ".lock").touch()


class CheckpointLockContentionTests(unittest.TestCase):
    def _prepare(self, directory):
        path = Path(directory) / "checkpoint.json"
        _checkpoint(path)
        return path

    def test_separate_process_contender_fails_fast_and_can_retry_after_release(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._prepare(directory)
            script = (
                "import sys, time\n"
                "import servo_motor_thermal_profile_bootstrap_precision as p\n"
                "case = " + repr(_case()) + "\n"
                "start = time.monotonic()\n"
                "try:\n"
                "    with p._checkpoint_lock(sys.argv[1], case):\n"
                "        pass\n"
                "except RuntimeError as exc:\n"
                "    state = 'LOCKED' if 'already locked' in str(exc) else 'OTHER'\n"
                "    print(state + ' ' + str(time.monotonic() - start), flush=True)\n"
            )
            env = dict(os.environ)
            env["PYTHONPATH"] = str(Path(__file__).resolve().parent)
            with production._checkpoint_lock(path, _case()):
                child = subprocess.run(
                    [sys.executable, "-c", script, str(path)],
                    text=True, capture_output=True, timeout=5, env=env,
                )
                self.assertEqual(child.returncode, 0, child.stderr)
                state, elapsed = child.stdout.strip().split()
                self.assertEqual(state, "LOCKED")
                self.assertLess(float(elapsed), 1.0)
            with production._checkpoint_lock(path, _case()):
                pass

    def test_failed_acquisition_closes_newly_opened_sidecar_descriptor(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._prepare(directory)
            captured = []
            real_open = os.open

            def capture_open(*args, **kwargs):
                fd = real_open(*args, **kwargs)
                if args[0] == path.name + ".lock" and kwargs.get("dir_fd") is not None:
                    captured.append(fd)
                return fd

            with production._checkpoint_lock(path, _case()):
                with mock.patch.object(production.os, "open", side_effect=capture_open):
                    with self.assertRaisesRegex(RuntimeError, "already locked"):
                        with production._checkpoint_lock(path, _case()):
                            self.fail("contending process must not enter")
            self.assertEqual(len(captured), 1)
            with self.assertRaises(OSError) as caught:
                os.fstat(captured[0])
            self.assertEqual(caught.exception.errno, errno.EBADF)

    def test_nonblocking_contract_does_not_wait_for_a_deadline_or_retry_implicitly(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._prepare(directory)
            with production._checkpoint_lock(path, _case()):
                start = time.monotonic()
                with self.assertRaisesRegex(RuntimeError, "already locked"):
                    with production._checkpoint_lock(path, _case()):
                        pass
                elapsed = time.monotonic() - start
                self.assertLess(elapsed, 1.0)
            # Waiting, retry, deadline and cancellation belong to an explicit
            # caller policy; production lock acquisition remains fail-fast.


if __name__ == "__main__":
    unittest.main()
