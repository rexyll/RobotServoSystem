import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import servo_motor_thermal_profile_bootstrap as bootstrap
from servo_motor_thermal_profile_bootstrap import (
    calibrate_profile_likelihood_thresholds,
    calibrate_profile_likelihood_thresholds_incremental,
)
from servo_motor_thermal_profile_bootstrap_precision import (
    _load_or_create_checkpoint,
    _save_checkpoint_atomic,
)
from test_servo_motor_thermal_profile_bootstrap import _input


def _case(replicates=20, seed=7319):
    case = _input(replicates=replicates, seed=seed)
    case["null_values"] = [0.5]
    return case


class BootstrapReplicateCheckpointTests(unittest.TestCase):
    def test_incremental_result_matches_uncached_calibration(self):
        case = _case(20)
        expected = calibrate_profile_likelihood_thresholds(case)
        state = {}
        actual = calibrate_profile_likelihood_thresholds_incremental(case, state)
        expected_point = expected["null_value_calibrations"][0]
        actual_point = actual["null_value_calibrations"][0]
        self.assertEqual(
            actual_point["bootstrap_likelihood_ratio_statistics"],
            expected_point["bootstrap_likelihood_ratio_statistics"],
        )
        self.assertEqual(
            actual_point["bootstrap_critical_value"],
            expected_point["bootstrap_critical_value"],
        )
        self.assertEqual(
            actual_point["observed_likelihood_ratio_statistic"],
            expected_point["observed_likelihood_ratio_statistic"],
        )
        self.assertEqual(len(state["attempt_records"]), 20)

    def test_increasing_b_computes_only_new_replicates_after_json_resume(self):
        state = {}
        calibrate_profile_likelihood_thresholds_incremental(_case(20), state)
        restored = json.loads(json.dumps(state))
        with patch(
            "servo_motor_thermal_profile_bootstrap._simulate_runs",
            wraps=bootstrap._simulate_runs,
        ) as simulate:
            resumed = calibrate_profile_likelihood_thresholds_incremental(
                _case(40), restored
            )
        self.assertEqual(simulate.call_count, 20)
        self.assertEqual(len(restored["attempt_records"]), 40)
        expected = calibrate_profile_likelihood_thresholds(_case(40))
        self.assertEqual(
            resumed["null_value_calibrations"][0][
                "bootstrap_likelihood_ratio_statistics"
            ],
            expected["null_value_calibrations"][0][
                "bootstrap_likelihood_ratio_statistics"
            ],
        )
        self.assertEqual(
            resumed["null_value_calibrations"][0]["bootstrap_critical_value"],
            expected["null_value_calibrations"][0]["bootstrap_critical_value"],
        )

    def test_same_b_reuses_all_cached_attempts_without_simulating_again(self):
        state = {}
        expected = calibrate_profile_likelihood_thresholds_incremental(
            _case(20), state
        )
        with patch(
            "servo_motor_thermal_profile_bootstrap._simulate_runs",
            wraps=bootstrap._simulate_runs,
        ) as simulate:
            actual = calibrate_profile_likelihood_thresholds_incremental(
                _case(20), state
            )
        self.assertEqual(simulate.call_count, 0)
        self.assertEqual(
            actual["null_value_calibrations"][0][
                "bootstrap_likelihood_ratio_statistics"
            ],
            expected["null_value_calibrations"][0][
                "bootstrap_likelihood_ratio_statistics"
            ],
        )

    def test_checkpoint_identity_rejects_changed_seed_or_calibration_data(self):
        state = {}
        calibrate_profile_likelihood_thresholds_incremental(_case(20), state)
        changed_seed = _case(40, seed=7320)
        with self.assertRaisesRegex(ValueError, "does not match"):
            calibrate_profile_likelihood_thresholds_incremental(
                changed_seed, state
            )
        changed_data = _case(40)
        changed_data["calibration_runs"][0]["observations"][0][
            "measured_temperature_c"
        ] += 0.01
        with self.assertRaisesRegex(ValueError, "does not match"):
            calibrate_profile_likelihood_thresholds_incremental(
                changed_data, state
            )

    def test_corrupt_random_state_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "invalid random generator state"):
            bootstrap._random_state_from_json([3, ["bad"], None])

    def test_atomic_checkpoint_round_trip_and_schedule_extension(self):
        base_case = {
            "operation": "bootstrap_profile_precision_assessment",
            "case_id": "SYN-CHECKPOINT-TEST",
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [101, 202],
            "endpoint_stability_tolerance": 0.01,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap-checkpoint.json"
            checkpoint, resumed = _load_or_create_checkpoint(path, base_case)
            self.assertFalse(resumed)
            checkpoint["replicate_cache"]["example"] = {
                "attempt_records": [{"lr": 1.25, "failed": False}]
            }
            _save_checkpoint_atomic(path, checkpoint)
            self.assertTrue(path.is_file())
            self.assertEqual(list(Path(directory).glob("*.tmp")), [])
            extended_case = dict(
                base_case, bootstrap_replicate_schedule=[20, 40, 80]
            )
            loaded, resumed = _load_or_create_checkpoint(path, extended_case)
            self.assertTrue(resumed)
            self.assertEqual(
                loaded["replicate_cache"]["example"]["attempt_records"][0]["lr"],
                1.25,
            )
            self.assertEqual(
                loaded["bootstrap_replicate_schedule"], [20, 40, 80]
            )

    def test_checkpoint_integrity_detects_tampered_cache_records(self):
        base_case = {
            "operation": "bootstrap_profile_precision_assessment",
            "case_id": "SYN-CHECKPOINT-INTEGRITY-TEST",
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [101, 202],
            "endpoint_stability_tolerance": 0.01,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap-checkpoint.json"
            checkpoint, _ = _load_or_create_checkpoint(path, base_case)
            _save_checkpoint_atomic(path, checkpoint)
            tampered = json.loads(path.read_text(encoding="utf-8"))
            tampered["replicate_cache"]["injected"] = {
                "attempt_records": [{"lr": 9.99, "failed": False}]
            }
            path.write_text(json.dumps(tampered), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "integrity check failed"):
                _load_or_create_checkpoint(path, base_case)

    def test_checkpoint_rejects_schedule_rewrite_and_run_definition_change(self):
        base_case = {
            "operation": "bootstrap_profile_precision_assessment",
            "case_id": "SYN-CHECKPOINT-TEST",
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [101, 202],
            "endpoint_stability_tolerance": 0.01,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap-checkpoint.json"
            checkpoint, _ = _load_or_create_checkpoint(path, base_case)
            _save_checkpoint_atomic(path, checkpoint)
            reordered = dict(
                base_case, bootstrap_replicate_schedule=[20, 30, 40]
            )
            with self.assertRaisesRegex(ValueError, "exact prefix"):
                _load_or_create_checkpoint(path, reordered)
            changed = dict(base_case, endpoint_stability_tolerance=0.02)
            with self.assertRaisesRegex(ValueError, "run definition"):
                _load_or_create_checkpoint(path, changed)


if __name__ == "__main__":
    unittest.main()
