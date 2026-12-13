import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import servo_motor_thermal_profile_bootstrap_precision as production


def _case():
    return {
        "operation": "bootstrap_profile_precision_assessment",
        "case_id": "SIGINT-RECOVERY-56-310",
        "bootstrap_replicate_schedule": [20, 40],
        "random_seeds": [101, 202],
        "endpoint_stability_tolerance": 0.01,
    }


class CheckpointSigintRecoveryTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix" and hasattr(signal, "SIGINT"),
                         "requires POSIX process signals and flock")
    def test_sigint_during_assessment_releases_lock_and_keeps_resumable_checkpoint(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            case_path = root / "case.json"
            checkpoint_path = root / "checkpoint.json"
            output_path = root / "result.json"
            marker_path = root / "assessment-started"
            case_path.write_text(json.dumps(_case()), encoding="utf-8")

            script = (
                "import json, signal, sys, threading\n"
                "from pathlib import Path\n"
                "import servo_motor_thermal_profile_bootstrap_precision as p\n"
                "marker = Path(sys.argv[4])\n"
                "def blocked_assessment(case, cache, callback):\n"
                "    marker.write_text('started', encoding='utf-8')\n"
                "    threading.Event().wait()\n"
                "p.assess_bootstrap_profile_precision = blocked_assessment\n"
                "sys.argv = ['servo-bootstrap', sys.argv[1], '--checkpoint', sys.argv[2], '--output', sys.argv[3]]\n"
                "p.main()\n"
            )
            env = dict(os.environ)
            env["PYTHONPATH"] = str(Path(production.__file__).resolve().parent)
            child = subprocess.Popen(
                [sys.executable, "-c", script, str(case_path),
                 str(checkpoint_path), str(output_path), str(marker_path)],
                cwd=str(root), env=env, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True,
            )
            try:
                deadline = time.monotonic() + 10.0
                while not marker_path.exists() and time.monotonic() < deadline:
                    if child.poll() is not None:
                        stdout, stderr = child.communicate(timeout=2)
                        self.fail(
                            f"CLI exited before assessment started: {child.returncode}; "
                            f"stdout={stdout}; stderr={stderr}"
                        )
                    time.sleep(0.02)
                self.assertTrue(marker_path.exists(), "assessment did not start")
                child.send_signal(signal.SIGINT)
                stdout, stderr = child.communicate(timeout=10)
                self.assertNotEqual(child.returncode, 0, (stdout, stderr))
                self.assertFalse(output_path.exists(), "interrupted result must not be published")

                checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
                self.assertEqual(checkpoint["status"], "IN_PROGRESS")
                self.assertEqual(checkpoint["resume_count"], 0)
                self.assertNotIn("completed_overall_status", checkpoint)

                # Kernel lock ownership is authoritative; reacquisition proves
                # the interrupted CLI did not leave the sidecar locked.
                with production._checkpoint_lock(checkpoint_path, _case()):
                    pass
            finally:
                if child.poll() is None:
                    child.kill()
                    child.communicate(timeout=5)


if __name__ == "__main__":
    unittest.main()
