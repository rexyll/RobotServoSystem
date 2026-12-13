import errno
import json
import os
import random
import stat
import select
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import servo_motor_thermal_profile_bootstrap as bootstrap
from servo_motor_thermal_profile_bootstrap import (
    calibrate_profile_likelihood_thresholds,
    calibrate_profile_likelihood_thresholds_incremental,
)
import servo_motor_thermal_profile_bootstrap_precision as bootstrap_precision

from servo_motor_thermal_profile_bootstrap_precision import (
    _canonical_checkpoint_path,
    _checkpoint_lock,
    _ensure_checkpoint_single_link,
    _load_or_create_checkpoint,
    _save_checkpoint_atomic,
    _validate_cli_checkpoint_output_paths,
    _write_output_atomic,
)
from servo_motor_thermal_profile_bootstrap_validation import (
    _evaluate_bootstrap_point,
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
            cache_key = "a" * 64
            replicate_state = {}
            calibrate_profile_likelihood_thresholds_incremental(
                _case(20), replicate_state
            )
            checkpoint["replicate_cache"][cache_key] = replicate_state
            _save_checkpoint_atomic(path, checkpoint)
            self.assertTrue(path.is_file())
            self.assertEqual(list(Path(directory).glob("*.tmp")), [])
            extended_case = dict(
                base_case, bootstrap_replicate_schedule=[20, 40, 80]
            )
            loaded, resumed = _load_or_create_checkpoint(path, extended_case)
            self.assertTrue(resumed)
            self.assertEqual(
                loaded["replicate_cache"][cache_key]["attempt_records"][0]["lr"],
                replicate_state["attempt_records"][0]["lr"],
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


    def test_injected_crash_after_checkpoint_interval_replays_only_uncommitted_attempts(self):
        baseline = calibrate_profile_likelihood_thresholds(_case(20))
        live_state = {}
        persisted_state = {}
        completed_since_snapshot = 0
        attempted_before_crash = 0

        def crash_after_seven(updated_state):
            nonlocal persisted_state, completed_since_snapshot
            nonlocal attempted_before_crash
            attempted_before_crash = len(updated_state["attempt_records"])
            completed_since_snapshot += 1
            if completed_since_snapshot % 5 == 0:
                persisted_state = json.loads(json.dumps(updated_state))
            if completed_since_snapshot == 7:
                raise RuntimeError("injected process interruption")

        with self.assertRaisesRegex(RuntimeError, "injected process interruption"):
            calibrate_profile_likelihood_thresholds_incremental(
                _case(20), live_state, crash_after_seven
            )

        self.assertEqual(attempted_before_crash, 7)
        self.assertEqual(len(persisted_state["attempt_records"]), 5)
        restored = json.loads(json.dumps(persisted_state))
        with patch(
            "servo_motor_thermal_profile_bootstrap._simulate_runs",
            wraps=bootstrap._simulate_runs,
        ) as simulate:
            resumed = calibrate_profile_likelihood_thresholds_incremental(
                _case(20), restored
            )
        # Five attempts were durable; attempts 6 and 7 are replayed, then
        # the remaining 13 attempts are newly evaluated.
        self.assertEqual(simulate.call_count, 15)
        self.assertEqual(len(restored["attempt_records"]), 20)
        self.assertEqual(
            resumed["null_value_calibrations"][0][
                "bootstrap_likelihood_ratio_statistics"
            ],
            baseline["null_value_calibrations"][0][
                "bootstrap_likelihood_ratio_statistics"
            ],
        )

    def test_atomic_checkpoint_partial_temporary_write_failure_preserves_previous_checkpoint(self):
        base_case = {
            "operation": "bootstrap_profile_precision_assessment",
            "case_id": "SYN-CHECKPOINT-PARTIAL-WRITE-FAILURE",
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [101, 202],
            "endpoint_stability_tolerance": 0.01,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap-checkpoint.json"
            with _checkpoint_lock(path, base_case) as parent_fd:
                checkpoint, resumed = _load_or_create_checkpoint(
                    path, base_case, parent_dir_fd=parent_fd
                )
                self.assertFalse(resumed)
                _save_checkpoint_atomic(
                    path, checkpoint, parent_dir_fd=parent_fd
                )
                original_bytes = path.read_bytes()

                changed = dict(checkpoint)
                changed["resume_count"] = 73
                real_write = os.write
                state = {"temporary_write_calls": 0}

                def fail_after_partial_temporary_write(fd, payload):
                    info = os.fstat(fd)
                    if stat.S_ISREG(info.st_mode):
                        state["temporary_write_calls"] += 1
                        if state["temporary_write_calls"] == 1:
                            return real_write(fd, memoryview(payload)[:17])
                        if state["temporary_write_calls"] == 2:
                            raise OSError(
                                errno.EIO,
                                "injected checkpoint partial temporary write failure",
                            )
                    return real_write(fd, payload)

                with patch.object(
                    bootstrap_precision.os,
                    "write",
                    side_effect=fail_after_partial_temporary_write,
                ):
                    with self.assertRaisesRegex(
                        OSError, "injected checkpoint partial temporary write failure"
                    ):
                        _save_checkpoint_atomic(
                            path, changed, parent_dir_fd=parent_fd
                        )

                self.assertEqual(state["temporary_write_calls"], 2)
                self.assertEqual(path.read_bytes(), original_bytes)
                self.assertEqual(
                    list(Path(directory).glob(".bootstrap-checkpoint.json.*.tmp")),
                    [],
                )
                recovered, was_resumed = _load_or_create_checkpoint(
                    path, base_case, parent_dir_fd=parent_fd
                )
                self.assertTrue(was_resumed)
                self.assertEqual(recovered["resume_count"], 1)
                self.assertEqual(path.read_bytes(), original_bytes)

    def test_atomic_replace_failure_preserves_previous_checkpoint(self):
        base_case = {
            "operation": "bootstrap_profile_precision_assessment",
            "case_id": "SYN-CHECKPOINT-ATOMIC-TEST",
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [101, 202],
            "endpoint_stability_tolerance": 0.01,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap-checkpoint.json"
            checkpoint, _ = _load_or_create_checkpoint(path, base_case)
            _save_checkpoint_atomic(path, checkpoint)
            original_bytes = path.read_bytes()

            changed = dict(checkpoint)
            changed["resume_count"] = 99
            with patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.replace",
                side_effect=OSError("injected atomic replace failure"),
            ):
                with self.assertRaisesRegex(OSError, "injected atomic replace failure"):
                    _save_checkpoint_atomic(path, changed)

            self.assertEqual(path.read_bytes(), original_bytes)
            self.assertEqual(list(Path(directory).glob(".*.tmp")), [])
            recovered, resumed = _load_or_create_checkpoint(path, base_case)
            self.assertTrue(resumed)
            self.assertEqual(recovered["resume_count"], 1)

    def test_atomic_fsync_failure_before_replace_preserves_previous_checkpoint(self):
        base_case = {
            "operation": "bootstrap_profile_precision_assessment",
            "case_id": "SYN-CHECKPOINT-FSYNC-TEST",
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [101, 202],
            "endpoint_stability_tolerance": 0.01,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap-checkpoint.json"
            checkpoint, _ = _load_or_create_checkpoint(path, base_case)
            _save_checkpoint_atomic(path, checkpoint)
            original_bytes = path.read_bytes()

            changed = dict(checkpoint)
            changed["resume_count"] = 77
            with patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.fsync",
                side_effect=OSError("injected fsync failure"),
            ):
                with self.assertRaisesRegex(OSError, "injected fsync failure"):
                    _save_checkpoint_atomic(path, changed)

            self.assertEqual(path.read_bytes(), original_bytes)
            self.assertEqual(list(Path(directory).glob(".*.tmp")), [])

    def test_atomic_checkpoint_cleanup_failure_preserves_original_sync_error_context(self):
        base_case = {
            "operation": "bootstrap_profile_precision_assessment",
            "case_id": "SYN-CHECKPOINT-CLEANUP-FAILURE",
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [101, 202],
            "endpoint_stability_tolerance": 0.01,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap-checkpoint.json"
            checkpoint, _ = _load_or_create_checkpoint(path, base_case)
            _save_checkpoint_atomic(path, checkpoint)
            original_bytes = path.read_bytes()

            changed = dict(checkpoint)
            changed["resume_count"] = 77
            real_unlink = Path.unlink

            def fail_temporary_cleanup(candidate, *args, **kwargs):
                if (
                    candidate.name.startswith(".bootstrap-checkpoint.json.")
                    and candidate.name.endswith(".tmp")
                ):
                    raise OSError(
                        errno.EACCES,
                        "injected checkpoint temporary-file cleanup failure",
                    )
                return real_unlink(candidate, *args, **kwargs)

            with patch.object(
                bootstrap_precision,
                "_sync_checkpoint_descriptor",
                side_effect=OSError(errno.EIO, "injected checkpoint file sync failure"),
            ):
                with patch.object(Path, "unlink", new=fail_temporary_cleanup):
                    with self.assertRaises(OSError) as raised:
                        _save_checkpoint_atomic(path, changed)

            # Cleanup failure is the propagated exception, while Python retains
            # the original sync failure as its exception context. The old
            # checkpoint remains intact and the unremoved temporary file is
            # explicitly observable for caller/operator cleanup.
            self.assertEqual(raised.exception.errno, errno.EACCES)
            self.assertIsInstance(raised.exception.__context__, OSError)
            self.assertEqual(raised.exception.__context__.errno, errno.EIO)
            self.assertIn(
                "injected checkpoint file sync failure",
                str(raised.exception.__context__),
            )
            self.assertEqual(path.read_bytes(), original_bytes)
            leftovers = list(Path(directory).glob(".bootstrap-checkpoint.json.*.tmp"))
            self.assertEqual(len(leftovers), 1)
            leftovers[0].unlink()

            recovered, resumed = _load_or_create_checkpoint(path, base_case)
            self.assertTrue(resumed)
            self.assertEqual(recovered["resume_count"], 1)
            self.assertEqual(path.read_bytes(), original_bytes)

    def test_atomic_checkpoint_rejects_hardlink_added_while_temporary_file_is_synced(self):
        base_case = {
            "operation": "bootstrap_profile_precision_assessment",
            "case_id": "SYN-CHECKPOINT-LATE-HARDLINK",
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [101, 202],
            "endpoint_stability_tolerance": 0.01,
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "bootstrap-checkpoint.json"
            alias = root / "late-checkpoint-alias.json"
            checkpoint, _ = _load_or_create_checkpoint(path, base_case)
            _save_checkpoint_atomic(path, checkpoint)
            original_bytes = path.read_bytes()

            changed = dict(checkpoint)
            changed["resume_count"] = 17
            real_sync = bootstrap_precision._sync_checkpoint_descriptor

            def add_hardlink_before_sync(fd, durability_mode):
                if not alias.exists():
                    os.link(path, alias)
                return real_sync(fd, durability_mode)

            with patch.object(
                bootstrap_precision,
                "_sync_checkpoint_descriptor",
                side_effect=add_hardlink_before_sync,
            ):
                with self.assertRaisesRegex(
                    ValueError, "hard-link aliases are unsupported"
                ):
                    _save_checkpoint_atomic(path, changed)

            self.assertEqual(path.read_bytes(), original_bytes)
            self.assertEqual(alias.read_bytes(), original_bytes)
            self.assertEqual(alias.stat().st_nlink, 2)
            self.assertEqual(
                list(root.glob(".bootstrap-checkpoint.json.*.tmp")), []
            )

            alias.unlink()
            recovered, resumed = _load_or_create_checkpoint(path, base_case)
            self.assertTrue(resumed)
            self.assertEqual(recovered["resume_count"], 1)
            self.assertEqual(path.read_bytes(), original_bytes)

    def test_atomic_checkpoint_parent_directory_rename_during_sync_can_orphan_temp_file(self):
        base_case = {
            "operation": "bootstrap_profile_precision_assessment",
            "case_id": "SYN-CHECKPOINT-PARENT-DIRECTORY-RENAMED",
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [101, 202],
            "endpoint_stability_tolerance": 0.01,
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent = root / "checkpoint-dir"
            parent.mkdir()
            displaced_parent = root / "displaced-checkpoint-dir"
            path = parent / "bootstrap-checkpoint.json"
            checkpoint, _ = _load_or_create_checkpoint(path, base_case)
            _save_checkpoint_atomic(path, checkpoint)
            original_bytes = path.read_bytes()
            changed = dict(checkpoint)
            changed["resume_count"] = 31
            real_sync = bootstrap_precision._sync_checkpoint_descriptor

            def rename_parent_after_temp_sync(fd, durability_mode):
                result = real_sync(fd, durability_mode)
                if displaced_parent.exists():
                    return result
                os.rename(parent, displaced_parent)
                parent.mkdir()
                return result

            with patch.object(
                bootstrap_precision,
                "_sync_checkpoint_descriptor",
                side_effect=rename_parent_after_temp_sync,
            ):
                with self.assertRaisesRegex(
                    RuntimeError, "target inode changed during atomic save"
                ):
                    _save_checkpoint_atomic(path, changed)

            # The path-based finally cleanup resolves through the replacement
            # directory. The original temporary entry is still in the renamed
            # directory and is therefore observable as an orphan.
            self.assertEqual(
                (displaced_parent / path.name).read_bytes(), original_bytes
            )
            leftovers = list(
                displaced_parent.glob(".bootstrap-checkpoint.json.*.tmp")
            )
            self.assertEqual(len(leftovers), 1)
            self.assertFalse(list(parent.glob(".bootstrap-checkpoint.json.*.tmp")))

    def test_atomic_checkpoint_dirfd_parent_rename_during_sync_aborts_and_cleans_original_temp(self):
        base_case = {
            "operation": "bootstrap_profile_precision_assessment",
            "case_id": "SYN-CHECKPOINT-DIRFD-PARENT-RENAME",
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [101, 202],
            "endpoint_stability_tolerance": 0.01,
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent = root / "checkpoint-dir"
            parent.mkdir()
            displaced_parent = root / "displaced-checkpoint-dir"
            path = parent / "bootstrap-checkpoint.json"

            with _checkpoint_lock(path, base_case) as parent_fd:
                checkpoint, resumed = _load_or_create_checkpoint(
                    path, base_case, parent_dir_fd=parent_fd
                )
                self.assertFalse(resumed)
                _save_checkpoint_atomic(
                    path, checkpoint, parent_dir_fd=parent_fd
                )
                original_bytes = (parent / path.name).read_bytes()

                changed = dict(checkpoint)
                changed["resume_count"] = 31
                real_sync = bootstrap_precision._sync_checkpoint_descriptor
                renamed = {"value": False}

                def rename_parent_after_temp_sync(fd, durability_mode):
                    result = real_sync(fd, durability_mode)
                    if stat.S_ISREG(os.fstat(fd).st_mode) and not renamed["value"]:
                        os.rename(parent, displaced_parent)
                        parent.mkdir()
                        renamed["value"] = True
                    return result

                with patch.object(
                    bootstrap_precision,
                    "_sync_checkpoint_descriptor",
                    side_effect=rename_parent_after_temp_sync,
                ):
                    with self.assertRaisesRegex(
                        RuntimeError, "parent directory changed during checkpoint I/O"
                    ):
                        _save_checkpoint_atomic(
                            path, changed, parent_dir_fd=parent_fd
                        )

                self.assertTrue(renamed["value"])
                self.assertEqual(
                    (displaced_parent / path.name).read_bytes(), original_bytes
                )
                self.assertFalse(
                    list(displaced_parent.glob(f".{path.name}.*.tmp")),
                    "temporary cleanup must use the pinned original directory FD",
                )
                self.assertEqual(
                    list(parent.iterdir()), [],
                    "replacement directory must not receive checkpoint temp or target entries",
                )

            # The lock sidecar remains with the original directory object and is
            # not recreated in the replacement directory.
            self.assertTrue((displaced_parent / f"{path.name}.lock").exists())
            self.assertEqual(list(parent.iterdir()), [])

    def test_atomic_checkpoint_dirfd_last_target_stat_is_not_compare_and_swap(self):
        """A non-cooperating writer can replace the basename after our final stat."""
        base_case = {
            "operation": "bootstrap_profile_precision_assessment",
            "case_id": "SYN-CHECKPOINT-DIRFD-NONCOOPERATING-WRITER",
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [101, 202],
            "endpoint_stability_tolerance": 0.01,
        }
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory) / "checkpoint-dir"
            parent.mkdir()
            path = parent / "bootstrap-checkpoint.json"
            displaced_name = "checkpoint-before-racing-writer.json"

            with _checkpoint_lock(path, base_case) as parent_fd:
                checkpoint, resumed = _load_or_create_checkpoint(
                    path, base_case, parent_dir_fd=parent_fd
                )
                self.assertFalse(resumed)
                _save_checkpoint_atomic(
                    path, checkpoint, parent_dir_fd=parent_fd
                )
                original_bytes = path.read_bytes()
                changed = dict(checkpoint)
                changed["resume_count"] = 41

                real_replace = os.replace
                raced = {"value": False}

                def replace_after_final_stat(
                    source, destination, *, src_dir_fd=None, dst_dir_fd=None
                ):
                    if (
                        not raced["value"]
                        and src_dir_fd == parent_fd
                        and dst_dir_fd == parent_fd
                        and destination == path.name
                    ):
                        # Simulate a writer that ignores the advisory sidecar
                        # lock and changes the target after the production
                        # helper's final stat but before the actual replace.
                        os.rename(
                            destination,
                            displaced_name,
                            src_dir_fd=parent_fd,
                            dst_dir_fd=parent_fd,
                        )
                        competing_fd = os.open(
                            destination,
                            os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                            0o600,
                            dir_fd=parent_fd,
                        )
                        try:
                            os.write(competing_fd, b"non-cooperating writer")
                        finally:
                            os.close(competing_fd)
                        raced["value"] = True
                    return real_replace(
                        source,
                        destination,
                        src_dir_fd=src_dir_fd,
                        dst_dir_fd=dst_dir_fd,
                    )

                with patch.object(
                    os,
                    "replace",
                    side_effect=replace_after_final_stat,
                ):
                    _save_checkpoint_atomic(
                        path, changed, parent_dir_fd=parent_fd
                    )

                self.assertTrue(raced["value"])
                self.assertEqual(
                    (parent / displaced_name).read_bytes(), original_bytes
                )
                committed = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(committed["resume_count"], 41)
                self.assertNotEqual(path.read_bytes(), b"non-cooperating writer")

    def test_atomic_checkpoint_dirfd_parent_rename_after_final_check_commits_to_displaced_directory_then_reports_error(self):
        """A post-check directory rename keeps dirfd writes anchored but can expose a commit outside the original path."""
        base_case = {
            "operation": "bootstrap_profile_precision_assessment",
            "case_id": "SYN-CHECKPOINT-DIRFD-PARENT-RENAME-AFTER-CHECK",
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [101, 202],
            "endpoint_stability_tolerance": 0.01,
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent = root / "checkpoint-dir"
            parent.mkdir()
            displaced_parent = root / "displaced-checkpoint-dir"
            path = parent / "bootstrap-checkpoint.json"

            with _checkpoint_lock(path, base_case) as parent_fd:
                checkpoint, resumed = _load_or_create_checkpoint(
                    path, base_case, parent_dir_fd=parent_fd
                )
                self.assertFalse(resumed)
                _save_checkpoint_atomic(
                    path, checkpoint, parent_dir_fd=parent_fd
                )
                original_bytes = path.read_bytes()
                changed = dict(checkpoint)
                changed["resume_count"] = 47

                real_replace = os.replace
                renamed = {"value": False}

                def rename_parent_after_final_check(
                    source, destination, *, src_dir_fd=None, dst_dir_fd=None
                ):
                    if (
                        not renamed["value"]
                        and src_dir_fd == parent_fd
                        and dst_dir_fd == parent_fd
                        and destination == path.name
                    ):
                        # This hook runs after the production helper's final
                        # parent-path and target-inode checks, immediately
                        # before the kernel renameat operation.
                        os.rename(parent, displaced_parent)
                        parent.mkdir()
                        renamed["value"] = True
                    return real_replace(
                        source,
                        destination,
                        src_dir_fd=src_dir_fd,
                        dst_dir_fd=dst_dir_fd,
                    )

                with patch.object(
                    os,
                    "replace",
                    side_effect=rename_parent_after_final_check,
                ):
                    with self.assertRaisesRegex(
                        RuntimeError,
                        "parent directory changed during checkpoint I/O",
                    ):
                        _save_checkpoint_atomic(
                            path, changed, parent_dir_fd=parent_fd
                        )

                self.assertTrue(renamed["value"])
                committed = json.loads(
                    (displaced_parent / path.name).read_text(encoding="utf-8")
                )
                self.assertEqual(committed["resume_count"], 47)
                self.assertNotEqual(
                    (displaced_parent / path.name).read_bytes(), original_bytes
                )
                self.assertEqual(list(parent.iterdir()), [])
                self.assertTrue(
                    (displaced_parent / f"{path.name}.lock").exists(),
                    "the original lock sidecar remains with the pinned directory object",
                )

    def test_atomic_checkpoint_rejects_target_inode_replacement_during_temporary_sync(self):
        base_case = {
            "operation": "bootstrap_profile_precision_assessment",
            "case_id": "SYN-CHECKPOINT-TARGET-INODE-REPLACED",
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [101, 202],
            "endpoint_stability_tolerance": 0.01,
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "bootstrap-checkpoint.json"
            displaced = root / "displaced-original-checkpoint.json"
            checkpoint, _ = _load_or_create_checkpoint(path, base_case)
            _save_checkpoint_atomic(path, checkpoint)
            original_bytes = path.read_bytes()
            replacement_checkpoint = dict(checkpoint)
            replacement_checkpoint["resume_count"] = 99
            replacement_payload = dict(replacement_checkpoint)
            replacement_payload.pop("integrity_sha256", None)
            replacement_checkpoint["integrity_sha256"] = (
                bootstrap_precision._canonical_sha256(replacement_payload)
            )
            replacement_bytes = (
                json.dumps(
                    replacement_checkpoint,
                    ensure_ascii=False,
                    indent=2,
                    allow_nan=False,
                ) + "\n"
            ).encode("utf-8")
            changed = dict(checkpoint)
            changed["resume_count"] = 23
            real_ensure = bootstrap_precision._ensure_checkpoint_single_link
            calls = 0

            def replace_target_after_second_check(candidate):
                nonlocal calls
                result = real_ensure(candidate)
                calls += 1
                if calls == 2:
                    os.replace(path, displaced)
                    path.write_bytes(replacement_bytes)
                return result

            with patch.object(
                bootstrap_precision,
                "_ensure_checkpoint_single_link",
                side_effect=replace_target_after_second_check,
            ):
                with self.assertRaisesRegex(
                    RuntimeError, "target inode changed during atomic save"
                ):
                    _save_checkpoint_atomic(path, changed)

            self.assertEqual(displaced.read_bytes(), original_bytes)
            self.assertEqual(path.read_bytes(), replacement_bytes)
            self.assertEqual(
                list(root.glob(".bootstrap-checkpoint.json.*.tmp")), []
            )
            recovered, resumed = _load_or_create_checkpoint(path, base_case)
            self.assertTrue(resumed)
            self.assertEqual(recovered["resume_count"], 100)
            self.assertEqual(path.read_bytes(), replacement_bytes)

    def test_macos_fullfsync_policy_requires_darwin_and_constant(self):
        with patch.object(bootstrap_precision.sys, "platform", "linux"):
            with self.assertRaisesRegex(ValueError, "only available on macOS"):
                bootstrap_precision._validate_checkpoint_durability_mode(
                    "macos-fullfsync"
                )
        with patch.object(bootstrap_precision.sys, "platform", "darwin"), patch.object(
            bootstrap_precision.fcntl, "F_FULLFSYNC", None, create=True
        ):
            with self.assertRaisesRegex(ValueError, "F_FULLFSYNC support"):
                bootstrap_precision._validate_checkpoint_durability_mode(
                    "macos-fullfsync"
                )

    def test_macos_fullfsync_atomic_checkpoint_syncs_file_and_parent_directory(self):
        descriptor_kinds = []
        commands = []

        def record_fullfsync(fd, command, *args):
            descriptor_kinds.append(stat.S_ISDIR(os.fstat(fd).st_mode))
            commands.append(command)
            return 0

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            with patch.object(bootstrap_precision.sys, "platform", "darwin"), patch.object(
                bootstrap_precision.fcntl, "F_FULLFSYNC", 0x33, create=True
            ), patch.object(
                bootstrap_precision.fcntl, "fcntl", side_effect=record_fullfsync
            ):
                _save_checkpoint_atomic(
                    path, {"status": "IN_PROGRESS"}, "macos-fullfsync"
                )

            checkpoint = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(descriptor_kinds, [False, True])
            self.assertEqual(commands, [0x33, 0x33])
            self.assertEqual(
                checkpoint["durability_policy"],
                {
                    "policy_version": 1,
                    "requested_mode": "macos-fullfsync",
                    "platform": "darwin",
                    "file_sync_api": "fcntl.F_FULLFSYNC",
                    "parent_directory_sync_api": "fcntl.F_FULLFSYNC",
                },
            )
            self.assertEqual(list(Path(directory).glob(".*.tmp")), [])

    def test_legacy_v2_checkpoint_upgrades_durability_policy_and_integrity_protects_it(self):
        base_case = {
            "operation": "bootstrap_profile_precision_assessment",
            "case_id": "SYN-CHECKPOINT-DURABILITY-LEGACY",
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [101, 202],
            "endpoint_stability_tolerance": 0.01,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            legacy, resumed = _load_or_create_checkpoint(path, base_case)
            self.assertFalse(resumed)
            self.assertNotIn("durability_policy", legacy)
            legacy["integrity_sha256"] = bootstrap_precision._canonical_sha256(
                legacy
            )
            path.write_text(
                json.dumps(legacy, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

            restored, resumed = _load_or_create_checkpoint(path, base_case)
            self.assertTrue(resumed)
            self.assertNotIn("durability_policy", restored)
            _save_checkpoint_atomic(path, restored)

            upgraded = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(
                upgraded["durability_policy"]["requested_mode"], "os-fsync"
            )
            upgraded["durability_policy"]["requested_mode"] = "macos-fullfsync"
            path.write_text(
                json.dumps(upgraded, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "integrity check failed"):
                _load_or_create_checkpoint(path, base_case)

    def test_checkpoint_default_durability_policy_is_recorded(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            _save_checkpoint_atomic(path, {"status": "IN_PROGRESS"})
            checkpoint = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(
                checkpoint["durability_policy"],
                {
                    "policy_version": 1,
                    "requested_mode": "os-fsync",
                    "platform": sys.platform,
                    "file_sync_api": "os.fsync",
                    "parent_directory_sync_api": "os.fsync",
                },
            )

    def test_checkpoint_directory_fsync_fallback_without_o_directory(self):
        original_fsync = os.fsync
        descriptor_kinds = []

        def record_fsync_descriptor(fd):
            descriptor_kinds.append(stat.S_ISDIR(os.fstat(fd).st_mode))
            return original_fsync(fd)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            with patch.object(
                bootstrap_precision.os, "O_DIRECTORY", 0, create=True
            ), patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.fsync",
                side_effect=record_fsync_descriptor,
            ):
                _save_checkpoint_atomic(path, {"status": "IN_PROGRESS"})

            self.assertTrue(path.is_file())
            self.assertEqual(descriptor_kinds, [False, True])
            self.assertEqual(list(Path(directory).glob(".*.tmp")), [])

    def test_directory_fsync_fallback_rejects_non_directory_descriptor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            expected_directory = root / "expected-directory"
            expected_directory.mkdir()
            regular_file = root / "not-a-directory"
            regular_file.write_bytes(b"sentinel")
            real_open = os.open
            redirected_fds = []

            def redirect_directory_open(path, flags, *args, **kwargs):
                if os.fspath(path) == str(expected_directory):
                    fd = real_open(str(regular_file), flags, *args, **kwargs)
                    redirected_fds.append(fd)
                    return fd
                return real_open(path, flags, *args, **kwargs)

            with patch.object(
                bootstrap_precision.os, "O_DIRECTORY", 0, create=True
            ), patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.open",
                side_effect=redirect_directory_open,
            ):
                with self.assertRaises(OSError) as caught:
                    bootstrap_precision._fsync_directory(expected_directory)

            self.assertEqual(caught.exception.errno, errno.ENOTDIR)
            self.assertEqual(len(redirected_fds), 1)
            with self.assertRaises(OSError):
                os.fstat(redirected_fds[0])

    def test_cli_in_progress_checkpoint_temporary_file_fsync_failure_preserves_attempt_and_can_resume(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint_directory = root / "checkpoints"
            output_directory = root / "outputs"
            checkpoint_directory.mkdir()
            output_directory.mkdir()
            input_path = root / "input.json"
            checkpoint_path = checkpoint_directory / "checkpoint.json"
            output_path = output_directory / "result.json"
            failure_marker = root / "progress-checkpoint-file-fsync.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            # Fail the first IN_PROGRESS checkpoint temporary-file fsync that
            # already contains a completed attempt. The old checkpoint remains
            # intact because os.replace has not yet run. The CLI exception
            # handler's follow-up save is deliberately allowed to succeed.
            launcher = """import errno
import json
import os
import runpy
import stat
import sys

tool_path = sys.argv[1]
cli_arguments = sys.argv[2:]
sys.path.insert(0, os.path.dirname(tool_path))
sys.argv = [tool_path] + cli_arguments

_real_fstat = os.fstat
_real_fsync = os.fsync
expected_parent = os.environ["SERVO_TEST_CHECKPOINT_PARENT"]
_injected_file_fsync_failure = False

def _inject_progress_checkpoint_temporary_file_fsync_failure(fd):
    global _injected_file_fsync_failure
    info = _real_fstat(fd)
    if (
        os.environ.get("SERVO_TEST_FAIL_PROGRESS_CHECKPOINT_FILE_FSYNC") == "1"
        and not _injected_file_fsync_failure
        and stat.S_ISREG(info.st_mode)
    ):
        try:
            names = os.listdir(expected_parent)
        except OSError:
            names = []
        for name in names:
            if not (
                name.startswith(".checkpoint.json.")
                and name.endswith(".tmp")
            ):
                continue
            candidate = os.path.join(expected_parent, name)
            try:
                candidate_info = os.stat(candidate)
                if not (
                    candidate_info.st_dev == info.st_dev
                    and candidate_info.st_ino == info.st_ino
                ):
                    continue
                with open(candidate, encoding="utf-8") as stream:
                    temporary_checkpoint = json.load(stream)
            except (OSError, ValueError, TypeError):
                continue
            if temporary_checkpoint.get("status") != "IN_PROGRESS":
                continue
            cache = temporary_checkpoint.get("replicate_cache")
            if not isinstance(cache, dict):
                continue
            populated = [
                (key, state)
                for key, state in cache.items()
                if isinstance(state, dict)
                and isinstance(state.get("attempt_records"), list)
                and state["attempt_records"]
            ]
            if not populated:
                continue
            cache_key, state = populated[0]
            first_attempt = state["attempt_records"][0]
            _injected_file_fsync_failure = True
            with open(
                os.environ["SERVO_TEST_FAILURE_MARKER"],
                "w",
                encoding="utf-8",
            ) as marker_stream:
                json.dump(
                    {
                        "injected_before_real_file_fsync": True,
                        "temporary_filename": name,
                        "checkpoint_status": temporary_checkpoint["status"],
                        "resume_count": temporary_checkpoint["resume_count"],
                        "attempt_count": sum(
                            len(item.get("attempt_records", []))
                            for item in cache.values()
                            if isinstance(item, dict)
                        ),
                        "cache_key": cache_key,
                        "first_attempt": first_attempt,
                    },
                    marker_stream,
                )
            raise OSError(
                errno.EIO,
                "injected IN_PROGRESS checkpoint temporary-file fsync failure",
            )
    return _real_fsync(fd)

os.fsync = _inject_progress_checkpoint_temporary_file_fsync_failure
runpy.run_path(tool_path, run_name="__main__")
"""
            environment = dict(os.environ)
            environment["SERVO_TEST_FAIL_PROGRESS_CHECKPOINT_FILE_FSYNC"] = "1"
            environment["SERVO_TEST_CHECKPOINT_PATH"] = str(checkpoint_path)
            environment["SERVO_TEST_CHECKPOINT_PARENT"] = str(
                checkpoint_directory.resolve()
            )
            environment["SERVO_TEST_FAILURE_MARKER"] = str(failure_marker)
            command = [
                sys.executable,
                "-c",
                launcher,
                str(tool_path),
                str(input_path),
                "--checkpoint",
                str(checkpoint_path),
                "--checkpoint-every-replicates",
                "1",
                "--output",
                str(output_path),
            ]

            failed = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertNotEqual(failed.returncode, 0, failed.stdout + failed.stderr)
            self.assertIn(
                "injected IN_PROGRESS checkpoint temporary-file fsync failure",
                failed.stderr,
            )
            self.assertTrue(failure_marker.is_file())
            marker = json.loads(failure_marker.read_text(encoding="utf-8"))
            self.assertTrue(marker["injected_before_real_file_fsync"])
            self.assertEqual(marker["checkpoint_status"], "IN_PROGRESS")
            self.assertGreaterEqual(marker["attempt_count"], 1)

            # The failed temporary snapshot was never atomically replaced.
            # The CLI exception handler then saved the same cache through a
            # second temporary file, producing a durable resumable checkpoint.
            self.assertTrue(checkpoint_path.is_file())
            self.assertFalse(output_path.exists())
            checkpoint_bytes = checkpoint_path.read_bytes()
            progress_checkpoint = json.loads(checkpoint_bytes.decode("utf-8"))
            self.assertEqual(progress_checkpoint["status"], "IN_PROGRESS")
            self.assertEqual(progress_checkpoint["resume_count"], 0)
            self.assertIn(marker["cache_key"], progress_checkpoint["replicate_cache"])
            self.assertEqual(
                progress_checkpoint["replicate_cache"][marker["cache_key"]][
                    "attempt_records"
                ][0],
                marker["first_attempt"],
            )
            self.assertEqual(
                list(checkpoint_directory.glob(".checkpoint.json.*.tmp")), []
            )
            self.assertEqual(list(output_directory.glob(".result.json.*.tmp")), [])

            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), checkpoint_bytes)

            environment.pop("SERVO_TEST_FAIL_PROGRESS_CHECKPOINT_FILE_FSYNC")
            environment.pop("SERVO_TEST_FAIL_OUTPUT_PARENT_OPEN", None)
            recovered = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertTrue(result["checkpointing"]["resumed_existing_checkpoint"])
            self.assertEqual(result["checkpointing"]["resume_count"], 1)
            self.assertEqual(result["checkpointing"]["status"], "COMPLETED")
            reuse_metrics = result["bootstrap_replicate_cache_summary"][
                "work_and_reuse_metrics"
            ]
            self.assertGreater(reuse_metrics["bootstrap_replicates_reused"], 0)
            completed_checkpoint = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            self.assertEqual(completed_checkpoint["status"], "COMPLETED")
            self.assertEqual(completed_checkpoint["resume_count"], 1)
            self.assertEqual(
                completed_checkpoint["replicate_cache"][marker["cache_key"]][
                    "attempt_records"
                ][0],
                marker["first_attempt"],
            )
            self.assertEqual(
                list(checkpoint_directory.glob(".checkpoint.json.*.tmp")), []
            )
            self.assertEqual(list(output_directory.glob(".result.json.*.tmp")), [])

    def test_cli_in_progress_checkpoint_temporary_file_close_failure_preserves_attempt_and_can_resume(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint_directory = root / "checkpoints"
            output_directory = root / "outputs"
            checkpoint_directory.mkdir()
            output_directory.mkdir()
            input_path = root / "input.json"
            checkpoint_path = checkpoint_directory / "checkpoint.json"
            output_path = output_directory / "result.json"
            close_marker = root / "progress-checkpoint-file-close.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            # Wrap only the checkpoint NamedTemporaryFile context manager.
            # Its real close is allowed to finish; the wrapper then reports a
            # deterministic close-boundary EIO. This exercises the with-block
            # unwind before os.replace without pretending to reproduce a
            # kernel close(2) failure.
            # Patch close() for the actual dir_fd-created temporary file.
            # The wrapper performs the real close, then reports a deterministic
            # close-boundary error before os.replace.
            launcher = """import errno
import json
import os
import runpy
import stat
import sys

tool_path = sys.argv[1]
cli_arguments = sys.argv[2:]
sys.path.insert(0, os.path.dirname(tool_path))
sys.argv = [tool_path] + cli_arguments

_real_close = os.close
_real_fstat = os.fstat
_real_open = os.open
_injected_close_failure = False
_checkpoint_temp_fds = {}

def _track_checkpoint_temp_open(path, flags, *args, **kwargs):
    fd = _real_open(path, flags, *args, **kwargs)
    if (
        kwargs.get("dir_fd") is not None
        and isinstance(path, str)
        and path.startswith(".checkpoint.json.")
        and path.endswith(".tmp")
    ):
        _checkpoint_temp_fds[fd] = (path, kwargs["dir_fd"])
    return fd

def _inject_checkpoint_temp_close(fd):
    global _injected_close_failure
    entry = _checkpoint_temp_fds.pop(fd, None)
    if (
        entry is not None
        and os.environ.get("SERVO_TEST_FAIL_PROGRESS_CHECKPOINT_FILE_CLOSE") == "1"
        and not _injected_close_failure
    ):
        temporary_name, parent_fd = entry
        read_fd = _real_open(temporary_name, os.O_RDONLY, dir_fd=parent_fd)
        with os.fdopen(read_fd, "r", encoding="utf-8") as stream:
            snapshot = json.load(stream)
        if isinstance(snapshot, dict) and snapshot.get("status") == "IN_PROGRESS":
            cache = snapshot.get("replicate_cache")
            populated = (
                [(key, state) for key, state in cache.items()
                 if isinstance(state, dict)
                 and isinstance(state.get("attempt_records"), list)
                 and state["attempt_records"]]
                if isinstance(cache, dict) else []
            )
            if populated:
                cache_key, state = populated[0]
                first_attempt = state["attempt_records"][0]
                _real_close(fd)
                try:
                    _real_fstat(fd)
                    descriptor_closed = False
                except OSError as error:
                    descriptor_closed = error.errno == errno.EBADF
                _injected_close_failure = True
                with open(os.environ["SERVO_TEST_CLOSE_MARKER"], "w", encoding="utf-8") as stream:
                    json.dump({
                        "real_close_returned": True,
                        "descriptor_closed_after_real_close": descriptor_closed,
                        "close_error_reported_after_close": True,
                        "temporary_file_still_named_at_close_boundary": True,
                        "checkpoint_status": snapshot["status"],
                        "resume_count": snapshot["resume_count"],
                        "attempt_count": sum(
                            len(item.get("attempt_records", []))
                            for item in cache.values() if isinstance(item, dict)
                        ),
                        "cache_key": cache_key,
                        "first_attempt": first_attempt,
                    }, stream)
                raise OSError(
                    errno.EIO,
                    "injected IN_PROGRESS checkpoint temporary-file close boundary failure",
                )
    return _real_close(fd)

os.open = _track_checkpoint_temp_open
os.close = _inject_checkpoint_temp_close
runpy.run_path(tool_path, run_name="__main__")
"""
            environment = dict(os.environ)
            environment["SERVO_TEST_FAIL_PROGRESS_CHECKPOINT_FILE_CLOSE"] = "1"
            environment["SERVO_TEST_CHECKPOINT_PATH"] = str(checkpoint_path)
            environment["SERVO_TEST_CHECKPOINT_PARENT"] = str(
                checkpoint_directory.resolve()
            )
            environment["SERVO_TEST_CLOSE_MARKER"] = str(close_marker)
            command = [
                sys.executable,
                "-c",
                launcher,
                str(tool_path),
                str(input_path),
                "--checkpoint",
                str(checkpoint_path),
                "--checkpoint-every-replicates",
                "1",
                "--output",
                str(output_path),
            ]

            failed = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertNotEqual(failed.returncode, 0, failed.stdout + failed.stderr)
            self.assertIn(
                "injected IN_PROGRESS checkpoint temporary-file close boundary failure",
                failed.stderr,
            )
            self.assertTrue(close_marker.is_file())
            marker_data = json.loads(close_marker.read_text(encoding="utf-8"))
            self.assertTrue(marker_data["real_close_returned"])
            self.assertTrue(marker_data["descriptor_closed_after_real_close"])
            self.assertTrue(marker_data["close_error_reported_after_close"])
            self.assertTrue(marker_data["temporary_file_still_named_at_close_boundary"])
            self.assertEqual(marker_data["checkpoint_status"], "IN_PROGRESS")
            self.assertGreaterEqual(marker_data["attempt_count"], 1)

            # The close-boundary exception occurs before os.replace. The
            # failed temporary is removed by finally; the CLI exception
            # handler then writes a fresh resumable checkpoint successfully.
            self.assertTrue(checkpoint_path.is_file())
            self.assertFalse(output_path.exists())
            checkpoint_bytes = checkpoint_path.read_bytes()
            progress_checkpoint = json.loads(checkpoint_bytes.decode("utf-8"))
            self.assertEqual(progress_checkpoint["status"], "IN_PROGRESS")
            self.assertEqual(progress_checkpoint["resume_count"], 0)
            self.assertIn(marker_data["cache_key"], progress_checkpoint["replicate_cache"])
            self.assertEqual(
                progress_checkpoint["replicate_cache"][marker_data["cache_key"]][
                    "attempt_records"
                ][0],
                marker_data["first_attempt"],
            )
            self.assertEqual(
                list(checkpoint_directory.glob(".checkpoint.json.*.tmp")), []
            )
            self.assertEqual(list(output_directory.glob(".result.json.*.tmp")), [])

            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), checkpoint_bytes)

            environment.pop("SERVO_TEST_FAIL_PROGRESS_CHECKPOINT_FILE_CLOSE")
            recovered = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertTrue(result["checkpointing"]["resumed_existing_checkpoint"])
            self.assertEqual(result["checkpointing"]["resume_count"], 1)
            self.assertEqual(result["checkpointing"]["status"], "COMPLETED")
            reuse_metrics = result["bootstrap_replicate_cache_summary"][
                "work_and_reuse_metrics"
            ]
            self.assertGreater(reuse_metrics["bootstrap_replicates_reused"], 0)
            completed_checkpoint = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            self.assertEqual(completed_checkpoint["status"], "COMPLETED")
            self.assertEqual(completed_checkpoint["resume_count"], 1)
            self.assertEqual(
                completed_checkpoint["replicate_cache"][marker_data["cache_key"]][
                    "attempt_records"
                ][0],
                marker_data["first_attempt"],
            )
            self.assertEqual(
                list(checkpoint_directory.glob(".checkpoint.json.*.tmp")), []
            )
            self.assertEqual(list(output_directory.glob(".result.json.*.tmp")), [])

    def test_cli_in_progress_checkpoint_temporary_file_replace_failure_preserves_attempt_and_can_resume(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint_directory = root / "checkpoints"
            output_directory = root / "outputs"
            checkpoint_directory.mkdir()
            output_directory.mkdir()
            input_path = root / "input.json"
            checkpoint_path = checkpoint_directory / "checkpoint.json"
            output_path = output_directory / "result.json"
            failure_marker = root / "progress-checkpoint-replace.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            # Fail only the first atomic replace whose source is a real
            # checkpoint temporary file containing a completed attempt.
            # The exception handler's follow-up checkpoint save is allowed.
            # Intercept the dir_fd-relative replace for a checkpoint temp
            # containing a committed attempt; permit the exception handler's
            # follow-up save.
            launcher = """import errno
import json
import os
import runpy
import sys

tool_path = sys.argv[1]
cli_arguments = sys.argv[2:]
sys.path.insert(0, os.path.dirname(tool_path))
sys.argv = [tool_path] + cli_arguments

_real_replace = os.replace
_real_open = os.open
_injected_replace_failure = False
expected_checkpoint_name = "checkpoint.json"
expected_parent = os.path.dirname(os.path.realpath(os.environ["SERVO_TEST_CHECKPOINT_PATH"]))

def _inject_progress_checkpoint_replace_failure(source, destination, *args, **kwargs):
    global _injected_replace_failure
    source_dir_fd = kwargs.get("src_dir_fd")
    destination_dir_fd = kwargs.get("dst_dir_fd")
    if (
        os.environ.get("SERVO_TEST_FAIL_PROGRESS_CHECKPOINT_REPLACE") == "1"
        and not _injected_replace_failure
        and source_dir_fd is not None
        and destination_dir_fd == source_dir_fd
        and isinstance(source, str)
        and source.startswith(".checkpoint.json.")
        and source.endswith(".tmp")
        and destination == expected_checkpoint_name
    ):
        try:
            parent_info = os.fstat(source_dir_fd)
            expected_info = os.stat(expected_parent)
            if (parent_info.st_dev, parent_info.st_ino) != (expected_info.st_dev, expected_info.st_ino):
                return _real_replace(source, destination, *args, **kwargs)
            fd = _real_open(source, os.O_RDONLY, dir_fd=source_dir_fd)
            with os.fdopen(fd, "r", encoding="utf-8") as stream:
                snapshot = json.load(stream)
        except (OSError, ValueError, TypeError):
            snapshot = None
        if isinstance(snapshot, dict) and snapshot.get("status") == "IN_PROGRESS":
            cache = snapshot.get("replicate_cache")
            if isinstance(cache, dict):
                populated = [
                    (key, state) for key, state in cache.items()
                    if isinstance(state, dict)
                    and isinstance(state.get("attempt_records"), list)
                    and state["attempt_records"]
                ]
                if populated:
                    cache_key, state = populated[0]
                    _injected_replace_failure = True
                    with open(os.environ["SERVO_TEST_FAILURE_MARKER"], "w", encoding="utf-8") as stream:
                        json.dump({
                            "injected_before_real_replace": True,
                            "temporary_filename": source,
                            "checkpoint_status": snapshot["status"],
                            "resume_count": snapshot["resume_count"],
                            "attempt_count": sum(
                                len(item.get("attempt_records", []))
                                for item in cache.values() if isinstance(item, dict)
                            ),
                            "cache_key": cache_key,
                            "first_attempt": state["attempt_records"][0],
                        }, stream)
                    raise OSError(
                        errno.EIO,
                        "injected IN_PROGRESS checkpoint temporary-file replace failure",
                    )
    return _real_replace(source, destination, *args, **kwargs)

os.replace = _inject_progress_checkpoint_replace_failure
runpy.run_path(tool_path, run_name="__main__")
"""
            environment = dict(os.environ)
            environment["SERVO_TEST_FAIL_PROGRESS_CHECKPOINT_REPLACE"] = "1"
            environment["SERVO_TEST_CHECKPOINT_PATH"] = str(checkpoint_path)
            environment["SERVO_TEST_FAILURE_MARKER"] = str(failure_marker)
            command = [
                sys.executable,
                "-c",
                launcher,
                str(tool_path),
                str(input_path),
                "--checkpoint",
                str(checkpoint_path),
                "--checkpoint-every-replicates",
                "1",
                "--output",
                str(output_path),
            ]

            failed = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertNotEqual(failed.returncode, 0, failed.stdout + failed.stderr)
            self.assertIn(
                "injected IN_PROGRESS checkpoint temporary-file replace failure",
                failed.stderr,
            )
            self.assertTrue(failure_marker.is_file())
            marker_data = json.loads(failure_marker.read_text(encoding="utf-8"))
            self.assertTrue(marker_data["injected_before_real_replace"])
            self.assertEqual(marker_data["checkpoint_status"], "IN_PROGRESS")
            self.assertGreaterEqual(marker_data["attempt_count"], 1)

            # The failed replace never publishes the temporary snapshot.
            # The CLI exception handler subsequently saves the same cache.
            self.assertTrue(checkpoint_path.is_file())
            self.assertFalse(output_path.exists())
            checkpoint_bytes = checkpoint_path.read_bytes()
            progress_checkpoint = json.loads(checkpoint_bytes.decode("utf-8"))
            self.assertEqual(progress_checkpoint["status"], "IN_PROGRESS")
            self.assertEqual(progress_checkpoint["resume_count"], 0)
            self.assertIn(marker_data["cache_key"], progress_checkpoint["replicate_cache"])
            self.assertEqual(
                progress_checkpoint["replicate_cache"][marker_data["cache_key"]][
                    "attempt_records"
                ][0],
                marker_data["first_attempt"],
            )
            self.assertEqual(
                list(checkpoint_directory.glob(".checkpoint.json.*.tmp")), []
            )
            self.assertEqual(list(output_directory.glob(".result.json.*.tmp")), [])

            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), checkpoint_bytes)

            environment.pop("SERVO_TEST_FAIL_PROGRESS_CHECKPOINT_REPLACE")
            recovered = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertTrue(result["checkpointing"]["resumed_existing_checkpoint"])
            self.assertEqual(result["checkpointing"]["resume_count"], 1)
            self.assertEqual(result["checkpointing"]["status"], "COMPLETED")
            reuse_metrics = result["bootstrap_replicate_cache_summary"][
                "work_and_reuse_metrics"
            ]
            self.assertGreater(reuse_metrics["bootstrap_replicates_reused"], 0)
            completed_checkpoint = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            self.assertEqual(completed_checkpoint["status"], "COMPLETED")
            self.assertEqual(completed_checkpoint["resume_count"], 1)
            self.assertEqual(
                completed_checkpoint["replicate_cache"][marker_data["cache_key"]][
                    "attempt_records"
                ][0],
                marker_data["first_attempt"],
            )
            self.assertEqual(
                list(checkpoint_directory.glob(".checkpoint.json.*.tmp")), []
            )
            self.assertEqual(list(output_directory.glob(".result.json.*.tmp")), [])

    def test_cli_in_progress_checkpoint_parent_directory_close_failure_preserves_attempt_and_can_resume(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint_directory = root / "checkpoints"
            output_directory = root / "outputs"
            checkpoint_directory.mkdir()
            output_directory.mkdir()
            input_path = root / "input.json"
            checkpoint_path = checkpoint_directory / "checkpoint.json"
            output_path = output_directory / "result.json"
            close_marker = root / "in-progress-checkpoint-directory-close.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            # Inject only after an IN_PROGRESS checkpoint contains at least
            # one completed bootstrap attempt and its parent-directory fsync
            # succeeds. The exception handler's follow-up checkpoint save is
            # allowed through so that the CLI exits with a resumable snapshot.
            launcher = """import errno
import json
import os
import runpy
import stat
import sys

tool_path = sys.argv[1]
cli_arguments = sys.argv[2:]
sys.path.insert(0, os.path.dirname(tool_path))
sys.argv = [tool_path] + cli_arguments

_real_fstat = os.fstat
_real_fsync = os.fsync
_real_close = os.close
expected_parent_stat = os.stat(os.environ["SERVO_TEST_CHECKPOINT_PARENT"])
_progress_directory_fsync_succeeded = False
_injected_close_error = False
_progress_attempt_count = 0

def _read_checkpoint_progress():
    checkpoint_path = os.environ.get("SERVO_TEST_CHECKPOINT_PATH")
    try:
        with open(checkpoint_path, encoding="utf-8") as stream:
            checkpoint = json.load(stream)
    except (OSError, ValueError, TypeError):
        return None
    if checkpoint.get("status") != "IN_PROGRESS":
        return None
    cache = checkpoint.get("replicate_cache")
    if not isinstance(cache, dict):
        return None
    attempt_count = sum(
        len(state.get("attempt_records", []))
        for state in cache.values()
        if isinstance(state, dict)
        and isinstance(state.get("attempt_records"), list)
    )
    return attempt_count if attempt_count > 0 else None

def _is_checkpoint_parent_fd(fd):
    info = _real_fstat(fd)
    return (
        stat.S_ISDIR(info.st_mode)
        and info.st_dev == expected_parent_stat.st_dev
        and info.st_ino == expected_parent_stat.st_ino
    )

def _track_in_progress_checkpoint_directory_fsync(fd):
    global _progress_directory_fsync_succeeded, _progress_attempt_count
    is_checkpoint_parent = _is_checkpoint_parent_fd(fd)
    attempt_count = _read_checkpoint_progress() if is_checkpoint_parent else None
    result = _real_fsync(fd)
    if (
        os.environ.get("SERVO_TEST_FAIL_PROGRESS_CHECKPOINT_PARENT_CLOSE") == "1"
        and is_checkpoint_parent
        and attempt_count is not None
        and not _injected_close_error
    ):
        _progress_directory_fsync_succeeded = True
        _progress_attempt_count = attempt_count
    return result

def _inject_progress_checkpoint_directory_close_error(fd):
    global _injected_close_error
    is_checkpoint_parent = _is_checkpoint_parent_fd(fd)
    if (
        os.environ.get("SERVO_TEST_FAIL_PROGRESS_CHECKPOINT_PARENT_CLOSE") == "1"
        and _progress_directory_fsync_succeeded
        and is_checkpoint_parent
        and not _injected_close_error
    ):
        _real_close(fd)
        try:
            _real_fstat(fd)
            descriptor_closed = False
        except OSError as error:
            descriptor_closed = error.errno == errno.EBADF
        _injected_close_error = True
        with open(
            os.environ["SERVO_TEST_CLOSE_MARKER"],
            "w",
            encoding="utf-8",
        ) as stream:
            json.dump(
                {
                    "directory_fsync_succeeded": _progress_directory_fsync_succeeded,
                    "attempt_count_at_failure": _progress_attempt_count,
                    "close_reported_error": True,
                    "closed_after_close": descriptor_closed,
                },
                stream,
            )
        raise OSError(
            errno.EIO,
            "injected in-progress checkpoint parent directory close failure",
        )
    return _real_close(fd)

os.fsync = _track_in_progress_checkpoint_directory_fsync
os.close = _inject_progress_checkpoint_directory_close_error
runpy.run_path(tool_path, run_name="__main__")
"""
            environment = dict(os.environ)
            environment["SERVO_TEST_FAIL_PROGRESS_CHECKPOINT_PARENT_CLOSE"] = "1"
            environment["SERVO_TEST_CHECKPOINT_PATH"] = str(checkpoint_path)
            environment["SERVO_TEST_CHECKPOINT_PARENT"] = str(
                checkpoint_directory.resolve()
            )
            environment["SERVO_TEST_CLOSE_MARKER"] = str(close_marker)
            command = [
                sys.executable,
                "-c",
                launcher,
                str(tool_path),
                str(input_path),
                "--checkpoint",
                str(checkpoint_path),
                "--checkpoint-every-replicates",
                "1",
                "--output",
                str(output_path),
            ]

            failed = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertNotEqual(failed.returncode, 0, failed.stdout + failed.stderr)
            self.assertIn(
                "injected in-progress checkpoint parent directory close failure",
                failed.stderr,
            )

            # The progress callback's atomic save reported a close-boundary
            # error, but the CLI exception handler persisted the same cache in
            # a follow-up save before exiting.
            self.assertTrue(checkpoint_path.is_file())
            self.assertFalse(output_path.exists())
            self.assertTrue(close_marker.is_file())
            close_record = json.loads(close_marker.read_text(encoding="utf-8"))
            self.assertTrue(close_record["directory_fsync_succeeded"])
            self.assertTrue(close_record["close_reported_error"])
            self.assertTrue(close_record["closed_after_close"])
            self.assertGreaterEqual(close_record["attempt_count_at_failure"], 1)

            checkpoint_bytes = checkpoint_path.read_bytes()
            progress_checkpoint = json.loads(checkpoint_bytes.decode("utf-8"))
            self.assertEqual(progress_checkpoint["status"], "IN_PROGRESS")
            self.assertEqual(progress_checkpoint["resume_count"], 0)
            progress_cache = progress_checkpoint["replicate_cache"]
            cache_entries = [
                (key, state)
                for key, state in progress_cache.items()
                if isinstance(state, dict)
                and state.get("attempt_records")
            ]
            self.assertTrue(cache_entries)
            cache_key, first_state = cache_entries[0]
            first_attempt = first_state["attempt_records"][0]
            self.assertEqual(list(checkpoint_directory.glob(".checkpoint.json.*.tmp")), [])
            self.assertEqual(list(output_directory.glob(".result.json.*.tmp")), [])

            # Verify the same checkpoint lock is immediately available and
            # the first committed attempt remains byte-for-byte unchanged.
            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), checkpoint_bytes)

            environment.pop("SERVO_TEST_FAIL_PROGRESS_CHECKPOINT_PARENT_CLOSE")
            recovered = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertTrue(result["checkpointing"]["resumed_existing_checkpoint"])
            self.assertEqual(result["checkpointing"]["resume_count"], 1)
            self.assertEqual(result["checkpointing"]["status"], "COMPLETED")
            reuse_metrics = result["bootstrap_replicate_cache_summary"][
                "work_and_reuse_metrics"
            ]
            self.assertGreater(reuse_metrics["bootstrap_replicates_reused"], 0)
            final_checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(final_checkpoint["status"], "COMPLETED")
            self.assertEqual(final_checkpoint["resume_count"], 1)
            self.assertIn(cache_key, final_checkpoint["replicate_cache"])
            self.assertEqual(
                final_checkpoint["replicate_cache"][cache_key]["attempt_records"][0],
                first_attempt,
            )
            self.assertEqual(list(checkpoint_directory.glob(".checkpoint.json.*.tmp")), [])
            self.assertEqual(list(output_directory.glob(".result.json.*.tmp")), [])

    def test_cli_completed_checkpoint_parent_directory_close_failure_releases_lock_and_can_retry(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint_directory = root / "checkpoints"
            output_directory = root / "outputs"
            checkpoint_directory.mkdir()
            output_directory.mkdir()
            input_path = root / "input.json"
            checkpoint_path = checkpoint_directory / "checkpoint.json"
            output_path = output_directory / "result.json"
            close_marker = root / "completed-checkpoint-directory-close.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            # Target only the final COMPLETED checkpoint directory sync.
            # The real directory fd is closed before the wrapper reports EIO,
            # keeping descriptor cleanup deterministic on Linux and macOS.
            launcher = """import errno
import json
import os
import runpy
import stat
import sys

tool_path = sys.argv[1]
cli_arguments = sys.argv[2:]
sys.path.insert(0, os.path.dirname(tool_path))
sys.argv = [tool_path] + cli_arguments

_real_fstat = os.fstat
_real_fsync = os.fsync
_real_close = os.close
expected_parent_stat = os.stat(os.environ["SERVO_TEST_CHECKPOINT_PARENT"])
_completed_checkpoint_directory_fsync_succeeded = False
_close_failure_injected = False

def _checkpoint_is_completed():
    checkpoint_path = os.environ.get("SERVO_TEST_CHECKPOINT_PATH")
    try:
        with open(checkpoint_path, encoding="utf-8") as stream:
            checkpoint = json.load(stream)
    except (OSError, ValueError, TypeError):
        return False
    return checkpoint.get("status") == "COMPLETED"

def _track_completed_checkpoint_parent_fsync(fd):
    global _completed_checkpoint_directory_fsync_succeeded
    info = _real_fstat(fd)
    is_checkpoint_parent = (
        stat.S_ISDIR(info.st_mode)
        and info.st_dev == expected_parent_stat.st_dev
        and info.st_ino == expected_parent_stat.st_ino
        and _checkpoint_is_completed()
    )
    result = _real_fsync(fd)
    if (
        os.environ.get("SERVO_TEST_FAIL_COMPLETED_CHECKPOINT_PARENT_CLOSE") == "1"
        and is_checkpoint_parent
    ):
        _completed_checkpoint_directory_fsync_succeeded = True
    return result

def _inject_completed_checkpoint_parent_close_failure(fd):
    global _close_failure_injected
    info = _real_fstat(fd)
    is_checkpoint_parent = (
        stat.S_ISDIR(info.st_mode)
        and info.st_dev == expected_parent_stat.st_dev
        and info.st_ino == expected_parent_stat.st_ino
        and _checkpoint_is_completed()
    )
    if (
        os.environ.get("SERVO_TEST_FAIL_COMPLETED_CHECKPOINT_PARENT_CLOSE") == "1"
        and _completed_checkpoint_directory_fsync_succeeded
        and is_checkpoint_parent
        and not _close_failure_injected
    ):
        real_close_result = _real_close(fd)
        try:
            _real_fstat(fd)
            descriptor_closed = False
        except OSError as error:
            descriptor_closed = error.errno == errno.EBADF
        _close_failure_injected = True
        with open(
            os.environ["SERVO_TEST_CLOSE_MARKER"],
            "w",
            encoding="utf-8",
        ) as stream:
            json.dump(
                {
                    "checkpoint_directory_fsync_succeeded": (
                        _completed_checkpoint_directory_fsync_succeeded
                    ),
                    "close_reported_error": True,
                    "closed_after_close": descriptor_closed,
                },
                stream,
            )
        raise OSError(
            errno.EIO,
            "injected completed checkpoint parent directory close failure",
        )
    return _real_close(fd)

os.fsync = _track_completed_checkpoint_parent_fsync
os.close = _inject_completed_checkpoint_parent_close_failure
runpy.run_path(tool_path, run_name="__main__")
"""
            environment = dict(os.environ)
            environment["SERVO_TEST_FAIL_COMPLETED_CHECKPOINT_PARENT_CLOSE"] = "1"
            environment["SERVO_TEST_CHECKPOINT_PATH"] = str(checkpoint_path)
            environment["SERVO_TEST_CHECKPOINT_PARENT"] = str(checkpoint_directory.resolve())
            environment["SERVO_TEST_CLOSE_MARKER"] = str(close_marker)
            command = [
                sys.executable,
                "-c",
                launcher,
                str(tool_path),
                str(input_path),
                "--checkpoint",
                str(checkpoint_path),
                "--checkpoint-every-replicates",
                "1",
                "--output",
                str(output_path),
            ]

            failed = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertNotEqual(failed.returncode, 0, failed.stdout + failed.stderr)
            self.assertIn(
                "injected completed checkpoint parent directory close failure",
                failed.stderr,
            )

            # The final atomic replace and directory fsync have completed;
            # only the close-boundary error prevented result publication.
            self.assertTrue(checkpoint_path.is_file())
            self.assertFalse(output_path.exists())
            self.assertTrue(close_marker.is_file())
            close_record = json.loads(close_marker.read_text(encoding="utf-8"))
            self.assertTrue(close_record["checkpoint_directory_fsync_succeeded"])
            self.assertTrue(close_record["close_reported_error"])
            self.assertTrue(close_record["closed_after_close"])

            checkpoint_bytes = checkpoint_path.read_bytes()
            visible_checkpoint = json.loads(checkpoint_bytes.decode("utf-8"))
            self.assertEqual(visible_checkpoint["status"], "COMPLETED")
            self.assertEqual(visible_checkpoint["resume_count"], 0)
            self.assertGreater(
                sum(
                    len(state.get("attempt_records", []))
                    for state in visible_checkpoint.get("replicate_cache", {}).values()
                    if isinstance(state, dict)
                ),
                0,
            )
            self.assertEqual(
                list(checkpoint_directory.glob(".checkpoint.json.*.tmp")), []
            )
            self.assertEqual(list(output_directory.glob(".result.json.*.tmp")), [])

            # Prove that the failed final checkpoint publication unwound flock.
            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), checkpoint_bytes)

            environment.pop("SERVO_TEST_FAIL_COMPLETED_CHECKPOINT_PARENT_CLOSE")
            recovered = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertTrue(result["checkpointing"]["resumed_existing_checkpoint"])
            self.assertEqual(result["checkpointing"]["resume_count"], 1)
            self.assertEqual(result["checkpointing"]["status"], "COMPLETED")
            final_checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(final_checkpoint["status"], "COMPLETED")
            self.assertEqual(final_checkpoint["resume_count"], 1)
            self.assertEqual(
                list(checkpoint_directory.glob(".checkpoint.json.*.tmp")), []
            )
            self.assertEqual(list(output_directory.glob(".result.json.*.tmp")), [])

    def test_checkpoint_directory_fsync_failure_leaves_visible_commit_and_cli_can_resume(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inject_dir = root / "fsync-injection"
            inject_dir.mkdir()
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            output_path = root / "result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            sitecustomize = """import errno
import json
import os
import stat

_real_fsync = os.fsync

def _inject_checkpoint_directory_fsync_failure(fd):
    if os.environ.get("SERVO_TEST_FAIL_COMPLETED_CHECKPOINT_DIR_FSYNC") == "1":
        try:
            is_directory = stat.S_ISDIR(os.fstat(fd).st_mode)
        except OSError:
            is_directory = False
        if is_directory:
            checkpoint_path = os.environ.get("SERVO_TEST_CHECKPOINT_PATH")
            try:
                with open(checkpoint_path, encoding="utf-8") as stream:
                    checkpoint = json.load(stream)
            except (OSError, ValueError, TypeError):
                checkpoint = {}
            if checkpoint.get("status") == "COMPLETED":
                raise OSError(errno.EIO, "injected checkpoint directory fsync failure")
    return _real_fsync(fd)

os.fsync = _inject_checkpoint_directory_fsync_failure
"""
            (inject_dir / "sitecustomize.py").write_text(
                sitecustomize, encoding="utf-8"
            )

            environment = dict(os.environ)
            existing_pythonpath = environment.get("PYTHONPATH", "")
            environment["PYTHONPATH"] = (
                str(inject_dir) + os.pathsep + str(module_dir)
                + (os.pathsep + existing_pythonpath if existing_pythonpath else "")
            )
            environment["SERVO_TEST_FAIL_COMPLETED_CHECKPOINT_DIR_FSYNC"] = "1"
            environment["SERVO_TEST_CHECKPOINT_PATH"] = str(checkpoint_path)
            command = [
                sys.executable, str(tool_path), str(input_path),
                "--checkpoint", str(checkpoint_path),
                "--checkpoint-every-replicates", "1",
                "--output", str(output_path),
            ]

            failed = subprocess.run(
                command, cwd=str(module_dir), env=environment,
                capture_output=True, text=True, timeout=120,
            )
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn("injected checkpoint directory fsync failure", failed.stderr)
            self.assertTrue(checkpoint_path.is_file())
            self.assertFalse(output_path.exists())

            visible_checkpoint_bytes = checkpoint_path.read_bytes()
            visible_checkpoint = json.loads(visible_checkpoint_bytes.decode("utf-8"))
            self.assertEqual(visible_checkpoint["status"], "COMPLETED")
            self.assertGreater(
                sum(
                    len(state.get("attempt_records", []))
                    for state in visible_checkpoint.get("replicate_cache", {}).values()
                    if isinstance(state, dict)
                ),
                0,
            )
            visible_replicate_cache = json.loads(
                json.dumps(visible_checkpoint["replicate_cache"])
            )
            visible_attempt_record_count = sum(
                len(state.get("attempt_records", []))
                for state in visible_replicate_cache.values()
                if isinstance(state, dict)
            )
            self.assertEqual(list(root.glob(".checkpoint.json.*.tmp")), [])

            # The failed CLI must have exited its lock context despite the
            # directory-fsync error that occurred after os.replace().
            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), visible_checkpoint_bytes)

            environment.pop("SERVO_TEST_FAIL_COMPLETED_CHECKPOINT_DIR_FSYNC")
            recovered = subprocess.run(
                command, cwd=str(module_dir), env=environment,
                capture_output=True, text=True, timeout=120,
            )
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertTrue(result["checkpointing"]["resumed_existing_checkpoint"])
            self.assertEqual(result["checkpointing"]["resume_count"], 1)
            self.assertEqual(result["checkpointing"]["status"], "COMPLETED")

            final_checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(final_checkpoint["status"], "COMPLETED")
            self.assertEqual(final_checkpoint["resume_count"], 1)
            self.assertEqual(
                final_checkpoint["replicate_cache"], visible_replicate_cache
            )
            self.assertEqual(
                sum(
                    len(state.get("attempt_records", []))
                    for state in final_checkpoint["replicate_cache"].values()
                    if isinstance(state, dict)
                ),
                visible_attempt_record_count,
            )
            reuse_metrics = result["bootstrap_replicate_cache_summary"][
                "work_and_reuse_metrics"
            ]
            self.assertGreater(
                reuse_metrics["bootstrap_replicates_reused"], 0
            )

    def test_optimizer_work_counters_match_actual_fit_function_invocations(self):
        state = {}
        with patch(
            "servo_motor_thermal_profile_bootstrap._fit_constrained",
            wraps=bootstrap._fit_constrained,
        ) as constrained, patch(
            "servo_motor_thermal_profile_bootstrap._fit_unrestricted",
            wraps=bootstrap._fit_unrestricted,
        ) as unrestricted:
            result = calibrate_profile_likelihood_thresholds_incremental(
                _case(20), state
            )
        actual_calls = constrained.call_count + unrestricted.call_count
        observed_calls = state["observed"]["optimizer_fit_invocations"]
        attempt_calls = sum(
            item["optimizer_fit_invocations"]
            for item in state["attempt_records"]
        )
        self.assertEqual(actual_calls, observed_calls + attempt_calls)
        self.assertEqual(result["bootstrap_design"]["bootstrap_optimizer_fit_invocations"], attempt_calls)
        self.assertEqual(result["bootstrap_design"]["observed_optimizer_fit_invocations"], observed_calls)

    def test_checkpoint_v2_schema_declares_optimizer_work_counters(self):
        schema_path = (
            Path(__file__).resolve().parents[1]
            / "schemas"
            / "servo-motor-thermal-profile-bootstrap-checkpoint-v2.schema.json"
        )
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        self.assertEqual(schema["properties"]["format_version"]["const"], 2)
        self.assertEqual(schema["properties"]["format_version"]["type"], "integer")
        self.assertIn("resume_count", schema["required"])
        self.assertEqual(
            schema["properties"]["resume_count"],
            {"type": "integer", "minimum": 0},
        )
        self.assertEqual(schema["$defs"]["replicateState"]["properties"]["state_version"]["type"], "integer")
        attempt = schema["$defs"]["attempt"]
        self.assertEqual(attempt["required"][-2:], [
            "optimizer_fit_invocations",
            "optimizer_sweeps_completed",
        ])
        self.assertIn("optimizer_fit_invocations", attempt["properties"])
        self.assertIn("optimizer_sweeps_completed", attempt["properties"])
        durability = schema["properties"]["durability_policy"]
        self.assertEqual(
            durability["properties"]["policy_version"],
            {"type": "integer", "const": 1},
        )
        # Absence is the sole legacy-v2 compatibility signal. If the field is
        # present, JSON null or another non-object value is not equivalent.
        self.assertNotIn("durability_policy", schema["required"])
        self.assertEqual(durability["type"], "object")
        self.assertEqual(
            set(durability["required"]),
            {
                "policy_version",
                "requested_mode",
                "platform",
                "file_sync_api",
                "parent_directory_sync_api",
            },
        )
        self.assertEqual(
            durability["properties"]["requested_mode"]["enum"],
            ["os-fsync", "macos-fullfsync"],
        )
        conditions = {
            item["if"]["properties"]["requested_mode"]["const"]:
                item["then"]["properties"]
            for item in durability["allOf"]
        }
        self.assertEqual(
            durability["properties"]["platform"]["pattern"],
            r"^\S(?:.*\S)?$",
        )
        self.assertEqual(
            conditions["macos-fullfsync"],
            {
                "platform": {"const": "darwin"},
                "file_sync_api": {"const": "fcntl.F_FULLFSYNC"},
                "parent_directory_sync_api": {"const": "fcntl.F_FULLFSYNC"},
            },
        )
        self.assertEqual(
            conditions["os-fsync"],
            {
                "file_sync_api": {"const": "os.fsync"},
                "parent_directory_sync_api": {"const": "os.fsync"},
            },
        )

    def test_full_cache_hit_reports_zero_computed_optimizer_work(self):
        cache = {}
        metric_keys = (
            "profile_point_calibrations", "profile_point_cache_entries_created",
            "profile_points_cache_misses", "profile_points_cache_partial_hits",
            "profile_points_cache_full_hits", "bootstrap_replicates_requested",
            "bootstrap_replicates_reused", "bootstrap_replicates_computed",
            "optimizer_fit_invocations_reused", "optimizer_fit_invocations_computed",
            "optimizer_sweeps_reused", "optimizer_sweeps_computed",
        )
        first_metrics = dict.fromkeys(metric_keys, 0)
        _evaluate_bootstrap_point(
            _case(20), 0.5, cache, cache_metrics=first_metrics
        )
        state = next(iter(cache.values()))
        expected_reused_fits = (
            state["observed"]["optimizer_fit_invocations"]
            + sum(item["optimizer_fit_invocations"] for item in state["attempt_records"])
        )
        expected_reused_sweeps = (
            state["observed"]["optimizer_sweeps_completed"]
            + sum(item["optimizer_sweeps_completed"] for item in state["attempt_records"])
        )
        second_metrics = dict.fromkeys(metric_keys, 0)
        _evaluate_bootstrap_point(
            _case(20), 0.5, cache, cache_metrics=second_metrics
        )
        self.assertEqual(second_metrics["profile_points_cache_full_hits"], 1)
        self.assertEqual(second_metrics["profile_points_cache_misses"], 0)
        self.assertEqual(second_metrics["bootstrap_replicates_reused"], 20)
        self.assertEqual(second_metrics["bootstrap_replicates_computed"], 0)
        self.assertEqual(
            second_metrics["optimizer_fit_invocations_reused"],
            expected_reused_fits,
        )
        self.assertEqual(second_metrics["optimizer_fit_invocations_computed"], 0)
        self.assertEqual(
            second_metrics["optimizer_sweeps_reused"],
            expected_reused_sweeps,
        )
        self.assertEqual(second_metrics["optimizer_sweeps_computed"], 0)


    def test_checkpoint_hardlink_alias_is_rejected_before_sidecar_creation(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint = root / "checkpoint.json"
            alias_dir = root / "alias"
            alias_dir.mkdir()
            alias = alias_dir / "checkpoint-alias.json"
            original = b"stable checkpoint bytes\\n"
            checkpoint.write_bytes(original)
            os.link(checkpoint, alias)
            lock_path = Path(str(checkpoint) + ".lock")

            self.assertEqual(checkpoint.stat().st_nlink, 2)
            self.assertTrue(os.path.samefile(checkpoint, alias))
            with self.assertRaisesRegex(ValueError, "hard-link aliases are unsupported"):
                with _checkpoint_lock(checkpoint, _case()):
                    self.fail("hard-linked checkpoint unexpectedly acquired a sidecar lock")

            self.assertFalse(lock_path.exists(), "rejection must happen before sidecar creation")
            self.assertEqual(checkpoint.read_bytes(), original)
            self.assertEqual(alias.read_bytes(), original)
            self.assertEqual(alias.stat().st_nlink, 2)

    def test_checkpoint_hardlink_alias_is_rejected_by_load_and_atomic_save(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint = root / "checkpoint.json"
            alias = root / "checkpoint-alias.json"
            original = b"do not read or replace a multi-link checkpoint\\n"
            checkpoint.write_bytes(original)
            os.link(checkpoint, alias)

            with self.assertRaisesRegex(ValueError, "hard-link aliases are unsupported"):
                _load_or_create_checkpoint(checkpoint, _case())
            self.assertEqual(checkpoint.read_bytes(), original)
            self.assertEqual(alias.read_bytes(), original)

            with self.assertRaisesRegex(ValueError, "hard-link aliases are unsupported"):
                _save_checkpoint_atomic(checkpoint, {"status": "IN_PROGRESS"})
            self.assertEqual(checkpoint.read_bytes(), original)
            self.assertEqual(alias.read_bytes(), original)

    def test_checkpoint_hardlink_added_after_lock_acquisition_is_detected_and_lock_released(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint = root / "checkpoint.json"
            alias = root / "late-alias.json"
            original = b"stable checkpoint bytes\\n"
            checkpoint.write_bytes(original)
            real_flock = bootstrap_precision.fcntl.flock
            exclusive_operation = (
                bootstrap_precision.fcntl.LOCK_EX | bootstrap_precision.fcntl.LOCK_NB
            )

            def add_alias_after_lock(fd, operation):
                result = real_flock(fd, operation)
                if operation == exclusive_operation and not alias.exists():
                    os.link(checkpoint, alias)
                return result

            with patch.object(
                bootstrap_precision.fcntl, "flock", side_effect=add_alias_after_lock
            ):
                with self.assertRaisesRegex(ValueError, "hard-link aliases are unsupported"):
                    with _checkpoint_lock(checkpoint, _case()):
                        self.fail("lock context yielded after a hard-link alias was added")

            self.assertEqual(checkpoint.read_bytes(), original)
            self.assertEqual(alias.read_bytes(), original)
            alias.unlink()
            with _checkpoint_lock(checkpoint, _case()):
                self.assertTrue(Path(str(checkpoint) + ".lock").exists())

    def test_cli_rejects_hardlinked_checkpoint_before_sidecar_or_output_mutation(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        case = _case(replicates=6)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint = root / "checkpoint.json"
            alias_dir = root / "alias"
            alias_dir.mkdir()
            alias = alias_dir / "checkpoint-alias.json"
            checkpoint_bytes = b"checkpoint hard-link sentinel\\n"
            output = root / "result.json"
            output_bytes = b"previous output sentinel\\n"
            checkpoint.write_bytes(checkpoint_bytes)
            os.link(checkpoint, alias)
            output.write_bytes(output_bytes)
            input_path = root / "input.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")
            environment = dict(os.environ)
            existing_pythonpath = environment.get("PYTHONPATH", "")
            environment["PYTHONPATH"] = (
                str(module_dir)
                + (os.pathsep + existing_pythonpath if existing_pythonpath else "")
            )
            command = [
                sys.executable, str(tool_path), str(input_path),
                "--checkpoint", str(checkpoint),
                "--checkpoint-every-replicates", "1",
                "--output", str(output),
            ]
            failed = subprocess.run(
                command, cwd=str(module_dir), env=environment,
                capture_output=True, text=True, timeout=30,
            )

            self.assertNotEqual(failed.returncode, 0)
            self.assertIn("hard-link aliases are unsupported", failed.stderr)
            self.assertFalse(Path(str(checkpoint) + ".lock").exists())
            self.assertEqual(checkpoint.read_bytes(), checkpoint_bytes)
            self.assertEqual(alias.read_bytes(), checkpoint_bytes)
            self.assertEqual(output.read_bytes(), output_bytes)

    def test_checkpoint_lock_is_exclusive_and_records_owner_metadata(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        schema_path = (
            Path(__file__).resolve().parents[1]
            / "schemas"
            / "servo-motor-thermal-profile-bootstrap-lock-v1.schema.json"
        )
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        properties = schema["properties"]
        with tempfile.TemporaryDirectory() as directory:
            # A private user's 0755 directory is accepted by the conservative
            # policy because only the owner has directory-entry write access.
            os.chmod(directory, 0o755)
            path = Path(directory) / "bootstrap.json"
            case = _case()
            path.write_bytes(b"stable checkpoint bytes")
            checkpoint_before = path.read_bytes()
            lock_path = Path(str(path) + ".lock")

            with _checkpoint_lock(path, case):
                metadata = json.loads(lock_path.read_text(encoding="utf-8"))

                # Validate the actual emitted diagnostic record against every
                # field/constraint declared by the lock metadata schema.
                self.assertIs(schema["additionalProperties"], False)
                self.assertEqual(set(metadata), set(schema["required"]))
                self.assertEqual(
                    metadata["format"], properties["format"]["const"]
                )
                self.assertIs(type(metadata["format_version"]), int)
                self.assertEqual(
                    metadata["format_version"],
                    properties["format_version"]["const"],
                )
                self.assertIs(type(metadata["pid"]), int)
                self.assertGreaterEqual(
                    metadata["pid"], properties["pid"]["minimum"]
                )
                self.assertEqual(metadata["pid"], os.getpid())

                hostname = metadata["hostname"]
                self.assertIs(type(hostname), str)
                self.assertGreaterEqual(
                    len(hostname), properties["hostname"]["minLength"]
                )

                timestamp = metadata["started_at_utc"]
                self.assertIs(type(timestamp), str)
                self.assertEqual(
                    properties["started_at_utc"]["format"], "date-time"
                )
                parsed_timestamp = datetime.strptime(
                    timestamp, "%Y-%m-%dT%H:%M:%SZ"
                )
                self.assertEqual(
                    parsed_timestamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    timestamp,
                )

                run_digest = metadata["run_definition_sha256"]
                self.assertIs(type(run_digest), str)
                self.assertEqual(
                    properties["run_definition_sha256"]["pattern"],
                    "^[0-9a-f]{64}$",
                )
                self.assertEqual(len(run_digest), 64)
                self.assertTrue(
                    all(character in "0123456789abcdef" for character in run_digest)
                )
                self.assertEqual(
                    run_digest,
                    bootstrap_precision._checkpoint_run_fingerprint(case),
                )

                with self.assertRaisesRegex(RuntimeError, "already locked"):
                    with _checkpoint_lock(path, case):
                        self.fail("a second writer acquired the same checkpoint")
                self.assertEqual(path.read_bytes(), checkpoint_before)

    def test_checkpoint_relative_and_parent_segment_paths_share_one_lock_identity(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "nested").mkdir()
            canonical = root / "bootstrap.json"
            canonical.write_bytes(b"stable checkpoint bytes")
            previous_cwd = Path.cwd()
            try:
                os.chdir(root)
                relative_alias = Path("nested") / ".." / "bootstrap.json"
                absolute_alias = root / "nested" / ".." / "bootstrap.json"
                self.assertEqual(_canonical_checkpoint_path(relative_alias), canonical.resolve())
                self.assertEqual(_canonical_checkpoint_path(absolute_alias), canonical.resolve())
                with _checkpoint_lock(relative_alias, _case()):
                    with self.assertRaisesRegex(RuntimeError, "already locked"):
                        with _checkpoint_lock(canonical, _case()):
                            self.fail("absolute checkpoint path bypassed relative-path lock")
                canonical_lock = Path(str(canonical.resolve()) + ".lock")
                alias_lock = Path(str(absolute_alias) + ".lock")
                self.assertTrue(canonical_lock.exists())
                self.assertTrue(alias_lock.exists())
                self.assertTrue(os.path.samefile(canonical_lock, alias_lock))
            finally:
                os.chdir(previous_cwd)

    def test_checkpoint_final_symlink_alias_uses_target_lock_and_io_identity(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "bootstrap.json"
            target.write_bytes(b"stable target bytes")
            alias = root / "bootstrap-alias.json"
            alias.symlink_to(target.name)
            target_lock = Path(str(target.resolve()) + ".lock")
            alias_lock = Path(str(alias) + ".lock")
            self.assertEqual(_canonical_checkpoint_path(alias), target.resolve())
            with _checkpoint_lock(alias, _case()):
                self.assertTrue(target_lock.exists())
                self.assertFalse(alias_lock.exists())
                with self.assertRaisesRegex(RuntimeError, "already locked"):
                    with _checkpoint_lock(target, _case()):
                        self.fail("target path bypassed final-component symlink lock")
            self.assertEqual(target.read_bytes(), b"stable target bytes")

    def test_checkpoint_symlinked_parent_directory_uses_real_directory_lock(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            real_parent = root / "real"
            real_parent.mkdir()
            alias_parent = root / "alias"
            alias_parent.symlink_to(real_parent, target_is_directory=True)
            real_path = real_parent / "bootstrap.json"
            alias_path = alias_parent / "bootstrap.json"
            self.assertEqual(_canonical_checkpoint_path(alias_path), real_path.resolve())
            with _checkpoint_lock(alias_path, _case()):
                real_lock = Path(str(real_path) + ".lock")
                alias_lock = Path(str(alias_path) + ".lock")
                self.assertTrue(real_lock.exists())
                self.assertTrue(alias_lock.exists())
                self.assertTrue(os.path.samefile(real_lock, alias_lock))
                with self.assertRaisesRegex(RuntimeError, "already locked"):
                    with _checkpoint_lock(real_path, _case()):
                        self.fail("real parent path bypassed symlinked-parent lock")

    def test_checkpoint_lock_open_permission_failure_fails_closed(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap.json"
            path.write_bytes(b"stable checkpoint bytes")
            lock_path = Path(str(path) + ".lock")
            with patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.open",
                side_effect=PermissionError(errno.EACCES, "injected permission denial"),
            ):
                with self.assertRaises(PermissionError):
                    with _checkpoint_lock(path, _case()):
                        self.fail("lock context unexpectedly entered")
            self.assertFalse(lock_path.exists())
            self.assertEqual(path.read_bytes(), b"stable checkpoint bytes")

    def test_checkpoint_lock_flock_io_error_closes_descriptor_and_releases_path(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap.json"
            path.write_bytes(b"stable checkpoint bytes")
            real_flock = bootstrap_precision.fcntl.flock
            first_call = {"pending": True}
            def fail_once(fd, operation):
                if first_call["pending"] and operation == (
                    bootstrap_precision.fcntl.LOCK_EX | bootstrap_precision.fcntl.LOCK_NB
                ):
                    first_call["pending"] = False
                    raise OSError(errno.EIO, "injected flock I/O failure")
                return real_flock(fd, operation)
            with patch.object(bootstrap_precision.fcntl, "flock", side_effect=fail_once):
                with self.assertRaisesRegex(OSError, "injected flock I/O failure"):
                    with _checkpoint_lock(path, _case()):
                        self.fail("lock context unexpectedly entered")
            with _checkpoint_lock(path, _case()):
                self.assertEqual(path.read_bytes(), b"stable checkpoint bytes")

    def test_checkpoint_lock_metadata_stage_failures_release_lock_without_checkpoint_io(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        targets = (
            "servo_motor_thermal_profile_bootstrap_precision.os.fchmod",
            "servo_motor_thermal_profile_bootstrap_precision.os.write",
            "servo_motor_thermal_profile_bootstrap_precision.os.fsync",
        )
        for target in targets:
            with self.subTest(failure_stage=target.rsplit(".", 1)[-1]):
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "bootstrap.json"
                    path.write_bytes(b"stable checkpoint bytes")
                    entered = {"value": False}
                    with patch(target, side_effect=OSError(errno.EIO, "injected metadata failure")):
                        with self.assertRaisesRegex(OSError, "injected metadata failure"):
                            with _checkpoint_lock(path, _case()):
                                entered["value"] = True
                    self.assertFalse(entered["value"])
                    self.assertEqual(path.read_bytes(), b"stable checkpoint bytes")
                    with _checkpoint_lock(path, _case()):
                        self.assertEqual(path.read_bytes(), b"stable checkpoint bytes")

    def test_checkpoint_lock_repairs_existing_sidecar_permissions_to_0600(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap.json"
            lock_path = Path(str(path) + ".lock")
            lock_path.write_bytes(b"stale diagnostic metadata")
            os.chmod(lock_path, 0o644)
            with _checkpoint_lock(path, _case()):
                self.assertEqual(stat.S_IMODE(lock_path.stat().st_mode), 0o600)
                metadata = json.loads(lock_path.read_text(encoding="utf-8"))
                self.assertEqual(metadata["pid"], os.getpid())

    def test_checkpoint_lock_rejects_hardlinked_sidecar_before_mutating_alias(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap.json"
            path.write_bytes(b"stable checkpoint bytes")
            lock_path = Path(str(path) + ".lock")
            alias = Path(directory) / "unrelated-user-file.bin"
            lock_sentinel = b"preserve linked file bytes"
            lock_path.write_bytes(lock_sentinel)
            os.chmod(lock_path, 0o644)
            os.link(lock_path, alias)
            original_mode = stat.S_IMODE(lock_path.stat().st_mode)

            with self.assertRaisesRegex(RuntimeError, "exactly one hard link"):
                with _checkpoint_lock(path, _case()):
                    self.fail("hard-linked sidecar unexpectedly entered lock context")

            self.assertEqual(lock_path.read_bytes(), lock_sentinel)
            self.assertEqual(alias.read_bytes(), lock_sentinel)
            self.assertEqual(stat.S_IMODE(lock_path.stat().st_mode), original_mode)
            self.assertTrue(os.path.samefile(lock_path, alias))
            self.assertEqual(path.read_bytes(), b"stable checkpoint bytes")

    def test_checkpoint_lock_rejects_group_or_world_writable_parent_before_sidecar_creation(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap.json"
            path.write_bytes(b"stable checkpoint bytes")
            lock_path = Path(str(path) + ".lock")
            os.chmod(directory, 0o777)
            try:
                with self.assertRaisesRegex(RuntimeError, "must not be group/world writable"):
                    with _checkpoint_lock(path, _case()):
                        self.fail("writable parent unexpectedly accepted")
                self.assertFalse(lock_path.exists())
                self.assertEqual(path.read_bytes(), b"stable checkpoint bytes")
            finally:
                os.chmod(directory, 0o700)

    def test_checkpoint_lock_rejects_parent_not_owned_by_effective_user(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap.json"
            path.write_bytes(b"stable checkpoint bytes")
            lock_path = Path(str(path) + ".lock")
            current_uid = os.geteuid()
            with patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.geteuid",
                return_value=current_uid + 1,
            ):
                with self.assertRaisesRegex(RuntimeError, "owned by the effective user"):
                    with _checkpoint_lock(path, _case()):
                        self.fail("parent with a different owner unexpectedly accepted")
            self.assertFalse(lock_path.exists())
            self.assertEqual(path.read_bytes(), b"stable checkpoint bytes")

    def test_checkpoint_lock_rejects_sidecar_not_owned_by_effective_user(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap.json"
            path.write_bytes(b"stable checkpoint bytes")
            lock_path = Path(str(path) + ".lock")
            real_open = os.open
            real_fstat = os.fstat
            opened = {}

            def capture_sidecar_fd(file_path, flags, mode=0o777, *, dir_fd=None):
                if dir_fd is None:
                    return real_open(file_path, flags, mode)
                fd = real_open(file_path, flags, mode, dir_fd=dir_fd)
                opened["sidecar_fd"] = fd
                return fd

            def report_different_sidecar_owner(fd):
                info = real_fstat(fd)
                if fd == opened.get("sidecar_fd"):
                    values = list(info)
                    values[4] = os.geteuid() + 1
                    return os.stat_result(values)
                return info

            with patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.open",
                side_effect=capture_sidecar_fd,
            ), patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.fstat",
                side_effect=report_different_sidecar_owner,
            ):
                with self.assertRaisesRegex(RuntimeError, "sidecar must be owned by the effective user"):
                    with _checkpoint_lock(path, _case()):
                        self.fail("sidecar with a different owner unexpectedly accepted")

            self.assertTrue(lock_path.exists())
            self.assertEqual(lock_path.read_bytes(), b"")
            self.assertEqual(path.read_bytes(), b"stable checkpoint bytes")

    def test_checkpoint_lock_refuses_symlinked_sidecar_without_touching_target(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "bootstrap.json"
            path.write_bytes(b"stable checkpoint bytes")
            victim = root / "do-not-truncate.txt"
            victim.write_bytes(b"protected victim content")
            lock_path = Path(str(path) + ".lock")
            lock_path.symlink_to(victim.name)
            with self.assertRaises((OSError, RuntimeError)):
                with _checkpoint_lock(path, _case()):
                    self.fail("symlinked sidecar unexpectedly accepted")
            self.assertEqual(victim.read_bytes(), b"protected victim content")
            self.assertEqual(path.read_bytes(), b"stable checkpoint bytes")

    def test_checkpoint_lock_detects_sidecar_inode_replacement_during_acquisition(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap.json"
            path.write_bytes(b"stable checkpoint bytes")
            lock_path = Path(str(path) + ".lock")
            real_fchmod = os.fchmod
            def replace_sidecar_after_chmod(fd, mode):
                real_fchmod(fd, mode)
                lock_path.unlink()
                lock_path.write_bytes(b"replacement inode")
            with patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.fchmod",
                side_effect=replace_sidecar_after_chmod,
            ):
                with self.assertRaisesRegex(RuntimeError, "path changed during lock acquisition"):
                    with _checkpoint_lock(path, _case()):
                        self.fail("replaced sidecar inode was accepted")
            self.assertEqual(lock_path.read_bytes(), b"replacement inode")
            self.assertEqual(path.read_bytes(), b"stable checkpoint bytes")
            with _checkpoint_lock(path, _case()):
                self.assertEqual(path.read_bytes(), b"stable checkpoint bytes")

    def test_checkpoint_atomic_replace_changes_checkpoint_inode_but_not_sidecar_inode(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap.json"
            path.write_text("old checkpoint", encoding="utf-8")
            lock_path = Path(str(path) + ".lock")
            checkpoint_inode_before = (path.stat().st_dev, path.stat().st_ino)
            with _checkpoint_lock(path, _case()):
                lock_inode_before = (lock_path.stat().st_dev, lock_path.stat().st_ino)
                _save_checkpoint_atomic(path, {"status": "IN_PROGRESS"})
                checkpoint_inode_after = (path.stat().st_dev, path.stat().st_ino)
                lock_inode_after = (lock_path.stat().st_dev, lock_path.stat().st_ino)
                self.assertNotEqual(checkpoint_inode_before, checkpoint_inode_after)
                self.assertEqual(lock_inode_before, lock_inode_after)
                self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["status"], "IN_PROGRESS")

    def test_checkpoint_lock_releases_after_exception_in_critical_section(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap.json"
            with self.assertRaisesRegex(ValueError, "injected owner failure"):
                with _checkpoint_lock(path, _case()):
                    raise ValueError("injected owner failure")
            with _checkpoint_lock(path, _case()):
                self.assertTrue(Path(str(path.resolve()) + ".lock").exists())

    def test_checkpoint_lock_releases_on_scope_exit_without_unlinking_lockfile(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap.json"
            case = _case()
            lock_path = Path(str(path) + ".lock")
            with _checkpoint_lock(path, case):
                original_inode = lock_path.stat().st_ino
            self.assertTrue(lock_path.exists())
            self.assertEqual(lock_path.stat().st_ino, original_inode)
            with _checkpoint_lock(path, case):
                updated = json.loads(lock_path.read_text(encoding="utf-8"))
                self.assertEqual(updated["pid"], os.getpid())

    def test_checkpoint_lock_is_released_when_owner_process_exits(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bootstrap.json"
            case = _case()
            module_dir = Path(__file__).resolve().parent
            child_code = (
                "import json,sys,time\n"
                "from pathlib import Path\n"
                "from servo_motor_thermal_profile_bootstrap_precision import _checkpoint_lock\n"
                "with _checkpoint_lock(Path(sys.argv[1]), json.loads(sys.argv[2])):\n"
                " print('LOCKED', flush=True)\n"
                " time.sleep(30)\n"
            )
            environment = dict(os.environ)
            existing_pythonpath = environment.get("PYTHONPATH", "")
            environment["PYTHONPATH"] = (
                str(module_dir)
                + (os.pathsep + existing_pythonpath if existing_pythonpath else "")
            )
            process = subprocess.Popen(
                [sys.executable, "-c", child_code, str(path), json.dumps(case)],
                cwd=str(module_dir),
                env=environment,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            try:
                ready, _, _ = select.select([process.stdout], [], [], 8)
                if not ready:
                    process.terminate()
                    _, stderr = process.communicate(timeout=5)
                    self.fail(f"lock owner process did not start: {stderr}")
                self.assertEqual(process.stdout.readline().strip(), "LOCKED")
                with self.assertRaisesRegex(RuntimeError, "already locked"):
                    with _checkpoint_lock(path, case):
                        self.fail("a parent process acquired a lock held by its child")
                process.terminate()
                process.communicate(timeout=5)
                with _checkpoint_lock(path, case):
                    self.assertTrue(Path(str(path) + ".lock").exists())
            finally:
                if process.poll() is None:
                    process.kill()
                    process.communicate(timeout=5)


    def test_competing_cli_process_cannot_mutate_checkpoint_or_output_while_owner_is_stopped(self):
        if bootstrap_precision.fcntl is None or not sys.platform.startswith("linux"):
            self.skipTest("requires Linux POSIX flock and SIGSTOP/SIGCONT")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent
            / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))
        # A larger synthetic B schedule keeps the owner inside its critical section.
        case["bootstrap_replicate_schedule"] = [40, 42]
        case["minimum_bootstrap_replicates"] = 42

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "shared-checkpoint.json"
            checkpoint_alias_path = root / "shared-checkpoint-alias.json"
            checkpoint_alias_path.symlink_to(checkpoint_path.name)
            owner_output = root / "owner-output.json"
            competitor_output = root / "competitor-output.json"
            competitor_sentinel = b"competitor output must remain untouched\n"
            input_path.write_text(json.dumps(case), encoding="utf-8")
            competitor_output.write_bytes(competitor_sentinel)

            environment = dict(os.environ)
            existing_pythonpath = environment.get("PYTHONPATH", "")
            environment["PYTHONPATH"] = (
                str(module_dir)
                + (os.pathsep + existing_pythonpath if existing_pythonpath else "")
            )
            common_command = [sys.executable, str(tool_path), str(input_path)]
            owner_command = common_command + [
                "--checkpoint", str(checkpoint_alias_path),
                "--checkpoint-every-replicates", "1",
            ]
            competitor_command = common_command + [
                "--checkpoint", str(checkpoint_path),
                "--checkpoint-every-replicates", "1",
            ]
            owner = subprocess.Popen(
                owner_command + ["--output", str(owner_output)],
                cwd=str(module_dir), env=environment,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            competitor = None
            owner_stopped = False
            try:
                lock_path = Path(str(checkpoint_path) + ".lock")
                deadline = time.monotonic() + 30
                lock_acquired = False
                while time.monotonic() < deadline:
                    if owner.poll() is not None:
                        stdout, stderr = owner.communicate(timeout=5)
                        self.fail(
                            "winning CLI exited before acquiring its checkpoint lock; "
                            f"returncode={owner.returncode}, stderr={stderr}, stdout={stdout}"
                        )
                    try:
                        metadata = json.loads(lock_path.read_text(encoding="utf-8"))
                        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
                    except (OSError, json.JSONDecodeError):
                        time.sleep(0.01)
                        continue
                    if metadata.get("pid") == owner.pid and checkpoint.get("status") == "IN_PROGRESS":
                        lock_acquired = True
                        break
                    time.sleep(0.01)
                self.assertTrue(lock_acquired, "owner CLI did not publish an in-progress checkpoint")

                os.kill(owner.pid, signal.SIGSTOP)
                owner_stopped = True
                stop_deadline = time.monotonic() + 5
                stopped = False
                status_path = Path("/proc") / str(owner.pid) / "status"
                while time.monotonic() < stop_deadline and owner.poll() is None:
                    try:
                        state_line = next(
                            line for line in status_path.read_text(encoding="utf-8").splitlines()
                            if line.startswith("State:")
                        )
                        if "T" in state_line or "t" in state_line:
                            stopped = True
                            break
                    except (OSError, StopIteration):
                        pass
                    time.sleep(0.01)
                self.assertTrue(stopped, "winning CLI did not enter the stopped state")

                checkpoint_before = checkpoint_path.read_bytes()
                competitor = subprocess.Popen(
                    competitor_command + ["--output", str(competitor_output)],
                    cwd=str(module_dir), env=environment,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                )
                _, competitor_stderr = competitor.communicate(timeout=15)
                self.assertNotEqual(
                    competitor.returncode, 0,
                    "competing CLI unexpectedly completed while the winner held the lock",
                )
                self.assertIn("checkpoint is already locked", competitor_stderr)
                self.assertEqual(
                    checkpoint_path.read_bytes(), checkpoint_before,
                    "losing CLI changed the checkpoint while the owner was stopped",
                )
                self.assertEqual(
                    competitor_output.read_bytes(), competitor_sentinel,
                    "losing CLI overwrote its pre-existing output file",
                )

                os.kill(owner.pid, signal.SIGCONT)
                owner_stopped = False
                owner_stdout, owner_stderr = owner.communicate(timeout=120)
                self.assertEqual(
                    owner.returncode, 0,
                    f"winning CLI failed after competitor rejection: {owner_stderr}; {owner_stdout}",
                )
                self.assertTrue(owner_output.is_file())
                owner_result = json.loads(owner_output.read_text(encoding="utf-8"))
                self.assertTrue(owner_result["checkpointing"]["enabled"])
                self.assertEqual(
                    owner_result["checkpointing"]["checkpoint_path"],
                    str(checkpoint_path.resolve()),
                )
                self.assertTrue(checkpoint_alias_path.is_symlink())
                self.assertEqual(owner_result["checkpointing"]["status"], "COMPLETED")
                completed_checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
                self.assertEqual(completed_checkpoint["status"], "COMPLETED")
                self.assertEqual(completed_checkpoint["resume_count"], 0)
            finally:
                if owner_stopped and owner.poll() is None:
                    os.kill(owner.pid, signal.SIGCONT)
                if owner.poll() is None:
                    owner.terminate()
                    owner.communicate(timeout=10)
                if competitor is not None and competitor.poll() is None:
                    competitor.kill()
                    competitor.communicate(timeout=5)

    def test_atomic_output_parent_rename_during_temp_sync_aborts_and_cleans_original_temp(self):
        if os.name != "posix":
            self.skipTest("pinned parent directory descriptor requires POSIX semantics")
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "output-dir"
            displaced = workspace / "displaced-output-dir"
            root.mkdir()
            output = root / "result.json"
            output.write_bytes(b"previous committed output\n")
            real_fsync = os.fsync
            state = {"renamed": False}

            def fsync_then_rename_parent(fd):
                result = real_fsync(fd)
                if not state["renamed"]:
                    os.rename(root, displaced)
                    root.mkdir()
                    state["renamed"] = True
                return result

            with patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.fsync",
                side_effect=fsync_then_rename_parent,
            ):
                with self.assertRaisesRegex(
                    RuntimeError, "CLI output parent directory changed"
                ):
                    _write_output_atomic(output, '{"status":"new"}\n')

            self.assertTrue(state["renamed"])
            self.assertEqual(
                (displaced / output.name).read_bytes(),
                b"previous committed output\n",
            )
            self.assertFalse((root / output.name).exists())
            self.assertEqual(list(displaced.glob(".result.json.*.tmp")), [])
            self.assertEqual(list(root.iterdir()), [])

    def test_atomic_output_parent_rename_after_final_check_commits_to_displaced_directory_then_reports_error(self):
        if os.name != "posix":
            self.skipTest("pinned parent directory descriptor requires POSIX semantics")
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "output-dir"
            displaced = workspace / "displaced-output-dir"
            root.mkdir()
            output = root / "result.json"
            real_replace = os.replace
            state = {"renamed": False}

            def rename_parent_after_final_check(src, dst, *args, **kwargs):
                if not state["renamed"] and kwargs.get("src_dir_fd") is not None:
                    os.rename(root, displaced)
                    root.mkdir()
                    state["renamed"] = True
                return real_replace(src, dst, *args, **kwargs)

            with patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.replace",
                side_effect=rename_parent_after_final_check,
            ):
                with self.assertRaisesRegex(
                    RuntimeError, "CLI output parent directory changed"
                ):
                    _write_output_atomic(output, '{"status":"committed"}\n')

            self.assertTrue(state["renamed"])
            self.assertEqual(
                (displaced / output.name).read_text(encoding="utf-8"),
                '{"status":"committed"}\n',
            )
            self.assertFalse((root / output.name).exists())
            self.assertEqual(list(displaced.glob(".result.json.*.tmp")), [])
            self.assertEqual(list(root.iterdir()), [])

    def test_atomic_output_target_replacement_before_final_check_is_rejected(self):
        if os.name != "posix":
            self.skipTest("pinned parent directory descriptor requires POSIX semantics")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "result.json"
            displaced = root / "original-result.json"
            output.write_bytes(b"previous committed output\n")
            real_fsync = os.fsync
            state = {"replaced": False}

            def fsync_then_replace_target(fd):
                result = real_fsync(fd)
                if not state["replaced"]:
                    os.rename(output, displaced)
                    output.write_bytes(b"concurrent writer result\n")
                    state["replaced"] = True
                return result

            with patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.fsync",
                side_effect=fsync_then_replace_target,
            ):
                with self.assertRaisesRegex(
                    RuntimeError, "CLI output target changed during atomic save"
                ):
                    _write_output_atomic(output, '{"status":"new"}\n')

            self.assertTrue(state["replaced"])
            self.assertEqual(displaced.read_bytes(), b"previous committed output\n")
            self.assertEqual(output.read_bytes(), b"concurrent writer result\n")
            self.assertEqual(list(root.glob(".result.json.*.tmp")), [])

    def test_atomic_output_ancestor_symlink_swap_after_resolution_is_rejected(self):
        if os.name != "posix":
            self.skipTest("component-wise dir_fd traversal requires POSIX semantics")
        with tempfile.TemporaryDirectory(prefix="servo-output-ancestor-production-") as directory:
            root = Path(directory)
            ancestor = root / "ancestor"
            original_parent = ancestor / "output"
            original_parent.mkdir(parents=True)
            output = original_parent / "result.json"
            previous_bytes = b"previous output must stay in original directory\n"
            output.write_bytes(previous_bytes)

            redirected = root / "redirected"
            redirected_parent = redirected / "output"
            redirected_parent.mkdir(parents=True)
            displaced = root / "displaced-ancestor"
            real_open = os.open
            state = {"swapped": False}

            def replace_ancestor_before_component_open(path, flags, *args, **kwargs):
                if (
                    not state["swapped"]
                    and path == "ancestor"
                    and kwargs.get("dir_fd") is not None
                ):
                    os.rename(ancestor, displaced)
                    os.symlink(redirected, ancestor, target_is_directory=True)
                    state["swapped"] = True
                return real_open(path, flags, *args, **kwargs)

            with patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.open",
                side_effect=replace_ancestor_before_component_open,
            ):
                with self.assertRaises(OSError) as caught:
                    _write_output_atomic(output, '{"status":"must-not-publish"}\n')

            self.assertTrue(state["swapped"])
            self.assertIn(caught.exception.errno, (errno.ELOOP, errno.ENOTDIR))
            displaced_output = displaced / "output" / "result.json"
            self.assertEqual(displaced_output.read_bytes(), previous_bytes)
            self.assertFalse((redirected_parent / "result.json").exists())
            self.assertEqual(
                list((displaced / "output").glob(".result.json.*.tmp")), []
            )
            self.assertEqual(
                list(redirected_parent.glob(".result.json.*.tmp")), []
            )

    def test_atomic_output_last_target_stat_is_not_compare_and_swap(self):
        if os.name != "posix":
            self.skipTest("dir_fd relative replace requires POSIX semantics")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "result.json"
            displaced = root / "original-result.json"
            competing = root / "competing-result-at-commit.json"
            output.write_bytes(b"previous committed output\n")
            real_replace = os.replace
            state = {"raced": False}

            def replace_after_competing_writer(src, dst, *args, **kwargs):
                if not state["raced"] and kwargs.get("src_dir_fd") is not None:
                    os.rename(output, displaced)
                    output.write_bytes(b"concurrent basename replacement\n")
                    competing.write_bytes(b"concurrent basename replacement\n")
                    state["raced"] = True
                return real_replace(src, dst, *args, **kwargs)

            with patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.replace",
                side_effect=replace_after_competing_writer,
            ):
                _write_output_atomic(output, '{"status":"our-result"}\n')

            self.assertTrue(state["raced"])
            self.assertEqual(displaced.read_bytes(), b"previous committed output\n")
            self.assertEqual(competing.read_bytes(), b"concurrent basename replacement\n")
            self.assertEqual(
                output.read_text(encoding="utf-8"), '{"status":"our-result"}\n'
            )
            self.assertEqual(list(root.glob(".result.json.*.tmp")), [])

    def test_atomic_output_file_fsync_failure_preserves_previous_result(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "result.json"
            output.write_bytes(b"previous committed output\n")
            with patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.fsync",
                side_effect=OSError(errno.EIO, "injected output file fsync failure"),
            ):
                with self.assertRaisesRegex(OSError, "injected output file fsync failure"):
                    _write_output_atomic(output, '{"status":"new"}\n')
            self.assertEqual(output.read_bytes(), b"previous committed output\n")
            self.assertEqual(list(root.glob(".result.json.*.tmp")), [])

    def test_atomic_output_replace_failure_preserves_previous_result_and_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "result.json"
            output.write_bytes(b"previous committed output\n")
            os.chmod(output, 0o640)
            with patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.replace",
                side_effect=OSError(errno.EIO, "injected output replace failure"),
            ):
                with self.assertRaisesRegex(OSError, "injected output replace failure"):
                    _write_output_atomic(output, '{"status":"new"}\n')
            self.assertEqual(output.read_bytes(), b"previous committed output\n")
            self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o640)
            self.assertEqual(list(root.glob(".result.json.*.tmp")), [])

    def test_atomic_output_component_walk_requires_o_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "result.json"
            with patch.object(
                bootstrap_precision.os, "O_DIRECTORY", 0, create=True
            ):
                with self.assertRaisesRegex(RuntimeError, "O_NOFOLLOW and O_DIRECTORY"):
                    _write_output_atomic(output, '{"status":"must-not-publish"}\n')
            self.assertFalse(output.exists())
            self.assertEqual(list(Path(directory).glob(".result.json.*.tmp")), [])

    def test_atomic_output_component_walk_rejects_non_directory_before_publish(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            not_directory = root / "not-a-directory"
            not_directory.write_bytes(b"sentinel")
            output = not_directory / "child" / "result.json"

            with self.assertRaises(OSError) as caught:
                _write_output_atomic(output, '{"status":"must-not-publish"}\n')

            self.assertEqual(caught.exception.errno, errno.ENOTDIR)
            self.assertFalse(output.exists())
            self.assertEqual(not_directory.read_bytes(), b"sentinel")
            self.assertEqual(list(root.glob(".result.json.*.tmp")), [])

    def test_atomic_output_directory_fsync_failure_reports_visible_commit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "result.json"
            calls = {"count": 0}
            real_fsync = os.fsync
            def fail_directory_sync(fd):
                calls["count"] += 1
                if calls["count"] == 2:
                    raise OSError(errno.EIO, "injected output directory fsync failure")
                return real_fsync(fd)
            with patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.fsync",
                side_effect=fail_directory_sync,
            ):
                with self.assertRaisesRegex(OSError, "injected output directory fsync failure"):
                    _write_output_atomic(output, '{"status":"new"}\n')
            self.assertEqual(calls["count"], 2)
            self.assertEqual(output.read_text(encoding="utf-8"), '{"status":"new"}\n')
            self.assertEqual(list(root.glob(".result.json.*.tmp")), [])

    def test_atomic_output_new_file_is_owner_only_and_existing_mode_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "result.json"
            _write_output_atomic(output, '{"status":"created"}\n')
            self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o600)
            os.chmod(output, 0o640)
            _write_output_atomic(output, '{"status":"replaced"}\n')
            self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o640)

    def test_cli_output_target_failure_releases_lock_and_completed_checkpoint_can_retry(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            bad_output_path = root / "output-directory"
            bad_output_path.mkdir()
            sentinel = bad_output_path / "keep.txt"
            sentinel.write_bytes(b"do not replace directory contents\n")
            good_output_path = root / "result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")
            environment = dict(os.environ)
            pythonpath = environment.get("PYTHONPATH", "")
            environment["PYTHONPATH"] = str(module_dir) + (os.pathsep + pythonpath if pythonpath else "")
            command = [
                sys.executable, str(tool_path), str(input_path),
                "--checkpoint", str(checkpoint_path),
                "--checkpoint-every-replicates", "1",
            ]
            failed = subprocess.run(
                command + ["--output", str(bad_output_path)],
                cwd=str(module_dir), env=environment, capture_output=True,
                text=True, timeout=120,
            )
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn("regular file", failed.stderr)
            self.assertEqual(sentinel.read_bytes(), b"do not replace directory contents\n")
            checkpoint_before_lock_probe = checkpoint_path.read_bytes()
            checkpoint = json.loads(checkpoint_before_lock_probe.decode("utf-8"))
            self.assertEqual(checkpoint["status"], "COMPLETED")
            self.assertEqual(checkpoint["resume_count"], 0)
            self.assertEqual(list(root.glob(".output-directory.*.tmp")), [])
            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), checkpoint_before_lock_probe)
            recovered = subprocess.run(
                command + ["--output", str(good_output_path)],
                cwd=str(module_dir), env=environment, capture_output=True,
                text=True, timeout=120,
            )
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            result = json.loads(good_output_path.read_text(encoding="utf-8"))
            self.assertTrue(result["checkpointing"]["resumed_existing_checkpoint"])
            self.assertEqual(result["checkpointing"]["resume_count"], 1)
            completed = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(completed["status"], "COMPLETED")
            self.assertEqual(completed["resume_count"], 1)

    def test_cli_output_parent_directory_open_failure_before_publish_releases_lock_and_completed_checkpoint_can_retry(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            output_path = root / "result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            # Fail the result-parent open only after the checkpoint has reached
            # COMPLETED. Output publication now pins the directory before
            # creating its temporary file, so no result should be visible.
            launcher = """import errno
import json
import os
import runpy
import sys

tool_path = sys.argv[1]
cli_arguments = sys.argv[2:]
sys.path.insert(0, os.path.dirname(tool_path))
sys.argv = [tool_path] + cli_arguments

_real_open = os.open
_injected = False

def _inject_output_parent_open_failure(path, flags, *args, **kwargs):
    global _injected
    expected_parent = os.environ.get("SERVO_TEST_OUTPUT_PARENT")
    output_path = os.environ.get("SERVO_TEST_OUTPUT_PATH")
    checkpoint_path = os.environ.get("SERVO_TEST_CHECKPOINT_PATH")
    try:
        candidate = os.fspath(path)
    except (TypeError, ValueError):
        candidate = None
    expected_component = os.path.basename(expected_parent) if expected_parent else None
    checkpoint_status = None
    if checkpoint_path and os.path.isfile(checkpoint_path):
        try:
            with open(checkpoint_path, encoding="utf-8") as stream:
                checkpoint_status = json.load(stream).get("status")
        except (OSError, ValueError):
            pass
    if (
        not _injected
        and os.environ.get("SERVO_TEST_FAIL_OUTPUT_PARENT_OPEN") == "1"
        and expected_component
        and candidate == expected_component
        and kwargs.get("dir_fd") is not None
        and output_path
        and checkpoint_status == "COMPLETED"
        and not os.path.exists(output_path)
    ):
        _injected = True
        raise OSError(
            errno.EACCES,
            "injected CLI output parent directory open failure",
            expected_parent,
        )
    return _real_open(path, flags, *args, **kwargs)

os.open = _inject_output_parent_open_failure
runpy.run_path(tool_path, run_name="__main__")
"""
            environment = dict(os.environ)
            environment["SERVO_TEST_FAIL_OUTPUT_PARENT_OPEN"] = "1"
            environment["SERVO_TEST_OUTPUT_PATH"] = str(output_path)
            environment["SERVO_TEST_OUTPUT_PARENT"] = str(root.resolve())
            environment["SERVO_TEST_CHECKPOINT_PATH"] = str(checkpoint_path)
            command = [
                sys.executable,
                "-c",
                launcher,
                str(tool_path),
                str(input_path),
                "--checkpoint",
                str(checkpoint_path),
                "--checkpoint-every-replicates",
                "1",
                "--output",
                str(output_path),
            ]

            failed = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertNotEqual(failed.returncode, 0, failed.stdout + failed.stderr)
            self.assertIn(
                "injected CLI output parent directory open failure",
                failed.stderr,
            )

            # The failure precedes publication; the completed checkpoint is
            # intact and can be resumed by a new process after flock is released.
            self.assertFalse(output_path.exists())
            checkpoint_bytes = checkpoint_path.read_bytes()
            failed_checkpoint = json.loads(checkpoint_bytes.decode("utf-8"))
            self.assertEqual(failed_checkpoint["status"], "COMPLETED")
            self.assertEqual(failed_checkpoint["resume_count"], 0)
            self.assertEqual(list(root.glob(".result.json.*.tmp")), [])

            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), checkpoint_bytes)

            environment.pop("SERVO_TEST_FAIL_OUTPUT_PARENT_OPEN", None)
            recovered = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertTrue(result["checkpointing"]["resumed_existing_checkpoint"])
            self.assertEqual(result["checkpointing"]["resume_count"], 1)
            completed = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(completed["status"], "COMPLETED")
            self.assertEqual(completed["resume_count"], 1)

    def test_cli_output_parent_directory_close_failure_releases_lock_and_completed_checkpoint_can_retry(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            output_path = root / "result.json"
            close_marker = root / "directory-close-failure.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            # Model a close call that releases the target directory fd and
            # then reports EIO. This keeps descriptor state deterministic
            # across Linux/macOS while exercising _fsync_directory's finally.
            launcher = """import errno
import json
import os
import runpy
import stat
import sys

tool_path = sys.argv[1]
cli_arguments = sys.argv[2:]
sys.path.insert(0, os.path.dirname(tool_path))
sys.argv = [tool_path] + cli_arguments

_real_fstat = os.fstat
_real_fsync = os.fsync
_real_close = os.close
expected_parent_stat = os.stat(os.environ["SERVO_TEST_OUTPUT_PARENT"])
_directory_fsync_succeeded = False
_close_failure_injected = False

def _track_output_parent_fsync(fd):
    global _directory_fsync_succeeded
    info = _real_fstat(fd)
    output_path = os.environ.get("SERVO_TEST_OUTPUT_PATH")
    is_output_parent = (
        output_path
        and os.path.isfile(output_path)
        and stat.S_ISDIR(info.st_mode)
        and info.st_dev == expected_parent_stat.st_dev
        and info.st_ino == expected_parent_stat.st_ino
    )
    result = _real_fsync(fd)
    if is_output_parent:
        _directory_fsync_succeeded = True
    return result

def _inject_output_parent_close_failure(fd):
    global _close_failure_injected
    info = _real_fstat(fd)
    output_path = os.environ.get("SERVO_TEST_OUTPUT_PATH")
    is_output_parent = (
        output_path
        and os.path.isfile(output_path)
        and stat.S_ISDIR(info.st_mode)
        and info.st_dev == expected_parent_stat.st_dev
        and info.st_ino == expected_parent_stat.st_ino
    )
    if (
        os.environ.get("SERVO_TEST_FAIL_OUTPUT_PARENT_CLOSE") == "1"
        and _directory_fsync_succeeded
        and is_output_parent
        and not _close_failure_injected
    ):
        # Close successfully first so the test can deterministically assert
        # cleanup; then inject the error reported by the close boundary.
        result = _real_close(fd)
        try:
            _real_fstat(fd)
            descriptor_closed = False
        except OSError as error:
            descriptor_closed = error.errno == errno.EBADF
        _close_failure_injected = True
        with open(
            os.environ["SERVO_TEST_CLOSE_MARKER"],
            "w",
            encoding="utf-8",
        ) as stream:
            json.dump(
                {
                    "directory_fsync_succeeded": _directory_fsync_succeeded,
                    "close_reported_error": True,
                    "closed_after_close": descriptor_closed,
                },
                stream,
            )
        raise OSError(
            errno.EIO,
            "injected CLI output parent directory close failure",
        )
    return _real_close(fd)

os.fsync = _track_output_parent_fsync
os.close = _inject_output_parent_close_failure
runpy.run_path(tool_path, run_name="__main__")
"""
            environment = dict(os.environ)
            environment["SERVO_TEST_FAIL_OUTPUT_PARENT_CLOSE"] = "1"
            environment["SERVO_TEST_OUTPUT_PATH"] = str(output_path)
            environment["SERVO_TEST_OUTPUT_PARENT"] = str(root.resolve())
            environment["SERVO_TEST_CLOSE_MARKER"] = str(close_marker)
            command = [
                sys.executable,
                "-c",
                launcher,
                str(tool_path),
                str(input_path),
                "--checkpoint",
                str(checkpoint_path),
                "--checkpoint-every-replicates",
                "1",
                "--output",
                str(output_path),
            ]

            failed = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertNotEqual(failed.returncode, 0, failed.stdout + failed.stderr)
            self.assertIn(
                "injected CLI output parent directory close failure",
                failed.stderr,
            )

            # The directory fsync already succeeded and the real close ran,
            # but the injected close-boundary error still fails the CLI call.
            self.assertTrue(output_path.is_file())
            failed_result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual(failed_result["checkpointing"]["status"], "COMPLETED")
            self.assertTrue(close_marker.is_file())
            close_record = json.loads(close_marker.read_text(encoding="utf-8"))
            self.assertTrue(close_record["directory_fsync_succeeded"])
            self.assertTrue(close_record["close_reported_error"])
            self.assertTrue(close_record["closed_after_close"])

            checkpoint_bytes = checkpoint_path.read_bytes()
            failed_checkpoint = json.loads(checkpoint_bytes.decode("utf-8"))
            self.assertEqual(failed_checkpoint["status"], "COMPLETED")
            self.assertEqual(failed_checkpoint["resume_count"], 0)
            self.assertEqual(list(root.glob(".result.json.*.tmp")), [])

            # The CLI unwinds its lock context despite the final close error.
            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), checkpoint_bytes)

            environment.pop("SERVO_TEST_FAIL_OUTPUT_PARENT_CLOSE")
            recovered = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            recovered_result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertTrue(
                recovered_result["checkpointing"]["resumed_existing_checkpoint"]
            )
            self.assertEqual(recovered_result["checkpointing"]["resume_count"], 1)
            self.assertEqual(recovered_result["checkpointing"]["status"], "COMPLETED")
            completed_checkpoint = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            self.assertEqual(completed_checkpoint["status"], "COMPLETED")
            self.assertEqual(completed_checkpoint["resume_count"], 1)
            self.assertEqual(list(root.glob(".result.json.*.tmp")), [])

    def test_cli_output_parent_directory_fstat_failure_releases_lock_and_completed_checkpoint_can_retry(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            output_path = root / "result.json"
            close_marker = root / "failed-directory-fd-close.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            # Fail while inspecting the already-open result-parent descriptor.
            # Record os.close() after the exception so descriptor cleanup is
            # observed before the child process exits.
            launcher = """import errno
import json
import os
import runpy
import stat
import sys

tool_path = sys.argv[1]
cli_arguments = sys.argv[2:]
sys.path.insert(0, os.path.dirname(tool_path))
sys.argv = [tool_path] + cli_arguments

_real_fstat = os.fstat
_real_close = os.close
_failed_directory_fds = set()
expected_parent_stat = os.stat(os.environ["SERVO_TEST_OUTPUT_PARENT"])

def _inject_output_parent_fstat_failure(fd):
    info = _real_fstat(fd)
    output_path = os.environ.get("SERVO_TEST_OUTPUT_PATH")
    if (
        os.environ.get("SERVO_TEST_FAIL_OUTPUT_PARENT_FSTAT") == "1"
        and output_path
        and os.path.isfile(output_path)
        and stat.S_ISDIR(info.st_mode)
        and info.st_dev == expected_parent_stat.st_dev
        and info.st_ino == expected_parent_stat.st_ino
    ):
        _failed_directory_fds.add(fd)
        raise OSError(
            errno.EIO,
            "injected CLI output parent directory fstat failure",
        )
    return info

def _close_and_record_failed_directory_fd(fd):
    result = _real_close(fd)
    if fd in _failed_directory_fds:
        try:
            _real_fstat(fd)
            descriptor_closed = False
        except OSError as error:
            descriptor_closed = error.errno == errno.EBADF
        with open(
            os.environ["SERVO_TEST_CLOSE_MARKER"],
            "w",
            encoding="utf-8",
        ) as stream:
            json.dump(
                {"fd": fd, "closed_after_error": descriptor_closed},
                stream,
            )
    return result

os.fstat = _inject_output_parent_fstat_failure
os.close = _close_and_record_failed_directory_fd
runpy.run_path(tool_path, run_name="__main__")
"""
            environment = dict(os.environ)
            environment["SERVO_TEST_FAIL_OUTPUT_PARENT_FSTAT"] = "1"
            environment["SERVO_TEST_OUTPUT_PATH"] = str(output_path)
            environment["SERVO_TEST_OUTPUT_PARENT"] = str(root.resolve())
            environment["SERVO_TEST_CLOSE_MARKER"] = str(close_marker)
            command = [
                sys.executable,
                "-c",
                launcher,
                str(tool_path),
                str(input_path),
                "--checkpoint",
                str(checkpoint_path),
                "--checkpoint-every-replicates",
                "1",
                "--output",
                str(output_path),
            ]

            failed = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertNotEqual(failed.returncode, 0, failed.stdout + failed.stderr)
            self.assertIn(
                "injected CLI output parent directory fstat failure",
                failed.stderr,
            )

            # The output has already been atomically published, but the
            # directory durability request failed during descriptor inspection.
            self.assertTrue(output_path.is_file())
            failed_result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual(failed_result["checkpointing"]["status"], "COMPLETED")
            self.assertTrue(close_marker.is_file())
            close_record = json.loads(close_marker.read_text(encoding="utf-8"))
            self.assertTrue(close_record["closed_after_error"])

            checkpoint_bytes = checkpoint_path.read_bytes()
            failed_checkpoint = json.loads(checkpoint_bytes.decode("utf-8"))
            self.assertEqual(failed_checkpoint["status"], "COMPLETED")
            self.assertEqual(failed_checkpoint["resume_count"], 0)
            self.assertEqual(list(root.glob(".result.json.*.tmp")), [])

            # The failing CLI unwound its lock context; prove the same lock is
            # immediately available and the durable checkpoint bytes are intact.
            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), checkpoint_bytes)

            environment.pop("SERVO_TEST_FAIL_OUTPUT_PARENT_FSTAT")
            recovered = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            recovered_result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertTrue(
                recovered_result["checkpointing"]["resumed_existing_checkpoint"]
            )
            self.assertEqual(recovered_result["checkpointing"]["resume_count"], 1)
            self.assertEqual(recovered_result["checkpointing"]["status"], "COMPLETED")
            completed_checkpoint = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            self.assertEqual(completed_checkpoint["status"], "COMPLETED")
            self.assertEqual(completed_checkpoint["resume_count"], 1)
            self.assertEqual(list(root.glob(".result.json.*.tmp")), [])

    def test_cli_output_directory_fsync_failure_releases_lock_and_completed_checkpoint_can_retry(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            output_path = root / "result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            # Run the official CLI entry point in a child process, installing
            # the fault hook before run_path executes the production module.
            # This avoids relying on interpreter sitecustomize discovery.
            launcher = """import errno
import os
import runpy
import stat
import sys

tool_path = sys.argv[1]
cli_arguments = sys.argv[2:]
sys.path.insert(0, os.path.dirname(tool_path))
sys.argv = [tool_path] + cli_arguments

# Record actual bootstrap simulations per CLI process. A retry from a
# COMPLETED checkpoint must reuse the full cache without simulating again.
import servo_motor_thermal_profile_bootstrap as bootstrap
_real_simulate_runs = bootstrap._simulate_runs

def _count_simulate_runs(prepared_runs, null_means, rng):
    count_path = os.environ.get("SERVO_TEST_SIMULATION_COUNT_PATH")
    if count_path:
        with open(count_path, "a", encoding="utf-8") as count_file:
            count_file.write("simulate\\n")
    return _real_simulate_runs(prepared_runs, null_means, rng)

bootstrap._simulate_runs = _count_simulate_runs

_real_fsync = os.fsync

def _inject_output_parent_fsync_failure(fd):
    if os.environ.get("SERVO_TEST_FAIL_OUTPUT_PARENT_FSYNC") == "1":
        try:
            is_directory = stat.S_ISDIR(os.fstat(fd).st_mode)
        except OSError:
            is_directory = False
        output_path = os.environ.get("SERVO_TEST_OUTPUT_PATH")
        if is_directory and output_path and os.path.isfile(output_path):
            raise OSError(
                errno.EIO,
                "injected CLI output parent directory fsync failure",
            )
    return _real_fsync(fd)

os.fsync = _inject_output_parent_fsync_failure
runpy.run_path(tool_path, run_name="__main__")
"""
            environment = dict(os.environ)
            first_simulation_count = root / "first-simulation-count.txt"
            retry_simulation_count = root / "retry-simulation-count.txt"
            environment["SERVO_TEST_FAIL_OUTPUT_PARENT_FSYNC"] = "1"
            environment["SERVO_TEST_OUTPUT_PATH"] = str(output_path)
            environment["SERVO_TEST_SIMULATION_COUNT_PATH"] = str(first_simulation_count)
            command = [
                sys.executable,
                "-c",
                launcher,
                str(tool_path),
                str(input_path),
                "--checkpoint",
                str(checkpoint_path),
                "--checkpoint-every-replicates",
                "1",
                "--output",
                str(output_path),
            ]

            failed = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertNotEqual(failed.returncode, 0, failed.stdout + failed.stderr)
            self.assertIn(
                "injected CLI output parent directory fsync failure",
                failed.stderr,
            )

            # os.replace() has already published the output, but the directory
            # sync is unconfirmed. The completed checkpoint remains resumable.
            self.assertTrue(output_path.is_file())
            failed_output_bytes = output_path.read_bytes()
            failed_result = json.loads(failed_output_bytes.decode("utf-8"))
            self.assertEqual(failed_result["checkpointing"]["status"], "COMPLETED")
            self.assertFalse(
                failed_result["checkpointing"]["resumed_existing_checkpoint"]
            )
            self.assertEqual(failed_result["checkpointing"]["resume_count"], 0)
            self.assertEqual(
                failed_result["checkpointing"]["checkpoint_path"],
                str(checkpoint_path.resolve()),
            )
            checkpoint_bytes = checkpoint_path.read_bytes()
            failed_checkpoint = json.loads(checkpoint_bytes.decode("utf-8"))
            self.assertEqual(failed_checkpoint["status"], "COMPLETED")
            self.assertEqual(failed_checkpoint["resume_count"], 0)
            failed_cache = json.loads(json.dumps(failed_checkpoint["replicate_cache"]))
            failed_attempt_record_count = sum(
                len(state.get("attempt_records", []))
                for state in failed_cache.values()
                if isinstance(state, dict)
            )
            self.assertEqual(
                failed_result["bootstrap_replicate_cache_summary"][
                    "attempt_records_retained"
                ],
                failed_attempt_record_count,
            )
            self.assertGreater(
                len(first_simulation_count.read_text(encoding="utf-8").splitlines()),
                0,
                "initial execution must perform bootstrap simulations",
            )
            self.assertEqual(list(root.glob(".result.json.*.tmp")), [])

            def stable_result_projection(result):
                projection = {
                    key: result[key]
                    for key in (
                        "case_id",
                        "operation",
                        "precision_targets",
                        "experiment_design",
                        "replicate_count_stages",
                        "adaptive_stopping",
                        "overall_status",
                        "interpretation",
                        "limitations",
                        "verdict",
                    )
                }
                projection["configuration_results"] = []
                for record in result["configuration_results"]:
                    stable_record = dict(record)
                    stable_record.pop("elapsed_seconds", None)
                    stable_record.pop("bootstrap_replicate_cache_metrics", None)
                    projection["configuration_results"].append(stable_record)
                cache_summary = dict(result["bootstrap_replicate_cache_summary"])
                cache_summary.pop("work_and_reuse_metrics", None)
                projection["bootstrap_replicate_cache_summary"] = cache_summary
                return projection

            failed_semantic_result = stable_result_projection(failed_result)

            # A new process can acquire the same lock: the failed CLI released it.
            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), checkpoint_bytes)

            environment.pop("SERVO_TEST_FAIL_OUTPUT_PARENT_FSYNC")
            environment["SERVO_TEST_SIMULATION_COUNT_PATH"] = str(retry_simulation_count)
            recovered = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            recovered_output_bytes = output_path.read_bytes()
            recovered_result = json.loads(recovered_output_bytes.decode("utf-8"))
            self.assertTrue(
                recovered_result["checkpointing"]["resumed_existing_checkpoint"]
            )
            self.assertEqual(recovered_result["checkpointing"]["resume_count"], 1)
            self.assertEqual(recovered_result["checkpointing"]["status"], "COMPLETED")
            self.assertEqual(
                stable_result_projection(recovered_result),
                failed_semantic_result,
                "retry must republish the same semantic result from the completed checkpoint",
            )
            self.assertNotEqual(
                recovered_output_bytes,
                failed_output_bytes,
                "checkpoint resume metadata is expected to reflect the new process",
            )
            completed_checkpoint = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            self.assertEqual(completed_checkpoint["status"], "COMPLETED")
            self.assertEqual(completed_checkpoint["resume_count"], 1)
            self.assertEqual(completed_checkpoint["replicate_cache"], failed_cache)
            self.assertEqual(
                sum(
                    len(state.get("attempt_records", []))
                    for state in completed_checkpoint["replicate_cache"].values()
                    if isinstance(state, dict)
                ),
                failed_attempt_record_count,
            )
            self.assertFalse(
                retry_simulation_count.exists(),
                "retry from a COMPLETED checkpoint must not rerun bootstrap simulations",
            )
            self.assertEqual(list(root.glob(".result.json.*.tmp")), [])

    def test_completed_checkpoint_preserves_existing_output_on_publish_failure_and_retries_without_simulation(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("requires POSIX checkpoint flock")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            output_path = root / "result.json"
            first_count_path = root / "first-simulation-count.txt"
            retry_count_path = root / "retry-simulation-count.txt"
            previous_output = b'{"previous_run":"preserve-until-replace"}\n'
            output_path.write_bytes(previous_output)
            input_path.write_text(json.dumps(case), encoding="utf-8")

            # Fail only the final output replace. The checkpoint replace has
            # already completed by the time the CLI reaches this operation.
            launcher = """import errno
import os
import runpy
import sys

tool_path = sys.argv[1]
cli_arguments = sys.argv[2:]
sys.path.insert(0, os.path.dirname(tool_path))
sys.argv = [tool_path] + cli_arguments

import servo_motor_thermal_profile_bootstrap as bootstrap
_real_simulate_runs = bootstrap._simulate_runs

def _count_simulate_runs(prepared_runs, null_means, rng):
    count_path = os.environ.get("SERVO_TEST_SIMULATION_COUNT_PATH")
    if count_path:
        with open(count_path, "a", encoding="utf-8") as count_file:
            count_file.write("simulate\\n")
    return _real_simulate_runs(prepared_runs, null_means, rng)

bootstrap._simulate_runs = _count_simulate_runs

_real_replace = os.replace

def _replace_with_optional_output_failure(src, dst, *args, **kwargs):
    output_path = os.environ.get("SERVO_TEST_OUTPUT_PATH")
    output_name = os.path.basename(output_path) if output_path else None
    try:
        source_name = os.path.basename(os.fspath(src))
        destination_name = os.path.basename(os.fspath(dst))
        destination_is_output = (
            os.fspath(dst) == output_path
            or (
                kwargs.get("dst_dir_fd") is not None
                and destination_name == output_name
                and source_name.startswith("." + output_name + ".")
            )
        )
    except (TypeError, ValueError):
        destination_is_output = False
    if (
        os.environ.get("SERVO_TEST_FAIL_OUTPUT_REPLACE") == "1"
        and destination_is_output
    ):
        raise OSError(errno.EIO, "injected final output replace failure")
    return _real_replace(src, dst, *args, **kwargs)

os.replace = _replace_with_optional_output_failure
runpy.run_path(tool_path, run_name="__main__")
"""
            environment = dict(os.environ)
            environment["SERVO_TEST_OUTPUT_PATH"] = str(output_path)
            environment["SERVO_TEST_SIMULATION_COUNT_PATH"] = str(first_count_path)
            environment["SERVO_TEST_FAIL_OUTPUT_REPLACE"] = "1"
            command = [
                sys.executable, "-c", launcher, str(tool_path), str(input_path),
                "--checkpoint", str(checkpoint_path),
                "--checkpoint-every-replicates", "1",
                "--output", str(output_path),
            ]

            failed = subprocess.run(
                command, cwd=str(module_dir), env=environment,
                capture_output=True, text=True, timeout=180,
            )
            self.assertNotEqual(failed.returncode, 0, failed.stdout + failed.stderr)
            self.assertIn("injected final output replace failure", failed.stderr)
            self.assertEqual(output_path.read_bytes(), previous_output)
            failed_checkpoint = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            self.assertEqual(failed_checkpoint["status"], "COMPLETED")
            self.assertEqual(failed_checkpoint["resume_count"], 0)
            self.assertGreater(
                len(first_count_path.read_text(encoding="utf-8").splitlines()),
                0,
            )
            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(
                    json.loads(checkpoint_path.read_text(encoding="utf-8"))["status"],
                    "COMPLETED",
                )

            environment.pop("SERVO_TEST_FAIL_OUTPUT_REPLACE")
            environment["SERVO_TEST_SIMULATION_COUNT_PATH"] = str(retry_count_path)
            recovered = subprocess.run(
                command, cwd=str(module_dir), env=environment,
                capture_output=True, text=True, timeout=180,
            )
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            self.assertTrue(output_path.is_file())
            self.assertNotEqual(output_path.read_bytes(), previous_output)
            result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertTrue(result["checkpointing"]["resumed_existing_checkpoint"])
            self.assertEqual(result["checkpointing"]["resume_count"], 1)
            self.assertEqual(result["checkpointing"]["status"], "COMPLETED")
            self.assertFalse(
                retry_count_path.exists(),
                "retry must publish output from the completed cache without new simulations",
            )
            completed_checkpoint = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            self.assertEqual(completed_checkpoint["status"], "COMPLETED")
            self.assertEqual(completed_checkpoint["resume_count"], 1)

    def test_killed_cli_releases_lock_and_resumes_last_durable_checkpoint(self):
        if bootstrap_precision.fcntl is None or not sys.platform.startswith("linux"):
            self.skipTest("requires Linux POSIX flock and SIGKILL")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))
        case["bootstrap_replicate_schedule"] = [40, 42]
        case["minimum_bootstrap_replicates"] = 42
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            lock_path = Path(str(checkpoint_path) + ".lock")
            killed_output = root / "killed-result.json"
            recovered_output = root / "recovered-result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")
            environment = dict(os.environ)
            pythonpath = environment.get("PYTHONPATH", "")
            environment["PYTHONPATH"] = str(module_dir) + (os.pathsep + pythonpath if pythonpath else "")
            command = [
                sys.executable, str(tool_path), str(input_path),
                "--checkpoint", str(checkpoint_path),
                "--checkpoint-every-replicates", "1",
            ]
            owner = subprocess.Popen(
                command + ["--output", str(killed_output)],
                cwd=str(module_dir), env=environment,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            killed = False
            try:
                deadline = time.monotonic() + 60
                durable_attempts = 0
                while time.monotonic() < deadline:
                    if owner.poll() is not None:
                        stdout, stderr = owner.communicate(timeout=5)
                        self.fail(
                            "CLI owner exited before a durable attempt was checkpointed; "
                            f"returncode={owner.returncode}, stdout={stdout}, stderr={stderr}"
                        )
                    try:
                        metadata = json.loads(lock_path.read_text(encoding="utf-8"))
                        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
                        durable_attempts = sum(
                            len(state.get("attempt_records", []))
                            for state in checkpoint.get("replicate_cache", {}).values()
                            if isinstance(state, dict)
                        )
                        if metadata.get("pid") == owner.pid and checkpoint.get("status") == "IN_PROGRESS" and durable_attempts > 0:
                            break
                    except (OSError, json.JSONDecodeError):
                        pass
                    time.sleep(0.01)
                self.assertGreater(durable_attempts, 0, "owner did not persist any Bootstrap attempts before deadline")
                checkpoint_before_kill = json.loads(checkpoint_path.read_text(encoding="utf-8"))
                pre_kill_durable_attempts = sum(
                    len(state.get("attempt_records", []))
                    for state in checkpoint_before_kill.get("replicate_cache", {}).values()
                    if isinstance(state, dict)
                )
                self.assertGreater(pre_kill_durable_attempts, 0)
                os.kill(owner.pid, signal.SIGKILL)
                killed = True
                owner_stdout, owner_stderr = owner.communicate(timeout=10)
                self.assertEqual(owner.returncode, -signal.SIGKILL)
                self.assertFalse(killed_output.exists())
                interrupted_bytes = checkpoint_path.read_bytes()
                interrupted = json.loads(interrupted_bytes.decode("utf-8"))
                self.assertEqual(interrupted["status"], "IN_PROGRESS")
                interrupted_durable_attempts = sum(
                    len(state.get("attempt_records", []))
                    for state in interrupted.get("replicate_cache", {}).values()
                    if isinstance(state, dict)
                )
                # The owner may finish another atomic checkpoint publication
                # between our pre-kill snapshot and SIGKILL. Only require that
                # the post-exit durable state does not regress; exact equality
                # with the earlier observation is a scheduling race.
                self.assertGreaterEqual(
                    interrupted_durable_attempts, pre_kill_durable_attempts
                )
                with _checkpoint_lock(checkpoint_path, case):
                    self.assertTrue(lock_path.exists())
                    self.assertEqual(checkpoint_path.read_bytes(), interrupted_bytes)
                resumed = subprocess.run(
                    command + ["--output", str(recovered_output)],
                    cwd=str(module_dir), env=environment, capture_output=True,
                    text=True, timeout=180,
                )
                self.assertEqual(resumed.returncode, 0, resumed.stderr)
                result = json.loads(recovered_output.read_text(encoding="utf-8"))
                self.assertTrue(result["checkpointing"]["resumed_existing_checkpoint"])
                self.assertEqual(result["checkpointing"]["resume_count"], 1)
                self.assertEqual(result["checkpointing"]["status"], "COMPLETED")
                completed = json.loads(checkpoint_path.read_text(encoding="utf-8"))
                self.assertEqual(completed["status"], "COMPLETED")
                self.assertEqual(completed["resume_count"], 1)
                baseline = bootstrap_precision.assess_bootstrap_profile_precision(case, {})
                stable_fields = {
                    "run_id", "bootstrap_replicates_requested", "random_seed",
                    "confidence_level", "confidence_set_component_count",
                    "confidence_set_components", "profile_points_evaluated",
                    "profile_point_budget_exhausted", "endpoint_precision_quality_passed",
                    "endpoint_precision_quality_reasons", "endpoint_precision_diagnostics",
                }
                resumed_records = [{k: v for k, v in item.items() if k in stable_fields} for item in result["configuration_results"]]
                baseline_records = [{k: v for k, v in item.items() if k in stable_fields} for item in baseline["configuration_results"]]
                self.assertEqual(resumed_records, baseline_records)
            finally:
                if owner.poll() is None:
                    owner.kill()
                    owner.communicate(timeout=10)

    def test_checkpoint_lock_schema_declares_diagnostic_owner_fields(self):
        schema_path = (
            Path(__file__).resolve().parents[1]
            / "schemas"
            / "servo-motor-thermal-profile-bootstrap-lock-v1.schema.json"
        )
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        self.assertEqual(schema["type"], "object")
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(
            schema["required"],
            [
                "format",
                "format_version",
                "pid",
                "hostname",
                "started_at_utc",
                "run_definition_sha256",
            ],
        )
        properties = schema["properties"]
        self.assertEqual(
            properties["format"]["const"],
            "robot-servo-bootstrap-checkpoint-lock",
        )
        self.assertEqual(properties["format_version"]["const"], 1)
        self.assertEqual(properties["pid"]["type"], "integer")
        self.assertEqual(properties["pid"]["minimum"], 1)
        self.assertEqual(properties["hostname"]["type"], "string")
        self.assertEqual(properties["hostname"]["minLength"], 1)
        self.assertEqual(properties["started_at_utc"]["type"], "string")
        self.assertEqual(properties["started_at_utc"]["format"], "date-time")
        self.assertEqual(properties["run_definition_sha256"]["type"], "string")
        self.assertEqual(
            properties["run_definition_sha256"]["pattern"], "^[0-9a-f]{64}$"
        )


    def test_output_guard_rejects_checkpoint_same_path_and_symlink_aliases(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint = root / "checkpoint.json"
            with self.assertRaisesRegex(ValueError, "must not refer"):
                _validate_cli_checkpoint_output_paths(checkpoint, checkpoint)

            checkpoint.write_bytes(b"checkpoint sentinel\n")
            symlink_alias = root / "output-symlink.json"
            os.symlink(checkpoint.name, symlink_alias)
            with self.assertRaisesRegex(ValueError, "symlink/hard-link aliases"):
                _validate_cli_checkpoint_output_paths(checkpoint, symlink_alias)
            self.assertEqual(checkpoint.read_bytes(), b"checkpoint sentinel\n")
            self.assertTrue(symlink_alias.is_symlink())

    def test_output_guard_rejects_checkpoint_and_lock_hardlink_aliases(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint = root / "checkpoint.json"
            checkpoint.write_bytes(b"checkpoint sentinel\n")
            checkpoint_hardlink = root / "checkpoint-hardlink.json"
            os.link(checkpoint, checkpoint_hardlink)
            with self.assertRaisesRegex(ValueError, "checkpoint file"):
                _validate_cli_checkpoint_output_paths(
                    checkpoint, checkpoint_hardlink
                )
            self.assertTrue(os.path.samefile(checkpoint, checkpoint_hardlink))
            self.assertEqual(checkpoint.read_bytes(), b"checkpoint sentinel\n")

            lock_path = Path(str(checkpoint) + ".lock")
            lock_path.write_bytes(b"lock sentinel\n")
            lock_hardlink = root / "lock-hardlink.json"
            os.link(lock_path, lock_hardlink)
            with self.assertRaisesRegex(ValueError, "lock sidecar"):
                _validate_cli_checkpoint_output_paths(checkpoint, lock_hardlink)
            self.assertTrue(os.path.samefile(lock_path, lock_hardlink))
            self.assertEqual(lock_path.read_bytes(), b"lock sentinel\n")

    def test_cli_rejects_output_checkpoint_or_lock_alias_before_lock_or_mutation(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")
            environment = dict(os.environ)
            pythonpath = environment.get("PYTHONPATH", "")
            environment["PYTHONPATH"] = str(module_dir) + (
                os.pathsep + pythonpath if pythonpath else ""
            )
            checkpoint_path = root / "checkpoint.json"
            lock_path = Path(str(checkpoint_path) + ".lock")
            command = [
                sys.executable, str(tool_path), str(input_path),
                "--checkpoint", str(checkpoint_path),
                "--checkpoint-every-replicates", "1",
            ]

            same_path = subprocess.run(
                command + ["--output", str(checkpoint_path)],
                cwd=str(module_dir), env=environment, capture_output=True,
                text=True, timeout=30,
            )
            self.assertNotEqual(same_path.returncode, 0)
            self.assertIn("must not refer to the checkpoint file", same_path.stderr)
            self.assertFalse(checkpoint_path.exists())
            self.assertFalse(lock_path.exists())

            lock_sentinel = b"protected lock sidecar bytes\n"
            lock_path.write_bytes(lock_sentinel)
            sidecar_output = subprocess.run(
                command + ["--output", str(lock_path)],
                cwd=str(module_dir), env=environment, capture_output=True,
                text=True, timeout=30,
            )
            self.assertNotEqual(sidecar_output.returncode, 0)
            self.assertIn("lock sidecar", sidecar_output.stderr)
            self.assertFalse(checkpoint_path.exists())
            self.assertEqual(lock_path.read_bytes(), lock_sentinel)

    def test_sigkill_after_completed_checkpoint_before_output_publish_recovers(self):
        if bootstrap_precision.fcntl is None or not sys.platform.startswith("linux"):
            self.skipTest("requires Linux POSIX flock and SIGKILL")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            lock_path = Path(str(checkpoint_path) + ".lock")
            output_path = root / "result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")
            environment = dict(os.environ)
            pythonpath = environment.get("PYTHONPATH", "")
            environment["PYTHONPATH"] = str(module_dir) + (
                os.pathsep + pythonpath if pythonpath else ""
            )
            wrapper = (
                "import sys, time\n"
                "import servo_motor_thermal_profile_bootstrap_precision as cli\n"
                "def gate_before_publish(path, rendered):\n"
                "    print('OUTPUT_PUBLISH_GATE_REACHED', flush=True)\n"
                "    while True:\n"
                "        time.sleep(1)\n"
                "cli._write_output_atomic = gate_before_publish\n"
                "sys.argv = ['servo_motor_thermal_profile_bootstrap_precision.py'] + sys.argv[1:]\n"
                "raise SystemExit(cli.main())\n"
            )
            owner_args = [
                sys.executable, "-c", wrapper,
                str(input_path),
                "--checkpoint", str(checkpoint_path),
                "--checkpoint-every-replicates", "1",
                "--output", str(output_path),
            ]
            owner = subprocess.Popen(
                owner_args, cwd=str(module_dir), env=environment,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, bufsize=1,
            )
            try:
                ready, _, _ = select.select([owner.stdout], [], [], 90)
                self.assertTrue(
                    ready,
                    "CLI did not reach the result-publication gate; "
                    f"returncode={owner.poll()}",
                )
                marker = owner.stdout.readline().strip()
                self.assertEqual(marker, "OUTPUT_PUBLISH_GATE_REACHED")
                self.assertIsNone(owner.poll())
                self.assertFalse(output_path.exists())

                checkpoint_before_kill = checkpoint_path.read_bytes()
                checkpoint = json.loads(checkpoint_before_kill.decode("utf-8"))
                lock_metadata = json.loads(lock_path.read_text(encoding="utf-8"))
                self.assertEqual(checkpoint["status"], "COMPLETED")
                self.assertEqual(lock_metadata["pid"], owner.pid)

                os.kill(owner.pid, signal.SIGKILL)
                owner_stdout, owner_stderr = owner.communicate(timeout=15)
                self.assertEqual(owner.returncode, -signal.SIGKILL)
                self.assertEqual(checkpoint_path.read_bytes(), checkpoint_before_kill)
                self.assertFalse(output_path.exists())

                with _checkpoint_lock(checkpoint_path, case):
                    self.assertTrue(lock_path.exists())

                resumed = subprocess.run(
                    [
                        sys.executable, str(tool_path), str(input_path),
                        "--checkpoint", str(checkpoint_path),
                        "--checkpoint-every-replicates", "1",
                        "--output", str(output_path),
                    ],
                    cwd=str(module_dir), env=environment, capture_output=True,
                    text=True, timeout=180,
                )
                self.assertEqual(resumed.returncode, 0, resumed.stderr)
                result = json.loads(output_path.read_text(encoding="utf-8"))
                self.assertTrue(result["checkpointing"]["resumed_existing_checkpoint"])
                self.assertEqual(result["checkpointing"]["resume_count"], 1)
                self.assertEqual(result["checkpointing"]["status"], "COMPLETED")
                completed = json.loads(checkpoint_path.read_text(encoding="utf-8"))
                self.assertEqual(completed["status"], "COMPLETED")
                self.assertEqual(completed["resume_count"], 1)
            finally:
                if owner.poll() is None:
                    owner.kill()
                    owner.communicate(timeout=15)


    def test_cli_stdout_broken_pipe_releases_lock_and_completed_checkpoint_can_retry(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock is unavailable")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            lock_path = Path(str(checkpoint_path) + ".lock")
            output_path = root / "recovered-result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")
            environment = dict(os.environ)
            pythonpath = environment.get("PYTHONPATH", "")
            environment["PYTHONPATH"] = str(module_dir) + (
                os.pathsep + pythonpath if pythonpath else ""
            )
            wrapper = (
                "import builtins, sys\n"
                "import servo_motor_thermal_profile_bootstrap_precision as cli\n"
                "def broken_stdout(*args, **kwargs):\n"
                "    raise BrokenPipeError('injected stdout BrokenPipeError')\n"
                "builtins.print = broken_stdout\n"
                "sys.argv = ['servo_motor_thermal_profile_bootstrap_precision.py'] + sys.argv[1:]\n"
                "raise SystemExit(cli.main())\n"
            )
            failed = subprocess.run(
                [
                    sys.executable, "-c", wrapper,
                    str(input_path),
                    "--checkpoint", str(checkpoint_path),
                    "--checkpoint-every-replicates", "1",
                ],
                cwd=str(module_dir), env=environment, capture_output=True,
                text=True, timeout=180,
            )
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn("injected stdout BrokenPipeError", failed.stderr)
            self.assertTrue(checkpoint_path.is_file())
            completed = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(completed["status"], "COMPLETED")
            self.assertEqual(completed["resume_count"], 0)
            self.assertFalse(output_path.exists())
            with _checkpoint_lock(checkpoint_path, case):
                self.assertTrue(lock_path.exists())

            recovered = subprocess.run(
                [
                    sys.executable, str(tool_path), str(input_path),
                    "--checkpoint", str(checkpoint_path),
                    "--checkpoint-every-replicates", "1",
                    "--output", str(output_path),
                ],
                cwd=str(module_dir), env=environment, capture_output=True,
                text=True, timeout=180,
            )
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertTrue(result["checkpointing"]["resumed_existing_checkpoint"])
            self.assertEqual(result["checkpointing"]["resume_count"], 1)
            self.assertEqual(result["checkpointing"]["status"], "COMPLETED")
            final_checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(final_checkpoint["status"], "COMPLETED")
            self.assertEqual(final_checkpoint["resume_count"], 1)


    def test_macos_fullfsync_file_failure_preserves_previous_checkpoint_and_releases_lock(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock/fcntl is unavailable")
        case = {
            "operation": "bootstrap_profile_precision_assessment",
            "case_id": "SYN-CHECKPOINT-FULLFSYNC-FILE-FAILURE",
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [101, 202],
            "endpoint_stability_tolerance": 0.01,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            checkpoint, _ = _load_or_create_checkpoint(path, case)
            _save_checkpoint_atomic(path, checkpoint)
            previous_bytes = path.read_bytes()

            def fail_file_sync(fd, command, *args):
                self.assertEqual(command, 0x33)
                self.assertFalse(stat.S_ISDIR(os.fstat(fd).st_mode))
                raise OSError(errno.EIO, "injected F_FULLFSYNC file failure")

            with patch.object(bootstrap_precision.sys, "platform", "darwin"), patch.object(
                bootstrap_precision.fcntl, "F_FULLFSYNC", 0x33, create=True
            ), patch.object(
                bootstrap_precision.fcntl, "fcntl", side_effect=fail_file_sync
            ):
                with self.assertRaisesRegex(OSError, "injected F_FULLFSYNC file failure"):
                    with _checkpoint_lock(path, case):
                        loaded, _ = _load_or_create_checkpoint(path, case)
                        _save_checkpoint_atomic(path, loaded, "macos-fullfsync")

            self.assertEqual(path.read_bytes(), previous_bytes)
            self.assertEqual(list(Path(directory).glob(".checkpoint.json.*.tmp")), [])
            with _checkpoint_lock(path, case):
                loaded, resumed = _load_or_create_checkpoint(path, case)
                self.assertTrue(resumed)
                self.assertEqual(loaded["durability_policy"]["requested_mode"], "os-fsync")

            # Once the injected failure is removed, the same checkpoint can be
            # saved under the stronger policy and the lock remains usable.
            with patch.object(bootstrap_precision.sys, "platform", "darwin"), patch.object(
                bootstrap_precision.fcntl, "F_FULLFSYNC", 0x33, create=True
            ), patch.object(bootstrap_precision.fcntl, "fcntl", return_value=0):
                with _checkpoint_lock(path, case):
                    loaded, _ = _load_or_create_checkpoint(path, case)
                    _save_checkpoint_atomic(path, loaded, "macos-fullfsync")
            restored, resumed = _load_or_create_checkpoint(path, case)
            self.assertTrue(resumed)
            self.assertEqual(
                restored["durability_policy"]["requested_mode"], "macos-fullfsync"
            )

    def test_macos_fullfsync_parent_directory_failure_reports_visible_checkpoint_and_recovers(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock/fcntl is unavailable")
        case = {
            "operation": "bootstrap_profile_precision_assessment",
            "case_id": "SYN-CHECKPOINT-FULLFSYNC-DIRECTORY-FAILURE",
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [101, 202],
            "endpoint_stability_tolerance": 0.01,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            checkpoint, _ = _load_or_create_checkpoint(path, case)
            _save_checkpoint_atomic(path, checkpoint)
            previous_bytes = path.read_bytes()
            calls = {"count": 0}

            def fail_parent_directory_sync(fd, command, *args):
                calls["count"] += 1
                self.assertEqual(command, 0x33)
                if calls["count"] == 1:
                    self.assertFalse(stat.S_ISDIR(os.fstat(fd).st_mode))
                    return 0
                if calls["count"] == 2:
                    self.assertTrue(stat.S_ISDIR(os.fstat(fd).st_mode))
                    raise OSError(
                        errno.EIO, "injected F_FULLFSYNC parent directory failure"
                    )
                self.fail("unexpected extra F_FULLFSYNC call")

            with patch.object(bootstrap_precision.sys, "platform", "darwin"), patch.object(
                bootstrap_precision.fcntl, "F_FULLFSYNC", 0x33, create=True
            ), patch.object(
                bootstrap_precision.fcntl, "fcntl",
                side_effect=fail_parent_directory_sync,
            ):
                with self.assertRaisesRegex(
                    OSError, "injected F_FULLFSYNC parent directory failure"
                ):
                    with _checkpoint_lock(path, case):
                        loaded, _ = _load_or_create_checkpoint(path, case)
                        loaded["status"] = "IN_PROGRESS"
                        _save_checkpoint_atomic(path, loaded, "macos-fullfsync")

            self.assertEqual(calls["count"], 2)
            self.assertNotEqual(path.read_bytes(), previous_bytes)
            visible = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(visible["status"], "IN_PROGRESS")
            self.assertEqual(
                visible["durability_policy"]["requested_mode"], "macos-fullfsync"
            )
            self.assertEqual(list(Path(directory).glob(".checkpoint.json.*.tmp")), [])

            # The failed directory flush is a visible replace, not a rollback.
            # A new lock owner can validate and retry the visible checkpoint.
            with _checkpoint_lock(path, case):
                loaded, resumed = _load_or_create_checkpoint(path, case)
                self.assertTrue(resumed)
                self.assertEqual(loaded["status"], "IN_PROGRESS")
                with patch.object(bootstrap_precision.sys, "platform", "darwin"), patch.object(
                    bootstrap_precision.fcntl, "F_FULLFSYNC", 0x33, create=True
                ), patch.object(bootstrap_precision.fcntl, "fcntl", return_value=0):
                    _save_checkpoint_atomic(path, loaded, "macos-fullfsync")

            recovered, resumed = _load_or_create_checkpoint(path, case)
            self.assertTrue(resumed)
            self.assertEqual(recovered["status"], "IN_PROGRESS")
            self.assertEqual(
                recovered["durability_policy"]["requested_mode"], "macos-fullfsync"
            )


    def test_macos_fullfsync_unsupported_file_errors_fail_closed_without_fsync_fallback(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("fcntl is unavailable")
        unsupported_errors = sorted({errno.EINVAL, errno.ENOTSUP})
        for error_code in unsupported_errors:
            with self.subTest(error_code=error_code):
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "checkpoint.json"
                    _save_checkpoint_atomic(path, {"status": "OLD"}, "os-fsync")
                    previous_bytes = path.read_bytes()
                    calls = []

                    def reject_unsupported_file_sync(fd, command, *args):
                        self.assertEqual(command, 0x33)
                        self.assertFalse(stat.S_ISDIR(os.fstat(fd).st_mode))
                        calls.append(fd)
                        raise OSError(
                            error_code,
                            "injected unsupported F_FULLFSYNC file operation",
                        )

                    with patch.object(
                        bootstrap_precision.sys, "platform", "darwin"
                    ), patch.object(
                        bootstrap_precision.fcntl, "F_FULLFSYNC", 0x33, create=True
                    ), patch.object(
                        bootstrap_precision.fcntl,
                        "fcntl",
                        side_effect=reject_unsupported_file_sync,
                    ), patch.object(
                        bootstrap_precision.os, "fsync"
                    ) as fsync_mock:
                        with self.assertRaises(OSError) as caught:
                            _save_checkpoint_atomic(
                                path,
                                {"status": "NEW"},
                                "macos-fullfsync",
                            )
                        self.assertEqual(caught.exception.errno, error_code)
                        fsync_mock.assert_not_called()

                    self.assertEqual(len(calls), 1)
                    self.assertEqual(path.read_bytes(), previous_bytes)
                    self.assertEqual(list(Path(directory).glob(".*.tmp")), [])

    def test_macos_fullfsync_unsupported_parent_directory_error_is_visible_without_fallback(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("fcntl is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            _save_checkpoint_atomic(path, {"status": "OLD"}, "os-fsync")
            calls = []

            def reject_unsupported_directory_sync(fd, command, *args):
                self.assertEqual(command, 0x33)
                calls.append(stat.S_ISDIR(os.fstat(fd).st_mode))
                if len(calls) == 1:
                    self.assertFalse(calls[-1])
                    return 0
                self.assertEqual(len(calls), 2)
                self.assertTrue(calls[-1])
                raise OSError(
                    errno.ENOTSUP,
                    "injected unsupported F_FULLFSYNC directory operation",
                )

            with patch.object(
                bootstrap_precision.sys, "platform", "darwin"
            ), patch.object(
                bootstrap_precision.fcntl, "F_FULLFSYNC", 0x33, create=True
            ), patch.object(
                bootstrap_precision.fcntl,
                "fcntl",
                side_effect=reject_unsupported_directory_sync,
            ), patch.object(
                bootstrap_precision.os, "fsync"
            ) as fsync_mock:
                with self.assertRaises(OSError) as caught:
                    _save_checkpoint_atomic(
                        path,
                        {"status": "VISIBLE_AFTER_REPLACE"},
                        "macos-fullfsync",
                    )
                self.assertEqual(caught.exception.errno, errno.ENOTSUP)
                fsync_mock.assert_not_called()

            self.assertEqual(calls, [False, True])
            visible = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(visible["status"], "VISIBLE_AFTER_REPLACE")
            self.assertEqual(
                visible["durability_policy"]["requested_mode"],
                "macos-fullfsync",
            )
            self.assertEqual(list(Path(directory).glob(".*.tmp")), [])

            # The failed directory flush is not a rollback. Once the injected
            # unsupported result is removed, the visible checkpoint can be
            # saved again with the explicitly requested policy.
            with patch.object(
                bootstrap_precision.sys, "platform", "darwin"
            ), patch.object(
                bootstrap_precision.fcntl, "F_FULLFSYNC", 0x33, create=True
            ), patch.object(
                bootstrap_precision.fcntl, "fcntl", return_value=0
            ):
                _save_checkpoint_atomic(path, visible, "macos-fullfsync")

            recovered = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(recovered["status"], "VISIBLE_AFTER_REPLACE")
            self.assertEqual(
                recovered["durability_policy"]["requested_mode"],
                "macos-fullfsync",
            )


    def test_macos_fullfsync_unsupported_parent_directory_error_releases_checkpoint_lock_and_allows_retry(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock/fcntl is unavailable")
        case = {
            "operation": "bootstrap_profile_precision_assessment",
            "case_id": "SYN-CHECKPOINT-FULLFSYNC-UNSUPPORTED-DIRECTORY-LOCK-RECOVERY",
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [101, 202],
            "endpoint_stability_tolerance": 0.01,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            lock_path = Path(str(path) + ".lock")
            checkpoint, _ = _load_or_create_checkpoint(path, case)
            _save_checkpoint_atomic(path, checkpoint, "os-fsync")
            calls = []

            def reject_unsupported_directory_sync(fd, command, *args):
                self.assertEqual(command, 0x33)
                is_directory = stat.S_ISDIR(os.fstat(fd).st_mode)
                calls.append(is_directory)
                if len(calls) == 1:
                    self.assertFalse(is_directory)
                    return 0
                self.assertEqual(len(calls), 2)
                self.assertTrue(is_directory)
                raise OSError(
                    errno.ENOTSUP,
                    "injected unsupported F_FULLFSYNC directory operation",
                )

            with patch.object(
                bootstrap_precision.sys, "platform", "darwin"
            ), patch.object(
                bootstrap_precision.fcntl, "F_FULLFSYNC", 0x33, create=True
            ), patch.object(
                bootstrap_precision.fcntl,
                "fcntl",
                side_effect=reject_unsupported_directory_sync,
            ):
                with self.assertRaises(OSError) as caught:
                    with _checkpoint_lock(path, case):
                        loaded, resumed = _load_or_create_checkpoint(path, case)
                        self.assertTrue(resumed)
                        loaded["status"] = "IN_PROGRESS"
                        with patch.object(bootstrap_precision.os, "fsync") as fsync_mock:
                            try:
                                _save_checkpoint_atomic(
                                    path, loaded, "macos-fullfsync"
                                )
                            finally:
                                fsync_mock.assert_not_called()
                self.assertEqual(caught.exception.errno, errno.ENOTSUP)

            self.assertEqual(calls, [False, True])
            self.assertTrue(lock_path.exists(), "sidecar is persistent after unlock")
            visible = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(visible["status"], "IN_PROGRESS")
            self.assertEqual(
                visible["durability_policy"]["requested_mode"],
                "macos-fullfsync",
            )
            self.assertEqual(list(Path(directory).glob(".checkpoint.json.*.tmp")), [])

            # The failed critical section must release flock even though the
            # directory entry is visible but its requested durability is unknown.
            with _checkpoint_lock(path, case):
                recovered, resumed = _load_or_create_checkpoint(path, case)
                self.assertTrue(resumed)
                self.assertEqual(recovered["status"], "IN_PROGRESS")
                with patch.object(
                    bootstrap_precision.sys, "platform", "darwin"
                ), patch.object(
                    bootstrap_precision.fcntl, "F_FULLFSYNC", 0x33, create=True
                ), patch.object(
                    bootstrap_precision.fcntl, "fcntl", return_value=0
                ):
                    _save_checkpoint_atomic(
                        path, recovered, "macos-fullfsync"
                    )

            final_checkpoint = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(final_checkpoint["status"], "IN_PROGRESS")
            self.assertEqual(
                final_checkpoint["durability_policy"]["requested_mode"],
                "macos-fullfsync",
            )


    def test_cli_macos_fullfsync_unsupported_parent_directory_error_releases_lock_and_resumes_completed_checkpoint(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX flock/fcntl is unavailable")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inject_dir = root / "fullfsync-injection"
            inject_dir.mkdir()
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            output_path = root / "result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            # The child process simulates the opt-in macOS F_FULLFSYNC API on
            # every host. It succeeds for file descriptors and non-final
            # checkpoint snapshots, then injects ENOTSUP only after the
            # COMPLETED checkpoint has been atomically replaced.
            sitecustomize = """import errno
import fcntl
import json
import os
import stat
import sys

sys.platform = "darwin"
fcntl.F_FULLFSYNC = 0x33
_real_fcntl = fcntl.fcntl

def _inject_fullfsync_directory_enotsup(fd, command, *args):
    if command == fcntl.F_FULLFSYNC:
        if os.environ.get("SERVO_TEST_FAIL_COMPLETED_CHECKPOINT_FULLFSYNC_DIR") == "1":
            try:
                is_directory = stat.S_ISDIR(os.fstat(fd).st_mode)
            except OSError:
                is_directory = False
            if is_directory:
                checkpoint_path = os.environ.get("SERVO_TEST_CHECKPOINT_PATH")
                try:
                    with open(checkpoint_path, encoding="utf-8") as stream:
                        checkpoint = json.load(stream)
                except (OSError, ValueError, TypeError):
                    checkpoint = {}
                if checkpoint.get("status") == "COMPLETED":
                    raise OSError(
                        errno.ENOTSUP,
                        "injected unsupported F_FULLFSYNC parent directory operation",
                    )
        return 0
    return _real_fcntl(fd, command, *args)

fcntl.fcntl = _inject_fullfsync_directory_enotsup
"""
            (inject_dir / "sitecustomize.py").write_text(
                sitecustomize, encoding="utf-8"
            )

            environment = dict(os.environ)
            existing_pythonpath = environment.get("PYTHONPATH", "")
            environment["PYTHONPATH"] = (
                str(inject_dir) + os.pathsep + str(module_dir)
                + (os.pathsep + existing_pythonpath if existing_pythonpath else "")
            )
            environment["SERVO_TEST_FAIL_COMPLETED_CHECKPOINT_FULLFSYNC_DIR"] = "1"
            environment["SERVO_TEST_CHECKPOINT_PATH"] = str(checkpoint_path)
            command = [
                sys.executable,
                str(tool_path),
                str(input_path),
                "--checkpoint",
                str(checkpoint_path),
                "--checkpoint-every-replicates",
                "1",
                "--checkpoint-durability",
                "macos-fullfsync",
                "--output",
                str(output_path),
            ]

            failed = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn(
                "injected unsupported F_FULLFSYNC parent directory operation",
                failed.stderr,
            )
            self.assertTrue(checkpoint_path.is_file())
            self.assertFalse(output_path.exists())

            visible_bytes = checkpoint_path.read_bytes()
            visible = json.loads(visible_bytes.decode("utf-8"))
            self.assertEqual(visible["status"], "COMPLETED")
            self.assertEqual(
                visible["durability_policy"]["requested_mode"],
                "macos-fullfsync",
            )
            self.assertEqual(list(root.glob(".checkpoint.json.*.tmp")), [])

            # A failed CLI invocation must leave the persistent sidecar
            # available while releasing its kernel flock for the next owner.
            with _checkpoint_lock(checkpoint_path, case):
                resumed, was_resumed = _load_or_create_checkpoint(
                    checkpoint_path, case
                )
                self.assertTrue(was_resumed)
                # Loading a completed checkpoint transitions the in-memory
                # resume state to IN_PROGRESS; the durable file stays COMPLETED.
                self.assertEqual(resumed["status"], "IN_PROGRESS")
                self.assertEqual(checkpoint_path.read_bytes(), visible_bytes)

            # Keep the same durability request, remove only the injected
            # unsupported result, and let the normal CLI publish its output.
            environment.pop("SERVO_TEST_FAIL_COMPLETED_CHECKPOINT_FULLFSYNC_DIR")
            recovered = subprocess.run(
                command,
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            result = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertTrue(result["checkpointing"]["resumed_existing_checkpoint"])
            self.assertEqual(result["checkpointing"]["resume_count"], 1)
            self.assertEqual(result["checkpointing"]["status"], "COMPLETED")

            final_checkpoint = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            self.assertEqual(final_checkpoint["status"], "COMPLETED")
            self.assertEqual(final_checkpoint["resume_count"], 1)
            self.assertEqual(
                final_checkpoint["durability_policy"]["requested_mode"],
                "macos-fullfsync",
            )



    def test_checkpoint_durability_resume_inherits_persisted_policy_and_allows_explicit_override(self):
        checkpoint = {
            "durability_policy": {
                "policy_version": 1,
                "requested_mode": "macos-fullfsync",
                "platform": "darwin",
                "file_sync_api": "fcntl.F_FULLFSYNC",
                "parent_directory_sync_api": "fcntl.F_FULLFSYNC",
            }
        }
        with patch.object(
            bootstrap_precision.sys, "platform", "darwin"
        ), patch.object(
            bootstrap_precision.fcntl, "F_FULLFSYNC", 0x33, create=True
        ):
            self.assertEqual(
                bootstrap_precision._resolve_checkpoint_durability_mode(
                    None, checkpoint
                ),
                "macos-fullfsync",
            )
            self.assertEqual(
                bootstrap_precision._resolve_checkpoint_durability_mode(
                    "os-fsync", checkpoint
                ),
                "os-fsync",
            )

        legacy_checkpoint = {"status": "IN_PROGRESS"}
        self.assertEqual(
            bootstrap_precision._resolve_checkpoint_durability_mode(
                None, legacy_checkpoint
            ),
            "os-fsync",
        )
        with self.assertRaisesRegex(
            ValueError, "durability policy metadata"
        ):
            bootstrap_precision._resolve_checkpoint_durability_mode(
                None,
                {
                    "durability_policy": {
                        "policy_version": 2,
                        "requested_mode": "macos-fullfsync",
                        "platform": "darwin",
                        "file_sync_api": "fcntl.F_FULLFSYNC",
                        "parent_directory_sync_api": "fcntl.F_FULLFSYNC",
                    }
                },
            )

    def test_cli_resume_inherits_persisted_macos_fullfsync_when_option_is_omitted(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX fcntl is unavailable")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inject_dir = root / "fullfsync-trace"
            inject_dir.mkdir()
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            first_output_path = root / "first-result.json"
            resumed_output_path = root / "resumed-result.json"
            trace_path = root / "fullfsync-calls.txt"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            sitecustomize = """import fcntl
import os
import stat
import sys

sys.platform = "darwin"
fcntl.F_FULLFSYNC = 0x33
_real_fcntl = fcntl.fcntl

def _record_fullfsync(fd, command, *args):
    if command == fcntl.F_FULLFSYNC:
        trace_path = os.environ["SERVO_TEST_FULLFSYNC_TRACE_PATH"]
        kind = "directory" if stat.S_ISDIR(os.fstat(fd).st_mode) else "file"
        with open(trace_path, "a", encoding="utf-8") as stream:
            stream.write(kind + "\\n")
        return 0
    return _real_fcntl(fd, command, *args)

fcntl.fcntl = _record_fullfsync
"""
            (inject_dir / "sitecustomize.py").write_text(
                sitecustomize, encoding="utf-8"
            )

            environment = dict(os.environ)
            existing_pythonpath = environment.get("PYTHONPATH", "")
            environment["PYTHONPATH"] = (
                str(inject_dir) + os.pathsep + str(module_dir)
                + (os.pathsep + existing_pythonpath if existing_pythonpath else "")
            )
            environment["SERVO_TEST_FULLFSYNC_TRACE_PATH"] = str(trace_path)
            base_command = [
                sys.executable,
                str(tool_path),
                str(input_path),
                "--checkpoint",
                str(checkpoint_path),
            ]

            first = subprocess.run(
                base_command + [
                    "--checkpoint-durability", "macos-fullfsync",
                    "--output", str(first_output_path),
                ],
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(first.returncode, 0, first.stderr)
            first_result = json.loads(first_output_path.read_text(encoding="utf-8"))
            self.assertEqual(
                first_result["checkpointing"]["durability_policy"]["requested_mode"],
                "macos-fullfsync",
            )

            trace_path.write_text("", encoding="utf-8")
            resumed = subprocess.run(
                base_command + ["--output", str(resumed_output_path)],
                cwd=str(module_dir),
                env=environment,
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(resumed.returncode, 0, resumed.stderr)
            resumed_result = json.loads(
                resumed_output_path.read_text(encoding="utf-8")
            )
            self.assertTrue(resumed_result["checkpointing"]["resumed_existing_checkpoint"])
            self.assertEqual(resumed_result["checkpointing"]["resume_count"], 1)
            self.assertEqual(
                resumed_result["checkpointing"]["durability_policy"]["requested_mode"],
                "macos-fullfsync",
            )

            resumed_calls = trace_path.read_text(encoding="utf-8").splitlines()
            self.assertIn("file", resumed_calls)
            self.assertIn("directory", resumed_calls)
            persisted = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(
                persisted["durability_policy"]["requested_mode"],
                "macos-fullfsync",
            )


    def test_checkpoint_durability_resolution_fails_closed_for_unsupported_runtime_and_unknown_policy(self):
        checkpoint = {
            "durability_policy": {
                "policy_version": 1,
                "requested_mode": "macos-fullfsync",
                "platform": "darwin",
                "file_sync_api": "fcntl.F_FULLFSYNC",
                "parent_directory_sync_api": "fcntl.F_FULLFSYNC",
            }
        }
        with patch.object(bootstrap_precision.sys, "platform", "linux"):
            with self.assertRaisesRegex(
                ValueError, "only available on macOS"
            ):
                bootstrap_precision._resolve_checkpoint_durability_mode(
                    None, checkpoint
                )
            self.assertEqual(
                bootstrap_precision._resolve_checkpoint_durability_mode(
                    "os-fsync", checkpoint
                ),
                "os-fsync",
            )

        with patch.object(
            bootstrap_precision.sys, "platform", "darwin"
        ), patch.object(bootstrap_precision, "fcntl", None):
            with self.assertRaisesRegex(
                ValueError, "requires CPython/platform fcntl.F_FULLFSYNC support"
            ):
                bootstrap_precision._resolve_checkpoint_durability_mode(
                    None, checkpoint
                )

        with self.assertRaisesRegex(
            ValueError, "unknown requested_mode"
        ):
            bootstrap_precision._resolve_checkpoint_durability_mode(
                None,
                {
                    "durability_policy": {
                        "policy_version": 1,
                        "requested_mode": "future-sync-policy",
                        "platform": "darwin",
                        "file_sync_api": "fcntl.F_FULLFSYNC",
                        "parent_directory_sync_api": "fcntl.F_FULLFSYNC",
                    }
                },
            )

    def test_cli_resume_inherited_macos_fullfsync_fails_closed_off_darwin_and_allows_explicit_override(self):
        if bootstrap_precision.fcntl is None:
            self.skipTest("POSIX fcntl is unavailable")
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            darwin_dir = root / "darwin-runtime"
            unsupported_dir = root / "unsupported-runtime"
            darwin_dir.mkdir()
            unsupported_dir.mkdir()

            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            first_output_path = root / "first-result.json"
            rejected_output_path = root / "rejected-result.json"
            override_output_path = root / "override-result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            darwin_sitecustomize = """import fcntl
import os
import stat
import sys

sys.platform = "darwin"
fcntl.F_FULLFSYNC = 0x33
_real_fcntl = fcntl.fcntl

def _record_fullfsync(fd, command, *args):
    if command == fcntl.F_FULLFSYNC:
        return 0
    return _real_fcntl(fd, command, *args)

fcntl.fcntl = _record_fullfsync
"""
            unsupported_sitecustomize = """import sys

sys.platform = "linux"
"""
            (darwin_dir / "sitecustomize.py").write_text(
                darwin_sitecustomize, encoding="utf-8"
            )
            (unsupported_dir / "sitecustomize.py").write_text(
                unsupported_sitecustomize, encoding="utf-8"
            )

            def environment_with(site_dir):
                environment = dict(os.environ)
                existing_pythonpath = environment.get("PYTHONPATH", "")
                environment["PYTHONPATH"] = (
                    str(site_dir) + os.pathsep + str(module_dir)
                    + (os.pathsep + existing_pythonpath if existing_pythonpath else "")
                )
                return environment

            base_command = [
                sys.executable,
                str(tool_path),
                str(input_path),
                "--checkpoint",
                str(checkpoint_path),
            ]

            created = subprocess.run(
                base_command + [
                    "--checkpoint-durability", "macos-fullfsync",
                    "--output", str(first_output_path),
                ],
                cwd=str(module_dir),
                env=environment_with(darwin_dir),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(created.returncode, 0, created.stderr)
            initial_result = json.loads(
                first_output_path.read_text(encoding="utf-8")
            )
            self.assertEqual(
                initial_result["checkpointing"]["durability_policy"]["requested_mode"],
                "macos-fullfsync",
            )
            stored_bytes = checkpoint_path.read_bytes()

            rejected = subprocess.run(
                base_command + ["--output", str(rejected_output_path)],
                cwd=str(module_dir),
                env=environment_with(unsupported_dir),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertNotEqual(rejected.returncode, 0, rejected.stdout)
            self.assertIn("only available on macOS", rejected.stderr)
            self.assertFalse(rejected_output_path.exists())
            self.assertEqual(checkpoint_path.read_bytes(), stored_bytes)

            with bootstrap_precision._checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), stored_bytes)

            overridden = subprocess.run(
                base_command + [
                    "--checkpoint-durability", "os-fsync",
                    "--output", str(override_output_path),
                ],
                cwd=str(module_dir),
                env=environment_with(unsupported_dir),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(overridden.returncode, 0, overridden.stderr)
            override_result = json.loads(
                override_output_path.read_text(encoding="utf-8")
            )
            self.assertTrue(
                override_result["checkpointing"]["resumed_existing_checkpoint"]
            )
            self.assertEqual(
                override_result["checkpointing"]["resume_count"], 1
            )
            self.assertEqual(
                override_result["checkpointing"]["durability_policy"]["requested_mode"],
                "os-fsync",
            )
            persisted = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(
                persisted["durability_policy"]["requested_mode"], "os-fsync"
            )


    def test_checkpoint_durability_policy_metadata_rejects_inconsistent_fields_and_preserves_portable_os_fsync(self):
        valid_macos_policy = {
            "policy_version": 1,
            "requested_mode": "macos-fullfsync",
            "platform": "darwin",
            "file_sync_api": "fcntl.F_FULLFSYNC",
            "parent_directory_sync_api": "fcntl.F_FULLFSYNC",
        }
        malformed_policies = []

        missing_platform = dict(valid_macos_policy)
        missing_platform.pop("platform")
        malformed_policies.append(("missing platform", missing_platform))

        unexpected_field = dict(valid_macos_policy)
        unexpected_field["future_field"] = "ignored-by-old-writer"
        malformed_policies.append(("unexpected field", unexpected_field))

        blank_platform = dict(valid_macos_policy)
        blank_platform["platform"] = " "
        malformed_policies.append(("blank platform", blank_platform))

        wrong_platform = dict(valid_macos_policy)
        wrong_platform["platform"] = "linux"
        malformed_policies.append(("macOS mode recorded on Linux", wrong_platform))

        wrong_file_api = dict(valid_macos_policy)
        wrong_file_api["file_sync_api"] = "os.fsync"
        malformed_policies.append(("file API contradicts mode", wrong_file_api))

        wrong_directory_api = dict(valid_macos_policy)
        wrong_directory_api["parent_directory_sync_api"] = "os.fsync"
        malformed_policies.append(("directory API contradicts mode", wrong_directory_api))

        for label, policy in malformed_policies:
            with self.subTest(label=label):
                with self.assertRaisesRegex(ValueError, "durability policy"):
                    bootstrap_precision._resolve_checkpoint_durability_mode(
                        None, {"durability_policy": policy}
                    )

        portable_policy = {
            "policy_version": 1,
            "requested_mode": "os-fsync",
            "platform": "linux",
            "file_sync_api": "os.fsync",
            "parent_directory_sync_api": "os.fsync",
        }
        with patch.object(bootstrap_precision.sys, "platform", "darwin"):
            self.assertEqual(
                bootstrap_precision._resolve_checkpoint_durability_mode(
                    None, {"durability_policy": portable_policy}
                ),
                "os-fsync",
            )

    def test_cli_resume_rejects_inconsistent_durability_policy_without_rewriting_checkpoint(self):
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            initial_output_path = root / "initial-result.json"
            rejected_output_path = root / "rejected-result.json"
            retry_output_path = root / "retry-result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            base_command = [
                sys.executable,
                str(tool_path),
                str(input_path),
                "--checkpoint",
                str(checkpoint_path),
            ]
            initial = subprocess.run(
                base_command + ["--output", str(initial_output_path)],
                cwd=str(module_dir),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(initial.returncode, 0, initial.stderr)
            self.assertTrue(initial_output_path.is_file())

            checkpoint = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            checkpoint["durability_policy"]["parent_directory_sync_api"] = (
                "fcntl.F_FULLFSYNC"
            )
            checkpoint.pop("integrity_sha256", None)
            checkpoint["integrity_sha256"] = (
                bootstrap_precision._canonical_sha256(checkpoint)
            )
            checkpoint_path.write_text(
                json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            contradictory_bytes = checkpoint_path.read_bytes()

            rejected = subprocess.run(
                base_command + ["--output", str(rejected_output_path)],
                cwd=str(module_dir),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertNotEqual(rejected.returncode, 0, rejected.stdout)
            self.assertIn("sync APIs do not match requested_mode", rejected.stderr)
            self.assertFalse(rejected_output_path.exists())
            self.assertEqual(
                checkpoint_path.read_bytes(), contradictory_bytes
            )

            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(
                    checkpoint_path.read_bytes(), contradictory_bytes
                )

            checkpoint["durability_policy"]["parent_directory_sync_api"] = (
                "os.fsync"
            )
            checkpoint.pop("integrity_sha256", None)
            checkpoint["integrity_sha256"] = (
                bootstrap_precision._canonical_sha256(checkpoint)
            )
            checkpoint_path.write_text(
                json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

            retried = subprocess.run(
                base_command + ["--output", str(retry_output_path)],
                cwd=str(module_dir),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(retried.returncode, 0, retried.stderr)
            self.assertTrue(retry_output_path.is_file())
            result = json.loads(
                retry_output_path.read_text(encoding="utf-8")
            )
            self.assertTrue(
                result["checkpointing"]["resumed_existing_checkpoint"]
            )
            self.assertEqual(
                result["checkpointing"]["durability_policy"]["requested_mode"],
                "os-fsync",
            )



    def test_checkpoint_durability_policy_absence_is_legacy_but_present_invalid_values_fail_closed(self):
        # A v2 checkpoint with no policy field is a historical checkpoint.
        self.assertEqual(
            bootstrap_precision._resolve_checkpoint_durability_mode(
                None, {"format_version": 2, "status": "IN_PROGRESS"}
            ),
            "os-fsync",
        )

        invalid_values = (
            ("explicit null", None),
            ("boolean", True),
            ("string", "legacy"),
            ("array", []),
            ("empty object", {}),
        )
        for label, value in invalid_values:
            with self.subTest(label=label):
                with self.assertRaisesRegex(
                    ValueError, "malformed checkpoint durability policy metadata fields"
                ):
                    bootstrap_precision._resolve_checkpoint_durability_mode(
                        None, {"durability_policy": value}
                    )

        valid_policy = {
            "policy_version": 1,
            "requested_mode": "os-fsync",
            "platform": "linux",
            "file_sync_api": "os.fsync",
            "parent_directory_sync_api": "os.fsync",
        }
        boolean_version = dict(valid_policy)
        boolean_version["policy_version"] = True
        with self.assertRaisesRegex(
            ValueError, "unsupported or malformed checkpoint durability policy metadata"
        ):
            bootstrap_precision._resolve_checkpoint_durability_mode(
                None, {"durability_policy": boolean_version}
            )


    def test_cli_resume_rejects_null_durability_policy_but_accepts_legacy_field_absence(self):
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            initial_output_path = root / "initial-result.json"
            rejected_output_path = root / "rejected-result.json"
            resumed_output_path = root / "legacy-resumed-result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            base_command = [
                sys.executable,
                str(tool_path),
                str(input_path),
                "--checkpoint",
                str(checkpoint_path),
            ]
            initial = subprocess.run(
                base_command + ["--output", str(initial_output_path)],
                cwd=str(module_dir),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(initial.returncode, 0, initial.stderr)
            self.assertTrue(initial_output_path.is_file())

            checkpoint = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            checkpoint["durability_policy"] = None
            checkpoint.pop("integrity_sha256", None)
            checkpoint["integrity_sha256"] = (
                bootstrap_precision._canonical_sha256(checkpoint)
            )
            checkpoint_path.write_text(
                json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            malformed_bytes = checkpoint_path.read_bytes()

            rejected = subprocess.run(
                base_command + ["--output", str(rejected_output_path)],
                cwd=str(module_dir),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertNotEqual(rejected.returncode, 0, rejected.stdout)
            self.assertIn(
                "malformed checkpoint durability policy metadata fields",
                rejected.stderr,
            )
            self.assertFalse(rejected_output_path.exists())
            self.assertEqual(checkpoint_path.read_bytes(), malformed_bytes)

            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), malformed_bytes)

            # Removing the optional field recreates the historical v2 shape.
            # Recalculate integrity so the retry tests compatibility, not hash failure.
            checkpoint.pop("durability_policy")
            checkpoint.pop("integrity_sha256", None)
            checkpoint["integrity_sha256"] = (
                bootstrap_precision._canonical_sha256(checkpoint)
            )
            checkpoint_path.write_text(
                json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

            resumed = subprocess.run(
                base_command + ["--output", str(resumed_output_path)],
                cwd=str(module_dir),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(resumed.returncode, 0, resumed.stderr)
            self.assertTrue(resumed_output_path.is_file())
            result = json.loads(
                resumed_output_path.read_text(encoding="utf-8")
            )
            self.assertTrue(
                result["checkpointing"]["resumed_existing_checkpoint"]
            )
            self.assertEqual(
                result["checkpointing"]["durability_policy"]["requested_mode"],
                "os-fsync",
            )
            persisted = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            self.assertEqual(
                persisted["durability_policy"]["requested_mode"],
                "os-fsync",
            )


    def test_checkpoint_durability_policy_version_matches_json_schema_integer_semantics(self):
        policy = {
            "policy_version": 1,
            "requested_mode": "os-fsync",
            "platform": "linux",
            "file_sync_api": "os.fsync",
            "parent_directory_sync_api": "os.fsync",
        }
        for label, value in (("integer", 1), ("zero-fraction float", 1.0)):
            with self.subTest(label=label):
                candidate = dict(policy)
                candidate["policy_version"] = value
                self.assertEqual(
                    bootstrap_precision._resolve_checkpoint_durability_mode(
                        None, {"durability_policy": candidate}
                    ),
                    "os-fsync",
                )

        for label, value in (
            ("boolean true", True),
            ("boolean false", False),
            ("fractional number", 1.25),
            ("string", "1"),
            ("null", None),
        ):
            with self.subTest(label=label):
                candidate = dict(policy)
                candidate["policy_version"] = value
                with self.assertRaisesRegex(
                    ValueError,
                    "unsupported or malformed checkpoint durability policy metadata",
                ):
                    bootstrap_precision._resolve_checkpoint_durability_mode(
                        None, {"durability_policy": candidate}
                    )


    def test_cli_resume_accepts_integral_float_policy_version_and_rewrites_canonical_integer(self):
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            initial_output_path = root / "initial-result.json"
            resumed_output_path = root / "resumed-result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            base_command = [
                sys.executable,
                str(tool_path),
                str(input_path),
                "--checkpoint",
                str(checkpoint_path),
            ]
            initial = subprocess.run(
                base_command + ["--output", str(initial_output_path)],
                cwd=str(module_dir),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(initial.returncode, 0, initial.stderr)
            self.assertTrue(initial_output_path.is_file())

            checkpoint = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            checkpoint["durability_policy"]["policy_version"] = 1.0
            checkpoint.pop("integrity_sha256", None)
            checkpoint["integrity_sha256"] = (
                bootstrap_precision._canonical_sha256(checkpoint)
            )
            checkpoint_path.write_text(
                json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

            resumed = subprocess.run(
                base_command + ["--output", str(resumed_output_path)],
                cwd=str(module_dir),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(resumed.returncode, 0, resumed.stderr)
            result = json.loads(
                resumed_output_path.read_text(encoding="utf-8")
            )
            self.assertTrue(
                result["checkpointing"]["resumed_existing_checkpoint"]
            )
            self.assertEqual(
                result["checkpointing"]["durability_policy"]["policy_version"],
                1,
            )
            persisted = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            self.assertIs(type(persisted["durability_policy"]["policy_version"]), int)
            self.assertEqual(
                persisted["durability_policy"]["policy_version"], 1
            )


    def test_checkpoint_resume_count_matches_json_schema_nonnegative_integer_semantics(self):
        case = {
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [7319, 7320],
            "case_id": "RESUME-COUNT-JSON-INTEGER-SEMANTICS",
        }
        accepted = (
            ("zero integer", 0, 1),
            ("zero-fraction float", 0.0, 1),
            ("positive integer", 7, 8),
            ("positive integral float", 7.0, 8),
        )
        for label, stored_value, expected in accepted:
            with self.subTest(label=label):
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "checkpoint.json"
                    checkpoint, _ = _load_or_create_checkpoint(path, case)
                    _save_checkpoint_atomic(path, checkpoint)
                    persisted = json.loads(path.read_text(encoding="utf-8"))
                    persisted["resume_count"] = stored_value
                    persisted.pop("integrity_sha256", None)
                    persisted["integrity_sha256"] = (
                        bootstrap_precision._canonical_sha256(persisted)
                    )
                    path.write_text(
                        json.dumps(persisted, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8",
                    )
                    restored, resumed = _load_or_create_checkpoint(path, case)
                    self.assertTrue(resumed)
                    self.assertEqual(restored["resume_count"], expected)
                    self.assertIs(type(restored["resume_count"]), int)

        invalid_values = (
            ("missing", False, None),
            ("null", True, None),
            ("boolean true", True, True),
            ("boolean false", True, False),
            ("numeric string", True, "0"),
            ("fractional number", True, 1.5),
            ("negative integer", True, -1),
            ("negative fractional number", True, -0.5),
        )
        for label, present, value in invalid_values:
            with self.subTest(label=label):
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "checkpoint.json"
                    checkpoint, _ = _load_or_create_checkpoint(path, case)
                    _save_checkpoint_atomic(path, checkpoint)
                    persisted = json.loads(path.read_text(encoding="utf-8"))
                    if present:
                        persisted["resume_count"] = value
                    else:
                        persisted.pop("resume_count")
                    persisted.pop("integrity_sha256", None)
                    persisted["integrity_sha256"] = (
                        bootstrap_precision._canonical_sha256(persisted)
                    )
                    path.write_text(
                        json.dumps(persisted, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8",
                    )
                    with self.assertRaisesRegex(
                        ValueError,
                        "bootstrap checkpoint resume_count",
                    ):
                        _load_or_create_checkpoint(path, case)


    def test_cli_resume_rejects_invalid_resume_count_and_accepts_integral_float(self):
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            initial_output_path = root / "initial-result.json"
            rejected_output_path = root / "rejected-result.json"
            resumed_output_path = root / "resumed-result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            base_command = [
                sys.executable,
                str(tool_path),
                str(input_path),
                "--checkpoint",
                str(checkpoint_path),
            ]
            initial = subprocess.run(
                base_command + ["--output", str(initial_output_path)],
                cwd=str(module_dir),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(initial.returncode, 0, initial.stderr)
            self.assertTrue(initial_output_path.is_file())

            checkpoint = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            checkpoint["resume_count"] = True
            checkpoint.pop("integrity_sha256", None)
            checkpoint["integrity_sha256"] = (
                bootstrap_precision._canonical_sha256(checkpoint)
            )
            checkpoint_path.write_text(
                json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            invalid_bytes = checkpoint_path.read_bytes()

            rejected = subprocess.run(
                base_command + ["--output", str(rejected_output_path)],
                cwd=str(module_dir),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertNotEqual(rejected.returncode, 0, rejected.stdout)
            self.assertIn(
                "bootstrap checkpoint resume_count must be a non-negative integer",
                rejected.stderr,
            )
            self.assertFalse(rejected_output_path.exists())
            self.assertEqual(checkpoint_path.read_bytes(), invalid_bytes)

            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), invalid_bytes)

            checkpoint["resume_count"] = 0.0
            checkpoint.pop("integrity_sha256", None)
            checkpoint["integrity_sha256"] = (
                bootstrap_precision._canonical_sha256(checkpoint)
            )
            checkpoint_path.write_text(
                json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            resumed = subprocess.run(
                base_command + ["--output", str(resumed_output_path)],
                cwd=str(module_dir),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(resumed.returncode, 0, resumed.stderr)
            result = json.loads(
                resumed_output_path.read_text(encoding="utf-8")
            )
            self.assertTrue(
                result["checkpointing"]["resumed_existing_checkpoint"]
            )
            self.assertEqual(result["checkpointing"]["resume_count"], 1)
            persisted = json.loads(
                checkpoint_path.read_text(encoding="utf-8")
            )
            self.assertIs(type(persisted["resume_count"]), int)
            self.assertEqual(persisted["resume_count"], 1)


    def test_checkpoint_status_matches_json_schema_required_enum_semantics(self):
        case = {
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [8219, 8220],
            "case_id": "CHECKPOINT-STATUS-ENUM-SEMANTICS",
        }
        schema_path = (
            Path(__file__).resolve().parent.parent
            / "schemas"
            / "servo-motor-thermal-profile-bootstrap-checkpoint-v2.schema.json"
        )
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        self.assertIn("status", schema["required"])
        self.assertEqual(
            schema["properties"]["status"]["enum"],
            ["IN_PROGRESS", "COMPLETED"],
        )

        for label, stored_status in (
            ("in progress", "IN_PROGRESS"),
            ("completed", "COMPLETED"),
        ):
            with self.subTest(label=label):
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "checkpoint.json"
                    checkpoint, _ = _load_or_create_checkpoint(path, case)
                    _save_checkpoint_atomic(path, checkpoint)
                    persisted = json.loads(path.read_text(encoding="utf-8"))
                    persisted["status"] = stored_status
                    if stored_status == "COMPLETED":
                        persisted["completed_overall_status"] = "PASS"
                    persisted.pop("integrity_sha256", None)
                    persisted["integrity_sha256"] = (
                        bootstrap_precision._canonical_sha256(persisted)
                    )
                    path.write_text(
                        json.dumps(persisted, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8",
                    )
                    restored, resumed = _load_or_create_checkpoint(path, case)
                    self.assertTrue(resumed)
                    self.assertEqual(restored["status"], "IN_PROGRESS")

        invalid_statuses = (
            ("missing", False, None),
            ("null", True, None),
            ("boolean true", True, True),
            ("boolean false", True, False),
            ("integer", True, 1),
            ("empty string", True, ""),
            ("unknown string", True, "FAILED"),
            ("array", True, []),
            ("object", True, {}),
        )
        for label, present, value in invalid_statuses:
            with self.subTest(label=label):
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "checkpoint.json"
                    checkpoint, _ = _load_or_create_checkpoint(path, case)
                    _save_checkpoint_atomic(path, checkpoint)
                    persisted = json.loads(path.read_text(encoding="utf-8"))
                    if present:
                        persisted["status"] = value
                    else:
                        persisted.pop("status")
                    persisted.pop("integrity_sha256", None)
                    persisted["integrity_sha256"] = (
                        bootstrap_precision._canonical_sha256(persisted)
                    )
                    path.write_text(
                        json.dumps(persisted, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8",
                    )
                    with self.assertRaisesRegex(
                        ValueError,
                        "unsupported or malformed bootstrap checkpoint status",
                    ):
                        _load_or_create_checkpoint(path, case)


    def test_completed_overall_status_matches_checkpoint_status_and_schema(self):
        case = {
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [8319, 8320],
            "case_id": "CHECKPOINT-COMPLETED-OVERALL-STATUS",
        }
        schema_path = (
            Path(__file__).resolve().parent.parent
            / "schemas"
            / "servo-motor-thermal-profile-bootstrap-checkpoint-v2.schema.json"
        )
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        self.assertEqual(
            schema["properties"]["completed_overall_status"],
            {"type": "string"},
        )
        completion_condition = next(
            item for item in schema["allOf"]
            if item["if"]["properties"]["status"]["const"] == "COMPLETED"
        )
        self.assertIn(
            "completed_overall_status", completion_condition["then"]["required"]
        )

        for label, stored_status, completed_value in (
            ("in progress without result", "IN_PROGRESS", None),
            ("in progress with previous result", "IN_PROGRESS", "PASS"),
            ("completed with result", "COMPLETED", "PASS"),
            ("completed with empty string", "COMPLETED", ""),
        ):
            with self.subTest(label=label):
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "checkpoint.json"
                    checkpoint, _ = _load_or_create_checkpoint(path, case)
                    checkpoint["status"] = stored_status
                    if completed_value is not None:
                        checkpoint["completed_overall_status"] = completed_value
                    _save_checkpoint_atomic(path, checkpoint)
                    restored, resumed = _load_or_create_checkpoint(path, case)
                    self.assertTrue(resumed)
                    self.assertEqual(restored["status"], "IN_PROGRESS")
                    if completed_value is not None:
                        self.assertEqual(
                            restored["completed_overall_status"], completed_value
                        )

        for label, invalid_value in (
            ("null", None),
            ("boolean", True),
            ("integer", 1),
            ("number", 0.5),
            ("array", []),
            ("object", {}),
        ):
            for stored_status in ("IN_PROGRESS", "COMPLETED"):
                with self.subTest(label=label, status=stored_status):
                    with tempfile.TemporaryDirectory() as directory:
                        path = Path(directory) / "checkpoint.json"
                        checkpoint, _ = _load_or_create_checkpoint(path, case)
                        checkpoint["status"] = stored_status
                        checkpoint["completed_overall_status"] = invalid_value
                        _save_checkpoint_atomic(path, checkpoint)
                        invalid_bytes = path.read_bytes()
                        with self.assertRaisesRegex(
                            ValueError,
                            "bootstrap checkpoint completed_overall_status must be a string",
                        ):
                            _load_or_create_checkpoint(path, case)
                        self.assertEqual(path.read_bytes(), invalid_bytes)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            checkpoint, _ = _load_or_create_checkpoint(path, case)
            checkpoint["status"] = "COMPLETED"
            _save_checkpoint_atomic(path, checkpoint)
            invalid_bytes = path.read_bytes()
            with self.assertRaisesRegex(
                ValueError,
                "completed_overall_status is required for COMPLETED status",
            ):
                _load_or_create_checkpoint(path, case)
            self.assertEqual(path.read_bytes(), invalid_bytes)


    def test_cli_resume_rejects_invalid_status_and_accepts_completed_checkpoint(self):
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            initial_output_path = root / "initial-result.json"
            rejected_output_path = root / "rejected-result.json"
            resumed_output_path = root / "resumed-result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            base_command = [
                sys.executable,
                str(tool_path),
                str(input_path),
                "--checkpoint",
                str(checkpoint_path),
            ]
            initial = subprocess.run(
                base_command + ["--output", str(initial_output_path)],
                cwd=str(module_dir),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(initial.returncode, 0, initial.stderr)
            self.assertTrue(initial_output_path.is_file())

            checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(checkpoint["status"], "COMPLETED")
            checkpoint["status"] = "FAILED"
            checkpoint.pop("integrity_sha256", None)
            checkpoint["integrity_sha256"] = (
                bootstrap_precision._canonical_sha256(checkpoint)
            )
            checkpoint_path.write_text(
                json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            invalid_bytes = checkpoint_path.read_bytes()

            rejected = subprocess.run(
                base_command + ["--output", str(rejected_output_path)],
                cwd=str(module_dir),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertNotEqual(rejected.returncode, 0, rejected.stdout)
            self.assertIn(
                "unsupported or malformed bootstrap checkpoint status",
                rejected.stderr,
            )
            self.assertFalse(rejected_output_path.exists())
            self.assertEqual(checkpoint_path.read_bytes(), invalid_bytes)

            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), invalid_bytes)

            checkpoint["status"] = "COMPLETED"
            checkpoint.pop("integrity_sha256", None)
            checkpoint["integrity_sha256"] = (
                bootstrap_precision._canonical_sha256(checkpoint)
            )
            checkpoint_path.write_text(
                json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            resumed = subprocess.run(
                base_command + ["--output", str(resumed_output_path)],
                cwd=str(module_dir),
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(resumed.returncode, 0, resumed.stderr)
            result = json.loads(resumed_output_path.read_text(encoding="utf-8"))
            self.assertTrue(result["checkpointing"]["resumed_existing_checkpoint"])
            self.assertEqual(result["checkpointing"]["resume_count"], 1)
            persisted = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(persisted["status"], "COMPLETED")
            self.assertEqual(persisted["resume_count"], 1)


    def test_checkpoint_random_seeds_match_run_definition_and_json_integer_semantics(self):
        case = {
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [8219, 8220],
            "case_id": "CHECKPOINT-RANDOM-SEEDS-RUN-DEFINITION",
        }
        schema_path = (
            Path(__file__).resolve().parent.parent
            / "schemas"
            / "servo-motor-thermal-profile-bootstrap-checkpoint-v2.schema.json"
        )
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        seed_schema = schema["properties"]["random_seeds"]
        self.assertEqual(seed_schema["minItems"], 2)
        self.assertEqual(seed_schema["maxItems"], 5)
        self.assertTrue(seed_schema["uniqueItems"])
        self.assertEqual(seed_schema["items"]["type"], "integer")
        self.assertEqual(seed_schema["items"]["minimum"], -2147483648)
        self.assertEqual(seed_schema["items"]["maximum"], 2147483647)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            checkpoint, _ = _load_or_create_checkpoint(path, case)
            _save_checkpoint_atomic(path, checkpoint)
            persisted = json.loads(path.read_text(encoding="utf-8"))
            persisted["random_seeds"] = [8219.0, 8220.0]
            persisted.pop("integrity_sha256", None)
            persisted["integrity_sha256"] = bootstrap_precision._canonical_sha256(persisted)
            path.write_text(json.dumps(persisted, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            restored, resumed = _load_or_create_checkpoint(path, case)
            self.assertTrue(resumed)
            self.assertEqual(restored["random_seeds"], [8219, 8220])
            self.assertTrue(all(type(value) is int for value in restored["random_seeds"]))

        invalid_values = (
            ("missing", False, None, "is required"),
            ("null", True, None, "must contain"),
            ("boolean", True, [8219, True], "must be an integer"),
            ("numeric string", True, ["8219", 8220], "must be an integer"),
            ("fractional", True, [8219.5, 8220], "must be an integer"),
            ("out of range", True, [2147483648, 8220], "must be an integer"),
            ("duplicate", True, [8219, 8219], "must contain unique"),
            ("too few", True, [8219], "must contain"),
            ("too many", True, [8219, 8220, 8221, 8222, 8223, 8224], "must contain"),
            ("different seed", True, [8219, 9999], "do not match"),
            ("different order", True, [8220, 8219], "do not match"),
        )
        for label, present, value, expected_error in invalid_values:
            with self.subTest(label=label):
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "checkpoint.json"
                    checkpoint, _ = _load_or_create_checkpoint(path, case)
                    _save_checkpoint_atomic(path, checkpoint)
                    persisted = json.loads(path.read_text(encoding="utf-8"))
                    if present:
                        persisted["random_seeds"] = value
                    else:
                        persisted.pop("random_seeds")
                    persisted.pop("integrity_sha256", None)
                    persisted["integrity_sha256"] = bootstrap_precision._canonical_sha256(persisted)
                    path.write_text(json.dumps(persisted, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                    invalid_bytes = path.read_bytes()
                    with self.assertRaisesRegex(ValueError, expected_error):
                        _load_or_create_checkpoint(path, case)
                    self.assertEqual(path.read_bytes(), invalid_bytes)


    def test_cli_resume_rejects_random_seed_mismatch_and_accepts_integral_float(self):
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            initial_output_path = root / "initial-result.json"
            rejected_output_path = root / "rejected-result.json"
            resumed_output_path = root / "resumed-result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            base_command = [
                sys.executable, str(tool_path), str(input_path),
                "--checkpoint", str(checkpoint_path),
            ]
            initial = subprocess.run(
                base_command + ["--output", str(initial_output_path)],
                cwd=str(module_dir), capture_output=True, text=True, timeout=120,
            )
            self.assertEqual(initial.returncode, 0, initial.stderr)
            self.assertTrue(initial_output_path.is_file())

            checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            original_seeds = list(case["random_seeds"])
            checkpoint["random_seeds"] = list(reversed(original_seeds))
            checkpoint.pop("integrity_sha256", None)
            checkpoint["integrity_sha256"] = bootstrap_precision._canonical_sha256(checkpoint)
            checkpoint_path.write_text(json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            invalid_bytes = checkpoint_path.read_bytes()

            rejected = subprocess.run(
                base_command + ["--output", str(rejected_output_path)],
                cwd=str(module_dir), capture_output=True, text=True, timeout=120,
            )
            self.assertNotEqual(rejected.returncode, 0, rejected.stdout)
            self.assertIn("do not match the current run definition", rejected.stderr)
            self.assertFalse(rejected_output_path.exists())
            self.assertEqual(checkpoint_path.read_bytes(), invalid_bytes)
            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), invalid_bytes)

            checkpoint["random_seeds"] = [float(value) for value in original_seeds]
            checkpoint.pop("integrity_sha256", None)
            checkpoint["integrity_sha256"] = bootstrap_precision._canonical_sha256(checkpoint)
            checkpoint_path.write_text(json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            resumed = subprocess.run(
                base_command + ["--output", str(resumed_output_path)],
                cwd=str(module_dir), capture_output=True, text=True, timeout=120,
            )
            self.assertEqual(resumed.returncode, 0, resumed.stderr)
            result = json.loads(resumed_output_path.read_text(encoding="utf-8"))
            self.assertTrue(result["checkpointing"]["resumed_existing_checkpoint"])
            self.assertEqual(result["checkpointing"]["resume_count"], 1)
            persisted = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(persisted["random_seeds"], original_seeds)
            self.assertTrue(all(type(value) is int for value in persisted["random_seeds"]))


    def test_checkpoint_schedule_matches_schema_shape_prefix_and_json_integer_semantics(self):
        case = {
            "bootstrap_replicate_schedule": [20, 40, 80],
            "random_seeds": [8319, 8320],
            "case_id": "CHECKPOINT-SCHEDULE-SCHEMA-PREFIX",
        }
        schema_path = (
            Path(__file__).resolve().parent.parent
            / "schemas"
            / "servo-motor-thermal-profile-bootstrap-checkpoint-v2.schema.json"
        )
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        schedule_schema = schema["properties"]["bootstrap_replicate_schedule"]
        self.assertEqual(schedule_schema["minItems"], 2)
        self.assertEqual(schedule_schema["maxItems"], 8)
        self.assertTrue(schedule_schema["uniqueItems"])
        self.assertEqual(schedule_schema["items"]["minimum"], 20)
        self.assertEqual(schedule_schema["items"]["maximum"], 500)

        # A shorter valid historical schedule is allowed when it is an exact prefix.
        # Integral JSON floats are accepted by the Schema integer model and normalized.
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            initial_case = dict(case, bootstrap_replicate_schedule=[20, 40])
            checkpoint, _ = _load_or_create_checkpoint(path, initial_case)
            _save_checkpoint_atomic(path, checkpoint)
            persisted = json.loads(path.read_text(encoding="utf-8"))
            persisted["bootstrap_replicate_schedule"] = [20.0, 40.0]
            persisted.pop("integrity_sha256", None)
            persisted["integrity_sha256"] = bootstrap_precision._canonical_sha256(persisted)
            path.write_text(
                json.dumps(persisted, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            restored, resumed = _load_or_create_checkpoint(path, case)
            self.assertTrue(resumed)
            self.assertEqual(restored["bootstrap_replicate_schedule"], [20, 40, 80])
            self.assertTrue(
                all(type(value) is int for value in restored["bootstrap_replicate_schedule"])
            )

        invalid_values = (
            ("missing", False, None, "is required"),
            ("null", True, None, "must contain"),
            ("empty", True, [], "must contain"),
            ("one item", True, [20], "must contain"),
            ("too many", True, [20, 40, 60, 80, 100, 120, 140, 160, 180], "must contain"),
            ("boolean", True, [20, True], "must be an integer"),
            ("numeric string", True, ["20", 40], "must be an integer"),
            ("fractional", True, [20.5, 40], "must be an integer"),
            ("below minimum", True, [19, 40], "must be an integer"),
            ("above maximum", True, [20, 501], "must be an integer"),
            ("duplicate", True, [20, 20], "must contain unique"),
            ("not increasing", True, [40, 20], "must be strictly increasing"),
            ("not current prefix", True, [20, 60], "exact prefix"),
        )
        for label, present, value, expected_error in invalid_values:
            with self.subTest(label=label):
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "checkpoint.json"
                    checkpoint, _ = _load_or_create_checkpoint(path, case)
                    _save_checkpoint_atomic(path, checkpoint)
                    persisted = json.loads(path.read_text(encoding="utf-8"))
                    if present:
                        persisted["bootstrap_replicate_schedule"] = value
                    else:
                        persisted.pop("bootstrap_replicate_schedule")
                    persisted.pop("integrity_sha256", None)
                    persisted["integrity_sha256"] = bootstrap_precision._canonical_sha256(persisted)
                    path.write_text(
                        json.dumps(persisted, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8",
                    )
                    invalid_bytes = path.read_bytes()
                    with self.assertRaisesRegex(ValueError, expected_error):
                        _load_or_create_checkpoint(path, case)
                    self.assertEqual(path.read_bytes(), invalid_bytes)

        # Invalid current input is rejected before a checkpoint file is created.
        for invalid_schedule in ([40, 20], [20], [20, 20], [19, 40]):
            with self.subTest(current_schedule=invalid_schedule):
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "checkpoint.json"
                    invalid_case = dict(case, bootstrap_replicate_schedule=invalid_schedule)
                    with self.assertRaises(ValueError):
                        _load_or_create_checkpoint(path, invalid_case)
                    self.assertFalse(path.exists())


    def test_cli_resume_rejects_invalid_schedule_before_state_mutation_and_accepts_integral_float(self):
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            initial_output_path = root / "initial-result.json"
            rejected_output_path = root / "rejected-result.json"
            resumed_output_path = root / "resumed-result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")

            base_command = [
                sys.executable, str(tool_path), str(input_path),
                "--checkpoint", str(checkpoint_path),
            ]
            initial = subprocess.run(
                base_command + ["--output", str(initial_output_path)],
                cwd=str(module_dir), capture_output=True, text=True, timeout=120,
            )
            self.assertEqual(initial.returncode, 0, initial.stderr)
            self.assertTrue(initial_output_path.is_file())

            checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            original_schedule = list(case["bootstrap_replicate_schedule"])
            checkpoint["bootstrap_replicate_schedule"] = []
            checkpoint.pop("integrity_sha256", None)
            checkpoint["integrity_sha256"] = bootstrap_precision._canonical_sha256(checkpoint)
            checkpoint_path.write_text(
                json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            invalid_bytes = checkpoint_path.read_bytes()

            rejected = subprocess.run(
                base_command + ["--output", str(rejected_output_path)],
                cwd=str(module_dir), capture_output=True, text=True, timeout=120,
            )
            self.assertNotEqual(rejected.returncode, 0, rejected.stdout)
            self.assertIn("bootstrap checkpoint bootstrap_replicate_schedule must contain", rejected.stderr)
            self.assertFalse(rejected_output_path.exists())
            self.assertEqual(checkpoint_path.read_bytes(), invalid_bytes)
            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), invalid_bytes)

            checkpoint["bootstrap_replicate_schedule"] = [
                float(value) for value in original_schedule
            ]
            checkpoint.pop("integrity_sha256", None)
            checkpoint["integrity_sha256"] = bootstrap_precision._canonical_sha256(checkpoint)
            checkpoint_path.write_text(
                json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            resumed = subprocess.run(
                base_command + ["--output", str(resumed_output_path)],
                cwd=str(module_dir), capture_output=True, text=True, timeout=120,
            )
            self.assertEqual(resumed.returncode, 0, resumed.stderr)
            result = json.loads(resumed_output_path.read_text(encoding="utf-8"))
            self.assertTrue(result["checkpointing"]["resumed_existing_checkpoint"])
            self.assertEqual(result["checkpointing"]["resume_count"], 1)
            persisted = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(persisted["bootstrap_replicate_schedule"], original_schedule)
            self.assertTrue(
                all(type(value) is int for value in persisted["bootstrap_replicate_schedule"])
            )


    def test_checkpoint_replicate_cache_entries_match_schema_and_normalize_json_integers(self):
        case = {
            "bootstrap_replicate_schedule": [20, 40],
            "random_seeds": [9319, 9320],
            "case_id": "CHECKPOINT-REPLICATE-CACHE-SCHEMA",
        }
        cache_key = "a" * 64
        schema_path = (
            Path(__file__).resolve().parent.parent
            / "schemas"
            / "servo-motor-thermal-profile-bootstrap-checkpoint-v2.schema.json"
        )
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        cache_schema = schema["properties"]["replicate_cache"]
        self.assertEqual(
            cache_schema["propertyNames"]["pattern"], "^[a-f0-9]{64}$"
        )
        self.assertEqual(cache_schema["propertyNames"]["minLength"], 64)
        self.assertEqual(cache_schema["propertyNames"]["maxLength"], 64)
        replicate_state_schema = schema["$defs"]["replicateState"]
        self.assertEqual(
            replicate_state_schema["properties"]["attempt_records"]["minItems"], 1
        )
        self.assertIn(
            "optimizer_fit_invocations",
            replicate_state_schema["properties"]["observed"]["required"],
        )
        self.assertIn(
            "optimizer_sweeps_completed",
            replicate_state_schema["properties"]["observed"]["required"],
        )
        for counter_name in (
            "optimizer_fit_invocations",
            "optimizer_sweeps_completed",
        ):
            counter_schema = replicate_state_schema["properties"]["observed"]["properties"][counter_name]
            self.assertEqual(counter_schema["type"], "integer")
            self.assertEqual(counter_schema["minimum"], 0)
        self.assertEqual(schema["$defs"]["sha256"]["minLength"], 64)
        self.assertEqual(schema["$defs"]["sha256"]["maxLength"], 64)

        def valid_state():
            random_state = random.Random(101).getstate()
            return {
                "state_version": 2.0,
                "case_fingerprint": "b" * 64,
                "seed": 101.0,
                "null_value": 0.5,
                "attempt_records": [{
                    "lr": 0.75,
                    "failed": False,
                    "nonnested_numerical": 0.0,
                    "unrestricted_nonconverged": 0.0,
                    "constrained_nonconverged": 0.0,
                    "optimizer_fit_invocations": 2.0,
                    "optimizer_sweeps_completed": 3.0,
                }],
                "rng_state": [
                    float(random_state[0]),
                    [float(value) for value in random_state[1]],
                    random_state[2],
                ],
                "observed": {
                    "unrestricted_fit": {},
                    "constrained_observed_fit": {},
                    "observed_lr": 0.5,
                    "null_means": [[1.0, 2.0]],
                    "optimizer_fit_invocations": 2.0,
                    "optimizer_sweeps_completed": 3.0,
                },
            }

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            checkpoint, _ = _load_or_create_checkpoint(path, case)
            checkpoint["replicate_cache"] = {cache_key: valid_state()}
            _save_checkpoint_atomic(path, checkpoint)

            restored, resumed = _load_or_create_checkpoint(path, case)
            self.assertTrue(resumed)
            restored_state = restored["replicate_cache"][cache_key]
            self.assertEqual(restored_state["state_version"], 2)
            self.assertIs(type(restored_state["state_version"]), int)
            self.assertEqual(restored_state["seed"], 101)
            self.assertIs(type(restored_state["seed"]), int)
            self.assertTrue(all(
                type(value) is int
                for value in restored_state["rng_state"][0:1]
            ))
            self.assertTrue(all(
                type(value) is int
                for value in restored_state["rng_state"][1]
            ))
            for field in (
                "nonnested_numerical",
                "unrestricted_nonconverged",
                "constrained_nonconverged",
                "optimizer_fit_invocations",
                "optimizer_sweeps_completed",
            ):
                self.assertIs(
                    type(restored_state["attempt_records"][0][field]), int
                )
            self.assertIs(
                type(restored_state["observed"]["optimizer_fit_invocations"]), int
            )
            self.assertIs(
                type(restored_state["observed"]["optimizer_sweeps_completed"]), int
            )

        invalid_mutations = (
            ("missing state property", lambda state: state.pop("attempt_records")),
            ("extra state property", lambda state: state.update(unexpected=True)),
            ("unsupported state version", lambda state: state.update(state_version=3)),
            ("empty attempt list", lambda state: state.update(attempt_records=[])),
            ("numeric seed string", lambda state: state.update(seed="101")),
            (
                "extra attempt property",
                lambda state: state["attempt_records"][0].update(unexpected=True),
            ),
            (
                "boolean counter",
                lambda state: state["attempt_records"][0].update(
                    optimizer_fit_invocations=True
                ),
            ),
            (
                "fractional counter",
                lambda state: state["attempt_records"][0].update(
                    optimizer_fit_invocations=1.5
                ),
            ),
            (
                "negative counter",
                lambda state: state["attempt_records"][0].update(
                    optimizer_fit_invocations=-1
                ),
            ),
            (
                "negative likelihood ratio",
                lambda state: state["attempt_records"][0].update(lr=-0.1),
            ),
            ("invalid RNG shape", lambda state: state.update(rng_state=[3, []])),
            (
                "boolean RNG word",
                lambda state: state["rng_state"][1].__setitem__(0, True),
            ),
            ("null observed object", lambda state: state.update(observed=None)),
            (
                "boolean observed LR",
                lambda state: state["observed"].update(observed_lr=True),
            ),
            (
                "malformed null means",
                lambda state: state["observed"].update(null_means=[1.0]),
            ),
            (
                "missing observed counter",
                lambda state: state["observed"].pop("optimizer_sweeps_completed"),
            ),
            ("boolean seed", lambda state: state.update(seed=True)),
            ("boolean null value", lambda state: state.update(null_value=True)),
            (
                "malformed fingerprint",
                lambda state: state.update(case_fingerprint="not-a-sha256"),
            ),
        )
        for label, mutate in invalid_mutations:
            with self.subTest(label=label):
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "checkpoint.json"
                    checkpoint, _ = _load_or_create_checkpoint(path, case)
                    invalid_state = valid_state()
                    mutate(invalid_state)
                    checkpoint["replicate_cache"] = {cache_key: invalid_state}
                    _save_checkpoint_atomic(path, checkpoint)
                    invalid_bytes = path.read_bytes()
                    with self.assertRaisesRegex(
                        ValueError, "bootstrap checkpoint replicate_cache"
                    ):
                        _load_or_create_checkpoint(path, case)
                    self.assertEqual(path.read_bytes(), invalid_bytes)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            checkpoint, _ = _load_or_create_checkpoint(path, case)
            checkpoint["replicate_cache"] = {"not-a-sha256-cache-key": valid_state()}
            _save_checkpoint_atomic(path, checkpoint)
            with self.assertRaisesRegex(ValueError, "invalid SHA-256 cache key"):
                _load_or_create_checkpoint(path, case)


    def test_cli_resume_rejects_malformed_unreferenced_replicate_cache_entry(self):
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            initial_output_path = root / "initial-result.json"
            rejected_output_path = root / "rejected-result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")
            command = [
                sys.executable, str(tool_path), str(input_path),
                "--checkpoint", str(checkpoint_path),
            ]
            initial = subprocess.run(
                command + ["--output", str(initial_output_path)],
                cwd=str(module_dir), capture_output=True, text=True, timeout=120,
            )
            self.assertEqual(initial.returncode, 0, initial.stderr)
            self.assertTrue(initial_output_path.is_file())

            checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertTrue(checkpoint["replicate_cache"])
            orphan_key = "f" * 64
            while orphan_key in checkpoint["replicate_cache"]:
                orphan_key = "e" * 64 if orphan_key[0] == "f" else "d" * 64
            template = next(iter(checkpoint["replicate_cache"].values()))
            orphan = json.loads(json.dumps(template))
            orphan["case_fingerprint"] = orphan_key
            orphan["attempt_records"][0]["unexpected"] = "unreferenced-invalid-entry"
            checkpoint["replicate_cache"][orphan_key] = orphan
            checkpoint.pop("integrity_sha256", None)
            checkpoint["integrity_sha256"] = bootstrap_precision._canonical_sha256(
                checkpoint
            )
            checkpoint_path.write_text(
                json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            invalid_bytes = checkpoint_path.read_bytes()

            rejected = subprocess.run(
                command + ["--output", str(rejected_output_path)],
                cwd=str(module_dir), capture_output=True, text=True, timeout=120,
            )
            self.assertNotEqual(rejected.returncode, 0, rejected.stdout)
            self.assertIn(
                "attempt_records[0] has malformed fields", rejected.stderr
            )
            self.assertFalse(rejected_output_path.exists())
            self.assertEqual(checkpoint_path.read_bytes(), invalid_bytes)
            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), invalid_bytes)


    def test_cli_resume_rejects_completed_checkpoint_without_overall_status_and_allows_retry(self):
        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        case = json.loads(example_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.json"
            checkpoint_path = root / "checkpoint.json"
            initial_output_path = root / "initial-result.json"
            rejected_output_path = root / "rejected-result.json"
            resumed_output_path = root / "resumed-result.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")
            command = [
                sys.executable, str(tool_path), str(input_path),
                "--checkpoint", str(checkpoint_path),
            ]
            initial = subprocess.run(
                command + ["--output", str(initial_output_path)],
                cwd=str(module_dir), capture_output=True, text=True, timeout=120,
            )
            self.assertEqual(initial.returncode, 0, initial.stderr)
            original = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(original["status"], "COMPLETED")
            self.assertIs(type(original["completed_overall_status"]), str)
            completed_status = original["completed_overall_status"]

            invalid = dict(original)
            invalid.pop("completed_overall_status")
            invalid.pop("integrity_sha256", None)
            invalid["integrity_sha256"] = bootstrap_precision._canonical_sha256(
                invalid
            )
            checkpoint_path.write_text(
                json.dumps(invalid, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            invalid_bytes = checkpoint_path.read_bytes()

            rejected = subprocess.run(
                command + ["--output", str(rejected_output_path)],
                cwd=str(module_dir), capture_output=True, text=True, timeout=120,
            )
            self.assertNotEqual(rejected.returncode, 0, rejected.stdout)
            self.assertIn(
                "completed_overall_status is required for COMPLETED status",
                rejected.stderr,
            )
            self.assertFalse(rejected_output_path.exists())
            self.assertEqual(checkpoint_path.read_bytes(), invalid_bytes)
            with _checkpoint_lock(checkpoint_path, case):
                self.assertEqual(checkpoint_path.read_bytes(), invalid_bytes)

            invalid["completed_overall_status"] = completed_status
            invalid.pop("integrity_sha256", None)
            invalid["integrity_sha256"] = bootstrap_precision._canonical_sha256(
                invalid
            )
            checkpoint_path.write_text(
                json.dumps(invalid, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            resumed = subprocess.run(
                command + ["--output", str(resumed_output_path)],
                cwd=str(module_dir), capture_output=True, text=True, timeout=120,
            )
            self.assertEqual(resumed.returncode, 0, resumed.stderr)
            result = json.loads(resumed_output_path.read_text(encoding="utf-8"))
            self.assertTrue(result["checkpointing"]["resumed_existing_checkpoint"])
            self.assertEqual(result["checkpointing"]["resume_count"], 1)
            persisted = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(persisted["status"], "COMPLETED")
            self.assertEqual(
                persisted["completed_overall_status"], completed_status
            )


class BootstrapReplicateProgressSnapshotTests(unittest.TestCase):
    def test_progress_callback_receives_attempt_and_matching_rng_snapshot(self):
        case = _case(20)
        callback_snapshots = []
        rng_states_after_simulation = []
        real_simulate_runs = bootstrap._simulate_runs

        def capture_rng_after_simulation(prepared_runs, null_means, rng):
            simulated = real_simulate_runs(prepared_runs, null_means, rng)
            rng_states_after_simulation.append(
                bootstrap._random_state_to_json(rng.getstate())
            )
            return simulated

        def capture_progress_snapshot(updated_state):
            snapshot_index = len(callback_snapshots)
            self.assertEqual(
                len(updated_state["attempt_records"]),
                snapshot_index + 1,
            )
            self.assertEqual(
                updated_state["rng_state"],
                rng_states_after_simulation[snapshot_index],
                "progress callback must observe the RNG state after the same attempt",
            )
            callback_snapshots.append(
                json.loads(json.dumps(updated_state))
            )

        with patch.object(
            bootstrap,
            "_simulate_runs",
            side_effect=capture_rng_after_simulation,
        ):
            uninterrupted = calibrate_profile_likelihood_thresholds_incremental(
                case, {}, capture_progress_snapshot
            )

        self.assertEqual(len(callback_snapshots), 20)
        self.assertEqual(len(rng_states_after_simulation), 20)
        for index, snapshot in enumerate(callback_snapshots, start=1):
            self.assertEqual(len(snapshot["attempt_records"]), index)
            self.assertEqual(
                snapshot["rng_state"],
                rng_states_after_simulation[index - 1],
            )

        # Restore a serialized mid-run snapshot. The suffix must be identical
        # to the uninterrupted execution, with only the uncached suffix run.
        restored = json.loads(json.dumps(callback_snapshots[6]))
        with patch(
            "servo_motor_thermal_profile_bootstrap._simulate_runs",
            wraps=bootstrap._simulate_runs,
        ) as resumed_simulation:
            resumed = calibrate_profile_likelihood_thresholds_incremental(
                case, restored
            )

        self.assertEqual(resumed_simulation.call_count, 13)
        self.assertEqual(len(restored["attempt_records"]), 20)
        self.assertEqual(
            resumed["null_value_calibrations"][0][
                "bootstrap_likelihood_ratio_statistics"
            ],
            uninterrupted["null_value_calibrations"][0][
                "bootstrap_likelihood_ratio_statistics"
            ],
        )
        self.assertEqual(
            restored["rng_state"],
            callback_snapshots[-1]["rng_state"],
        )


    def test_distinct_checkpoint_processes_racing_on_shared_output_are_last_writer_wins(self):
        if os.name != "posix" or bootstrap_precision.fcntl is None:
            self.skipTest("requires POSIX dir_fd output publication and checkpoint flock")

        module_dir = Path(__file__).resolve().parent
        tool_path = module_dir / "servo_motor_thermal_profile_bootstrap_precision.py"
        example_path = (
            module_dir.parent / "examples"
            / "servo-motor-thermal-profile-bootstrap-precision-synthetic-input-v1.json"
        )
        base_case = json.loads(example_path.read_text(encoding="utf-8"))

        cases = {}
        for writer, seed_base in (("writer-a", 31001), ("writer-b", 42001)):
            case = dict(base_case)
            case["case_id"] = f"{base_case['case_id']}-{writer}"
            case["random_seeds"] = [seed_base, seed_base + 1]
            cases[writer] = case

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            control = root / "barrier"
            control.mkdir()
            output_path = root / "shared-result.json"
            input_paths = {}
            checkpoint_paths = {}
            for writer, case in cases.items():
                input_path = root / f"{writer}-input.json"
                checkpoint_path = root / f"{writer}-checkpoint.json"
                input_path.write_text(json.dumps(case), encoding="utf-8")
                input_paths[writer] = input_path
                checkpoint_paths[writer] = checkpoint_path

            launcher = r'''import os
import runpy
import sys
import time
from pathlib import Path

tool_path = sys.argv[1]
cli_arguments = sys.argv[2:]
sys.path.insert(0, os.path.dirname(tool_path))
sys.argv = [tool_path] + cli_arguments

writer = os.environ["SERVO_TEST_OUTPUT_WRITER"]
control = Path(os.environ["SERVO_TEST_OUTPUT_CONTROL_DIR"])
output_name = Path(os.environ["SERVO_TEST_OUTPUT_PATH"]).name
_real_replace = os.replace

def _replace_with_shared_output_barrier(src, dst, *args, **kwargs):
    try:
        source_name = os.path.basename(os.fspath(src))
        destination_name = os.path.basename(os.fspath(dst))
    except (TypeError, ValueError):
        source_name = ""
        destination_name = ""
    is_shared_output = (
        kwargs.get("src_dir_fd") is not None
        and kwargs.get("dst_dir_fd") is not None
        and destination_name == output_name
        and source_name.startswith("." + output_name + ".")
    )
    if not is_shared_output:
        return _real_replace(src, dst, *args, **kwargs)

    source_fd = os.open(src, os.O_RDONLY, dir_fd=kwargs["src_dir_fd"])
    with os.fdopen(source_fd, "rb") as source_file:
        staged_payload = source_file.read()
    (control / (writer + ".staged.json")).write_bytes(staged_payload)
    (control / (writer + ".ready")).write_text("ready\n", encoding="utf-8")

    deadline = time.monotonic() + 180
    release_path = control / (writer + ".release")
    while not release_path.exists():
        if time.monotonic() >= deadline:
            raise TimeoutError("timed out waiting for deterministic output release")
        time.sleep(0.01)

    result = _real_replace(src, dst, *args, **kwargs)
    (control / (writer + ".replaced")).write_text("replaced\n", encoding="utf-8")
    return result

os.replace = _replace_with_shared_output_barrier
runpy.run_path(tool_path, run_name="__main__")
'''

            environment_base = dict(os.environ)
            existing_pythonpath = environment_base.get("PYTHONPATH", "")
            environment_base["PYTHONPATH"] = str(module_dir) + (
                os.pathsep + existing_pythonpath if existing_pythonpath else ""
            )
            processes = {}
            try:
                for writer in ("writer-a", "writer-b"):
                    environment = dict(environment_base)
                    environment["SERVO_TEST_OUTPUT_WRITER"] = writer
                    environment["SERVO_TEST_OUTPUT_CONTROL_DIR"] = str(control)
                    environment["SERVO_TEST_OUTPUT_PATH"] = str(output_path)
                    command = [
                        sys.executable, "-c", launcher, str(tool_path),
                        str(input_paths[writer]),
                        "--checkpoint", str(checkpoint_paths[writer]),
                        "--checkpoint-every-replicates", "100",
                        "--output", str(output_path),
                    ]
                    processes[writer] = subprocess.Popen(
                        command,
                        cwd=str(module_dir),
                        env=environment,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                    )

                deadline = time.monotonic() + 180
                ready_paths = [
                    control / "writer-a.ready",
                    control / "writer-b.ready",
                ]
                while not all(path.is_file() for path in ready_paths):
                    for writer, process in processes.items():
                        if process.poll() is not None:
                            stdout, stderr = process.communicate(timeout=5)
                            self.fail(
                                f"{writer} exited before the shared-output barrier: "
                                f"returncode={process.returncode}, stderr={stderr}, stdout={stdout}"
                            )
                    if time.monotonic() >= deadline:
                        self.fail("both CLI processes did not reach the shared-output barrier")
                    time.sleep(0.01)

                # Both writers have already staged a complete JSON document and
                # passed the final target stat while the basename is still absent.
                self.assertFalse(output_path.exists())
                staged_a = (control / "writer-a.staged.json").read_bytes()
                staged_b = (control / "writer-b.staged.json").read_bytes()
                self.assertNotEqual(staged_a, staged_b)
                result_a = json.loads(staged_a.decode("utf-8"))
                result_b = json.loads(staged_b.decode("utf-8"))
                self.assertEqual(
                    result_a["checkpointing"]["checkpoint_path"],
                    str(checkpoint_paths["writer-a"].resolve()),
                )
                self.assertEqual(
                    result_b["checkpointing"]["checkpoint_path"],
                    str(checkpoint_paths["writer-b"].resolve()),
                )

                # Force A to publish and exit before B is allowed to replace it.
                (control / "writer-a.release").touch()
                stdout_a, stderr_a = processes["writer-a"].communicate(timeout=180)
                self.assertEqual(
                    processes["writer-a"].returncode, 0,
                    f"writer-a failed: {stderr_a}; {stdout_a}",
                )
                self.assertEqual(output_path.read_bytes(), staged_a)
                self.assertTrue((control / "writer-a.replaced").is_file())
                self.assertFalse((control / "writer-b.replaced").exists())

                # B passed its target check before A's replace. It still commits
                # successfully and atomically replaces A's complete result.
                (control / "writer-b.release").touch()
                stdout_b, stderr_b = processes["writer-b"].communicate(timeout=180)
                self.assertEqual(
                    processes["writer-b"].returncode, 0,
                    f"writer-b failed: {stderr_b}; {stdout_b}",
                )
                self.assertTrue((control / "writer-b.replaced").is_file())
                final_bytes = output_path.read_bytes()
                self.assertEqual(final_bytes, staged_b)
                self.assertNotEqual(final_bytes, staged_a)
                final_result = json.loads(final_bytes.decode("utf-8"))
                self.assertEqual(
                    final_result["checkpointing"]["checkpoint_path"],
                    str(checkpoint_paths["writer-b"].resolve()),
                )

                checkpoint_a = json.loads(
                    checkpoint_paths["writer-a"].read_text(encoding="utf-8")
                )
                checkpoint_b = json.loads(
                    checkpoint_paths["writer-b"].read_text(encoding="utf-8")
                )
                self.assertEqual(checkpoint_a["status"], "COMPLETED")
                self.assertEqual(checkpoint_b["status"], "COMPLETED")
                self.assertNotEqual(
                    checkpoint_a["run_definition_sha256"],
                    checkpoint_b["run_definition_sha256"],
                )
                self.assertEqual(
                    result_a["checkpointing"]["status"], "COMPLETED"
                )
                self.assertEqual(
                    result_b["checkpointing"]["status"], "COMPLETED"
                )


            finally:
                for process in processes.values():
                    if process.poll() is None:
                        process.terminate()
                        try:
                            process.communicate(timeout=10)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.communicate(timeout=5)


if __name__ == "__main__":
    unittest.main()
