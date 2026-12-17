"""Fixed-item-budget segmented weakref cleanup tests.

Synthetic registry model for the RobotServoSystem knowledge base; not production code.
"""
from __future__ import annotations

import gc
import threading
import time
import weakref
from collections import OrderedDict, deque
from dataclasses import dataclass
import unittest


@dataclass(frozen=True)
class _Entry:
    ref: weakref.ReferenceType[object]
    token: int


@dataclass(frozen=True)
class BatchResult:
    shard_index: int
    inspected: int
    removed: int
    inspected_tokens: tuple[int, ...]
    pending_remaining: int
    next_live: int
    arrivals: int
    cycle_active: bool


class _Shard:
    def __init__(self) -> None:
        self.entries: dict[int, _Entry] = {}
        self.pending_segments: deque[OrderedDict[int, int]] = deque()
        self.next_live: OrderedDict[int, int] = OrderedDict()
        self.arrivals: OrderedDict[int, int] = OrderedDict()
        self.cycle_active = False


class SegmentedBudgetRegistry:
    """Weak identity registry with at-most-B inspections per cleanup event."""

    def __init__(self, *, shard_count: int = 16, item_budget: int = 32) -> None:
        if shard_count < 1:
            raise ValueError("shard_count must be positive")
        if item_budget < 1:
            raise ValueError("item_budget must be positive")
        self._shards = [_Shard() for _ in range(shard_count)]
        self._shard_count = shard_count
        self._item_budget = item_budget
        self._cursor = 0
        self._next_token = 1
        self._lock = threading.Lock()
        self._max_lock_hold_ns = 0

    @staticmethod
    def _shard_index(owner_id: int, shard_count: int) -> int:
        mixed = (owner_id >> 4) ^ (owner_id >> 11) ^ (owner_id >> 19)
        return mixed % shard_count

    def _remove_token_locked(self, shard: _Shard, token: int) -> None:
        for segment in shard.pending_segments:
            segment.pop(token, None)
        shard.next_live.pop(token, None)
        shard.arrivals.pop(token, None)

    def _register_locked(self, owner: object) -> int:
        key = id(owner)
        shard = self._shards[self._shard_index(key, self._shard_count)]
        current = shard.entries.get(key)
        if current is not None and current.ref() is owner:
            return current.token
        if current is not None:
            self._remove_token_locked(shard, current.token)
            del shard.entries[key]
        token = self._next_token
        self._next_token += 1
        shard.entries[key] = _Entry(weakref.ref(owner), token)
        # New owners enter the arrivals lane. At the next cycle boundary,
        # existing live entries are processed before these later arrivals.
        shard.arrivals[token] = key
        return token

    def register(self, owner: object) -> int:
        with self._lock:
            return self._register_locked(owner)

    def _unregister_locked(self, owner: object) -> None:
        key = id(owner)
        shard = self._shards[self._shard_index(key, self._shard_count)]
        current = shard.entries.get(key)
        if current is not None and current.ref() is owner:
            del shard.entries[key]
            self._remove_token_locked(shard, current.token)

    def unregister(self, owner: object) -> None:
        with self._lock:
            self._unregister_locked(owner)

    def cleanup_next_batch(self) -> BatchResult:
        self._lock.acquire()
        started = time.perf_counter_ns()
        shard_index = self._cursor
        shard = self._shards[shard_index]
        inspected_tokens: list[int] = []
        removed = 0
        try:
            if not shard.cycle_active:
                segments = []
                if shard.next_live:
                    segments.append(shard.next_live)
                if shard.arrivals:
                    segments.append(shard.arrivals)
                shard.pending_segments = deque(segments)
                shard.next_live = OrderedDict()
                shard.arrivals = OrderedDict()
                shard.cycle_active = bool(segments)

            remaining = self._item_budget
            while remaining > 0 and shard.pending_segments:
                segment = shard.pending_segments[0]
                if not segment:
                    shard.pending_segments.popleft()
                    continue
                token, key = segment.popitem(last=False)
                inspected_tokens.append(token)
                remaining -= 1
                current = shard.entries.get(key)
                if current is None or current.token != token:
                    # Defensive stale node handling; normal unregister and
                    # id-slot replacement eagerly remove their queue nodes.
                    pass
                elif current.ref() is None:
                    del shard.entries[key]
                    removed += 1
                else:
                    shard.next_live[token] = key
                if not segment:
                    shard.pending_segments.popleft()

            if not shard.pending_segments:
                shard.cycle_active = False

            self._cursor = (self._cursor + 1) % self._shard_count
            # Capture all result metadata while still holding the registry lock.
            pending_remaining = sum(len(queue) for queue in shard.pending_segments)
            next_live_count = len(shard.next_live)
            arrivals_count = len(shard.arrivals)
            cycle_active = shard.cycle_active
        finally:
            held = time.perf_counter_ns() - started
            self._max_lock_hold_ns = max(self._max_lock_hold_ns, held)
            self._lock.release()

        return BatchResult(
            shard_index=shard_index,
            inspected=len(inspected_tokens),
            removed=removed,
            inspected_tokens=tuple(inspected_tokens),
            pending_remaining=pending_remaining,
            next_live=next_live_count,
            arrivals=arrivals_count,
            cycle_active=cycle_active,
        )

    def snapshot(self) -> tuple[tuple[int, object], ...]:
        with self._lock:
            live: list[tuple[int, object]] = []
            for shard in self._shards:
                for entry in shard.entries.values():
                    owner = entry.ref()
                    if owner is not None:
                        live.append((entry.token, owner))
            live.sort(key=lambda pair: pair[0])
            return tuple(live)

    def tombstone_count(self) -> int:
        with self._lock:
            return sum(entry.ref() is None for shard in self._shards for entry in shard.entries.values())

    def registry_size(self) -> int:
        with self._lock:
            return sum(len(shard.entries) for shard in self._shards)

    def queue_token_sets(self) -> tuple[set[int], set[int]]:
        with self._lock:
            queued: set[int] = set()
            for shard in self._shards:
                for segment in shard.pending_segments:
                    queued.update(segment)
                queued.update(shard.next_live)
                queued.update(shard.arrivals)
            entries = {entry.token for shard in self._shards for entry in shard.entries.values()}
            return queued, entries

    def queue_token_counts(self) -> dict[int, int]:
        with self._lock:
            counts: dict[int, int] = {}
            for shard in self._shards:
                for segment in shard.pending_segments:
                    for token in segment:
                        counts[token] = counts.get(token, 0) + 1
                for queue in (shard.next_live, shard.arrivals):
                    for token in queue:
                        counts[token] = counts.get(token, 0) + 1
            return counts

    def shard_sizes(self) -> tuple[int, ...]:
        with self._lock:
            return tuple(len(shard.entries) for shard in self._shards)

    @property
    def max_lock_hold_ns(self) -> int:
        return self._max_lock_hold_ns

    @property
    def item_budget(self) -> int:
        return self._item_budget


