#!/usr/bin/env python3
"""Isolated multi-axis trajectory interruption/reconciliation model."""
from __future__ import annotations
import unittest
from dataclasses import dataclass, field

AXIS_STATES = {"NOT_STARTED", "ACCEPTED", "EXECUTING", "PARTIAL",
               "COMPLETED", "STOPPING", "STOPPED", "UNKNOWN", "FAULTED"}

@dataclass
class AxisProgress:
    state: str = "NOT_STARTED"
    checkpoint: int = 0
    actual_position: float | None = None
    trusted_feedback: bool = False

@dataclass
class Trajectory:
    trajectory_id: str
    axes: dict[str, AxisProgress]
    state: str = "PREPARED"
    cancel_requested: bool = False
    group_checkpoint: int | None = None
    history: list[str] = field(default_factory=list)

    def start(self):
        if self.state != "PREPARED":
            raise ValueError("trajectory can only start once")
        if not self.axes:
            raise ValueError("trajectory requires axes")
        self.state = "EXECUTING"
        for p in self.axes.values():
            p.state = "EXECUTING"
        self.history.append("STARTED")

    def update_axis(self, axis, state, checkpoint, actual_position=None,
                    trusted_feedback=False):
        if axis not in self.axes or state not in AXIS_STATES:
            raise ValueError("unknown axis or state")
        if checkpoint < self.axes[axis].checkpoint:
            raise ValueError("axis checkpoint cannot move backwards")
        p = self.axes[axis]
        p.state, p.checkpoint = state, checkpoint
        p.actual_position, p.trusted_feedback = actual_position, trusted_feedback
        self._derive_group_state()

    def request_cancel(self):
        if self.state not in {"EXECUTING", "CANCELING", "PARTIAL", "UNKNOWN"}:
            raise ValueError("cancel not valid in current state")
        self.cancel_requested = True
        self.state = "CANCELING"
        self.history.append("CANCEL_REQUESTED")

    def _derive_group_state(self):
        states = {p.state for p in self.axes.values()}
        if "UNKNOWN" in states or "FAULTED" in states:
            self.state = "RECONCILIATION_REQUIRED"
        elif all(s == "COMPLETED" for s in states):
            self.state = "COMPLETED"
        elif self.cancel_requested:
            if all(s in {"STOPPED", "COMPLETED"} for s in states):
                self.state = "INTERRUPTED"
            else:
                self.state = "CANCELING"
        elif any(s in {"PARTIAL", "STOPPING", "STOPPED"} for s in states):
            self.state = "PARTIAL"
        elif any(s == "EXECUTING" for s in states):
            self.state = "EXECUTING"

    def reconcile(self, reports: dict[str, tuple[str, int, float]], trusted: bool):
        if self.state not in {"RECONCILIATION_REQUIRED", "CANCELING", "PARTIAL"}:
            raise ValueError("no interrupted/uncertain state to reconcile")
        if not trusted or set(reports) != set(self.axes):
            raise ValueError("trusted complete axis snapshot required")
        for axis, (state, checkpoint, position) in reports.items():
            if state not in AXIS_STATES or state == "UNKNOWN":
                raise ValueError("reported axis state is not actionable")
            p = self.axes[axis]
            if checkpoint < 0:
                raise ValueError("invalid checkpoint")
            p.state, p.checkpoint = state, checkpoint
            p.actual_position, p.trusted_feedback = position, True
        self._derive_group_state()
        if self.state not in {"INTERRUPTED", "COMPLETED", "PARTIAL"}:
            raise ValueError("reconciliation did not produce a stable group state")

    def establish_group_checkpoint(self, checkpoint: int):
        if self.state not in {"INTERRUPTED", "PARTIAL"}:
            raise ValueError("group checkpoint requires stable interrupted state")
        if not all(p.trusted_feedback and p.state in {"STOPPED", "COMPLETED"}
                   for p in self.axes.values()):
            raise ValueError("all axes need trusted stopped/completed feedback")
        if any(p.checkpoint < checkpoint for p in self.axes.values()):
            raise ValueError("group checkpoint exceeds an axis checkpoint")
        self.group_checkpoint = checkpoint
        self.history.append(f"GROUP_CHECKPOINT:{checkpoint}")

    def authorize_resume(self, checkpoint: int):
        if self.state != "INTERRUPTED" or self.group_checkpoint != checkpoint:
            raise ValueError("resume requires reconciled common checkpoint")
        if not all(p.trusted_feedback and p.state in {"STOPPED", "COMPLETED"}
                   for p in self.axes.values()):
            raise ValueError("all axes must be reconciled")
        self.state = "RESUME_AUTHORIZED"
        self.history.append(f"RESUME_AUTHORIZED:{checkpoint}")

