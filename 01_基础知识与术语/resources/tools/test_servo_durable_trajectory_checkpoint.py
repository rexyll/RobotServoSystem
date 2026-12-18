#!/usr/bin/env python3
"""Crash/restart and trajectory-version fencing model; no hardware I/O."""
from __future__ import annotations
import sqlite3
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE trajectory (
 trajectory_id TEXT PRIMARY KEY, version INTEGER NOT NULL,
 execution_attempt INTEGER NOT NULL, state TEXT NOT NULL,
 group_checkpoint INTEGER, snapshot_generation INTEGER NOT NULL);
CREATE TABLE axis_checkpoint (
 trajectory_id TEXT NOT NULL, version INTEGER NOT NULL, axis TEXT NOT NULL,
 checkpoint INTEGER NOT NULL, state TEXT NOT NULL, position REAL,
 feedback_epoch TEXT NOT NULL, trusted INTEGER NOT NULL,
 PRIMARY KEY (trajectory_id, version, axis));
"""

class Store:
    def __init__(self, path):
        self.path = str(path)
        with self.connect() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        try:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("PRAGMA foreign_keys=ON")
            yield db
        except Exception:
            db.rollback()
            raise
        else:
            db.commit()
        finally:
            db.close()

    def prepare(self, tid, version, axes):
        with self.connect() as db:
            db.execute("INSERT INTO trajectory VALUES(?,?,1,'PREPARED',NULL,0)",
                       (tid, version))
            for axis in axes:
                db.execute("""INSERT INTO axis_checkpoint
                    VALUES(?,?,?,0,'NOT_STARTED',NULL,'boot-1',0)""",
                    (tid, version, axis))

    def commit_group_snapshot(self, tid, version, generation, checkpoint,
                              reports, fail_before_commit=False):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT version,snapshot_generation FROM trajectory WHERE trajectory_id=?",
                             (tid,)).fetchone()
            if row is None or row[0] != version:
                raise ValueError("stale trajectory version")
            if generation <= row[1]:
                raise ValueError("snapshot generation must increase")
            expected = {r[0] for r in db.execute(
                "SELECT axis FROM axis_checkpoint WHERE trajectory_id=? AND version=?",
                (tid, version))}
            if set(reports) != expected:
                raise ValueError("complete axis set required")
            for axis, (axis_cp, state, position, epoch, trusted) in reports.items():
                if not trusted or state not in {"STOPPED", "COMPLETED"}:
                    raise ValueError("trusted stable device feedback required")
                previous = db.execute("""SELECT checkpoint FROM axis_checkpoint
                    WHERE trajectory_id=? AND version=? AND axis=?""",
                    (tid, version, axis)).fetchone()[0]
                if axis_cp < previous or axis_cp < checkpoint:
                    raise ValueError("axis checkpoint regression or group mismatch")
                db.execute("""UPDATE axis_checkpoint SET checkpoint=?,state=?,position=?,
                    feedback_epoch=?,trusted=? WHERE trajectory_id=? AND version=? AND axis=?""",
                    (axis_cp, state, position, epoch, int(trusted), tid, version, axis))
            db.execute("""UPDATE trajectory SET state='INTERRUPTED',group_checkpoint=?,
                snapshot_generation=? WHERE trajectory_id=? AND version=?""",
                (checkpoint, generation, tid, version))
            if fail_before_commit:
                db.rollback()
                return "ROLLED_BACK"
            db.commit()
            return "COMMITTED"

    def restart_view(self, tid):
        with self.connect() as db:
            trajectory = db.execute("""SELECT version,execution_attempt,state,
                group_checkpoint,snapshot_generation FROM trajectory WHERE trajectory_id=?""",
                (tid,)).fetchone()
            axes = db.execute("""SELECT version,axis,checkpoint,state,position,
                feedback_epoch,trusted FROM axis_checkpoint
                WHERE trajectory_id=? ORDER BY axis""", (tid,)).fetchall()
            return trajectory, axes

    def authorize_resume(self, tid, requested_version, requested_checkpoint,
                         device_epoch_by_axis):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("""SELECT version,execution_attempt,state,group_checkpoint
                FROM trajectory WHERE trajectory_id=?""", (tid,)).fetchone()
            if row is None or row[0] != requested_version:
                raise ValueError("stale trajectory version")
            if row[2] != "INTERRUPTED" or row[3] != requested_checkpoint:
                raise ValueError("durable common checkpoint required")
            axes = db.execute("""SELECT axis,checkpoint,state,feedback_epoch,trusted
                FROM axis_checkpoint WHERE trajectory_id=? AND version=?""",
                (tid, requested_version)).fetchall()
            if set(device_epoch_by_axis) != {r[0] for r in axes}:
                raise ValueError("device epoch snapshot incomplete")
            for axis, cp, state, epoch, trusted in axes:
                if not trusted or state not in {"STOPPED", "COMPLETED"}:
                    raise ValueError("durable axis feedback not stable")
                if device_epoch_by_axis[axis] != epoch:
                    raise ValueError("device reboot/epoch mismatch")
                if cp < requested_checkpoint:
                    raise ValueError("axis behind group checkpoint")
            db.execute("""UPDATE trajectory SET execution_attempt=execution_attempt+1,
                state='RESUME_AUTHORIZED' WHERE trajectory_id=?""", (tid,))
            db.commit()
            return row[1] + 1

class DurableCheckpointTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "servo.db")
        self.store.prepare("T-1", 7, ["axis-a", "axis-b"])
        self.reports = {
            "axis-a": (12, "STOPPED", 120.0, "boot-1", True),
            "axis-b": (12, "COMPLETED", 240.0, "boot-1", True),
        }

    def tearDown(self):
        self.tmp.cleanup()

    def test_crash_before_commit_leaves_previous_snapshot(self):
        self.assertEqual(self.store.commit_group_snapshot(
            "T-1", 7, 1, 12, self.reports, fail_before_commit=True), "ROLLED_BACK")
        row, axes = self.store.restart_view("T-1")
        self.assertEqual(row[2:], ("PREPARED", None, 0))
        self.assertTrue(all(a[2] == 0 for a in axes))

    def test_commit_then_process_crash_reloads_whole_group_snapshot(self):
        self.store.commit_group_snapshot("T-1", 7, 1, 12, self.reports)
        row, axes = self.store.restart_view("T-1")
        self.assertEqual(row[2:], ("INTERRUPTED", 12, 1))
        self.assertEqual({a[2] for a in axes}, {12})

    def test_partial_axis_set_rejected_without_partial_write(self):
        with self.assertRaises(ValueError):
            self.store.commit_group_snapshot("T-1", 7, 1, 12,
                {"axis-a": self.reports["axis-a"]})
        row, axes = self.store.restart_view("T-1")
        self.assertEqual(row[2], "PREPARED")
        self.assertTrue(all(a[2] == 0 for a in axes))

    def test_untrusted_axis_feedback_rejected(self):
        bad = dict(self.reports)
        bad["axis-b"] = (12, "STOPPED", 240.0, "boot-1", False)
        with self.assertRaises(ValueError):
            self.store.commit_group_snapshot("T-1", 7, 1, 12, bad)

    def test_group_checkpoint_must_not_exceed_any_axis(self):
        bad = dict(self.reports)
        bad["axis-b"] = (11, "STOPPED", 240.0, "boot-1", True)
        with self.assertRaises(ValueError):
            self.store.commit_group_snapshot("T-1", 7, 1, 12, bad)

    def test_stale_snapshot_generation_rejected(self):
        self.store.commit_group_snapshot("T-1", 7, 1, 12, self.reports)
        with self.assertRaises(ValueError):
            self.store.commit_group_snapshot("T-1", 7, 1, 12, self.reports)

    def test_old_trajectory_version_cannot_commit(self):
        with self.assertRaises(ValueError):
            self.store.commit_group_snapshot("T-1", 6, 1, 12, self.reports)

    def test_resume_increments_attempt_only_after_reconciliation(self):
        self.store.commit_group_snapshot("T-1", 7, 1, 12, self.reports)
        attempt = self.store.authorize_resume("T-1", 7, 12,
            {"axis-a": "boot-1", "axis-b": "boot-1"})
        self.assertEqual(attempt, 2)
        self.assertEqual(self.store.restart_view("T-1")[0][2], "RESUME_AUTHORIZED")

    def test_device_reboot_epoch_mismatch_blocks_resume(self):
        self.store.commit_group_snapshot("T-1", 7, 1, 12, self.reports)
        with self.assertRaises(ValueError):
            self.store.authorize_resume("T-1", 7, 12,
                {"axis-a": "boot-2", "axis-b": "boot-1"})

    def test_missing_device_axis_report_blocks_resume(self):
        self.store.commit_group_snapshot("T-1", 7, 1, 12, self.reports)
        with self.assertRaises(ValueError):
            self.store.authorize_resume("T-1", 7, 12, {"axis-a": "boot-1"})

    def test_resume_checkpoint_mismatch_blocks_resume(self):
        self.store.commit_group_snapshot("T-1", 7, 1, 12, self.reports)
        with self.assertRaises(ValueError):
            self.store.authorize_resume("T-1", 7, 11,
                {"axis-a": "boot-1", "axis-b": "boot-1"})

if __name__ == "__main__":
    unittest.main(verbosity=2)
