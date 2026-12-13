import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from inspect_servo_run_lifecycle import inspect_run_directory, inventory_runs


class RunLifecycleInventoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "runs"
        self.root.mkdir()
        self.now = datetime(2026, 12, 13, 12, tzinfo=timezone.utc)

    def make_run(self, name="run-1", status=None, output=True, lock=False):
        run = self.root / name
        for part in ("input", "checkpoint", "output", "logs", "metadata"):
            (run / part).mkdir(parents=True, exist_ok=True)
        manifest = {
            "format": "servo-run-directory-manifest",
            "version": 1,
            "run_directory_id": name,
            "created_at_utc": "2026-12-13T10:00:00.000000Z",
            "layout": {
                "input_json": "input/case.json",
                "checkpoint": "checkpoint/bootstrap-checkpoint.json",
                "output_json": "output/result.json",
                "stdout_log": "logs/stdout.log",
                "stderr_log": "logs/stderr.log",
                "manifest": "metadata/run.json",
            },
        }
        (run / "metadata/run.json").write_text(json.dumps(manifest), encoding="utf-8")
        checkpoint_path = run / "checkpoint/bootstrap-checkpoint.json"
        if status:
            checkpoint_path.write_text(json.dumps({"status": status}), encoding="utf-8")
        if output:
            (run / "output/result.json").write_text(json.dumps({
                "checkpointing": {
                    "status": "COMPLETED",
                    "checkpoint_path": str(checkpoint_path.resolve()),
                }
            }), encoding="utf-8")
        if lock:
            (run / "checkpoint/bootstrap-checkpoint.json.lock").write_text("{}", encoding="utf-8")
        return run

    def test_completed_requires_matching_output_and_checkpoint_path(self):
        run = self.make_run(status="COMPLETED")
        row = inspect_run_directory(run, now=self.now)
        self.assertEqual(row["state"], "COMPLETED")
        self.assertEqual(row["recommendation"], "REVIEW_FOR_ARCHIVE_AFTER_RETENTION")
        self.assertFalse(row["mutated"])

    def test_completed_checkpoint_without_output_is_inconsistent(self):
        run = self.make_run(status="COMPLETED", output=False)
        self.assertEqual(inspect_run_directory(run, now=self.now)["state"], "COMPLETION_INCONSISTENT")

    def test_completed_output_pointing_elsewhere_is_inconsistent(self):
        run = self.make_run(status="COMPLETED")
        path = run / "output/result.json"
        data = json.loads(path.read_text())
        data["checkpointing"]["checkpoint_path"] = "/tmp/other-checkpoint.json"
        path.write_text(json.dumps(data))
        self.assertEqual(inspect_run_directory(run, now=self.now)["state"], "COMPLETION_INCONSISTENT")

    def test_in_progress_without_lock_is_interrupted_or_idle_not_active(self):
        run = self.make_run(status="IN_PROGRESS", output=False)
        self.assertEqual(inspect_run_directory(run, now=self.now)["state"], "INTERRUPTED_OR_IDLE")

    def test_missing_checkpoint_and_lock_is_allocated(self):
        run = self.make_run(status=None, output=False)
        self.assertEqual(inspect_run_directory(run, now=self.now)["state"], "ALLOCATED_OR_NOT_STARTED")

    def test_existing_unheld_lock_sidecar_is_not_deleted(self):
        run = self.make_run(status="IN_PROGRESS", output=False, lock=True)
        row = inspect_run_directory(run, now=self.now)
        self.assertIn(row["lock_state"], ("unheld", "unsupported"))
        self.assertTrue((run / "checkpoint/bootstrap-checkpoint.json.lock").exists())

    @unittest.skipUnless(os.name == "posix", "flock requires POSIX")
    def test_held_lock_is_active(self):
        import fcntl
        run = self.make_run(status="IN_PROGRESS", output=False, lock=True)
        lock_path = run / "checkpoint/bootstrap-checkpoint.json.lock"
        with lock_path.open("r") as stream:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                row = inspect_run_directory(run, now=self.now)
                self.assertEqual(row["lock_state"], "held")
                self.assertEqual(row["state"], "ACTIVE_LOCKED")
            finally:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)

    def test_malformed_manifest_is_unknown_and_not_eligible(self):
        run = self.make_run(status="COMPLETED")
        (run / "metadata/run.json").write_text("{broken", encoding="utf-8")
        row = inspect_run_directory(run, now=self.now)
        self.assertEqual(row["state"], "UNKNOWN")
        self.assertEqual(row["recommendation"], "MANUAL_REVIEW")

    def test_inventory_skips_symlinked_children(self):
        self.make_run(status="COMPLETED")
        target = Path(self.tmp.name) / "outside-target"
        target.mkdir()
        try:
            (self.root / "linked-run").symlink_to(target, target_is_directory=True)
        except OSError:
            self.skipTest("symlink creation unavailable")
        rows = inventory_runs(self.root, now=self.now)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["run_directory_id"], "run-1")

    def test_future_timestamp_age_is_clamped_to_zero(self):
        run = self.make_run(status="COMPLETED")
        manifest_path = run / "metadata/run.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["created_at_utc"] = "2026-12-14T10:00:00Z"
        manifest_path.write_text(json.dumps(manifest))
        row = inspect_run_directory(run, now=self.now)
        self.assertEqual(row["age_seconds"], 0)


if __name__ == "__main__":
    unittest.main()
