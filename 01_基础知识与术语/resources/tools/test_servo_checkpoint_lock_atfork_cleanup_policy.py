"""Tests for eager and sharded-batch weak identity registry cleanup."""

# Kept importable by both the FRACAS suite and standalone cleanup-policy validation.
from __future__ import annotations

import gc
import threading
import time
import unittest
import weakref


class _RegistryBase:
    def __init__(self):
        self._lock = threading.Lock()
        self._next_token = 1
        self._max_lock_hold_ns = 0

    @property
    def max_lock_hold_ns(self) -> int:
        return self._max_lock_hold_ns


class EagerSweepRegistry(_RegistryBase):
    """One O(N) scan of the whole registry per cleanup event."""

    def __init__(self):
        super().__init__()
        self._entries: dict[int, tuple[weakref.ReferenceType[object], int]] = {}

    def register(self, owner: object) -> int:
        with self._lock:
            key = id(owner)
            current = self._entries.get(key)
            if current is not None and current[0]() is owner:
                return current[1]
            token = self._next_token
            self._next_token += 1
            self._entries[key] = (weakref.ref(owner), token)
            return token

    def unregister(self, owner: object) -> None:
        with self._lock:
            key = id(owner)
            current = self._entries.get(key)
            if current is not None and current[0]() is owner:
                del self._entries[key]

    def cleanup(self) -> tuple[int, int]:
        self._lock.acquire()
        started = time.perf_counter_ns()
        removed = scanned = 0
        try:
            for key in list(self._entries):
                scanned += 1
                current = self._entries.get(key)
                if current is not None and current[0]() is None:
                    del self._entries[key]
                    removed += 1
        finally:
            held = time.perf_counter_ns() - started
            self._max_lock_hold_ns = max(self._max_lock_hold_ns, held)
            self._lock.release()
        return removed, scanned

    def snapshot(self) -> tuple[tuple[int, object], ...]:
        with self._lock:
            live = []
            for ref, token in self._entries.values():
                owner = ref()
                if owner is not None:
                    live.append((token, owner))
            live.sort(key=lambda item: item[0])
            return tuple(live)

    def tombstone_count(self) -> int:
        with self._lock:
            return sum(ref() is None for ref, _token in self._entries.values())

    def registry_size(self) -> int:
        with self._lock:
            return len(self._entries)


class ShardedBatchRegistry(_RegistryBase):
    """One shard is scanned per cleanup event; no weakref callback is installed."""

    def __init__(self, *, shard_count: int = 64):
        super().__init__()
        if shard_count < 2:
            raise ValueError("shard_count must be at least 2")
        self._shards: list[dict[int, tuple[weakref.ReferenceType[object], int]]] = [
            {} for _ in range(shard_count)
        ]
        self._shard_count = shard_count
        self._cursor = 0

    def _shard_index(self, object_id: int) -> int:
        # Mix high and low address bits; raw id % power_of_two can be badly skewed
        # because object addresses are aligned.
        mixed = (object_id >> 4) ^ (object_id >> 11) ^ (object_id >> 19)
        return mixed % self._shard_count

    def register(self, owner: object) -> int:
        with self._lock:
            key = id(owner)
            shard = self._shards[self._shard_index(key)]
            current = shard.get(key)
            if current is not None and current[0]() is owner:
                return current[1]
            token = self._next_token
            self._next_token += 1
            shard[key] = (weakref.ref(owner), token)
            return token

    def unregister(self, owner: object) -> None:
        with self._lock:
            key = id(owner)
            shard = self._shards[self._shard_index(key)]
            current = shard.get(key)
            if current is not None and current[0]() is owner:
                del shard[key]

    def cleanup_next_batch(self) -> tuple[int, int, int]:
        self._lock.acquire()
        started = time.perf_counter_ns()
        removed = scanned = 0
        try:
            shard = self._shards[self._cursor]
            for key in list(shard):
                scanned += 1
                current = shard.get(key)
                if current is not None and current[0]() is None:
                    del shard[key]
                    removed += 1
            self._cursor = (self._cursor + 1) % self._shard_count
        finally:
            held = time.perf_counter_ns() - started
            self._max_lock_hold_ns = max(self._max_lock_hold_ns, held)
            self._lock.release()
        return removed, scanned, self._cursor

    def cleanup_cycle(self) -> tuple[int, int]:
        removed_total = scanned_total = 0
        for _ in range(self._shard_count):
            removed, scanned, _next_cursor = self.cleanup_next_batch()
            removed_total += removed
            scanned_total += scanned
        return removed_total, scanned_total

    def snapshot(self) -> tuple[tuple[int, object], ...]:
        with self._lock:
            live = []
            for shard in self._shards:
                for ref, token in shard.values():
                    owner = ref()
                    if owner is not None:
                        live.append((token, owner))
            live.sort(key=lambda item: item[0])
            return tuple(live)

    def tombstone_count(self) -> int:
        with self._lock:
            return sum(ref() is None for shard in self._shards for ref, _token in shard.values())

    def registry_size(self) -> int:
        with self._lock:
            return sum(len(shard) for shard in self._shards)

    def shard_sizes(self) -> tuple[int, ...]:
        with self._lock:
            return tuple(len(shard) for shard in self._shards)


class Owner:
    def __init__(self, name: str):
        self.name = name


