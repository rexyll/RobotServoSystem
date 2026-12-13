import hashlib
import json
import os
import shutil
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
        "overall_status": "TRUSTED_BACKUP_REHEARSAL_COMPLETE",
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


def _manifest(path):
    raw = path.read_bytes()
    payload = json.loads(raw.decode("utf-8"))
    info = path.stat()
    return {
        "manifest_version": 1,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "size_bytes": len(raw),
        "format_version": payload["format_version"],
        "run_definition_sha256": payload["run_definition_sha256"],
        "source_fingerprint_sha256": payload["source_fingerprint_sha256"],
        "environment": payload["environment"],
        "status": payload["status"],
        "resume_count": payload["resume_count"],
        "attempt_count": sum(
            len(state.get("attempt_records", []))
            for state in payload["replicate_cache"].values()
        ),
        "device": info.st_dev,
        "inode": info.st_ino,
    }


def _verify_manifest(path, manifest, case):
    observed = _manifest(path)
    fields = (
        "sha256", "size_bytes", "format_version", "run_definition_sha256",
        "source_fingerprint_sha256", "environment", "status",
        "resume_count", "attempt_count",
    )
    if any(observed[key] != manifest[key] for key in fields):
        return False
    if manifest["run_definition_sha256"] != production._checkpoint_run_fingerprint(case):
        return False
    if manifest["source_fingerprint_sha256"] != production._checkpoint_source_fingerprint():
        return False
    if manifest["environment"] != production._checkpoint_environment():
        return False
    return True


class TrustedCheckpointBackupRehearsalTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "requires POSIX flock and process exit semantics")
    def test_manual_restore_from_independently_verified_backup_matches_uninterrupted_run(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            case_path = root / "case.json"
            primary = root / "primary-checkpoint.json"
            backup = root / "backup-checkpoint.json"
            output = root / "recovered-result.json"
            baseline_output = root / "baseline-result.json"
            case = _case()
            case_path.write_text(json.dumps(case), encoding="utf-8")
            tool_dir = str(Path(production.__file__).resolve().parent)
            env = dict(os.environ)
            env["PYTHONPATH"] = tool_dir + os.pathsep + env.get("PYTHONPATH", "")

            def run(checkpoint, result, crash_at=0, exit_code=0):
                return subprocess.run(
                    [sys.executable, "-c", _CHILD, str(case_path),
                     str(checkpoint) if checkpoint is not None else "-",
                     str(result), str(crash_at), str(exit_code)],
                    cwd=str(root), env=env, capture_output=True, text=True, timeout=180,
                )

            first = run(primary, output, 7, 86)
            self.assertEqual(first.returncode, 86, (first.stdout, first.stderr))
            self.assertFalse(output.exists())
            committed = json.loads(primary.read_text(encoding="utf-8"))
            key = "a".ljust(64, "a")
            self.assertEqual(committed["status"], "IN_PROGRESS")
            self.assertEqual(committed["resume_count"], 0)
            self.assertEqual(len(committed["replicate_cache"][key]["attempt_records"]), 5)

            # Independent backup copy and test-only manifest, not a production format.
            shutil.copy2(primary, backup)
            backup_manifest = _manifest(backup)
            manifest_path = root / "backup-manifest.json"
            manifest_path.write_text(json.dumps(backup_manifest, sort_keys=True), encoding="utf-8")
            self.assertTrue(_verify_manifest(backup, json.loads(manifest_path.read_text()), case))

            # A damaged primary must be rejected by the production loader.
            primary_original = primary.read_bytes()
            primary.write_bytes(primary_original.replace(b'"resume_count": 0', b'"resume_count": 8'))
            with production._checkpoint_lock(primary, case) as parent_fd:
                with self.assertRaisesRegex(ValueError, "integrity check failed"):
                    production._load_or_create_checkpoint(primary, case, parent_dir_fd=parent_fd)
            self.assertFalse(output.exists())

            # A damaged backup fails independent evidence verification and loader validation.
            damaged_backup = root / "damaged-backup.json"
            damaged_backup.write_bytes(backup.read_bytes().replace(b'"resume_count": 0', b'"resume_count": 8'))
            self.assertFalse(_verify_manifest(damaged_backup, backup_manifest, case))
            with production._checkpoint_lock(damaged_backup, case) as parent_fd:
                with self.assertRaisesRegex(ValueError, "integrity check failed"):
                    production._load_or_create_checkpoint(
                        damaged_backup, case, parent_dir_fd=parent_fd
                    )

            # Explicit operator rehearsal: validate the untouched backup again,
            # then copy it over the primary. No automatic fallback is invoked.
            self.assertTrue(_verify_manifest(backup, backup_manifest, case))
            shutil.copy2(backup, primary)
            restored_bytes = primary.read_bytes()
            self.assertEqual(hashlib.sha256(restored_bytes).hexdigest(), backup_manifest["sha256"])
            with production._checkpoint_lock(primary, case) as parent_fd:
                restored, resumed = production._load_or_create_checkpoint(
                    primary, case, parent_dir_fd=parent_fd
                )
                self.assertTrue(resumed)
                self.assertEqual(restored["resume_count"], backup_manifest["resume_count"] + 1)
                self.assertEqual(restored["run_definition_sha256"], backup_manifest["run_definition_sha256"])
                self.assertEqual(restored["source_fingerprint_sha256"], backup_manifest["source_fingerprint_sha256"])
                self.assertEqual(restored["environment"], backup_manifest["environment"])
                self.assertEqual(
                    sum(len(state.get("attempt_records", [])) for state in restored["replicate_cache"].values()),
                    backup_manifest["attempt_count"],
                )

            resumed_run = run(primary, output)
            self.assertEqual(resumed_run.returncode, 0, (resumed_run.stdout, resumed_run.stderr))
            self.assertTrue(output.exists())
            final_checkpoint = json.loads(primary.read_text(encoding="utf-8"))
            recovered = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(final_checkpoint["status"], "COMPLETED")
            self.assertEqual(final_checkpoint["resume_count"], 1)
            self.assertEqual(len(final_checkpoint["replicate_cache"][key]["attempt_records"]), 20)

            baseline = run(None, baseline_output)
            self.assertEqual(baseline.returncode, 0, (baseline.stdout, baseline.stderr))
            baseline_result = json.loads(baseline_output.read_text(encoding="utf-8"))
            self.assertEqual(recovered["attempt_records"], baseline_result["attempt_records"])
            self.assertEqual(recovered["rng_state"], baseline_result["rng_state"])
            self.assertEqual(recovered["observed"], baseline_result["observed"])
            self.assertEqual(
                recovered["bootstrap_statistics_count"],
                baseline_result["bootstrap_statistics_count"],
            )
            # The independent backup remains unchanged throughout the rehearsal.
            self.assertTrue(_verify_manifest(backup, backup_manifest, case))


if __name__ == "__main__":
    unittest.main()
