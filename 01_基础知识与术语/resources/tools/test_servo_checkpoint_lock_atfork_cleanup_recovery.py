"""Exception-safe segmented cleanup recovery model.

Synthetic knowledge-base validation only; this is not production servo code.
The model uses a durable in-flight record and idempotent commit rules so a
failed cleanup call can resume without losing or duplicating registration
queue tokens.
"""
from __future__ import annotations

import gc
import threading
import unittest
import weakref
from collections import Counter, OrderedDict, deque
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class _Entry:
    ref: weakref.ReferenceType[object]
    token: int


@dataclass
class _QueueState:
    pending_segments: deque[OrderedDict[int, int]]
    next_live: OrderedDict[int, int]
    arrivals: OrderedDict[int, int]
    cycle_active: bool


@dataclass
class _Flight:
    token: int
    key: int
    source: OrderedDict[int, int]
    terminal: bool = False
    removed: bool = False


@dataclass(frozen=True)
class BatchResult:
    shard_index: int
    inspected: int
    removed: int
    inspected_tokens: tuple[int, ...]
    pending_remaining: int
    next_live: int
    arrivals: int
    inflight: int | None
    cycle_active: bool


class _Shard:
    def __init__(self) -> None:
        self.entries: dict[int, _Entry] = {}
        self.queues = _QueueState(deque(), OrderedDict(), OrderedDict(), False)
        self.inflight: _Flight | None = None


class InjectedFault(RuntimeError):
    pass


FaultHook = Callable[[str, int, int | None], None]


