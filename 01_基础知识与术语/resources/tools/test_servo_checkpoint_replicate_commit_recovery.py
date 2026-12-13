import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import servo_motor_thermal_profile_bootstrap_precision as production
from test_servo_motor_thermal_profile_bootstrap_precision import _case


class CheckpointReplicateCommitRecoveryTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "requires POSIX flock and process exit semantics")
    def test_cli_crash_after_uncommitted_replicates_replays_from_last_durable_prefix(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            case_path = root / "case.json"
            checkpoint_path = root / "checkpoint.json"
            output_path = root / "result.json"
            case_path.write_text(json.dumps(_case()), encoding="utf-8")
            tool_dir = str(Path(production.__file__).resolve().parent)
            env = dict(os.environ)
            env["PYTHONPATH"] = tool_dir + os.pathsep + env.get("PYTHONPATH", "")

            crash_script = r"""
import os, sys
import servo_motor_thermal_profile_bootstrap_precision as p
from servo_motor_thermal_profile_bootstrap import calibrate_profile_likelihood_thresholds_incremental
from test_servo_motor_thermal_profile_bootstrap_checkpoint import _case as bootstrap_case

def controlled_assessment(case, cache, callback):
    state = cache.setdefault("controlled-null-value", {})
    def progress(updated):
        if callback is not None:
            callback(cache)
        if len(updated["attempt_records"]) == 7:
            os._exit(86)
    calibrate_profile_likelihood_thresholds_incremental(
        bootstrap_case(20, 7319), state, progress
    )
    return {"overall_status": "TEST_SHOULD_NOT_COMPLETE"}

p.assess_bootstrap_profile_precision = controlled_assessment
sys.argv = ["servo-bootstrap", sys.argv[1], "--checkpoint", sys.argv[2],
            "--checkpoint-every-replicates", "5", "--output", sys.argv[3]]
p.main()
"""
            crash = subprocess.run(
                [sys.executable, "-c", crash_script, str(case_path),
                 str(checkpoint_path), str(output_path)],
                cwd=str(root), env=env, capture_output=True, text=True, timeout=120,
            )
            self.assertEqual(crash.returncode, 86, (crash.stdout, crash.stderr))
            self.assertFalse(output_path.exists())
            durable = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(durable["status"], "IN_PROGRESS")
            self.assertEqual(durable["resume_count"], 0)
            state = durable["replicate_cache"]["controlled-null-value"]
            self.assertEqual(len(state["attempt_records"]), 5)
            self.assertIsNotNone(state["rng_state"])
            self.assertIsNotNone(state["observed"])

            resume_script = r"""
import json, sys
import servo_motor_thermal_profile_bootstrap_precision as p
from servo_motor_thermal_profile_bootstrap import calibrate_profile_likelihood_thresholds_incremental
from test_servo_motor_thermal_profile_bootstrap_checkpoint import _case as bootstrap_case

def controlled_assessment(case, cache, callback):
    state = cache.setdefault("controlled-null-value", {})
    assert len(state.get("attempt_records", [])) == 5, len(state.get("attempt_records", []))
    calls = {"count": 0}
    def progress(updated):
        calls["count"] += 1
        if callback is not None:
            callback(cache)
    result = calibrate_profile_likelihood_thresholds_incremental(
        bootstrap_case(20, 7319), state, progress
    )
    assert calls["count"] == 15, calls
    assert len(state["attempt_records"]) == 20
    return {"overall_status": "CONTROLLED_RECOVERY_COMPLETE",
            "resumed_attempts_recomputed": calls["count"],
            "durable_prefix_reused": 5,
            "bootstrap_statistics_count": len(result["bootstrap_likelihood_ratio_statistics"])}

p.assess_bootstrap_profile_precision = controlled_assessment
sys.argv = ["servo-bootstrap", sys.argv[1], "--checkpoint", sys.argv[2],
            "--checkpoint-every-replicates", "5", "--output", sys.argv[3]]
p.main()
"""
            resumed = subprocess.run(
                [sys.executable, "-c", resume_script, str(case_path),
                 str(checkpoint_path), str(output_path)],
                cwd=str(root), env=env, capture_output=True, text=True, timeout=180,
            )
            self.assertEqual(resumed.returncode, 0, (resumed.stdout, resumed.stderr))
            result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual(result["overall_status"], "CONTROLLED_RECOVERY_COMPLETE")
            self.assertEqual(result["durable_prefix_reused"], 5)
            self.assertEqual(result["resumed_attempts_recomputed"], 15)
            final_checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(final_checkpoint["status"], "COMPLETED")
            self.assertEqual(final_checkpoint["resume_count"], 1)
            final_state = final_checkpoint["replicate_cache"]["controlled-null-value"]
            self.assertEqual(len(final_state["attempt_records"]), 20)
            self.assertEqual(
                final_state["attempt_records"],
                json.loads(json.dumps(final_state["attempt_records"])),
            )
            self.assertIn("completed_overall_status", final_checkpoint)


if __name__ == "__main__":
    unittest.main()
