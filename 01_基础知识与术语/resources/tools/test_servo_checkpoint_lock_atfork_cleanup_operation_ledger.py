"""Caller-visible idempotency and bounded replay ledger for cleanup batches.

This is an isolated knowledge-base model, not production servo code. It models
an in-memory cleanup queue and demonstrates how a stable, monotonically
increasing operation ID can make retries unambiguous while retaining only a
bounded cache of completed results.
"""
from __future__ import annotations

import threading
import unittest
from collections import OrderedDict, deque
from dataclasses import dataclass
from typing import Callable


class InjectedFault(RuntimeError):
    pass


class OperationInProgress(RuntimeError):
    pass


class OperationExpired(RuntimeError):
    pass


@dataclass(frozen=True)
class BatchResult:
    operation_id: int
    shard_index: int
    inspected_tokens: tuple[int, ...]
    removed_tokens: tuple[int, ...]
    cursor_after: int


@dataclass(frozen=True)
class _Progress:
    inspected_tokens: tuple[int, ...]
    removed_tokens: tuple[int, ...]
    remaining: int


@dataclass
class _Flight:
    token: int
    detached: bool = False


@dataclass
class _Operation:
    operation_id: int
    shard_index: int
    progress: _Progress
    flight: _Flight | None = None


@dataclass(frozen=True)
class _State:
    cursor: int
    last_accepted_id: int
    completed: OrderedDict[int, BatchResult]
    active: _Operation | None


FaultHook = Callable[[str, int, int | None], None]


class IdempotentCleanupService:
    """Single-writer batch executor with process-local in-memory replay cache."""

    def __init__(self, queues, dead_tokens, *, item_budget, replay_capacity, fault_hook=None):
        if not queues:
            raise ValueError("at least one shard queue is required")
        if item_budget < 1:
            raise ValueError("item_budget must be positive")
        if replay_capacity < 1:
            raise ValueError("replay_capacity must be positive")
        self._queues = [deque(items) for items in queues]
        self._dead_tokens = set(dead_tokens)
        self._item_budget = item_budget
        self._replay_capacity = replay_capacity
        self._fault_hook = fault_hook
        self._lock = threading.Lock()
        self._state = _State(0, 0, OrderedDict(), None)

    def _emit(self, phase, shard_index, token=None):
        if self._fault_hook is not None:
            self._fault_hook(phase, shard_index, token)

    def run(self, operation_id):
        """Run or resume a batch; repeat IDs replay cached results exactly."""
        if type(operation_id) is not int or operation_id <= 0:
            raise ValueError("operation_id must be a positive integer")

        with self._lock:
            state = self._state
            cached = state.completed.get(operation_id)
            if cached is not None:
                return cached

            operation = state.active
            if operation is not None:
                if operation.operation_id != operation_id:
                    raise OperationInProgress(
                        f"operation {operation.operation_id} must be resumed before {operation_id}"
                    )
            else:
                if operation_id <= state.last_accepted_id:
                    raise OperationExpired(
                        f"operation {operation_id} is not in the replay cache and is not new"
                    )
                operation = _Operation(
                    operation_id=operation_id,
                    shard_index=state.cursor,
                    progress=_Progress((), (), self._item_budget),
                )
                # Publish the active request before queue mutation. If the hook
                # raises, the same ID can resume this exact operation.
                self._state = _State(
                    cursor=state.cursor,
                    last_accepted_id=operation_id,
                    completed=state.completed,
                    active=operation,
                )
                self._emit("after_operation_publish", operation.shard_index, None)

            queue = self._queues[operation.shard_index]
            while operation.progress.remaining > 0:
                flight = operation.flight
                if flight is None:
                    if not queue:
                        break
                    flight = _Flight(queue[0])
                    operation.flight = flight
                    self._emit("after_flight_publish", operation.shard_index, flight.token)

                if not flight.detached:
                    if not queue or queue[0] != flight.token:
                        raise AssertionError("in-flight token no longer matches queue head")
                    queue.popleft()
                    flight.detached = True
                    self._emit("after_queue_pop", operation.shard_index, flight.token)

                token = flight.token
                if token not in operation.progress.inspected_tokens:
                    is_dead = token in self._dead_tokens
                    self._emit("after_classification", operation.shard_index, token)
                    inspected = operation.progress.inspected_tokens + (token,)
                    removed = operation.progress.removed_tokens + ((token,) if is_dead else ())
                    # One reference replacement publishes the entire progress
                    # tuple, so retry can distinguish committed from uncommitted.
                    operation.progress = _Progress(
                        inspected_tokens=inspected,
                        removed_tokens=removed,
                        remaining=operation.progress.remaining - 1,
                    )
                    self._emit("after_progress_publish", operation.shard_index, token)

                operation.flight = None
                self._emit("after_flight_commit", operation.shard_index, token)

            result = BatchResult(
                operation_id=operation.operation_id,
                shard_index=operation.shard_index,
                inspected_tokens=operation.progress.inspected_tokens,
                removed_tokens=operation.progress.removed_tokens,
                cursor_after=(operation.shard_index + 1) % len(self._queues),
            )

            # Build the bounded cache off to the side, then publish result,
            # cursor, and active-operation removal together with one state swap.
            completed = OrderedDict(self._state.completed)
            completed[operation_id] = result
            while len(completed) > self._replay_capacity:
                completed.popitem(last=False)
            next_state = _State(
                cursor=result.cursor_after,
                last_accepted_id=self._state.last_accepted_id,
                completed=completed,
                active=None,
            )
            self._emit("before_result_publish", operation.shard_index, None)
            self._state = next_state
            self._emit("after_result_publish", operation.shard_index, None)
            return result

    @property
    def cursor(self):
        with self._lock:
            return self._state.cursor

    @property
    def active_operation_id(self):
        with self._lock:
            active = self._state.active
            return None if active is None else active.operation_id

    def pending_tokens(self):
        with self._lock:
            return tuple(tuple(queue) for queue in self._queues)

    def cached_operation_ids(self):
        with self._lock:
            return tuple(self._state.completed)


