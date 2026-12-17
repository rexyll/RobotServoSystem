"""Tests for bounded at-fork failure aggregation and recovery idempotence."""
from __future__ import annotations

import collections
import gc
import json
import os
import subprocess
import sys
import textwrap
import threading
import unittest
import weakref
from collections.abc import Callable, Iterable


class FailureLedgerDispatcher:
    """Weak-identity owner registry and bounded, per-registration failure ledger."""

    def __init__(self, *, max_failure_keys: int = 64,
                 snapshot_factory: Callable[[Iterable[tuple[int, object]]], tuple[tuple[int, object], ...]] | None = None):
        if max_failure_keys < 1:
            raise ValueError("max_failure_keys must be positive")
        self._lock = threading.Lock()
        self._owners: dict[int, tuple[weakref.ReferenceType[object], int]] = {}
        self._next_registration_token = 1
        self._epoch = 0
        self._pending_snapshot: tuple[tuple[int, object], ...] = ()
        self._pending_epoch = 0
        self._prepared = False
        self._snapshot_factory = snapshot_factory or tuple
        self._max_failure_keys = max_failure_keys
        self._ledger: collections.OrderedDict[tuple[int, str], dict[str, object]] = collections.OrderedDict()

    def register(self, owner: object) -> int:
        with self._lock:
            key = id(owner)
            current = self._owners.get(key)
            if current is not None and current[0]() is owner:
                return current[1]
            token = self._next_registration_token
            self._next_registration_token += 1
            self._owners[key] = (weakref.ref(owner), token)
            return token

    def unregister(self, owner: object) -> None:
        with self._lock:
            key = id(owner)
            current = self._owners.get(key)
            if current is not None and current[0]() is owner:
                del self._owners[key]

    def _live_entries_locked(self) -> tuple[tuple[int, object], ...]:
        live: list[tuple[int, object]] = []
        dead: list[int] = []
        for key, (ref, token) in self._owners.items():
            owner = ref()
            if owner is None:
                dead.append(key)
            else:
                live.append((token, owner))
        for key in dead:
            self._owners.pop(key, None)
        live.sort(key=lambda item: item[0])
        return tuple(live)

    def before_fork(self) -> None:
        self._lock.acquire()
        self._prepared = False
        self._pending_snapshot = ()
        self._pending_epoch = 0
        try:
            snapshot = self._snapshot_factory(self._live_entries_locked())
            self._epoch += 1
            self._pending_snapshot = snapshot
            self._pending_epoch = self._epoch
            self._prepared = True
        except BaseException:
            self._pending_snapshot = ()
            self._pending_epoch = 0
            self._prepared = False
            self._lock.release()
            raise

    def _take_snapshot(self):
        if not self._prepared:
            return None
        snapshot = self._pending_snapshot
        epoch = self._pending_epoch
        self._pending_snapshot = ()
        self._pending_epoch = 0
        self._prepared = False
        self._lock.release()
        return snapshot, epoch

    def _failure(self, token: int, phase: str, epoch: int, exc: BaseException) -> None:
        key = (token, phase)
        record = self._ledger.get(key)
        if record is None:
            if len(self._ledger) >= self._max_failure_keys:
                self._ledger.popitem(last=False)
            record = {
                "registration_token": token,
                "phase": phase,
                "state": "healthy",
                "failure_count": 0,
                "consecutive_failures": 0,
                "recovery_count": 0,
                "first_failure_epoch": 0,
                "last_failure_epoch": 0,
                "last_success_epoch": 0,
                "last_error_module": "",
                "last_error_type": "",
            }
            self._ledger[key] = record
        else:
            self._ledger.move_to_end(key)

        if record["state"] == "failed":
            record["consecutive_failures"] = int(record["consecutive_failures"]) + 1
        else:
            record["consecutive_failures"] = 1
        record["failure_count"] = int(record["failure_count"]) + 1
        if not record["first_failure_epoch"]:
            record["first_failure_epoch"] = epoch
        record["last_failure_epoch"] = epoch
        record["last_error_module"] = type(exc).__module__
        record["last_error_type"] = type(exc).__qualname__
        record["state"] = "failed"

    def _success(self, token: int, phase: str, epoch: int) -> None:
        key = (token, phase)
        record = self._ledger.get(key)
        if record is None:
            return
        self._ledger.move_to_end(key)
        if record["state"] == "failed":
            record["recovery_count"] = int(record["recovery_count"]) + 1
            record["state"] = "healthy"
            record["consecutive_failures"] = 0
        record["last_success_epoch"] = epoch

    def _dispatch(self, phase: str) -> None:
        taken = self._take_snapshot()
        if taken is None:
            return
        snapshot, epoch = taken
        for token, owner in snapshot:
            try:
                hook = getattr(owner, f"after_fork_{phase}", None)
                if hook is not None:
                    hook()
            except BaseException as exc:
                try:
                    self._failure(token, phase, epoch, exc)
                except BaseException:
                    # Failure accounting must not abort the remaining owners.
                    pass
            else:
                try:
                    self._success(token, phase, epoch)
                except BaseException:
                    pass

    def after_parent(self) -> None:
        self._dispatch("parent")

    def after_child(self) -> None:
        self._dispatch("child")

    @property
    def ledger(self) -> tuple[dict[str, object], ...]:
        return tuple(dict(record) for record in self._ledger.values())

    def lock_available(self) -> bool:
        acquired = self._lock.acquire(blocking=False)
        if acquired:
            self._lock.release()
        return acquired


