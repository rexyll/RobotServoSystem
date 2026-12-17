"""Tests for weak-owner dispatch across fork and concurrent registry mutation."""
from __future__ import annotations

import gc
import json
import os
import subprocess
import sys
import textwrap
import threading
import unittest
import weakref


class WeakOwnerDispatcher:
    """One stable at-fork hook set dispatching to weakly held owners."""

    def __init__(self, before_attempted: threading.Event | None = None) -> None:
        self._lock = threading.Lock()
        self._owners: weakref.WeakSet[object] = weakref.WeakSet()
        self._fork_snapshot: tuple[object, ...] = ()
        self._prepared = False
        self._before_attempted = before_attempted

    def register(self, owner: object) -> None:
        with self._lock:
            self._owners.add(owner)

    def unregister(self, owner: object) -> None:
        with self._lock:
            self._owners.discard(owner)

    def live_owners(self) -> tuple[object, ...]:
        with self._lock:
            return tuple(self._owners)

    def before_fork(self) -> None:
        if self._before_attempted is not None:
            self._before_attempted.set()
        self._lock.acquire()
        self._prepared = False
        self._fork_snapshot = ()
        try:
            # Materialize strong references while registry mutations are gated.
            self._fork_snapshot = tuple(self._owners)
        except BaseException:
            # CPython reports at-fork callback exceptions as unraisable and
            # continues fork processing; never strand the registry lock.
            self._lock.release()
            raise
        self._prepared = True

    def _after_fork(self, phase: str) -> None:
        if not self._prepared:
            return
        snapshot = self._fork_snapshot
        self._fork_snapshot = ()
        self._prepared = False
        # Release before calling owners: owner hooks may schedule registry
        # changes, but must not depend on any other thread making progress.
        self._lock.release()
        for owner in snapshot:
            hook = getattr(owner, f"after_fork_{phase}", None)
            if hook is not None:
                hook()

    def after_parent(self) -> None:
        self._after_fork("parent")

    def after_child(self) -> None:
        self._after_fork("child")


