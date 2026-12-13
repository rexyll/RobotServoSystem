import hashlib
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

case_path, checkpoint_path = sys.argv[1:3]
def controlled_assessment(case, cache, callback):
    state = cache.setdefault("a".ljust(64, "a"), {})
    def progress(updated):
        if callback is not None:
            callback(cache)
        if len(updated["attempt_records"]) == 7:
            os._exit(86)
    calibrate_profile_likelihood_thresholds_incremental(
        bootstrap_case(20, 7319), state, progress
    )
    raise AssertionError("fault injection boundary was not reached")

p.assess_bootstrap_profile_precision = controlled_assessment
sys.argv = ["servo-bootstrap", case_path, "--checkpoint", checkpoint_path,
            "--checkpoint-every-replicates", "5", "--output", checkpoint_path + ".result"]
p.main()
"""


def _digest(value):
    return production._canonical_sha256(value)


class CheckpointCorruptionRejectionTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "requires POSIX flock and process exit semantics")
    def test_corrupt_or_incomplete_checkpoint_is_rejected_without_overwrite_or_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            case = _case()
            case_path = root / "case.json"
            source = root / "source-checkpoint.json"
            case_path.write_text(json.dumps(case), encoding="utf-8")
            tool_dir = str(Path(production.__file__).resolve().parent)
            env = dict(os.environ)
            env["PYTHONPATH"] = tool_dir + os.pathsep + env.get("PYTHONPATH", "")
            child = subprocess.run(
                [sys.executable, "-c", _CHILD, str(case_path), str(source)],
                cwd=str(root), env=env, capture_output=True, text=True, timeout=180,
            )
            self.assertEqual(child.returncode, 86, (child.stdout, child.stderr))
            original = json.loads(source.read_text(encoding="utf-8"))
            key = "a".ljust(64, "a")
            self.assertEqual(original["status"], "IN_PROGRESS")
            self.assertEqual(original["resume_count"], 0)
            self.assertEqual(len(original["replicate_cache"][key]["attempt_records"]), 5)

            variants = {}
            # Raw byte tampering: integrity digest must reject before interpreting state.
            raw_tamper = root / "raw-tamper.json"
            raw_tamper.write_bytes(source.read_bytes().replace(b'"resume_count": 0', b'"resume_count": 9'))
            variants["raw_digest_mismatch"] = (
                raw_tamper, "integrity check failed"
            )

            # Structurally incomplete committed prefix, but with a recomputed outer
            # digest: the payload validator itself must reject the empty record list.
            malformed_records = json.loads(json.dumps(original))
            malformed_records["replicate_cache"][key]["attempt_records"] = []
            malformed_records["integrity_sha256"] = _digest({
                k: v for k, v in malformed_records.items() if k != "integrity_sha256"
            })
            records_path = root / "incomplete-records.json"
            records_path.write_text(json.dumps(malformed_records), encoding="utf-8")
            variants["incomplete_attempt_records"] = (
                records_path, "attempt_records must contain"
            )

            # Invalid PRNG state with a valid outer digest must be rejected by
            # the production cache validator, not silently reseeded.
            malformed_rng = json.loads(json.dumps(original))
            malformed_rng["replicate_cache"][key]["rng_state"] = [999, [], None]
            malformed_rng["integrity_sha256"] = _digest({
                k: v for k, v in malformed_rng.items() if k != "integrity_sha256"
            })
            rng_path = root / "invalid-rng-state.json"
            rng_path.write_text(json.dumps(malformed_rng), encoding="utf-8")
            variants["invalid_rng_state"] = (
                rng_path, "rng_state is not a valid PRNG state"
            )

            for name, (path, message) in variants.items():
                with self.subTest(name=name):
                    before = path.read_bytes()
                    before_hash = hashlib.sha256(before).hexdigest()
                    before_stat = path.stat()
                    with production._checkpoint_lock(path, case) as parent_fd:
                        with self.assertRaisesRegex(ValueError, message):
                            production._load_or_create_checkpoint(
                                path, case, parent_dir_fd=parent_fd
                            )
                    after = path.read_bytes()
                    after_stat = path.stat()
                    self.assertEqual(after, before, "rejected checkpoint bytes were modified")
                    self.assertEqual(hashlib.sha256(after).hexdigest(), before_hash)
                    self.assertEqual(
                        (after_stat.st_dev, after_stat.st_ino),
                        (before_stat.st_dev, before_stat.st_ino),
                        "rejected checkpoint filesystem identity changed",
                    )
                    self.assertFalse(Path(str(path) + ".result").exists())
                    # The loader must not silently create an empty checkpoint or
                    # claim a successful resume after rejecting an existing file.
                    self.assertTrue(path.exists())
                    self.assertGreater(path.stat().st_size, 0)


if __name__ == "__main__":
    unittest.main()
