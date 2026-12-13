import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import servo_motor_thermal_profile_bootstrap_precision as production
from test_servo_motor_thermal_profile_bootstrap_precision import _case


_CHILD = r"""
import json, os, sys
import servo_motor_thermal_profile_bootstrap_precision as p
from servo_motor_thermal_profile_bootstrap import calibrate_profile_likelihood_thresholds_incremental
from test_servo_motor_thermal_profile_bootstrap_checkpoint import _case as bootstrap_case

case_path = sys.argv[1]
checkpoint_path = sys.argv[2]
output_path = sys.argv[3]
crash_at = int(sys.argv[4])
exit_code = int(sys.argv[5])
def controlled_assessment(case, cache, callback):
    state = cache.setdefault("a".ljust(64, "a"), {})
    def progress(updated):
        if callback is not None:
            callback(cache)
        if crash_at and len(updated["attempt_records"]) == crash_at:
            os._exit(exit_code)
    result = calibrate_profile_likelihood_thresholds_incremental(
        bootstrap_case(20, 7319), state, progress
    )
    return {
        "overall_status": "CONTROLLED_MULTI_RESUME_COMPLETE",
        "attempt_records": state["attempt_records"],
        "rng_state": state["rng_state"],
        "observed": state["observed"],
        "bootstrap_statistics_count": len(
            result["null_value_calibrations"][0]["bootstrap_likelihood_ratio_statistics"]
        ),
    }

p.assess_bootstrap_profile_precision = controlled_assessment
args = ["servo-bootstrap", case_path]
if checkpoint_path != "-":
    args += ["--checkpoint", checkpoint_path, "--checkpoint-every-replicates", "5"]
args += ["--output", output_path]
sys.argv = args
p.main()
"""


class CheckpointMultiResumeDeterminismTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "requires POSIX flock and process exit semantics")
    def test_two_crashes_and_two_resumes_match_uninterrupted_replicate_state(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            case_path = root / "case.json"
            checkpoint_path = root / "checkpoint.json"
            recovered_output = root / "recovered-result.json"
            baseline_output = root / "baseline-result.json"
            case_path.write_text(json.dumps(_case()), encoding="utf-8")
            tool_dir = str(Path(production.__file__).resolve().parent)
            env = dict(os.environ)
            env["PYTHONPATH"] = tool_dir + os.pathsep + env.get("PYTHONPATH", "")

            def run_child(checkpoint, output, crash_at, exit_code):
                return subprocess.run(
                    [sys.executable, "-c", _CHILD, str(case_path),
                     str(checkpoint) if checkpoint else "-", str(output),
                     str(crash_at), str(exit_code)],
                    cwd=str(root), env=env, capture_output=True, text=True, timeout=180,
                )

            first = run_child(checkpoint_path, recovered_output, 7, 86)
            self.assertEqual(first.returncode, 86, (first.stdout, first.stderr))
            self.assertFalse(recovered_output.exists())
            first_checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(first_checkpoint["status"], "IN_PROGRESS")
            self.assertEqual(first_checkpoint["resume_count"], 0)
            key = "a".ljust(64, "a")
            first_state = first_checkpoint["replicate_cache"][key]
            self.assertEqual(len(first_state["attempt_records"]), 5)
            first_rng = first_state["rng_state"]
            self.assertIsNotNone(first_rng)

            second = run_child(checkpoint_path, recovered_output, 12, 87)
            self.assertEqual(second.returncode, 87, (second.stdout, second.stderr))
            self.assertFalse(recovered_output.exists())
            second_checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(second_checkpoint["status"], "IN_PROGRESS")
            self.assertEqual(second_checkpoint["resume_count"], 1)
            second_state = second_checkpoint["replicate_cache"][key]
            self.assertEqual(len(second_state["attempt_records"]), 10)
            self.assertNotEqual(second_state["rng_state"], first_rng)
            self.assertIsNotNone(second_state["observed"])

            third = run_child(checkpoint_path, recovered_output, 0, 0)
            self.assertEqual(third.returncode, 0, (third.stdout, third.stderr))
            self.assertTrue(recovered_output.exists())
            final_checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            recovered = json.loads(recovered_output.read_text(encoding="utf-8"))
            self.assertEqual(final_checkpoint["status"], "COMPLETED")
            self.assertEqual(final_checkpoint["resume_count"], 2)
            final_state = final_checkpoint["replicate_cache"][key]
            self.assertEqual(len(final_state["attempt_records"]), 20)
            self.assertEqual(recovered["attempt_records"], final_state["attempt_records"])
            self.assertEqual(recovered["rng_state"], final_state["rng_state"])
            self.assertEqual(recovered["observed"], final_state["observed"])

            baseline = run_child(None, baseline_output, 0, 0)
            self.assertEqual(baseline.returncode, 0, (baseline.stdout, baseline.stderr))
            baseline_result = json.loads(baseline_output.read_text(encoding="utf-8"))
            self.assertEqual(
                baseline_result["attempt_records"], final_state["attempt_records"]
            )
            self.assertEqual(baseline_result["rng_state"], final_state["rng_state"])
            self.assertEqual(baseline_result["observed"], final_state["observed"])
            self.assertEqual(
                baseline_result["bootstrap_statistics_count"],
                recovered["bootstrap_statistics_count"],
            )


if __name__ == "__main__":
    unittest.main()