class Owner:
    def __init__(self, name: str) -> None:
        self.name = name


def math_ceil(n: int, d: int) -> int:
    return (n + d - 1) // d


class SegmentedCleanupTests(unittest.TestCase):
    def test_each_batch_inspects_at_most_fixed_item_budget(self):
        budget = 7
        registry = SegmentedBudgetRegistry(shard_count=1, item_budget=budget)
        owners = [Owner(str(i)) for i in range(50)]
        tokens = [registry.register(owner) for owner in owners]
        inspected = []
        calls = 0
        while len(inspected) < len(tokens):
            result = registry.cleanup_next_batch()
            calls += 1
            self.assertLessEqual(result.inspected, budget)
            inspected.extend(result.inspected_tokens)
        self.assertEqual(inspected, tokens)
        self.assertEqual(calls, 8)
        self.assertEqual(registry.queue_token_sets()[0], registry.queue_token_sets()[1])

    def test_tombstone_created_just_after_scan_is_revisited_within_cycle_bound(self):
        budget = 5
        count = 31
        registry = SegmentedBudgetRegistry(shard_count=1, item_budget=budget)
        owners = [Owner(str(i)) for i in range(count)]
        registry.register(owners[0])
        [registry.register(owner) for owner in owners[1:]]
        first = registry.cleanup_next_batch()
        self.assertEqual(first.inspected, budget)
        self.assertEqual(first.inspected_tokens[0], 1)
        target_ref = weakref.ref(owners[0])
        del owners[0]
        gc.collect()
        self.assertIsNone(target_ref())
        calls = 0
        while registry.tombstone_count():
            result = registry.cleanup_next_batch()
            calls += 1
            self.assertLessEqual(result.inspected, budget)
            self.assertLessEqual(calls, math_ceil(count, budget))
        self.assertEqual(registry.registry_size(), count - 1)

    def test_registrations_during_cycle_cannot_overtake_existing_live_entries(self):
        registry = SegmentedBudgetRegistry(shard_count=1, item_budget=2)
        original = [Owner(f"old-{i}") for i in range(6)]
        original_tokens = [registry.register(owner) for owner in original]
        first = registry.cleanup_next_batch()
        self.assertEqual(first.inspected_tokens, tuple(original_tokens[:2]))
        new_owners = [Owner("new-a"), Owner("new-b")]
        new_tokens = [registry.register(owner) for owner in new_owners]
        for _ in range(2):
            result = registry.cleanup_next_batch()
            self.assertLessEqual(result.inspected, 2)
        second_cycle_tokens = []
        for _ in range(3):
            result = registry.cleanup_next_batch()
            second_cycle_tokens.extend(result.inspected_tokens)
        self.assertEqual(second_cycle_tokens, original_tokens)
        arrivals_result = registry.cleanup_next_batch()
        self.assertEqual(arrivals_result.inspected_tokens, tuple(new_tokens))

    def test_fixed_budget_is_shared_across_live_and_arrival_segments(self):
        registry = SegmentedBudgetRegistry(shard_count=1, item_budget=2)
        old = [Owner(f"old-{i}") for i in range(3)]
        old_tokens = [registry.register(owner) for owner in old]
        self.assertEqual(registry.cleanup_next_batch().inspected_tokens, tuple(old_tokens[:2]))
        new_owner = Owner("arrived-during-cycle")
        new_token = registry.register(new_owner)
        self.assertEqual(registry.cleanup_next_batch().inspected_tokens, (old_tokens[2],))
        self.assertEqual(registry.cleanup_next_batch().inspected_tokens, tuple(old_tokens[:2]))
        crossing = registry.cleanup_next_batch()
        self.assertEqual(crossing.inspected_tokens, (old_tokens[2], new_token))
        self.assertEqual(crossing.inspected, 2)
        self.assertLessEqual(crossing.inspected, registry.item_budget)

    def test_unregister_removes_token_from_any_queue_and_reregister_uses_new_token(self):
        registry = SegmentedBudgetRegistry(shard_count=1, item_budget=3)
        owner = Owner("reused")
        first_token = registry.register(owner)
        self.assertEqual(registry.register(owner), first_token)
        registry.cleanup_next_batch()
        registry.unregister(owner)
        self.assertEqual(registry.queue_token_sets(), (set(), set()))
        second_token = registry.register(owner)
        self.assertGreater(second_token, first_token)
        queued, entries = registry.queue_token_sets()
        self.assertEqual(queued, entries)
        self.assertIn(second_token, queued)
        self.assertNotIn(first_token, queued)

    def test_id_slot_reuse_replaces_old_token_without_old_queue_node(self):
        registry = SegmentedBudgetRegistry(shard_count=1, item_budget=4)
        stale = Owner("stale")
        replacement = Owner("replacement")
        old_token = registry.register(stale)
        old_key = id(stale)
        key = id(replacement)
        shard = registry._shards[0]
        del shard.entries[old_key]
        shard.entries[key] = _Entry(weakref.ref(stale), old_token)
        shard.arrivals[old_token] = key
        new_token = registry.register(replacement)
        self.assertGreater(new_token, old_token)
        self.assertIs(shard.entries[key].ref(), replacement)
        queued, entries = registry.queue_token_sets()
        self.assertEqual(queued, entries)
        self.assertNotIn(old_token, queued)
        self.assertIn(new_token, queued)

    def test_snapshot_skips_dead_entries_and_holds_live_owner_strongly(self):
        registry = SegmentedBudgetRegistry(shard_count=4, item_budget=2)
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
        live_ref = weakref.ref(live)
        del live
        gc.collect()
        self.assertIsNotNone(live_ref())
        del snapshot
        gc.collect()
        self.assertIsNone(live_ref())
        self.assertEqual(registry.tombstone_count(), 2)

    def test_snapshot_waits_for_mutation_and_captures_complete_generation(self):
        registry = SegmentedBudgetRegistry(shard_count=1, item_budget=3)
        old_owner = Owner("old")
        new_owner = Owner("new")
        registry.register(old_owner)
        mutation_started = threading.Event()
        snapshot_attempted = threading.Event()
        release_mutation = threading.Event()

        def mutate():
            with registry._lock:
                registry._unregister_locked(old_owner)
                registry._register_locked(new_owner)
                mutation_started.set()
                if not release_mutation.wait(5):
                    raise TimeoutError("mutation not released")

        worker = threading.Thread(target=mutate)
        worker.start()
        self.assertTrue(mutation_started.wait(5))
        result_box = []

        def take_snapshot():
            snapshot_attempted.set()
            result_box.append(registry.snapshot())

        reader = threading.Thread(target=take_snapshot)
        reader.start()
        self.assertTrue(snapshot_attempted.wait(5))
        release_mutation.set()
        worker.join(5)
        reader.join(5)
        self.assertFalse(worker.is_alive())
        self.assertFalse(reader.is_alive())
        self.assertEqual([owner.name for _token, owner in result_box[0]], ["new"])

    def test_cursor_visits_each_shard_once_per_rotation_even_when_some_are_empty(self):
        registry = SegmentedBudgetRegistry(shard_count=7, item_budget=2)
        visited = [registry.cleanup_next_batch().shard_index for _ in range(7)]
        self.assertEqual(visited, list(range(7)))
        visited = [registry.cleanup_next_batch().shard_index for _ in range(7)]
        self.assertEqual(visited, list(range(7)))

    def test_tombstone_revisit_event_bound_scales_with_shards_and_budget(self):
        shard_count = 4
        budget = 3
        registry = SegmentedBudgetRegistry(shard_count=shard_count, item_budget=budget)
        owners_by_shard = [[] for _ in range(shard_count)]
        for index in range(800):
            owner = Owner(str(index))
            owners_by_shard[registry._shard_index(id(owner), shard_count)].append(owner)
        self.assertGreater(len(owners_by_shard[0]), budget * 2)
        tokens_by_owner = {id(owner): registry.register(owner) for group in owners_by_shard for owner in group}
        target = owners_by_shard[0][0]
        first = registry.cleanup_next_batch()
        self.assertEqual(first.shard_index, 0)
        self.assertIn(tokens_by_owner[id(target)], first.inspected_tokens)
        target_ref = weakref.ref(target)
        bucket_size = len(owners_by_shard[0])
        owners_by_shard[0].remove(target)
        del target
        gc.collect()
        self.assertIsNone(target_ref())
        calls = 0
        event_bound = shard_count * math_ceil(bucket_size, budget)
        while registry.tombstone_count():
            result = registry.cleanup_next_batch()
            calls += 1
            self.assertLessEqual(result.inspected, budget)
            self.assertLessEqual(calls, event_bound)
        self.assertEqual(registry.tombstone_count(), 0)

    def test_earlier_arrival_is_not_starved_by_continuous_new_registrations(self):
        registry = SegmentedBudgetRegistry(shard_count=1, item_budget=2)
        base = [Owner(f"base-{i}") for i in range(4)]
        [registry.register(owner) for owner in base]
        first = registry.cleanup_next_batch()
        self.assertEqual(first.inspected, 2)
        early = Owner("early")
        early_token = registry.register(early)
        registry.cleanup_next_batch()
        calls = 0
        seen = []
        while early_token not in seen and calls < 10:
            late = Owner(f"late-{calls}")
            registry.register(late)
            result = registry.cleanup_next_batch()
            seen.extend(result.inspected_tokens)
            calls += 1
        self.assertIn(early_token, seen)
        self.assertLessEqual(calls, 4)

    def test_queue_and_entry_tokens_remain_equal_under_registration_churn(self):
        registry = SegmentedBudgetRegistry(shard_count=4, item_budget=4)
        owners = [Owner(f"initial-{i}") for i in range(40)]
        for owner in owners:
            registry.register(owner)
        for index in range(5):
            registry.cleanup_next_batch()
            registry.unregister(owners[index])
            extra = Owner(f"extra-{index}")
            owners.append(extra)
            registry.register(extra)
            queued, entries = registry.queue_token_sets()
            self.assertEqual(queued, entries)
            self.assertTrue(all(count == 1 for count in registry.queue_token_counts().values()))
        for _ in range(100):
            result = registry.cleanup_next_batch()
            self.assertLessEqual(result.inspected, registry.item_budget)
            queued, entries = registry.queue_token_sets()
            self.assertEqual(queued, entries)
            self.assertTrue(all(count == 1 for count in registry.queue_token_counts().values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
