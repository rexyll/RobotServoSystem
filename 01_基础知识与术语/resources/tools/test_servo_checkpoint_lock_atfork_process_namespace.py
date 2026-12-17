"""Real os.fork() tests for process-scoped cleanup operation ledgers.

This is an isolated knowledge-base model, not production servo code.
"""
from __future__ import annotations

import os
import unittest
from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock


@dataclass(frozen=True)
class OperationIdentity:
    pid: int
    fork_generation: int
    operation_id: int


class ForkScopedLedger:
    """In-memory ledger whose child process starts a fresh identity namespace."""

    def __init__(self):
        self._pid = os.getpid()
        self._fork_generation = 0
        self._lock_epoch = 0
        self._lock = Lock()
        self._last_accepted = 0
        self._active = None
        self._completed = OrderedDict()
        os.register_at_fork(
            before=self._before_fork,
            after_in_parent=self._after_parent,
            after_in_child=self._after_child,
        )

    def _before_fork(self):
        # Quiesce this model's state while the process image is copied.
        self._lock.acquire()

    def _after_parent(self):
        self._lock.release()

    def _after_child(self):
        # The inherited lock may have been owned by a vanished parent thread.
        # Never acquire or release it in the child: replace it.
        self._lock = Lock()
        self._lock_epoch += 1
        self._pid = os.getpid()
        self._fork_generation += 1
        self._last_accepted = 0
        self._active = None
        self._completed = OrderedDict()

    @property
    def process_identity(self):
        with self._lock:
            return self._pid, self._fork_generation

    @property
    def lock_epoch(self):
        return self._lock_epoch

    def begin(self, operation_id):
        if type(operation_id) is not int or operation_id <= 0:
            raise ValueError("operation_id must be a positive integer")
        with self._lock:
            if self._active is not None:
                raise RuntimeError("operation already active")
            if operation_id <= self._last_accepted:
                raise ValueError("operation ID is not monotonic in this process")
            self._last_accepted = operation_id
            self._active = OperationIdentity(
                self._pid, self._fork_generation, operation_id
            )
            return self._active

    def complete(self, operation_id, result):
        with self._lock:
            if self._active is None or self._active.operation_id != operation_id:
                raise RuntimeError("operation is not active")
            self._completed[operation_id] = result
            self._active = None
            return self._completed[operation_id]

    def snapshot(self):
        with self._lock:
            return {
                "pid": self._pid,
                "fork_generation": self._fork_generation,
                "lock_epoch": self._lock_epoch,
                "last_accepted": self._last_accepted,
                "active": self._active,
                "completed": tuple(self._completed.items()),
            }


@unittest.skipUnless(hasattr(os, "fork") and hasattr(os, "register_at_fork"),
                     "requires POSIX os.fork and os.register_at_fork")
class ForkNamespaceTests(unittest.TestCase):
    def fork_child_snapshot(self, ledger):
        read_fd, write_fd = os.pipe()
        parent_pid = os.getpid()
        child_pid = os.fork()
        if child_pid == 0:
            try:
                os.close(read_fd)
                snap = ledger.snapshot()
                # Exercise the child's replacement lock and fresh operation ID.
                identity = ledger.begin(1)
                ledger.complete(1, "child-result")
                payload = (
                    f"{parent_pid}|{os.getpid()}|{snap['fork_generation']}|"
                    f"{snap['lock_epoch']}|{snap['last_accepted']}|"
                    f"{snap['active'] is None}|{len(snap['completed'])}|"
                    f"{identity.operation_id}|{identity.pid}"
                ).encode("ascii")
                os.write(write_fd, payload)
            finally:
                os.close(write_fd)
                os._exit(0)
        os.close(write_fd)
        chunks = []
        while True:
            chunk = os.read(read_fd, 4096)
            if not chunk:
                break
            chunks.append(chunk)
        os.close(read_fd)
        _, status = os.waitpid(child_pid, 0)
        self.assertEqual(os.waitstatus_to_exitcode(status), 0)
        return chunks[0].decode("ascii").split("|")

    def test_child_gets_new_pid_generation_and_lock_epoch(self):
        ledger = ForkScopedLedger()
        parent_pid, parent_generation = ledger.process_identity
        values = self.fork_child_snapshot(ledger)
        self.assertEqual(int(values[0]), parent_pid)
        self.assertNotEqual(int(values[1]), parent_pid)
        self.assertEqual(int(values[2]), parent_generation + 1)
        self.assertEqual(int(values[3]), 1)
        self.assertEqual(int(values[7]), 1)
        self.assertEqual(int(values[8]), int(values[1]))

    def test_child_discards_inherited_active_and_completed_records(self):
        ledger = ForkScopedLedger()
        ledger.begin(8)
        # Complete one ID, then start another so both replay and active state
        # are present in the parent snapshot at fork time.
        ledger._active = None
        ledger._completed[8] = "parent-result"
        ledger._active = ledger.begin(9)
        values = self.fork_child_snapshot(ledger)
        self.assertEqual(values[4], "0")
        self.assertEqual(values[5], "True")
        self.assertEqual(values[6], "0")
        parent = ledger.snapshot()
        self.assertEqual(parent["last_accepted"], 9)
        self.assertEqual(parent["active"].operation_id, 9)
        self.assertEqual(parent["completed"], ((8, "parent-result"),))

    def test_parent_state_is_unchanged_and_parent_namespace_can_continue(self):
        ledger = ForkScopedLedger()
        ledger.begin(4)
        ledger.complete(4, "parent-result")
        before = ledger.snapshot()
        self.fork_child_snapshot(ledger)
        after = ledger.snapshot()
        self.assertEqual(after, before)
        identity = ledger.begin(5)
        self.assertEqual(identity.pid, os.getpid())
        self.assertEqual(identity.fork_generation, 0)

    def test_child_can_reuse_numeric_id_without_colliding_with_parent_id(self):
        ledger = ForkScopedLedger()
        parent_identity = ledger.begin(1)
        ledger.complete(1, "parent-result")
        values = self.fork_child_snapshot(ledger)
        child_identity = (int(values[1]), int(values[2]), int(values[7]))
        self.assertEqual(child_identity[2], parent_identity.operation_id)
        self.assertNotEqual(child_identity[:2],
                            (parent_identity.pid, parent_identity.fork_generation))


if __name__ == "__main__":
    unittest.main(verbosity=2)