class CleanupPolicyTests(unittest.TestCase):
    def test_eager_sweep_removes_all_dead_entries(self):
        registry = EagerSweepRegistry()
        owners = [Owner(str(i)) for i in range(20)]
        for owner in owners:
            registry.register(owner)
        del owners[:15]
        gc.collect()
        removed, scanned = registry.cleanup()
        self.assertEqual((removed, scanned), (15, 20))
        self.assertEqual(registry.tombstone_count(), 0)
        self.assertEqual(registry.registry_size(), 5)

    def test_shard_batch_scans_no_more_than_one_shard(self):
        registry = ShardedBatchRegistry(shard_count=8)
        owners = [Owner(str(i)) for i in range(128)]
        for owner in owners:
            registry.register(owner)
        del owners[:96]
        gc.collect()
        max_bucket = max(registry.shard_sizes())
        removed, scanned, _cursor = registry.cleanup_next_batch()
        self.assertLessEqual(scanned, max_bucket)
        self.assertLessEqual(scanned, 128)
        self.assertLessEqual(removed, 96)
        self.assertEqual(registry.tombstone_count(), 96 - removed)

    def test_full_shard_rotation_removes_all_dead_entries(self):
        registry = ShardedBatchRegistry(shard_count=16)
        owners = [Owner(str(i)) for i in range(500)]
        for owner in owners:
            registry.register(owner)
        del owners[:450]
        gc.collect()
        removed, scanned = registry.cleanup_cycle()
        self.assertEqual(removed, 450)
        self.assertEqual(scanned, 500)
        self.assertEqual(registry.tombstone_count(), 0)
        self.assertEqual(registry.registry_size(), 50)

    def test_id_slot_reuse_and_stale_unregister_are_identity_checked(self):
        registry = ShardedBatchRegistry(shard_count=8)
        stale = Owner("stale")
        replacement = Owner("replacement")
        old_token = registry.register(stale)
        key = id(replacement)
        slot = registry._shards[registry._shard_index(key)]
        slot[key] = (weakref.ref(stale), old_token)
        new_token = registry.register(replacement)
        self.assertGreater(new_token, old_token)
        self.assertIs(slot[key][0](), replacement)
        stale_slot = id(stale)
        stale_bucket = registry._shards[registry._shard_index(stale_slot)]
        stale_bucket[stale_slot] = (weakref.ref(replacement), new_token)
        registry.unregister(stale)
        self.assertIs(stale_bucket[stale_slot][0](), replacement)

    def test_snapshot_skips_dead_owners_and_strongly_holds_live_owners(self):
        registry = ShardedBatchRegistry(shard_count=8)
        dead = Owner("dead")
        live = Owner("live")
        dead_ref = weakref.ref(dead)
        registry.register(dead)
        registry.register(live)
        del dead
        gc.collect()
        self.assertIsNone(dead_ref())
        snapshot = registry.snapshot()
        self.assertEqual([owner.name for _token, owner in snapshot], ["live"])
        del live
        gc.collect()
        self.assertEqual([owner.name for _token, owner in snapshot], ["live"])
        del snapshot
        gc.collect()
        self.assertEqual(registry.tombstone_count(), 2)

    def test_equal_unhashable_owners_remain_distinct(self):
        class EqualOwner(Owner):
            __hash__ = None
            def __eq__(self, other):
                return isinstance(other, EqualOwner)

        registry = ShardedBatchRegistry(shard_count=8)
        first, second = EqualOwner("first"), EqualOwner("second")
        first_token = registry.register(first)
        second_token = registry.register(second)
        self.assertNotEqual(first_token, second_token)
        self.assertEqual([owner.name for _token, owner in registry.snapshot()], ["first", "second"])

    def test_snapshot_waits_for_mutation_and_captures_complete_generation(self):
        registry = ShardedBatchRegistry(shard_count=8)
        old_owner, new_owner = Owner("old"), Owner("new")
        registry.register(old_owner)
        mutation_started = threading.Event()
        snapshot_attempted = threading.Event()
        release_mutation = threading.Event()

        def mutate():
            with registry._lock:
                old_key = id(old_owner)
                old_shard = registry._shards[registry._shard_index(old_key)]
                old_shard.pop(old_key, None)
                new_key = id(new_owner)
                new_shard = registry._shards[registry._shard_index(new_key)]
                token = registry._next_token
                registry._next_token += 1
                new_shard[new_key] = (weakref.ref(new_owner), token)
                mutation_started.set()
                if not release_mutation.wait(5):
                    raise TimeoutError("registry mutation not released")

        worker = threading.Thread(target=mutate)
        worker.start()
        self.assertTrue(mutation_started.wait(5))
        original_snapshot = registry.snapshot

        def snapshot_with_signal():
            snapshot_attempted.set()
            return original_snapshot()

        def release_worker():
            if not snapshot_attempted.wait(5):
                raise TimeoutError("snapshot did not attempt lock")
            release_mutation.set()

        releaser = threading.Thread(target=release_worker)
        releaser.start()
        snapshot = snapshot_with_signal()
        worker.join(5)
        releaser.join(5)
        self.assertFalse(worker.is_alive())
        self.assertFalse(releaser.is_alive())
        self.assertEqual([owner.name for _token, owner in snapshot], ["new"])

    def test_shard_distribution_uses_mixed_address_bits(self):
        registry = ShardedBatchRegistry(shard_count=64)
        owners = [Owner(str(i)) for i in range(5000)]
        for owner in owners:
            registry.register(owner)
        sizes = registry.shard_sizes()
        self.assertGreater(sum(size > 0 for size in sizes), 48)
        self.assertLess(max(sizes), 3 * (len(owners) // 64))


if __name__ == "__main__":
    unittest.main(verbosity=2)