class ExceptionSafeSegmentedRegistry:
    """Weak identity registry with recoverable, bounded cleanup batches."""

    def __init__(self, *, shard_count: int = 4, item_budget: int = 8,
                 fault_hook: FaultHook | None = None) -> None:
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
        self._fault_hook = fault_hook

    @staticmethod
    def _shard_index(owner_id: int, shard_count: int) -> int:
        mixed = (owner_id >> 4) ^ (owner_id >> 11) ^ (owner_id >> 19)
        return mixed % shard_count

    def _emit(self, phase: str, shard_index: int, token: int | None = None) -> None:
        hook = self._fault_hook
        if hook is not None:
            hook(phase, shard_index, token)

    def _remove_token_locked(self, shard: _Shard, token: int) -> None:
        queues = shard.queues
        for segment in queues.pending_segments:
            segment.pop(token, None)
        queues.next_live.pop(token, None)
        queues.arrivals.pop(token, None)
        if shard.inflight is not None and shard.inflight.token == token:
            shard.inflight = None

    def register(self, owner: object) -> int:
        key = id(owner)
        with self._lock:
            shard_index = self._shard_index(key, self._shard_count)
            shard = self._shards[shard_index]
            current = shard.entries.get(key)
            if current is not None and current.ref() is owner:
                return current.token
            if current is not None:
                del shard.entries[key]
                self._remove_token_locked(shard, current.token)
            token = self._next_token
            self._next_token += 1
            entry = _Entry(weakref.ref(owner), token)
            # Queue insertion first; roll it back if publishing the entry fails.
            shard.queues.arrivals[token] = key
            try:
                shard.entries[key] = entry
            except BaseException:
                shard.queues.arrivals.pop(token, None)
                raise
            return token

    def unregister(self, owner: object) -> None:
        key = id(owner)
        with self._lock:
            shard = self._shards[self._shard_index(key, self._shard_count)]
            current = shard.entries.get(key)
            if current is not None and current.ref() is owner:
                del shard.entries[key]
                self._remove_token_locked(shard, current.token)

    def _begin_cycle_locked(self, shard: _Shard, shard_index: int) -> None:
        old = shard.queues
        if old.cycle_active:
            return
        # Build all replacement containers before the single reference swap.
        segments: deque[OrderedDict[int, int]] = deque()
        if old.next_live:
            segments.append(old.next_live)
        if old.arrivals:
            segments.append(old.arrivals)
        replacement = _QueueState(segments, OrderedDict(), OrderedDict(), bool(segments))
        self._emit("before_cycle_swap", shard_index, None)
        shard.queues = replacement
        self._emit("after_cycle_swap", shard_index, None)

    def cleanup_next_batch(self) -> BatchResult:
        # Keep lock acquisition and every subsequent operation under the
        # context manager so even an exception immediately after acquisition
        # cannot strand the registry lock.
        with self._lock:
            shard_index = self._cursor
            shard = self._shards[shard_index]
            inspected_tokens: list[int] = []
            removed = 0
            self._begin_cycle_locked(shard, shard_index)
            queues = shard.queues
            remaining = self._item_budget

            while remaining > 0:
                flight = shard.inflight
                if flight is None:
                    while queues.pending_segments and not queues.pending_segments[0]:
                        queues.pending_segments.popleft()
                    if not queues.pending_segments:
                        break
                    source = queues.pending_segments[0]
                    # Peek is non-destructive. Publish recovery metadata before pop.
                    token, key = next(iter(source.items()))
                    flight = _Flight(token, key, source)
                    shard.inflight = flight
                    self._emit("after_inflight_publish", shard_index, token)

                # Idempotently detach the in-flight token. This also completes a
                # prior call that failed after publishing but before removing it.
                flight.source.pop(flight.token, None)
                self._emit("after_pending_pop", shard_index, flight.token)
                inspected_tokens.append(flight.token)
                remaining -= 1

                if not flight.terminal:
                    current = shard.entries.get(flight.key)
                    self._emit("after_entry_lookup", shard_index, flight.token)
                    if current is not None and current.token == flight.token:
                        owner = current.ref()
                        self._emit("after_weakref_lookup", shard_index, flight.token)
                        if owner is None:
                            del shard.entries[flight.key]
                            flight.removed = True
                            flight.terminal = True
                            self._emit("after_dead_entry_delete", shard_index, flight.token)
                        else:
                            if flight.token not in queues.next_live:
                                self._emit("before_live_enqueue", shard_index, flight.token)
                                queues.next_live[flight.token] = flight.key
                                self._emit("after_live_enqueue", shard_index, flight.token)
                            flight.terminal = True
                    else:
                        # Already unregistered or replaced: this token is stale.
                        flight.terminal = True

                if flight.removed:
                    removed += 1
                source = flight.source
                shard.inflight = None
                self._emit("after_flight_commit", shard_index, flight.token)
                if not source and queues.pending_segments and queues.pending_segments[0] is source:
                    queues.pending_segments.popleft()

            while queues.pending_segments and not queues.pending_segments[0]:
                queues.pending_segments.popleft()
            if not queues.pending_segments:
                queues.cycle_active = False

            # Build the result before committing the cursor. If allocation while
            # building diagnostics fails, the fully committed queue state remains
            # valid and the cursor is not advanced on an unreturned result.
            result = BatchResult(
                shard_index=shard_index,
                inspected=len(inspected_tokens),
                removed=removed,
                inspected_tokens=tuple(inspected_tokens),
                pending_remaining=sum(len(segment) for segment in queues.pending_segments),
                next_live=len(queues.next_live),
                arrivals=len(queues.arrivals),
                inflight=None if shard.inflight is None else shard.inflight.token,
                cycle_active=queues.cycle_active,
            )
            self._emit("before_cursor_advance", shard_index, None)
            self._cursor = (self._cursor + 1) % self._shard_count
            return result

    def snapshot(self) -> tuple[tuple[int, object], ...]:
        with self._lock:
            live: list[tuple[int, object]] = []
            for shard in self._shards:
                for entry in shard.entries.values():
                    owner = entry.ref()
                    if owner is not None:
                        live.append((entry.token, owner))
            live.sort(key=lambda item: item[0])
            return tuple(live)

    def registry_size(self) -> int:
        with self._lock:
            return sum(len(shard.entries) for shard in self._shards)

    def tombstone_count(self) -> int:
        with self._lock:
            return sum(entry.ref() is None for shard in self._shards for entry in shard.entries.values())

    def token_counts(self) -> dict[int, int]:
        """Logical queue ownership; a flight supersedes its temporary queue copy."""
        with self._lock:
            counts: Counter[int] = Counter()
            for shard in self._shards:
                q = shard.queues
                for segment in q.pending_segments:
                    counts.update(segment.keys())
                counts.update(q.next_live.keys())
                counts.update(q.arrivals.keys())
                if shard.inflight is not None:
                    # The token can briefly overlap its source or next_live lane.
                    counts[shard.inflight.token] = 1
            return dict(counts)

    def entry_tokens(self) -> set[int]:
        with self._lock:
            return {entry.token for shard in self._shards for entry in shard.entries.values()}

    def assert_invariants(self) -> None:
        counts = self.token_counts()
        entries = self.entry_tokens()
        for token in entries:
            if counts.get(token) != 1:
                raise AssertionError(f"registered token {token} has {counts.get(token, 0)} logical queue owners")
        extras = set(counts) - entries
        for shard in self._shards:
            flight = shard.inflight
            if flight is not None and flight.removed and extras == {flight.token}:
                extras.clear()
        if extras:
            raise AssertionError(f"orphan queue tokens: {sorted(extras)}")

    @property
    def cursor(self) -> int:
        with self._lock:
            return self._cursor

    @property
    def item_budget(self) -> int:
        return self._item_budget


