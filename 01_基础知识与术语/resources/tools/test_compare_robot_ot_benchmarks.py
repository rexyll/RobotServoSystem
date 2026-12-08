import copy
import unittest

from benchmark_robot_ot_poc import (
    build_environment_fingerprint,
    build_workload_fingerprint,
    run_benchmark,
)
from compare_robot_ot_benchmarks import compare_reports, validate_report


class BenchmarkComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baseline = run_benchmark(
            profile="ci_smoke", count=16, repetitions=2, warmup=0, seed=165)
        cls.candidate = copy.deepcopy(cls.baseline)
        cls.candidate["execution"]["code_revision"] = "candidate-revision"

    def test_identical_workload_and_environment_are_comparable(self):
        result = compare_reports(self.baseline, self.candidate)
        self.assertTrue(result["compatibility"]["comparable"])
        self.assertEqual(result["decision"], "REVIEW_REQUIRED")
        self.assertEqual(result["decision_policy"], "descriptive_only_no_threshold_or_significance_test")
        self.assertEqual(result["workload_fingerprint"], self.baseline["workload_fingerprint"])
        self.assertEqual(result["baseline"]["code_revision"], self.baseline["execution"]["code_revision"])
        self.assertEqual(result["candidate"]["code_revision"], "candidate-revision")

    def test_code_revision_change_is_reported_not_a_compatibility_blocker(self):
        candidate = copy.deepcopy(self.baseline)
        candidate["execution"]["code_revision"] = "new-commit"
        result = compare_reports(self.baseline, candidate)
        self.assertTrue(result["compatibility"]["comparable"])
        self.assertEqual(result["candidate"]["code_revision"], "new-commit")

    def test_workload_change_makes_comparison_incomparable(self):
        candidate = copy.deepcopy(self.baseline)
        candidate["seed"] += 1
        candidate["workload_fingerprint"] = build_workload_fingerprint(
            candidate["benchmark_version"], candidate["profile"], candidate["scenario"],
            candidate["seed"], candidate["generation"], candidate["generated_event_count"],
            candidate["average_serialized_event_bytes"], candidate["conditions"])
        result = compare_reports(self.baseline, candidate)
        self.assertFalse(result["compatibility"]["comparable"])
        self.assertIn("WORKLOAD_FINGERPRINT_MISMATCH", result["compatibility"]["blockers"])
        self.assertEqual(result["decision"], "INCOMPARABLE")

    def test_environment_change_makes_comparison_incomparable(self):
        candidate = copy.deepcopy(self.baseline)
        candidate["environment"]["machine"] = "different-host"
        candidate["environment_fingerprint"] = build_environment_fingerprint(candidate["environment"])
        result = compare_reports(self.baseline, candidate)
        self.assertFalse(result["compatibility"]["comparable"])
        self.assertIn("ENVIRONMENT_FINGERPRINT_MISMATCH", result["compatibility"]["blockers"])

    def test_lower_and_higher_is_better_directions_are_interpreted_correctly(self):
        baseline = copy.deepcopy(self.baseline)
        candidate = copy.deepcopy(self.candidate)
        baseline["pipeline"].update(wall_seconds_mean=10, received_events_per_second_mean=100,
            accepted_events_per_second_mean=90, cpu_seconds_mean=8,
            python_tracemalloc_peak_bytes_max=1000)
        candidate["pipeline"].update(wall_seconds_mean=9, received_events_per_second_mean=110,
            accepted_events_per_second_mean=80, cpu_seconds_mean=7,
            python_tracemalloc_peak_bytes_max=1200)
        baseline["single_event_validation_latency_ns"].update(p50=100, p95=200, p99=300)
        candidate["single_event_validation_latency_ns"].update(p50=90, p95=210, p99=330)
        result = compare_reports(baseline, candidate)
        by_id = {item["metric_id"]: item for item in result["metric_comparisons"]}
        self.assertEqual(by_id["pipeline.wall_seconds_mean"]["interpretation"], "improved")
        self.assertEqual(by_id["pipeline.received_events_per_second_mean"]["interpretation"], "improved")
        self.assertEqual(by_id["pipeline.accepted_events_per_second_mean"]["interpretation"], "regressed")
        self.assertEqual(by_id["validation_latency.p95_ns"]["interpretation"], "regressed")

    def test_zero_baseline_does_not_create_infinite_relative_delta(self):
        baseline = copy.deepcopy(self.baseline)
        candidate = copy.deepcopy(self.candidate)
        baseline["pipeline"]["cpu_seconds_mean"] = 0
        candidate["pipeline"]["cpu_seconds_mean"] = 1
        result = compare_reports(baseline, candidate)
        item = next(x for x in result["metric_comparisons"] if x["metric_id"] == "pipeline.cpu_seconds_mean")
        self.assertIsNone(item["relative_change_percent"])
        self.assertEqual(item["relative_change_status"], "baseline_zero_relative_delta_undefined")

    def test_invalid_or_missing_provenance_is_rejected(self):
        candidate = copy.deepcopy(self.baseline)
        candidate["network_calls"] = 1
        with self.assertRaises(ValueError):
            validate_report(candidate, "candidate")
        candidate = copy.deepcopy(self.baseline)
        candidate["environment_fingerprint"] = "bad"
        with self.assertRaises(ValueError):
            validate_report(candidate, "candidate")

    def test_single_repetition_is_not_comparable(self):
        candidate = copy.deepcopy(self.baseline)
        candidate["conditions"]["repetitions"] = 1
        candidate["run_summaries"] = candidate["run_summaries"][:1]
        with self.assertRaises(ValueError):
            validate_report(candidate, "candidate")

    def test_report_hash_changes_when_measurements_change(self):
        result_a = compare_reports(self.baseline, self.candidate)
        candidate = copy.deepcopy(self.candidate)
        candidate["pipeline"]["wall_seconds_mean"] *= 1.1
        result_b = compare_reports(self.baseline, candidate)
        self.assertNotEqual(result_a["candidate"]["report_sha256"], result_b["candidate"]["report_sha256"])


if __name__ == "__main__":
    unittest.main()
