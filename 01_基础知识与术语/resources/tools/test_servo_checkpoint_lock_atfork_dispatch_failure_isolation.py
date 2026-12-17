"""Tests for per-owner at-fork dispatcher failure isolation and recovery."""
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


FailureRecord = tuple[str, int, str, str, str, str]


class FailureIsolatingDispatcher:
    """Weak-owner dispatcher with bounded scalar diagnostics."""

    def __init__(
        self,
        *,
        max_failures: int = 32,
        snapshot_factory: Callable[[Iterable[object]], tuple[object, ...]] | None = None,
    ) -> None:
        if max_failures < 1:
            raise ValueError("max_failures must be positive")
        self._lock = threading.Lock()
        self._owners: weakref.WeakSet[object] = weakref.WeakSet()
        self._pending_snapshot: tuple[object, ...] | None = None
        self._prepared = False
        self._snapshot_factory = snapshot_factory or tuple
        self._failures: collections.deque[FailureRecord] = collections.deque(
            maxlen=max_failures
        )

    def register(self, owner: object) -> None:
        with self._lock:
            self._owners.add(owner)

    def unregister(self, owner: object) -> None:
        with self._lock:
            self._owners.discard(owner)

    def before_fork(self) -> None:
        self._lock.acquire()
        self._prepared = False
        self._pending_snapshot = None
        try:
            self._pending_snapshot = self._snapshot_factory(tuple(self._owners))
            self._prepared = True
        except BaseException:
            self._pending_snapshot = None
            self._prepared = False
            self._lock.release()
            raise

    def _take_snapshot(self) -> tuple[object, ...] | None:
        if not self._prepared:
            return None
        snapshot = self._pending_snapshot
        self._pending_snapshot = None
        self._prepared = False
        self._lock.release()
        return snapshot

    def _dispatch(self, phase: str) -> None:
        snapshot = self._take_snapshot()
        if snapshot is None:
            return
        for index, owner in enumerate(snapshot):
            try:
                hook = getattr(owner, f"after_fork_{phase}", None)
                if hook is not None:
                    hook()
            except BaseException as exc:
                try:
                    owner_type = type(owner)
                    exc_type = type(exc)
                    self._failures.append(
                        (
                            phase,
                            index,
                            owner_type.__module__,
                            owner_type.__qualname__,
                            exc_type.__module__,
                            exc_type.__qualname__,
                        )
                    )
                except BaseException:
                    # Failure reporting is best-effort; dispatch must continue.
                    pass

    def after_parent(self) -> None:
        self._dispatch("parent")

    def after_child(self) -> None:
        self._dispatch("child")

    @property
    def failures(self) -> tuple[FailureRecord, ...]:
        return tuple(self._failures)

    def lock_available(self) -> bool:
        acquired = self._lock.acquire(blocking=False)
        if acquired:
            self._lock.release()
        return acquired


class Owner:
    def __init__(self, order: int, events: list[str], *, parent_error=None, child_error=None):
        self.order = order
        self.events = events
        self.parent_error = parent_error
        self.child_error = child_error

    def after_fork_parent(self) -> None:
        self.events.append(f"parent:{self.order}")
        if self.parent_error is not None:
            raise self.parent_error

    def after_fork_child(self) -> None:
        self.events.append(f"child:{self.order}")
        if self.child_error is not None:
            raise self.child_error