class Owner:
    def __init__(self, name: str) -> None:
        self.name = name


class OneShotFault:
    def __init__(self, target: str) -> None:
        self.target = target
        self.fired = False
        self.seen: list[str] = []

    def __call__(self, phase: str, shard_index: int, token: int | None) -> None:
        self.seen.append(phase)
        if phase == self.target and not self.fired:
            self.fired = True
            raise InjectedFault(phase)


class CleanupRecoveryTests(unittest.TestCase):
    def registry_with_fault(self, phase: str, budget: int = 8):
        fault = OneShotFault(phase)
        registry = ExceptionSafeSegmentedRegistry(shard_count=1, item_budget=budget, fault_hook=fault)
        return registry, fault

    def dead_owner_registry(self, phase: str, budget: int = 8):
        registry, fault = self.registry_with_fault(phase, budget)
        owner = Owner("temporary")
        token = registry.register(owner)
        del owner
        gc.collect()
        self.assertEqual(registry.tombstone_count(), 1)
        return registry, fault, token

    def test_failure_after_inflight_publish_recovers_before_pop(self):
        registry, fault, token = self.dead_owner_registry("after_inflight_publish")
        with self.assertRaises(InjectedFault):
            registry.cleanup_next_batch()
        registry.assert_invariants()
        self.assertEqual(registry.token_counts(), {token: 1})
        result = registry.cleanup_next_batch()
        self.assertIn(token, result.inspected_tokens)
        self.assertEqual(result.removed, 1)
        self.assertEqual(registry.registry_size(), 0)
        self.assertEqual(registry.token_counts(), {})

    def test_failure_after_pending_pop_recovers_inflight_token(self):
        registry, _, token = self.dead_owner_registry("after_pending_pop")
        with self.assertRaises(InjectedFault):
            registry.cleanup_next_batch()
        registry.assert_invariants()
        self.assertEqual(registry.token_counts(), {token: 1})
        result = registry.cleanup_next_batch()
        self.assertEqual(result.inspected_tokens, (token,))
        self.assertEqual(result.removed, 1)
        self.assertEqual(registry.registry_size(), 0)

    def test_failure_after_lookup_recovers_without_losing_token(self):
        registry, _, token = self.dead_owner_registry("after_weakref_lookup")
        with self.assertRaises(InjectedFault):
            registry.cleanup_next_batch()
        registry.assert_invariants()
        result = registry.cleanup_next_batch()
        self.assertEqual(result.inspected_tokens, (token,))
        self.assertEqual(result.removed, 1)
        self.assertEqual(registry.registry_size(), 0)

    def test_failure_after_dead_delete_is_idempotent_and_reports_removal_on_retry(self):
        registry, _, token = self.dead_owner_registry("after_dead_entry_delete")
        with self.assertRaises(InjectedFault):
            registry.cleanup_next_batch()
        self.assertEqual(registry.registry_size(), 0)
        self.assertEqual(registry.token_counts(), {token: 1})
        registry.assert_invariants()
        result = registry.cleanup_next_batch()
        self.assertEqual(result.removed, 1)
        self.assertEqual(result.inspected_tokens, (token,))
        self.assertEqual(registry.token_counts(), {})
        self.assertEqual(registry.registry_size(), 0)

    def test_live_enqueue_failure_before_insert_is_retried(self):
        registry, _ = self.registry_with_fault("before_live_enqueue")
        owner = Owner("live")
        token = registry.register(owner)
        with self.assertRaises(InjectedFault):
            registry.cleanup_next_batch()
        registry.assert_invariants()
        result = registry.cleanup_next_batch()
        self.assertEqual(result.inspected_tokens, (token,))
        self.assertEqual(result.next_live, 1)
        self.assertEqual(registry.token_counts(), {token: 1})
        registry.assert_invariants()

    def test_failure_after_live_enqueue_does_not_duplicate_token(self):
        registry, _ = self.registry_with_fault("after_live_enqueue")
        owner = Owner("live")
        token = registry.register(owner)
        with self.assertRaises(InjectedFault):
            registry.cleanup_next_batch()
        registry.assert_invariants()
        result = registry.cleanup_next_batch()
        self.assertEqual(result.inspected_tokens, (token,))
        self.assertEqual(result.next_live, 1)
        self.assertEqual(registry.token_counts(), {token: 1})

    def test_failure_before_cycle_swap_leaves_old_queue_state_intact(self):
        registry, _, token = self.dead_owner_registry("before_cycle_swap")
        with self.assertRaises(InjectedFault):
            registry.cleanup_next_batch()
        registry.assert_invariants()
        result = registry.cleanup_next_batch()
        self.assertIn(token, result.inspected_tokens)
        self.assertEqual(registry.registry_size(), 0)

    def test_failure_after_cycle_swap_keeps_new_state_complete(self):
        registry, _, token = self.dead_owner_registry("after_cycle_swap")
        with self.assertRaises(InjectedFault):
            registry.cleanup_next_batch()
        registry.assert_invariants()
        result = registry.cleanup_next_batch()
        self.assertIn(token, result.inspected_tokens)
        self.assertEqual(result.removed, 1)
        self.assertEqual(registry.registry_size(), 0)

    def test_failure_before_cursor_advance_does_not_reprocess_committed_token(self):
        registry, _, token = self.dead_owner_registry("before_cursor_advance")
        with self.assertRaises(InjectedFault):
            registry.cleanup_next_batch()
        self.assertEqual(registry.registry_size(), 0)
        self.assertEqual(registry.cursor, 0)
        registry.assert_invariants()
        result = registry.cleanup_next_batch()
        self.assertEqual(result.inspected, 0)
        self.assertEqual(registry.registry_size(), 0)
        self.assertEqual(registry.cursor, 0)
        self.assertEqual(registry.token_counts(), {})

    def test_unregister_cancels_inflight_token_after_interrupted_cleanup(self):
        registry, _ = self.registry_with_fault("after_pending_pop")
        owner = Owner("unregister")
        token = registry.register(owner)
        with self.assertRaises(InjectedFault):
            registry.cleanup_next_batch()
        registry.unregister(owner)
        self.assertEqual(registry.registry_size(), 0)
        self.assertEqual(registry.token_counts(), {})
        registry.assert_invariants()
        result = registry.cleanup_next_batch()
        self.assertNotIn(token, result.inspected_tokens)

    def test_batch_budget_is_shared_with_inflight_retry_and_multiple_segments(self):
        registry, _ = self.registry_with_fault("after_pending_pop", budget=3)
        owners = [Owner(str(i)) for i in range(12)]
        tokens = [registry.register(owner) for owner in owners]
        with self.assertRaises(InjectedFault):
            registry.cleanup_next_batch()
        for _ in range(10):
            result = registry.cleanup_next_batch()
            self.assertLessEqual(result.inspected, 3)
            registry.assert_invariants()
        self.assertEqual(set(registry.entry_tokens()), set(tokens))
        self.assertEqual(registry.token_counts(), {token: 1 for token in tokens})

    def test_repeat_cleanup_calls_are_idempotent_after_recovery(self):
        registry, _ = self.registry_with_fault("after_live_enqueue")
        owner = Owner("live")
        token = registry.register(owner)
        with self.assertRaises(InjectedFault):
            registry.cleanup_next_batch()
        first = registry.cleanup_next_batch()
        self.assertEqual(first.next_live, 1)
        second = registry.cleanup_next_batch()
        self.assertLessEqual(second.inspected, registry.item_budget)
        self.assertEqual(registry.token_counts(), {token: 1})
        registry.assert_invariants()

    def test_snapshot_keeps_live_owner_strong_across_cleanup_retry(self):
        registry, _ = self.registry_with_fault("after_pending_pop")
        owner = Owner("snapshot")
        token = registry.register(owner)
        with self.assertRaises(InjectedFault):
            registry.cleanup_next_batch()
        snapshot = registry.snapshot()
        del owner
        gc.collect()
        self.assertEqual(snapshot[0][0], token)
        self.assertEqual(registry.tombstone_count(), 0)
        registry.assert_invariants()

    def test_concurrent_register_waits_for_recovery_batch_lock(self):
        entered = threading.Event()
        release = threading.Event()
        errors: list[BaseException] = []

        def blocking_hook(phase: str, shard_index: int, token: int | None) -> None:
            if phase == "after_pending_pop" and not entered.is_set():
                entered.set()
                if not release.wait(2):
                    raise TimeoutError("test barrier timed out")

        registry = ExceptionSafeSegmentedRegistry(shard_count=1, item_budget=4, fault_hook=blocking_hook)
        original = Owner("original")
        registry.register(original)

        def cleanup() -> None:
            try:
                registry.cleanup_next_batch()
            except BaseException as exc:
                errors.append(exc)

        cleanup_thread = threading.Thread(target=cleanup)
        cleanup_thread.start()
        self.assertTrue(entered.wait(2))
        new_owner = Owner("concurrent")
        register_done = threading.Event()

        def register() -> None:
            try:
                registry.register(new_owner)
            finally:
                register_done.set()

        register_thread = threading.Thread(target=register)
        register_thread.start()
        self.assertFalse(register_done.wait(0.05))
        release.set()
        cleanup_thread.join(2)
        register_thread.join(2)
        self.assertFalse(cleanup_thread.is_alive())
        self.assertFalse(register_thread.is_alive())
        self.assertEqual(errors, [])
        registry.assert_invariants()
        self.assertEqual(registry.registry_size(), 2)

    def test_failure_after_flight_commit_leaves_no_replayable_inflight_node(self):
        registry, _, token = self.dead_owner_registry("after_flight_commit")
        with self.assertRaises(InjectedFault):
            registry.cleanup_next_batch()
        self.assertEqual(registry.registry_size(), 0)
        self.assertEqual(registry.token_counts(), {})
        registry.assert_invariants()
        result = registry.cleanup_next_batch()
        self.assertEqual(result.inspected, 0)
        self.assertEqual(registry.token_counts(), {})

    def test_failure_matrix_recovers_for_live_and_dead_owners(self):
        cases = (
            ("after_inflight_publish", False),
            ("after_pending_pop", False),
            ("after_entry_lookup", False),
            ("after_weakref_lookup", False),
            ("before_live_enqueue", True),
            ("after_live_enqueue", True),
            ("after_dead_entry_delete", False),
            ("after_flight_commit", False),
            ("before_cursor_advance", False),
        )
        for phase, live in cases:
            with self.subTest(phase=phase, live=live):
                registry, _ = self.registry_with_fault(phase)
                owner = Owner(phase)
                token = registry.register(owner)
                if not live:
                    del owner
                    gc.collect()
                with self.assertRaises(InjectedFault):
                    registry.cleanup_next_batch()
                registry.assert_invariants()
                retry = registry.cleanup_next_batch()
                self.assertLessEqual(retry.inspected, registry.item_budget)
                registry.assert_invariants()
                self.assertIn(registry.registry_size(), (0, 1))
                counts = registry.token_counts()
                self.assertTrue(all(count == 1 for count in counts.values()))
                if live:
                    self.assertIn(token, registry.entry_tokens())
                else:
                    self.assertEqual(registry.registry_size(), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
