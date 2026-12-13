import os
import platform
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import servo_motor_thermal_profile_bootstrap_precision as production
from test_servo_motor_thermal_profile_bootstrap_precision import _case


class CheckpointNumericalEnvironmentBoundaryTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "requires POSIX flock")
    def test_restore_policy_does_not_fingerprint_machine_or_float_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            checkpoint_path = Path(directory) / "checkpoint.json"
            case = _case()
            with production._checkpoint_lock(checkpoint_path, case) as parent_fd:
                checkpoint, resumed = production._load_or_create_checkpoint(
                    checkpoint_path, case, parent_dir_fd=parent_fd
                )
                self.assertFalse(resumed)
                production._save_checkpoint_atomic(
                    checkpoint_path, checkpoint, parent_dir_fd=parent_fd
                )

            stored = production._checkpoint_environment()
            self.assertEqual(
                set(stored),
                {"python_implementation", "python_version", "random_state_version"},
            )

            # Simulate metadata from a different machine/float ABI. This is a
            # policy-boundary probe only; it does not emulate another CPU or libm.
            synthetic_float_info = SimpleNamespace(
                mant_dig=24,
                max_exp=128,
                max=3.4028234663852886e38,
                min=-3.4028234663852886e38,
                epsilon=2.0 ** -23,
                radix=2,
                rounds=1,
            )
            with (
                mock.patch.object(platform, "machine", return_value="synthetic-other-arch"),
                mock.patch.object(sys, "float_info", synthetic_float_info),
                mock.patch.object(sys, "byteorder", "big"),
            ):
                observed = production._checkpoint_environment()
                self.assertEqual(observed, stored)
                with production._checkpoint_lock(checkpoint_path, case) as parent_fd:
                    restored, resumed = production._load_or_create_checkpoint(
                        checkpoint_path, case, parent_dir_fd=parent_fd
                    )
                    self.assertTrue(resumed)
                    self.assertEqual(restored["resume_count"], 1)

            # The accepted checkpoint remains a valid v2 checkpoint. This test
            # intentionally documents current policy, not numerical equivalence.
            self.assertEqual(
                production._checkpoint_environment(),
                stored,
            )


if __name__ == "__main__":
    unittest.main()