class AtForkWeakrefDispatcherTests(unittest.TestCase):
    def run_helper(self, source: str) -> object:
        completed = subprocess.run(
            [sys.executable, "-c", textwrap.dedent(source)],
            capture_output=True,
            text=True,
            timeout=12,
            check=False,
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

    @unittest.skipUnless(
        os.name == "posix" and hasattr(os, "fork") and hasattr(os, "register_at_fork"),
        "requires POSIX fork and at-fork hooks",
    )
    def test_weak_registry_does_not_retain_owner_or_its_fd(self) -> None:
        result = self.run_helper(
            r'''
            import gc, json, os, tempfile, weakref, threading
            import weakref as weakref_module

            class Dispatcher:
                def __init__(self):
                    self.lock = threading.Lock()
                    self.owners = weakref_module.WeakSet()
                def register(self, owner):
                    with self.lock:
                        self.owners.add(owner)

            class Owner:
                def __init__(self):
                    self.resource = tempfile.TemporaryFile()
                def callback(self):
                    return self.resource.fileno()

            dispatcher = Dispatcher()
            def create_and_register():
                owner = Owner()
                ref = weakref.ref(owner)
                fd = owner.resource.fileno()
                dispatcher.register(owner)
                return ref, fd

            ref, fd = create_and_register()
            gc.collect()
            try:
                os.fstat(fd)
                fd_open = True
            except OSError:
                fd_open = False
            print(json.dumps({"owner_alive": ref() is not None, "fd_open": fd_open,
                              "registry_size": len(dispatcher.owners)}))
            '''
        )
        self.assertEqual(result, {"owner_alive": False, "fd_open": False, "registry_size": 0})

    @unittest.skipUnless(
        os.name == "posix" and hasattr(os, "fork") and hasattr(os, "register_at_fork"),
        "requires POSIX fork and at-fork hooks",
    )
    def test_snapshot_keeps_owner_alive_until_parent_and_child_hooks_finish(self) -> None:
        result = self.run_helper(
            r'''
            import json, os, tempfile, weakref
            from test_servo_checkpoint_lock_atfork_weakref_dispatcher import WeakOwnerDispatcher

            events = []
            holder = {}
            owner_ref = None
            owner_fd = None

            class Owner:
                def __init__(self):
                    self.resource = tempfile.TemporaryFile()
                def after_fork_parent(self):
                    events.append({"phase": "parent", "fd_open_in_hook": fd_open(owner_fd)})
                def after_fork_child(self):
                    events.append({"phase": "child", "fd_open_in_hook": fd_open(owner_fd)})

            def fd_open(fd):
                try:
                    os.fstat(fd)
                    return True
                except OSError:
                    return False

            dispatcher = WeakOwnerDispatcher()
            def drop_caller_reference():
                holder["owner"] = None
            # The snapshot is created before the last ordinary owner reference is dropped.
            original_before = dispatcher.before_fork
            def before_with_drop():
                original_before()
                drop_caller_reference()
            os.register_at_fork(before=before_with_drop,
                                after_in_parent=dispatcher.after_parent,
                                after_in_child=dispatcher.after_child)

            holder["owner"] = Owner()
            owner_ref = weakref.ref(holder["owner"])
            owner_fd = holder["owner"].resource.fileno()
            dispatcher.register(holder["owner"])

            read_fd, write_fd = os.pipe()
            pid = os.fork()
            if pid == 0:
                os.close(read_fd)
                payload = json.dumps({
                    "events": events,
                    "owner_alive_after_hook": owner_ref() is not None,
                    "fd_open_after_hook": fd_open(owner_fd),
                }).encode("utf-8")
                os.write(write_fd, payload)
                os.close(write_fd)
                os._exit(0)

            os.close(write_fd)
            _, status = os.waitpid(pid, 0)
            child_payload = json.loads(os.read(read_fd, 65536))
            os.close(read_fd)
            if status:
                raise RuntimeError(f"child status={status}")
            print(json.dumps({
                "parent_events": events,
                "parent_owner_alive_after_hook": owner_ref() is not None,
                "parent_fd_open_after_hook": fd_open(owner_fd),
                "child": child_payload,
            }))
            '''
        )
        self.assertEqual(
            result,
            {
                "parent_events": [{"phase": "parent", "fd_open_in_hook": True}],
                "parent_owner_alive_after_hook": False,
                "parent_fd_open_after_hook": False,
                "child": {
                    "events": [{"phase": "child", "fd_open_in_hook": True}],
                    "owner_alive_after_hook": False,
                    "fd_open_after_hook": False,
                },
            },
        )

    @unittest.skipUnless(
        os.name == "posix" and hasattr(os, "fork") and hasattr(os, "register_at_fork"),
        "requires POSIX fork and at-fork hooks",
    )
    def test_child_registry_mutation_is_process_local(self) -> None:
        result = self.run_helper(
            r'''
            import json, os
            from test_servo_checkpoint_lock_atfork_weakref_dispatcher import WeakOwnerDispatcher

            class Owner:
                def __init__(self, name): self.name = name

            dispatcher = WeakOwnerDispatcher()
            base_owner = Owner("base")
            dispatcher.register(base_owner)
            os.register_at_fork(before=dispatcher.before_fork,
                                after_in_parent=dispatcher.after_parent,
                                after_in_child=dispatcher.after_child)
            read_fd, write_fd = os.pipe()
            pid = os.fork()
            if pid == 0:
                os.close(read_fd)
                child_owner = Owner("child-only")
                dispatcher.register(child_owner)
                payload = json.dumps({"child_count": len(dispatcher.live_owners()),
                                      "names": sorted(x.name for x in dispatcher.live_owners())}).encode()
                os.write(write_fd, payload)
                os.close(write_fd)
                os._exit(0)

            os.close(write_fd)
            _, status = os.waitpid(pid, 0)
            child_payload = json.loads(os.read(read_fd, 65536))
            os.close(read_fd)
            if status: raise RuntimeError(f"child status={status}")
            parent_owners = dispatcher.live_owners()
            print(json.dumps({"parent_count": len(parent_owners),
                              "parent_names": sorted(x.name for x in parent_owners),
                              "child": child_payload}))
            '''
        )
        self.assertEqual(
            result,
            {
                "parent_count": 1,
                "parent_names": ["base"],
                "child": {"child_count": 2, "names": ["base", "child-only"]},
            },
        )

    def test_snapshot_waits_for_registry_mutation_critical_section(self) -> None:
        result = self.run_helper(
            r'''
            import json, threading
            from test_servo_checkpoint_lock_atfork_weakref_dispatcher import WeakOwnerDispatcher

            attempted = threading.Event()
            worker_locked = threading.Event()
            release_worker = threading.Event()
            dispatcher = WeakOwnerDispatcher(before_attempted=attempted)

            class Owner:
                def __init__(self, name): self.name = name
                def after_fork_parent(self): pass

            old_owner = Owner("old")
            new_owner = Owner("new")
            dispatcher.register(old_owner)

            def mutate_registry():
                with dispatcher._lock:
                    dispatcher._owners.discard(old_owner)
                    dispatcher._owners.add(new_owner)
                    worker_locked.set()
                    if not release_worker.wait(5):
                        raise TimeoutError("registry mutator was not released")

            worker = threading.Thread(target=mutate_registry)
            worker.start()
            if not worker_locked.wait(5):
                raise TimeoutError("worker did not enter registry critical section")

            def release_after_before_attempt():
                if not attempted.wait(5):
                    raise TimeoutError("before hook did not attempt the lock")
                release_worker.set()

            releaser = threading.Thread(target=release_after_before_attempt)
            releaser.start()
            dispatcher.before_fork()
            snapshot_names = sorted(owner.name for owner in dispatcher._fork_snapshot)
            dispatcher.after_parent()
            worker.join(5)
            releaser.join(5)
            if worker.is_alive() or releaser.is_alive():
                raise TimeoutError("threads failed to terminate")
            print(json.dumps({"snapshot_names": snapshot_names,
                              "live_names": sorted(x.name for x in dispatcher.live_owners())}))
            '''
        )
        self.assertEqual(result, {"snapshot_names": ["new"], "live_names": ["new"]})


if __name__ == "__main__":
    unittest.main(verbosity=2)