class OneShotFault:
    def __init__(self, target):
        self.target = target
        self.fired = False

    def __call__(self, phase, shard_index, token):
        if phase == self.target and not self.fired:
            self.fired = True
            raise InjectedFault(phase)


class CleanupOperationLedgerTests(unittest.TestCase):
    def service(self, *, hook=None, queues=None, dead=None, budget=3, capacity=2):
        return IdempotentCleanupService(
            queues=[[10, 11, 12], [20, 21]] if queues is None else queues,
            dead_tokens={11, 20} if dead is None else dead,
            item_budget=budget,
            replay_capacity=capacity,
            fault_hook=hook,
        )

    def test_completed_operation_id_replays_exact_result_without_advancing_cursor(self):
        service = self.service()
        first = service.run(1)
        cursor = service.cursor
        pending = service.pending_tokens()
        replay = service.run(1)
        self.assertEqual(replay, first)
        self.assertIs(replay, first)
        self.assertEqual(service.cursor, cursor)
        self.assertEqual(service.pending_tokens(), pending)

    def test_failure_after_operation_publish_resumes_same_request(self):
        service = self.service(hook=OneShotFault("after_operation_publish"))
        before = service.pending_tokens()
        with self.assertRaises(InjectedFault):
            service.run(1)
        self.assertEqual(service.active_operation_id, 1)
        self.assertEqual(service.pending_tokens(), before)
        result = service.run(1)
        self.assertEqual(result.inspected_tokens, (10, 11, 12))

    def test_failure_after_flight_publish_does_not_pop_twice(self):
        service = self.service(hook=OneShotFault("after_flight_publish"))
        with self.assertRaises(InjectedFault):
            service.run(1)
        self.assertEqual(service.pending_tokens()[0], (10, 11, 12))
        result = service.run(1)
        self.assertEqual(result.inspected_tokens, (10, 11, 12))
        self.assertEqual(service.pending_tokens()[0], ())

    def test_failure_after_flight_commit_does_not_replay_committed_token(self):
        service = self.service(hook=OneShotFault("after_flight_commit"))
        with self.assertRaises(InjectedFault):
            service.run(1)
        self.assertEqual(service.pending_tokens()[0], (11, 12))
        result = service.run(1)
        self.assertEqual(result.inspected_tokens, (10, 11, 12))
        self.assertEqual(len(set(result.inspected_tokens)), 3)

    def test_retry_after_queue_pop_resumes_same_inflight_token(self):
        service = self.service(hook=OneShotFault("after_queue_pop"))
        with self.assertRaises(InjectedFault):
            service.run(1)
        self.assertEqual(service.active_operation_id, 1)
        self.assertEqual(service.pending_tokens()[0], (11, 12))
        result = service.run(1)
        self.assertEqual(result.inspected_tokens, (10, 11, 12))
        self.assertEqual(result.removed_tokens, (11,))
        self.assertIsNone(service.active_operation_id)

    def test_retry_after_progress_publish_does_not_double_count_or_spend_budget_twice(self):
        service = self.service(hook=OneShotFault("after_progress_publish"), budget=3)
        with self.assertRaises(InjectedFault):
            service.run(1)
        result = service.run(1)
        self.assertEqual(result.inspected_tokens, (10, 11, 12))
        self.assertEqual(len(result.inspected_tokens), 3)
        self.assertEqual(result.removed_tokens, (11,))
        self.assertEqual(service.pending_tokens()[0], ())

    def test_failure_before_result_publish_keeps_operation_open_for_same_id(self):
        service = self.service(hook=OneShotFault("before_result_publish"), budget=3)
        with self.assertRaises(InjectedFault):
            service.run(1)
        self.assertEqual(service.active_operation_id, 1)
        with self.assertRaises(OperationInProgress):
            service.run(2)
        result = service.run(1)
        self.assertEqual(result.inspected_tokens, (10, 11, 12))
        self.assertEqual(service.cursor, 1)

    def test_failure_after_result_publish_is_replayed_without_duplicate_work(self):
        service = self.service(hook=OneShotFault("after_result_publish"), budget=3)
        with self.assertRaises(InjectedFault):
            service.run(1)
        self.assertIsNone(service.active_operation_id)
        cursor = service.cursor
        pending = service.pending_tokens()
        result = service.run(1)
        self.assertEqual(result.inspected_tokens, (10, 11, 12))
        self.assertEqual(service.cursor, cursor)
        self.assertEqual(service.pending_tokens(), pending)

    def test_old_id_is_expired_after_bounded_replay_cache_eviction(self):
        service = self.service(capacity=2, budget=1)
        first = service.run(1)
        service.run(2)
        service.run(3)
        self.assertEqual(service.cached_operation_ids(), (2, 3))
        with self.assertRaises(OperationExpired):
            service.run(1)
        self.assertEqual(service.cursor, 1)
        self.assertEqual(service.pending_tokens()[0], (12,))
        self.assertEqual(first.operation_id, 1)

    def test_rejects_non_monotonic_or_reused_uncached_ids(self):
        service = self.service(budget=1)
        service.run(7)
        with self.assertRaises(OperationExpired):
            service.run(6)
        service.run(8)
        service.run(9)
        with self.assertRaises(OperationExpired):
            service.run(7)

    def test_operation_id_requires_positive_exact_integer(self):
        service = self.service()
        for value in (0, -1, True, 1.0, "1", None):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    service.run(value)

    def test_cursor_advances_only_after_completed_result_publication(self):
        service = self.service(hook=OneShotFault("before_result_publish"), budget=1)
        with self.assertRaises(InjectedFault):
            service.run(1)
        self.assertEqual(service.cursor, 0)
        service.run(1)
        self.assertEqual(service.cursor, 1)
        second = service.run(2)
        self.assertEqual(second.shard_index, 1)
        self.assertEqual(service.cursor, 0)

    def test_same_id_concurrent_callers_observe_one_result(self):
        entered = threading.Event()
        release = threading.Event()
        results = []
        failures = []

        def hook(phase, shard_index, token):
            if phase == "after_flight_publish" and not entered.is_set():
                entered.set()
                if not release.wait(2):
                    raise TimeoutError("test barrier timed out")

        service = self.service(hook=hook, budget=3)

        def call():
            try:
                results.append(service.run(1))
            except BaseException as exc:
                failures.append(exc)

        first = threading.Thread(target=call)
        second = threading.Thread(target=call)
        first.start()
        self.assertTrue(entered.wait(2))
        second.start()
        release.set()
        first.join(2)
        second.join(2)
        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual(failures, [])
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0], results[1])
        self.assertEqual(results[0].inspected_tokens, (10, 11, 12))
        self.assertEqual(service.pending_tokens()[0], ())

    def test_retry_budget_is_not_reset_when_multiple_failures_interrupt_one_id(self):
        class TwoFaults:
            def __init__(self):
                self.remaining = 2

            def __call__(self, phase, shard_index, token):
                if phase == "after_progress_publish" and self.remaining:
                    self.remaining -= 1
                    raise InjectedFault(phase)

        service = self.service(hook=TwoFaults(), budget=3)
        with self.assertRaises(InjectedFault):
            service.run(1)
        with self.assertRaises(InjectedFault):
            service.run(1)
        result = service.run(1)
        self.assertEqual(result.inspected_tokens, (10, 11, 12))
        self.assertEqual(len(result.inspected_tokens), 3)
        self.assertEqual(service.pending_tokens()[0], ())

    def test_empty_batch_is_still_cached_and_replayable(self):
        service = self.service(queues=[[], []], dead=set(), budget=4)
        result = service.run(1)
        self.assertEqual(result.inspected_tokens, ())
        self.assertEqual(result.shard_index, 0)
        self.assertEqual(service.cursor, 1)
        self.assertEqual(service.run(1), result)
        self.assertEqual(service.cursor, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
