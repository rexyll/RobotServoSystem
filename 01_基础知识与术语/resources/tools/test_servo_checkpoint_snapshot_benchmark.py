import argparse
import unittest

import benchmark_servo_checkpoint_snapshots as benchmark


class CheckpointSnapshotBenchmarkTests(unittest.TestCase):
    def test_integer_list_parser_accepts_unique_bounded_values(self):
        self.assertEqual(
            benchmark._parse_integer_list("0, 1, 32", "entry-counts", 0, 4000),
            [0, 1, 32],
        )

    def test_integer_list_parser_rejects_empty_duplicate_and_out_of_range_values(self):
        for raw in ("", "1,1", "-1,2", "5001"):
            with self.subTest(raw=raw):
                with self.assertRaises(argparse.ArgumentTypeError):
                    benchmark._parse_integer_list(raw, "entry-counts", 0, 4000)

    def test_synthetic_cache_is_deterministic_and_validator_compatible(self):
        first = benchmark._synthetic_replicate_cache(3, 7)
        second = benchmark._synthetic_replicate_cache(3, 7)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 3)
        for key, state in first.items():
            self.assertEqual(key, state["case_fingerprint"])
            self.assertEqual(len(state["attempt_records"]), 7)
            self.assertEqual(state["state_version"], 2)
            self.assertIsInstance(state["observed"]["unrestricted_fit"], dict)
            self.assertIsInstance(state["observed"]["constrained_observed_fit"], dict)

    def test_empty_cache_is_valid(self):
        self.assertEqual(benchmark._synthetic_replicate_cache(0, 0), {})

    def test_rewrite_factor_is_not_reported_without_cache_entries(self):
        self.assertIsNone(benchmark._snapshot_rewrite_factor(2640, 2, 0))
        self.assertEqual(benchmark._snapshot_rewrite_factor(600, 100, 1), 6.0)

    def test_synthetic_cache_enforces_production_attempt_limit(self):
        with self.assertRaisesRegex(ValueError, "1 through 500"):
            benchmark._synthetic_replicate_cache(1, 501)

    def test_summary_reports_interpolated_percentiles_in_milliseconds(self):
        summary = benchmark._summarize([1_000_000, 2_000_000, 3_000_000])
        self.assertEqual(summary["sample_count"], 3)
        self.assertEqual(summary["p50_ms"], 2.0)
        self.assertEqual(summary["p95_ms"], 2.9)
        self.assertEqual(summary["p99_ms"], 2.98)
        self.assertEqual(summary["mean_ms"], 2.0)


if __name__ == "__main__":
    unittest.main()
