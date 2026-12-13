import argparse
import unittest

import benchmark_servo_checkpoint_intervals as benchmark


class CheckpointIntervalBenchmarkTests(unittest.TestCase):
    def test_interval_parser_accepts_unique_values(self):
        self.assertEqual(benchmark._parse_intervals("1, 5, 20, 50, 100"), [1, 5, 20, 50, 100])

    def test_interval_parser_rejects_empty_duplicate_and_out_of_range_values(self):
        for raw in ("", "1,1", "0,5", "101"):
            with self.subTest(raw=raw):
                with self.assertRaises(argparse.ArgumentTypeError):
                    benchmark._parse_intervals(raw)

    def test_total_attempts_counts_only_state_attempt_records(self):
        cache = {
            "a": {"attempt_records": [{}, {}, {}]},
            "b": {"attempt_records": [{}]},
            "orphan": "ignored",
        }
        self.assertEqual(benchmark._total_attempts(cache), 4)
        self.assertEqual(benchmark._cache_entry_count(cache), 2)

    def test_new_attempt_count_rejects_cache_shrinkage(self):
        before = {"a": {"attempt_records": [{}, {}]}}
        after = {"a": {"attempt_records": [{}, {}, {}]}, "b": {"attempt_records": [{}]}}
        self.assertEqual(benchmark._new_cache_attempt_count(before, after), 2)
        with self.assertRaisesRegex(RuntimeError, "decreased"):
            benchmark._new_cache_attempt_count(after, before)

    def test_recorder_sums_full_snapshot_bytes_and_save_times_per_phase(self):
        recorder = benchmark._Recorder()
        recorder.save_events = [
            {"phase": "normal", "elapsed_ns": 1_000_000, "snapshot_bytes": 100},
            {"phase": "resume", "elapsed_ns": 2_000_000, "snapshot_bytes": 120},
            {"phase": "normal", "elapsed_ns": 3_000_000, "snapshot_bytes": 150},
        ]
        recorder.simulations_by_phase = {"normal": 7, "resume": 2}
        self.assertEqual(
            recorder.phase_summary("normal"),
            {
                "checkpoint_write_count": 2,
                "checkpoint_save_wall_time_ms": 4.0,
                "snapshot_write_bytes_total": 250,
                "snapshot_sizes_bytes": [100, 150],
                "simulated_replicates": 7,
            },
        )

    def test_cache_attempts_digest_is_stable_for_mapping_order_and_sensitive_to_content(self):
        left = {
            "axis-b": {"attempt_records": [{"seed": 2}, {"seed": 4}]},
            "axis-a": {"attempt_records": [{"seed": 1}]},
        }
        right = {
            "axis-a": {"attempt_records": [{"seed": 1}]},
            "axis-b": {"attempt_records": [{"seed": 2}, {"seed": 4}]},
        }
        changed = {
            "axis-a": {"attempt_records": [{"seed": 1}]},
            "axis-b": {"attempt_records": [{"seed": 2}, {"seed": 5}]},
        }
        self.assertEqual(
            benchmark._cache_attempts_sha256(left),
            benchmark._cache_attempts_sha256(right),
        )
        self.assertNotEqual(
            benchmark._cache_attempts_sha256(left),
            benchmark._cache_attempts_sha256(changed),
        )

    def test_maximum_interval_loss_window_is_counted_from_durable_cache(self):
        durable = {"axis-a": {"attempt_records": [{"seed": 1}]}}
        memory = {
            "axis-a": {
                "attempt_records": [
                    {"seed": 1},
                    {"seed": 2},
                    {"seed": 3},
                    {"seed": 4},
                    {"seed": 5},
                    {"seed": 6},
                ]
            }
        }
        self.assertEqual(benchmark._new_cache_attempt_count(durable, memory), 5)


if __name__ == "__main__":
    unittest.main()
