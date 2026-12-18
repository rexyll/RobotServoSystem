#!/usr/bin/env python3
"""Isolated sequence/fencing/reboot model. No drive communication."""
from __future__ import annotations
import unittest
from dataclasses import dataclass, field

@dataclass(frozen=True)
class Command:
    axis_id: str
    device_epoch: str
    sequence: int
    command_id: str
    payload_hash: str

@dataclass
class AxisStream:
    axis_id: str
    device_epoch: str
    last_accepted: int = 0
    accepted: dict[int, tuple[str, str]] = field(default_factory=dict)

    def accept(self, command: Command) -> str:
        if command.axis_id != self.axis_id:
            return "WRONG_AXIS"
        if command.device_epoch != self.device_epoch:
            return "EPOCH_MISMATCH"
        if command.sequence <= 0:
            return "INVALID_SEQUENCE"
        identity = (command.command_id, command.payload_hash)
        prior = self.accepted.get(command.sequence)
        if prior is not None:
            return "DUPLICATE" if prior == identity else "SEQUENCE_CONFLICT"
        if command.sequence <= self.last_accepted:
            return "STALE"
        if command.sequence != self.last_accepted + 1:
            return "SEQUENCE_GAP"
        self.accepted[command.sequence] = identity
        self.last_accepted = command.sequence
        return "ACCEPTED"

    def reconcile_reboot(self, new_epoch: str, reported_last_sequence: int,
                         evidence_trusted: bool) -> None:
        if not evidence_trusted:
            raise ValueError("untrusted device state")
        if not new_epoch or new_epoch == self.device_epoch:
            raise ValueError("reboot requires a distinct epoch")
        if reported_last_sequence < 0:
            raise ValueError("invalid reported sequence")
        self.device_epoch = new_epoch
        self.last_accepted = reported_last_sequence
        self.accepted.clear()

@dataclass
class RelayLease:
    fencing_token: int = 0
    owner: str | None = None
    def acquire(self, owner: str) -> int:
        self.fencing_token += 1
        self.owner = owner
        return self.fencing_token
    def may_commit(self, token: int) -> bool:
        return token == self.fencing_token

class DeviceOutcome:
    def __init__(self):
        self.state = "PENDING"
    def sent(self):
        if self.state != "PENDING": raise ValueError("requires PENDING")
        self.state = "SENT"
    def ack_timeout(self):
        if self.state != "SENT": raise ValueError("requires SENT")
        self.state = "UNKNOWN"
    def require_reconciliation(self):
        if self.state != "UNKNOWN": raise ValueError("requires UNKNOWN")
        self.state = "RECONCILIATION_REQUIRED"
    def reconcile(self, executed: bool, evidence_trusted: bool):
        if self.state != "RECONCILIATION_REQUIRED" or not evidence_trusted:
            raise ValueError("trusted reconciliation required")
        self.state = "RECONCILED_EXECUTED" if executed else "RECONCILED_NOT_EXECUTED"
    def authorize_retry(self):
        if self.state != "RECONCILED_NOT_EXECUTED":
            raise ValueError("retry requires proof of non-execution")
        self.state = "RETRY_AUTHORIZED"

class SequenceAndRecoveryTests(unittest.TestCase):
    def cmd(self, axis="axis-1", epoch="boot-A", seq=1, cid=None, digest="h"):
        return Command(axis, epoch, seq, cid or f"cmd-{seq}", digest)

    def test_contiguous_acceptance_and_gap(self):
        s = AxisStream("axis-1", "boot-A")
        self.assertEqual(s.accept(self.cmd(seq=1)), "ACCEPTED")
        self.assertEqual(s.accept(self.cmd(seq=3)), "SEQUENCE_GAP")
        self.assertEqual(s.last_accepted, 1)
        self.assertEqual(s.accept(self.cmd(seq=2)), "ACCEPTED")

    def test_duplicate_and_sequence_identity_conflict(self):
        s = AxisStream("axis-1", "boot-A"); c = self.cmd()
        self.assertEqual(s.accept(c), "ACCEPTED")
        self.assertEqual(s.accept(c), "DUPLICATE")
        self.assertEqual(s.accept(self.cmd(cid="different")), "SEQUENCE_CONFLICT")

    def test_old_sequence_and_wrong_axis_rejected(self):
        s = AxisStream("axis-1", "boot-A")
        self.assertEqual(s.accept(self.cmd()), "ACCEPTED")
        self.assertEqual(s.accept(self.cmd(seq=2, axis="axis-2")), "WRONG_AXIS")
        self.assertEqual(s.accept(self.cmd(seq=1, cid="old")), "SEQUENCE_CONFLICT")

    def test_axes_have_independent_sequence_spaces(self):
        a = AxisStream("axis-1", "boot-A"); b = AxisStream("axis-2", "boot-B")
        self.assertEqual(a.accept(self.cmd()), "ACCEPTED")
        self.assertEqual(b.accept(self.cmd(axis="axis-2", epoch="boot-B")), "ACCEPTED")
        self.assertEqual((a.last_accepted, b.last_accepted), (1, 1))

    def test_old_relay_fencing_token_rejected(self):
        lease = RelayLease(); old = lease.acquire("old"); new = lease.acquire("new")
        self.assertFalse(lease.may_commit(old))
        self.assertTrue(lease.may_commit(new))

    def test_reboot_requires_trusted_epoch_reconciliation(self):
        s = AxisStream("axis-1", "boot-A")
        self.assertEqual(s.accept(self.cmd()), "ACCEPTED")
        with self.assertRaises(ValueError): s.reconcile_reboot("boot-B", 0, False)
        s.reconcile_reboot("boot-B", 7, True)
        self.assertEqual(s.last_accepted, 7)
        self.assertEqual(s.accept(self.cmd(epoch="boot-A", seq=2)), "EPOCH_MISMATCH")
        self.assertEqual(s.accept(self.cmd(epoch="boot-B", seq=8)), "ACCEPTED")

    def test_sequence_does_not_wrap_within_epoch(self):
        s = AxisStream("axis-1", "boot-A", last_accepted=2**63 - 1)
        self.assertEqual(s.accept(self.cmd(seq=1)), "STALE")
        with self.assertRaises(ValueError): s.reconcile_reboot("boot-B", -1, True)

    def test_ack_timeout_does_not_authorize_blind_retry(self):
        o = DeviceOutcome(); o.sent(); o.ack_timeout()
        self.assertEqual(o.state, "UNKNOWN")
        with self.assertRaises(ValueError): o.authorize_retry()
        o.require_reconciliation()
        with self.assertRaises(ValueError): o.reconcile(False, False)
        o.reconcile(False, True); o.authorize_retry()
        self.assertEqual(o.state, "RETRY_AUTHORIZED")

    def test_executed_after_ack_loss_blocks_retry(self):
        o = DeviceOutcome(); o.sent(); o.ack_timeout(); o.require_reconciliation()
        o.reconcile(True, True)
        with self.assertRaises(ValueError): o.authorize_retry()

if __name__ == "__main__":
    unittest.main(verbosity=2)
