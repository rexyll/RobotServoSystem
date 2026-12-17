"""Tests for sharding distribution, sweep fairness and bounded event-count delay."""
from __future__ import annotations

import gc
import math
import threading
import unittest
import weakref
from collections import Counter


def route(owner_id: int, shard_count: int, strategy: str) -> int:
    mask = (1 << 64) - 1
    if strategy == "raw_id_mod":
        value = owner_id
    elif strategy == "shift4_mod":
        value = owner_id >> 4
    elif strategy == "xor_mix":
        value = (owner_id >> 4) ^ (owner_id >> 11) ^ (owner_id >> 19)
    elif strategy == "splitmix64":
        value = (owner_id + 0x9E3779B97F4A7C15) & mask
        value = ((value ^ (value >> 30)) * 0xBF58476D1CE4E5B9) & mask
        value = ((value ^ (value >> 27)) * 0x94D049BB133111EB) & mask
        value ^= value >> 31
    else:
        raise ValueError(strategy)
    return value % shard_count


def distribution_stats(owner_ids: list[int], shard_count: int, strategy: str) -> dict[str, float]:
    counts = Counter(route(object_id, shard_count, strategy) for object_id in owner_ids)
    loads = [counts.get(index, 0) for index in range(shard_count)]
    ordered = sorted(loads)
    total = sum(loads)
    mean = total / shard_count if shard_count else 0.0
    if total:
        weighted = sum((index + 1) * value for index, value in enumerate(ordered))
        gini = 2 * weighted / (shard_count * total) - (shard_count + 1) / shard_count
    else:
        gini = 0.0
    p95 = ordered[math.ceil(0.95 * shard_count) - 1]
    return {
        "nonempty": float(sum(value > 0 for value in loads)),
        "min": float(min(loads)),
        "max": float(max(loads)),
        "mean": mean,
        "p95": float(p95),
        "max_to_mean": float(max(loads) / mean) if mean else 0.0,
        "gini": float(gini),
    }


class Owner:
    pass


class SweepCursor:
    def __init__(self, shard_count: int):
        self.shards: list[dict[int, weakref.ReferenceType[object]]] = [
            {} for _ in range(shard_count)
        ]
        self.cursor = 0
        self.lock = threading.Lock()

    def add(self, owner: object, shard_index: int) -> None:
        with self.lock:
            self.shards[shard_index][id(owner)] = weakref.ref(owner)

    def cleanup_next(self) -> tuple[int, int, int]:
        with self.lock:
            index = self.cursor
            bucket = self.shards[index]
            scanned = len(bucket)
            dead = [key for key, ref in bucket.items() if ref() is None]
            for key in dead:
                del bucket[key]
            self.cursor = (self.cursor + 1) % len(self.shards)
            return index, scanned, len(dead)

    def tombstone_count(self) -> int:
        with self.lock:
            return sum(ref() is None for bucket in self.shards for ref in bucket.values())


class ShardSkewAndFairnessTests(unittest.TestCase):
    def test_raw_id_mod_exposes_alignment_bias(self):
        owners = [Owner() for _ in range(5000)]
        stats = distribution_stats([id(owner) for owner in owners], 64, "raw_id_mod")
        self.assertLessEqual(stats["nonempty"], 4)
        self.assertGreater(stats["max_to_mean"], 10.0)

    def test_xor_mix_distributes_owners_across_shards(self):
        owners = [Owner() for _ in range(5000)]
        stats = distribution_stats([id(owner) for owner in owners], 64, "xor_mix")
        self.assertGreaterEqual(stats["nonempty"], 60)
        self.assertLess(stats["max_to_mean"], 1.5)
        self.assertLess(stats["gini"], 0.08)

    def test_splitmix64_is_a_viable_alternative(self):
        owners = [Owner() for _ in range(5000)]
        stats = distribution_stats([id(owner) for owner in owners], 64, "splitmix64")
        self.assertGreaterEqual(stats["nonempty"], 60)
        self.assertLess(stats["max_to_mean"], 1.8)
        self.assertLess(stats["gini"], 0.12)

    def test_shard_count_changes_bucket_load_and_empty_shards(self):
        owners = [Owner() for _ in range(10000)]
        owner_ids = [id(owner) for owner in owners]
        means = []
        max_loads = []
        for shard_count in (16, 64, 256):
            stats = distribution_stats(owner_ids, shard_count, "xor_mix")
            means.append(stats["mean"])
            max_loads.append(stats["max"])
            self.assertEqual(stats["nonempty"], shard_count)
        self.assertGreater(means[0], means[1])
        self.assertGreater(means[1], means[2])
        self.assertLess(max_loads[2], max_loads[0])

    def test_round_robin_visits_every_shard_once_per_rotation(self):
        cursor = SweepCursor(64)
        visited = [cursor.cleanup_next()[0] for _ in range(64)]
        self.assertEqual(visited, list(range(64)))
        self.assertEqual(cursor.cursor, 0)
        visited_next = [cursor.cleanup_next()[0] for _ in range(64)]
        self.assertEqual(visited_next, list(range(64)))

    def test_tombstone_added_after_shard_was_swept_waits_at_most_one_rotation(self):
        cursor = SweepCursor(16)
        first = Owner()
        cursor.add(first, 0)
        del first
        gc.collect()
        index, scanned, removed = cursor.cleanup_next()
        self.assertEqual((index, scanned, removed), (0, 1, 1))

        late = Owner()
        cursor.add(late, 0)
        del late
        gc.collect()
        for expected_index in range(1, 16):
            index, _scanned, removed = cursor.cleanup_next()
            self.assertEqual(index, expected_index)
            self.assertEqual(removed, 0)
        index, scanned, removed = cursor.cleanup_next()
        self.assertEqual((index, scanned, removed), (0, 1, 1))
        self.assertEqual(cursor.tombstone_count(), 0)

    def test_one_batch_work_is_bounded_by_visited_bucket_occupancy(self):
        cursor = SweepCursor(8)
        owners = [Owner() for _ in range(100)]
        for owner in owners:
            cursor.add(owner, 3)
        index, scanned, removed = cursor.cleanup_next()
        self.assertEqual((index, scanned, removed), (0, 0, 0))
        index, scanned, removed = cursor.cleanup_next()
        self.assertEqual((index, scanned, removed), (1, 0, 0))
        index, scanned, removed = cursor.cleanup_next()
        self.assertEqual((index, scanned, removed), (2, 0, 0))
        index, scanned, removed = cursor.cleanup_next()
        self.assertEqual((index, scanned, removed), (3, 100, 0))

    def test_newly_added_tombstones_never_starve_under_continuous_cursor_rotation(self):
        cursor = SweepCursor(8)
        weak_refs = []
        for _cycle in range(3):
            target_shard = cursor.cursor
            owner = Owner()
            cursor.add(owner, target_shard)
            weak_refs.append(weakref.ref(owner))
            del owner
            gc.collect()
            index, _scanned, removed = cursor.cleanup_next()
            self.assertEqual(index, target_shard)
            self.assertEqual(removed, 1)
        self.assertTrue(all(ref() is None for ref in weak_refs))
        self.assertEqual(cursor.tombstone_count(), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