class MultiAxisInterruptionTests(unittest.TestCase):
    def make(self):
        t = Trajectory("traj-1", {"x": AxisProgress(), "y": AxisProgress()})
        t.start()
        return t

    def test_cancel_request_is_not_proof_all_axes_stopped(self):
        t = self.make()
        t.request_cancel()
        t.update_axis("x", "STOPPED", 4, 10.0, True)
        self.assertEqual(t.state, "CANCELING")
        self.assertEqual(t.axes["y"].state, "EXECUTING")

    def test_partial_axis_completion_does_not_complete_group(self):
        t = self.make()
        t.update_axis("x", "COMPLETED", 10, 100.0, True)
        t.update_axis("y", "PARTIAL", 6, 60.0, True)
        self.assertEqual(t.state, "PARTIAL")

    def test_unknown_axis_forces_reconciliation_required(self):
        t = self.make()
        t.update_axis("x", "UNKNOWN", 3)
        self.assertEqual(t.state, "RECONCILIATION_REQUIRED")

    def test_untrusted_snapshot_cannot_reconcile(self):
        t = self.make()
        t.update_axis("x", "UNKNOWN", 3)
        reports = {"x": ("STOPPED", 3, 30.0), "y": ("STOPPED", 3, 30.0)}
        with self.assertRaises(ValueError):
            t.reconcile(reports, trusted=False)

    def test_incomplete_snapshot_cannot_reconcile_group(self):
        t = self.make()
        t.request_cancel()
        with self.assertRaises(ValueError):
            t.reconcile({"x": ("STOPPED", 4, 10.0)}, trusted=True)

    def test_resume_requires_every_axis_stopped_or_completed(self):
        t = self.make()
        t.request_cancel()
        t.reconcile({"x": ("STOPPED", 4, 10.0),
                     "y": ("STOPPED", 4, 20.0)}, trusted=True)
        t.establish_group_checkpoint(4)
        t.authorize_resume(4)
        self.assertEqual(t.state, "RESUME_AUTHORIZED")

    def test_mixed_checkpoints_cannot_claim_common_group_checkpoint(self):
        t = self.make()
        t.request_cancel()
        t.reconcile({"x": ("STOPPED", 5, 10.0),
                     "y": ("STOPPED", 3, 20.0)}, trusted=True)
        with self.assertRaises(ValueError):
            t.establish_group_checkpoint(4)

    def test_completed_axis_may_be_part_of_stable_group_checkpoint(self):
        t = self.make()
        t.request_cancel()
        t.reconcile({"x": ("COMPLETED", 8, 80.0),
                     "y": ("STOPPED", 8, 75.0)}, trusted=True)
        t.establish_group_checkpoint(8)
        t.authorize_resume(8)
        self.assertEqual(t.state, "RESUME_AUTHORIZED")

    def test_axis_checkpoint_cannot_move_backwards(self):
        t = self.make()
        t.update_axis("x", "PARTIAL", 7, 70.0, True)
        with self.assertRaises(ValueError):
            t.update_axis("x", "STOPPED", 6, 60.0, True)

    def test_all_axes_completed_is_required_for_group_completion(self):
        t = self.make()
        t.update_axis("x", "COMPLETED", 10, 100.0, True)
        self.assertNotEqual(t.state, "COMPLETED")
        t.update_axis("y", "COMPLETED", 10, 100.0, True)
        self.assertEqual(t.state, "COMPLETED")

    def test_resume_with_wrong_checkpoint_rejected(self):
        t = self.make()
        t.request_cancel()
        t.reconcile({"x": ("STOPPED", 5, 10.0),
                     "y": ("STOPPED", 5, 20.0)}, trusted=True)
        t.establish_group_checkpoint(5)
        with self.assertRaises(ValueError):
            t.authorize_resume(4)

if __name__ == "__main__":
    unittest.main(verbosity=2)
