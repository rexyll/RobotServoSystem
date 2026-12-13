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

case_path, checkpoint_path, output_path = sys.argv[1:4]
crash_at, exit_code = int(sys.argv[4]), int(sys.argv[5])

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
        "overall_status": "CONTROLLED_HASHSEED_COMPLETE",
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


class CheckpointHashSeedIndependenceTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "requires POSIX flock and process exit semantics")
    def test_checkpoint_resume_is_independent_of_python_hash_seed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            case_path = root / "case.json"
            checkpoint_path = root / "checkpoint.json"
            recovered_output = root / "recovered.json"
            baseline_a_output = root / "baseline-a.json"
            baseline_b_output = root / "baseline-b.json"
            case_path.write_text(json.dumps(_case()), encoding="utf-8")
            tool_dir = str(Path(production.__file__).resolve().parent)
            base_env = dict(os.environ)
            base_env["PYTHONPATH"] = tool_dir + os.pathsep + base_env.get("PYTHONPATH", "")

            def run_child(checkpoint, output, crash_at, exit_code, hash_seed):
                env = dict(base_env)
                env["PYTHONHASHSEED"] = str(hash_seed)
                return subprocess.run(
                    [sys.executable, "-c", _CHILD, str(case_path),
                     str(checkpoint) if checkpoint else "-", str(output),
                     str(crash_at), str(exit_code)],
                    cwd=str(root), env=env, capture_output=True, text=True, timeout=180,
                )

            # Start and interrupt under one interpreter hash randomization seed.
            first = run_child(checkpoint_path, recovered_output, 7, 86, 11)
            self.assertEqual(first.returncode, 86, (first.stdout, first.stderr))
            checkpoint_after_first = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(len(checkpoint_after_first["replicate_cache"]["a".ljust(64, "a")]["attempt_records"]), 5)
            environment_first = checkpoint_after_first["environment"]

            # Resume under a different hash seed, then interrupt at the next commit boundary.
            second = run_child(checkpoint_path, recovered_output, 12, 87, 98765)
            self.assertEqual(second.returncode, 87, (second.stdout, second.stderr))
            checkpoint_after_second = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(checkpoint_after_second["resume_count"], 1)
            self.assertEqual(len(checkpoint_after_second["replicate_cache"]["a".ljust(64, "a")]["attempt_records"]), 10)
            self.assertEqual(checkpoint_after_second["environment"], environment_first)

            # Complete under a third seed; persisted PRNG state must control continuation.
            third = run_child(checkpoint_path, recovered_output, 0, 0, 314159)
            self.assertEqual(third.returncode, 0, (third.stdout, third.stderr))
            recovered = json.loads(recovered_output.read_text(encoding="utf-8"))
            final_checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(final_checkpoint["status"], "COMPLETED")
            self.assertEqual(final_checkpoint["resume_count"], 2)

            # Independent uninterrupted executions under two hash seeds are the reference.
            baseline_a = run_child(None, baseline_a_output, 0, 0, 11)
            baseline_b = run_child(None, baseline_b_output, 0, 0, 98765)
            self.assertEqual(baseline_a.returncode, 0, (baseline_a.stdout, baseline_a.stderr))
            self.assertEqual(baseline_b.returncode, 0, (baseline_b.stdout, baseline_b.stderr))
            result_a = json.loads(baseline_a_output.read_text(encoding="utf-8"))
            result_b = json.loads(baseline_b_output.read_text(encoding="utf-8"))

            for result in (result_a, result_b):
                self.assertEqual(recovered["attempt_records"], result["attempt_records"])
                self.assertEqual(recovered["rng_state"], result["rng_state"])
                self.assertEqual(recovered["observed"], result["observed"])
                self.assertEqual(
                    recovered["bootstrap_statistics_count"],
                    result["bootstrap_statistics_count"],
                )


if __name__ == "__main__":
    unittest.main()
