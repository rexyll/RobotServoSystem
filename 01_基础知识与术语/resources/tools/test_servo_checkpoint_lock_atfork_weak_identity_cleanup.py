"""Tests for weak-identity registry tombstone cleanup and id reuse safety."""
from __future__ import annotations

import gc
import os
import tempfile
import threading
import unittest
import weakref

from test_servo_checkpoint_lock_atfork_dispatch_failure_idempotence import FailureLedgerDispatcher


class PruningIdentityDispatcher(FailureLedgerDispatcher):
    """Identity registry variant that prunes dead weakref slots on mutations."""

    def _prune_dead_locked(self) -> None:
        dead = [key for key, (ref, _token) in self._owners.items() if ref() is None]
        for key in dead:
            self._owners.pop(key, None)

    def register(self, owner: object) -> int:
        with self._lock:
            self._prune_dead_locked()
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
            self._prune_dead_locked()
            key = id(owner)
            current = self._owners.get(key)
            if current is not None and current[0]() is owner:
                del self._owners[key]

    def registry_size(self) -> int:
        with self._lock:
            self._prune_dead_locked()
            return len(self._owners)


class Owner:
    def __init__(self, name: str):
        self.name = name

    def after_fork_parent(self):
        pass

    def after_fork_child(self):
        pass


class WeakIdentityRegistryCleanupTests(unittest.TestCase):
    def test_registration_churn_prunes_dead_weakref_tombstones(self):
        dispatcher = PruningIdentityDispatcher()
        refs = []
        for index in range(100):
            owner = Owner(str(index))
            refs.append(weakref.ref(owner))
            dispatcher.register(owner)
            del owner
            gc.collect()
        self.assertTrue(all(ref() is None for ref in refs))
        self.assertEqual(dispatcher.registry_size(), 0)
        self.assertTrue(dispatcher.lock_available())

    def test_id_reuse_slot_is_replaced_only_after_referent_identity_check(self):
        dispatcher = PruningIdentityDispatcher()
        old_owner = Owner("old")
        old_token = dispatcher.register(old_owner)
        replacement = Owner("replacement")
        replacement_slot = id(replacement)
        # Simulate a recycled id slot while retaining the old referent so that
        # the test deterministically exercises ref() is replacement.
        dispatcher._owners[replacement_slot] = (weakref.ref(old_owner), old_token)
        replacement_token = dispatcher.register(replacement)
        self.assertGreater(replacement_token, old_token)
        self.assertIs(dispatcher._owners[replacement_slot][0](), replacement)
        self.assertEqual(dispatcher._owners[replacement_slot][1], replacement_token)

    def test_unregister_does_not_remove_another_referent_in_recycled_slot(self):
        dispatcher = PruningIdentityDispatcher()
        stale_owner = Owner("stale")
        live_owner = Owner("live")
        live_token = dispatcher.register(live_owner)
        stale_slot = id(stale_owner)
        # Model a slot whose numeric id belongs to stale_owner but whose live
        # weakref has already been replaced by a different referent.
        dispatcher._owners[stale_slot] = (weakref.ref(live_owner), live_token)
        dispatcher.unregister(stale_owner)
        self.assertIn(stale_slot, dispatcher._owners)
        self.assertIs(dispatcher._owners[stale_slot][0](), live_owner)

    def test_equal_unhashable_owners_remain_distinct_by_identity(self):
        class EqualOwner(Owner):
            __hash__ = None

            def __eq__(self, other):
                return isinstance(other, EqualOwner)

        dispatcher = PruningIdentityDispatcher()
        first = EqualOwner("first")
        second = EqualOwner("second")
        first_token = dispatcher.register(first)
        second_token = dispatcher.register(second)
        self.assertNotEqual(first_token, second_token)
        dispatcher.before_fork()
        snapshot = dispatcher._pending_snapshot
        self.assertEqual([token for token, _owner in snapshot], [first_token, second_token])
        self.assertEqual([owner.name for _token, owner in snapshot], ["first", "second"])
        dispatcher.after_parent()
        self.assertTrue(dispatcher.lock_available())

    def test_owner_finalizer_can_unregister_without_callback_lock_reentrancy(self):
        dispatcher = PruningIdentityDispatcher()
        finalized = []

        class FinalizingOwner:
            def __del__(self):
                finalized.append(True)
                dispatcher.unregister(self)

        owner = FinalizingOwner()
        ref = weakref.ref(owner)
        dispatcher.register(owner)
        del owner
        gc.collect()
        self.assertIsNone(ref())
        self.assertEqual(finalized, [True])
        self.assertEqual(dispatcher.registry_size(), 0)
        self.assertTrue(dispatcher.lock_available())

    def test_resource_owner_is_collectable_and_fd_is_closed_before_next_fork(self):
        dispatcher = PruningIdentityDispatcher()

        class FileOwner:
            def __init__(self):
                self.file = tempfile.TemporaryFile()

            def after_fork_parent(self):
                pass

            def __del__(self):
                self.file.close()

        owner = FileOwner()
        ref = weakref.ref(owner)
        fd = owner.file.fileno()
        dispatcher.register(owner)
        del owner
        gc.collect()
        self.assertIsNone(ref())
        with self.assertRaises(OSError):
            os.fstat(fd)
        self.assertEqual(dispatcher.registry_size(), 0)
        dispatcher.before_fork()
        dispatcher.after_parent()
        self.assertTrue(dispatcher.lock_available())

    def test_snapshot_waits_for_mutation_then_captures_complete_new_generation(self):
        dispatcher = PruningIdentityDispatcher()
        old_owner = Owner("old")
        new_owner = Owner("new")
        dispatcher.register(old_owner)
        mutation_started = threading.Event()
        before_attempted = threading.Event()
        release_mutation = threading.Event()

        def mutate():
            with dispatcher._lock:
                dispatcher._owners.pop(id(old_owner), None)
                new_token = dispatcher._next_registration_token
                dispatcher._next_registration_token += 1
                dispatcher._owners[id(new_owner)] = (weakref.ref(new_owner), new_token)
                mutation_started.set()
                if not release_mutation.wait(5):
                    raise TimeoutError("mutation release timed out")

        worker = threading.Thread(target=mutate)
        worker.start()
        self.assertTrue(mutation_started.wait(5))
        original_before = dispatcher.before_fork

        def before_with_signal():
            before_attempted.set()
            original_before()

        def release_after_before_attempts_lock():
            if not before_attempted.wait(5):
                raise TimeoutError("before hook did not attempt registry lock")
            release_mutation.set()

        releaser = threading.Thread(target=release_after_before_attempts_lock)
        releaser.start()
        before_with_signal()
        snapshot = dispatcher._pending_snapshot
        dispatcher.after_parent()
        worker.join(5)
        releaser.join(5)
        self.assertFalse(worker.is_alive())
        self.assertFalse(releaser.is_alive())
        self.assertEqual([owner.name for _token, owner in snapshot], ["new"])
        self.assertTrue(dispatcher.lock_available())


if __name__ == "__main__":
    unittest.main(verbosity=2)
