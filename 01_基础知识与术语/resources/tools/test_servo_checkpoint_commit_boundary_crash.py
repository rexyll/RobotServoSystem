import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import servo_motor_thermal_profile_bootstrap_precision as production
from test_servo_motor_thermal_profile_bootstrap_precision import _case


class CheckpointCommitBoundaryCrashTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "requires POSIX dir_fd and flock semantics")
    def test_process_exit_immediately_before_and_after_atomic_replace(self):
        tool_dir = str(Path(production.__file__).resolve().parent)
        env = dict(os.environ)
        env["PYTHONPATH"] = tool_dir + os.pathsep + env.get("PYTHONPATH", "")

        for phase, exit_code, expected_disk_count, expected_recovered_count in (
            ("before_replace", 86, 0, 1),
            ("after_replace", 87, 73, 74),
        ):
            with self.subTest(phase=phase), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                checkpoint_path = root / "checkpoint.json"
                case = _case()

                with production._checkpoint_lock(checkpoint_path, case) as parent_fd:
                    initial, resumed = production._load_or_create_checkpoint(
                        checkpoint_path, case, parent_dir_fd=parent_fd
                    )
                    self.assertFalse(resumed)
                    production._save_checkpoint_atomic(
                        checkpoint_path, initial, parent_dir_fd=parent_fd
                    )
                old_bytes = checkpoint_path.read_bytes()
                old_checkpoint = json.loads(old_bytes)

                crash_script = r"""
import os, sys
import servo_motor_thermal_profile_bootstrap_precision as p

phase, checkpoint_path, case_path = sys.argv[1:]
import json
case = json.loads(open(case_path, encoding="utf-8").read())
real_replace = os.replace

def crash_at_replace(*args, **kwargs):
    if phase == "after_replace":
        real_replace(*args, **kwargs)
        os._exit(87)
    os._exit(86)

with p._checkpoint_lock(checkpoint_path, case) as parent_fd:
    checkpoint, resumed = p._load_or_create_checkpoint(
        checkpoint_path, case, parent_dir_fd=parent_fd
    )
    assert resumed
    checkpoint["resume_count"] = 73
    p.os.replace = crash_at_replace
    p._save_checkpoint_atomic(
        checkpoint_path, checkpoint, parent_dir_fd=parent_fd
    )
raise SystemExit("fault injection did not terminate process")
"""
                case_path = root / "case.json"
                case_path.write_text(json.dumps(case), encoding="utf-8")
                child = subprocess.run(
                    [sys.executable, "-c", crash_script, phase,
                     str(checkpoint_path), str(case_path)],
                    cwd=str(root), env=env, capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(child.returncode, exit_code, (child.stdout, child.stderr))

                visible_bytes = checkpoint_path.read_bytes()
                visible = json.loads(visible_bytes)
                self.assertEqual(
                    visible["resume_count"],
                    expected_disk_count,
                    f"unexpected visible state at {phase}",
                )
                self.assertEqual(
                    visible["integrity_sha256"],
                    production._canonical_sha256({
                        key: value for key, value in visible.items()
                        if key != "integrity_sha256"
                    }),
                )

                temporary_files = list(root.glob(".checkpoint.json.*.tmp"))
                if phase == "before_replace":
                    self.assertEqual(visible_bytes, old_bytes)
                    self.assertEqual(len(temporary_files), 1)
                    self.assertEqual(temporary_files[0].stat().st_size > 0, True)
                else:
                    self.assertNotEqual(visible_bytes, old_bytes)
                    self.assertEqual(temporary_files, [])

                with production._checkpoint_lock(checkpoint_path, case) as parent_fd:
                    recovered, was_resumed = production._load_or_create_checkpoint(
                        checkpoint_path, case, parent_dir_fd=parent_fd
                    )
                    self.assertTrue(was_resumed)
                    self.assertEqual(recovered["resume_count"], expected_recovered_count)
                    self.assertEqual(recovered["status"], "IN_PROGRESS")

                # An orphaned pre-replace temporary file is not a checkpoint and
                # is deliberately ignored by the loader; remove it after proving this.
                for item in temporary_files:
                    item.unlink()


if __name__ == "__main__":
    unittest.main()