class Owner:
    def __init__(self, name: str, events: list[str], error=None):
        self.name = name
        self.events = events
        self.error = error

    def after_fork_parent(self):
        self.events.append(f"parent:{self.name}")
        if self.error is not None:
            raise self.error

    def after_fork_child(self):
        self.events.append(f"child:{self.name}")
        if self.error is not None:
            raise self.error


class FailureLedgerDispatcherTests(unittest.TestCase):
    def helper(self, source: str):
        result = subprocess.run([sys.executable, "-c", textwrap.dedent(source)],
                                cwd=os.path.dirname(__file__), capture_output=True,
                                text=True, timeout=15, check=False)
        self.assertEqual(result.returncode, 0,
                         msg=f"helper rc={result.returncode}; stdout={result.stdout!r}; stderr={result.stderr!r}")
        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            self.fail(f"invalid helper JSON {exc}: {result.stdout!r}; stderr={result.stderr!r}")

    def run_cycle(self, dispatcher: FailureLedgerDispatcher):
        dispatcher.before_fork()
        dispatcher.after_parent()

    def test_repeated_failures_are_aggregated_per_registration_and_phase(self):
        events = []
        dispatcher = FailureLedgerDispatcher()
        owner = Owner("flaky", events, error=RuntimeError("repeated"))
        token = dispatcher.register(owner)
        for _ in range(5):
            self.run_cycle(dispatcher)
        self.assertEqual(events, ["parent:flaky"] * 5)
        self.assertEqual(len(dispatcher.ledger), 1)
        record = dispatcher.ledger[0]
        self.assertEqual(record["registration_token"], token)
        self.assertEqual(record["failure_count"], 5)
        self.assertEqual(record["consecutive_failures"], 5)
        self.assertEqual(record["first_failure_epoch"], 1)
        self.assertEqual(record["last_failure_epoch"], 5)
        self.assertEqual(record["state"], "failed")
        self.assertTrue(dispatcher.lock_available())

    def test_success_resets_consecutive_streak_and_later_failure_is_new_streak(self):
        events = []
        dispatcher = FailureLedgerDispatcher()
        owner = Owner("recovering", events, error=RuntimeError("first"))
        token = dispatcher.register(owner)
        self.run_cycle(dispatcher)
        self.run_cycle(dispatcher)
        owner.error = None
        self.run_cycle(dispatcher)
        owner.error = ValueError("second incident")
        self.run_cycle(dispatcher)
        record = next(item for item in dispatcher.ledger if item["registration_token"] == token)
        self.assertEqual(record["failure_count"], 3)
        self.assertEqual(record["recovery_count"], 1)
        self.assertEqual(record["consecutive_failures"], 1)
        self.assertEqual(record["first_failure_epoch"], 1)
        self.assertEqual(record["last_failure_epoch"], 4)
        self.assertEqual(record["last_success_epoch"], 3)
        self.assertEqual(record["last_error_type"], "ValueError")
        self.assertEqual(record["state"], "failed")

    def test_duplicate_after_hook_invocation_is_idempotent(self):
        events = []
        dispatcher = FailureLedgerDispatcher()
        owner = Owner("once", events, error=RuntimeError("once"))
        dispatcher.register(owner)
        dispatcher.before_fork()
        dispatcher.after_parent()
        first_ledger = dispatcher.ledger
        dispatcher.after_parent()
        dispatcher.after_child()
        self.assertEqual(events, ["parent:once"])
        self.assertEqual(dispatcher.ledger, first_ledger)
        self.assertEqual(dispatcher.ledger[0]["failure_count"], 1)
        self.assertTrue(dispatcher.lock_available())

    def test_failure_ledger_has_bounded_cardinality_and_evicts_oldest_key(self):
        events = []
        dispatcher = FailureLedgerDispatcher(max_failure_keys=2)
        owners = [Owner(str(i), events, error=RuntimeError(str(i))) for i in range(3)]
        tokens = [dispatcher.register(owner) for owner in owners]
        self.run_cycle(dispatcher)
        records = dispatcher.ledger
        self.assertEqual(len(records), 2)
        self.assertEqual([item["registration_token"] for item in records], tokens[1:])
        self.assertEqual([item["failure_count"] for item in records], [1, 1])

    def test_weak_registry_does_not_retain_owner_and_reregister_gets_new_token(self):
        dispatcher = FailureLedgerDispatcher()
        owner = Owner("temporary", [])
        first_token = dispatcher.register(owner)
        self.assertEqual(dispatcher.register(owner), first_token)
        ref = weakref.ref(owner)
        dispatcher.unregister(owner)
        del owner
        gc.collect()
        self.assertIsNone(ref())
        replacement = Owner("replacement", [])
        second_token = dispatcher.register(replacement)
        self.assertGreater(second_token, first_token)
        self.assertTrue(dispatcher.lock_available())

    @unittest.skipUnless(os.name == "posix" and hasattr(os, "fork") and hasattr(os, "register_at_fork"),
                         "requires POSIX fork and at-fork hooks")
    def test_parent_and_child_ledgers_are_process_local_across_repeated_forks(self):
        result = self.helper(r'''
            import json, os
            from test_servo_checkpoint_lock_atfork_dispatch_failure_idempotence import FailureLedgerDispatcher

            events = []
            dispatcher = FailureLedgerDispatcher()
            class Owner:
                def after_fork_parent(self):
                    events.append("parent")
                    raise RuntimeError("parent keeps failing")
                def after_fork_child(self):
                    events.append("child")
                    raise SystemExit("child keeps failing")
            owner = Owner()
            dispatcher.register(owner)
            os.register_at_fork(before=dispatcher.before_fork,
                                after_in_parent=dispatcher.after_parent,
                                after_in_child=dispatcher.after_child)
            child_reports = []
            for iteration in range(1, 4):
                read_fd, write_fd = os.pipe()
                pid = os.fork()
                if pid == 0:
                    os.close(read_fd)
                    record = next(item for item in dispatcher.ledger if item["phase"] == "child")
                    os.write(write_fd, json.dumps({"phase": record["phase"],
                                                   "failure_count": record["failure_count"],
                                                   "epoch": record["last_failure_epoch"]}).encode())
                    os.close(write_fd)
                    os._exit(0)
                os.close(write_fd)
                _, status = os.waitpid(pid, 0)
                child_reports.append(json.loads(os.read(read_fd, 65536)))
                os.close(read_fd)
                if status:
                    raise RuntimeError("child status=%s" % status)
            print(json.dumps({"parent_events": events,
                              "parent_ledger": dispatcher.ledger,
                              "child_reports": child_reports,
                              "lock_available": dispatcher.lock_available()}))
        ''')
        self.assertEqual(result["parent_events"], ["parent"] * 3)
        self.assertEqual(result["parent_ledger"][0]["phase"], "parent")
        self.assertEqual(result["parent_ledger"][0]["failure_count"], 3)
        self.assertEqual([x["phase"] for x in result["child_reports"]], ["child"] * 3)
        self.assertEqual([x["failure_count"] for x in result["child_reports"]], [1, 1, 1])
        self.assertEqual([x["epoch"] for x in result["child_reports"]], [1, 2, 3])
        self.assertTrue(result["lock_available"])

    def test_repeated_registration_does_not_duplicate_dispatch_or_ledger_entry(self):
        events = []
        dispatcher = FailureLedgerDispatcher()
        owner = Owner("same", events, error=RuntimeError("same"))
        first = dispatcher.register(owner)
        second = dispatcher.register(owner)
        self.assertEqual(first, second)
        self.run_cycle(dispatcher)
        self.assertEqual(events, ["parent:same"])
        self.assertEqual(len(dispatcher.ledger), 1)
        self.assertEqual(dispatcher.ledger[0]["failure_count"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