class AtForkDispatcherFailureIsolationTests(unittest.TestCase):
    def run_helper(self, source: str) -> object:
        completed = subprocess.run(
            [sys.executable, "-c", textwrap.dedent(source)],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
            cwd=os.path.dirname(__file__),
        )
        self.assertEqual(
            completed.returncode,
            0,
            msg=(
                f"helper exited {completed.returncode}; "
                f"stdout={completed.stdout!r}; stderr={completed.stderr!r}"
            ),
        )
        try:
            return json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            self.fail(
                f"helper did not emit valid JSON: {exc}; "
                f"stdout={completed.stdout!r}; stderr={completed.stderr!r}"
            )

    def test_parent_failure_does_not_skip_later_owner_and_registry_recovers(self) -> None:
        events: list[str] = []
        dispatcher = FailureIsolatingDispatcher(
            snapshot_factory=lambda owners: tuple(sorted(owners, key=lambda x: x.order))
        )
        bad = Owner(0, events, parent_error=RuntimeError("not retained"))
        good = Owner(1, events)
        dispatcher.register(bad)
        dispatcher.register(good)

        dispatcher.before_fork()
        dispatcher.after_parent()

        self.assertEqual(events, ["parent:0", "parent:1"])
        self.assertEqual(
            dispatcher.failures,
            (("parent", 0, __name__, "Owner", "builtins", "RuntimeError"),),
        )
        self.assertTrue(dispatcher.lock_available())

        dispatcher.unregister(bad)
        new_owner = Owner(2, events)
        dispatcher.register(new_owner)
        dispatcher.before_fork()
        dispatcher.after_parent()
        self.assertEqual(events[-2:], ["parent:1", "parent:2"])
        self.assertTrue(dispatcher.lock_available())

    @unittest.skipUnless(
        os.name == "posix" and hasattr(os, "fork") and hasattr(os, "register_at_fork"),
        "requires POSIX fork and at-fork hooks",
    )
    def test_parent_and_child_errors_are_isolated_and_process_local(self) -> None:
        result = self.run_helper(
            r'''
            import json, os
            from test_servo_checkpoint_lock_atfork_dispatch_failure_isolation import FailureIsolatingDispatcher

            events = []
            dispatcher = FailureIsolatingDispatcher(
                snapshot_factory=lambda owners: tuple(sorted(owners, key=lambda x: x.order))
            )
            class Owner:
                def __init__(self, order, parent_error=None, child_error=None):
                    self.order = order
                    self.parent_error = parent_error
                    self.child_error = child_error
                def after_fork_parent(self):
                    events.append("parent:%s" % self.order)
                    if self.parent_error is not None: raise self.parent_error
                def after_fork_child(self):
                    events.append("child:%s" % self.order)
                    if self.child_error is not None: raise self.child_error

            first = Owner(0, RuntimeError("parent only"), SystemExit("child only"))
            second = Owner(1)
            dispatcher.register(first)
            dispatcher.register(second)
            os.register_at_fork(before=dispatcher.before_fork,
                                after_in_parent=dispatcher.after_parent,
                                after_in_child=dispatcher.after_child)
            read_fd, write_fd = os.pipe()
            pid = os.fork()
            if pid == 0:
                os.close(read_fd)
                payload = json.dumps({"events": events,
                                      "failures": dispatcher.failures,
                                      "lock_available": dispatcher.lock_available()}).encode()
                os.write(write_fd, payload)
                os.close(write_fd)
                os._exit(0)

            os.close(write_fd)
            _, status = os.waitpid(pid, 0)
            child = json.loads(os.read(read_fd, 65536))
            os.close(read_fd)
            if status: raise RuntimeError("child status=%s" % status)
            print(json.dumps({"parent_events": events,
                              "parent_failures": dispatcher.failures,
                              "parent_lock_available": dispatcher.lock_available(),
                              "child": child}))
            '''
        )
        self.assertEqual(
            result,
            {
                "parent_events": ["parent:0", "parent:1"],
                "parent_failures": [["parent", 0, "__main__", "Owner", "builtins", "RuntimeError"]],
                "parent_lock_available": True,
                "child": {
                    "events": ["child:0", "child:1"],
                    "failures": [["child", 0, "__main__", "Owner", "builtins", "SystemExit"]],
                    "lock_available": True,
                },
            },
        )

    def test_snapshot_failure_releases_lock_and_next_cycle_recovers(self) -> None:
        events: list[str] = []
        state = {"fail": True}

        def snapshot_factory(owners):
            if state["fail"]:
                state["fail"] = False
                raise MemoryError("injected snapshot allocation failure")
            return tuple(sorted(owners, key=lambda x: x.order))

        dispatcher = FailureIsolatingDispatcher(snapshot_factory=snapshot_factory)
        owner = Owner(0, events)
        dispatcher.register(owner)

        with self.assertRaisesRegex(MemoryError, "injected"):
            dispatcher.before_fork()
        self.assertTrue(dispatcher.lock_available())
        self.assertFalse(dispatcher._prepared)
        dispatcher.after_parent()
        self.assertEqual(events, [])

        dispatcher.before_fork()
        dispatcher.after_parent()
        self.assertEqual(events, ["parent:0"])
        self.assertTrue(dispatcher.lock_available())

    @unittest.skipUnless(
        os.name == "posix" and hasattr(os, "fork") and hasattr(os, "register_at_fork"),
        "requires POSIX fork and at-fork hooks",
    )
    def test_before_snapshot_failure_does_not_cancel_fork_and_next_fork_recovers(self) -> None:
        result = self.run_helper(
            r'''
            import json, os
            from test_servo_checkpoint_lock_atfork_dispatch_failure_isolation import FailureIsolatingDispatcher

            state = {"fail": True}
            events = []
            def snapshot_factory(owners):
                if state["fail"]:
                    state["fail"] = False
                    raise MemoryError("injected at-fork snapshot failure")
                return tuple(owners)

            class Owner:
                def after_fork_parent(self): events.append("parent")
                def after_fork_child(self): events.append("child")

            dispatcher = FailureIsolatingDispatcher(snapshot_factory=snapshot_factory)
            owner = Owner()
            dispatcher.register(owner)
            os.register_at_fork(before=dispatcher.before_fork,
                                after_in_parent=dispatcher.after_parent,
                                after_in_child=dispatcher.after_child)

            def fork_report():
                read_fd, write_fd = os.pipe()
                pid = os.fork()
                if pid == 0:
                    os.close(read_fd)
                    payload = json.dumps({"events": events,
                                          "lock_available": dispatcher.lock_available()}).encode()
                    os.write(write_fd, payload)
                    os.close(write_fd)
                    os._exit(0)
                os.close(write_fd)
                _, status = os.waitpid(pid, 0)
                child = json.loads(os.read(read_fd, 65536))
                os.close(read_fd)
                if status: raise RuntimeError("child status=%s" % status)
                return {"parent_events": list(events),
                        "parent_lock_available": dispatcher.lock_available(),
                        "child": child}

            print(json.dumps({"first": fork_report(), "second": fork_report()}))
            '''
        )
        self.assertEqual(
            result,
            {
                "first": {
                    "parent_events": [],
                    "parent_lock_available": True,
                    "child": {"events": [], "lock_available": True},
                },
                "second": {
                    "parent_events": ["parent"],
                    "parent_lock_available": True,
                    "child": {"events": ["child"], "lock_available": True},
                },
            },
        )

    def test_diagnostics_are_bounded_and_do_not_retain_owner_or_exception(self) -> None:
        events: list[str] = []
        dispatcher = FailureIsolatingDispatcher(
            max_failures=3,
            snapshot_factory=lambda owners: tuple(sorted(owners, key=lambda x: x.order)),
        )
        owners = [
            Owner(i, events, parent_error=ValueError(f"secret-{i}"))
            for i in range(5)
        ]
        owner_refs = [weakref.ref(owner) for owner in owners]
        for owner in owners:
            dispatcher.register(owner)

        dispatcher.before_fork()
        dispatcher.after_parent()
        self.assertEqual(events, [f"parent:{i}" for i in range(5)])
        self.assertEqual(len(dispatcher.failures), 3)
        self.assertEqual([entry[1] for entry in dispatcher.failures], [2, 3, 4])
        self.assertTrue(all(len(entry) == 6 for entry in dispatcher.failures))
        self.assertTrue(all(isinstance(field, str) or isinstance(field, int)
                            for entry in dispatcher.failures for field in entry))
        self.assertNotIn("secret-", repr(dispatcher.failures))

        owners.clear()
        del owner
        gc.collect()
        for ref in owner_refs:
            self.assertIsNone(ref())

    def test_diagnostic_sink_failure_does_not_abort_dispatch(self) -> None:
        events: list[str] = []
        dispatcher = FailureIsolatingDispatcher(
            snapshot_factory=lambda owners: tuple(sorted(owners, key=lambda x: x.order))
        )

        class BrokenSink:
            def append(self, item):
                raise MemoryError("diagnostic allocation failed")

        dispatcher._failures = BrokenSink()
        bad = Owner(0, events, parent_error=RuntimeError("owner failed"))
        good = Owner(1, events)
        dispatcher.register(bad)
        dispatcher.register(good)
        dispatcher.before_fork()
        dispatcher.after_parent()
        self.assertEqual(events, ["parent:0", "parent:1"])
        self.assertTrue(dispatcher.lock_available())


if __name__ == "__main__":
    unittest.main(verbosity=2)
