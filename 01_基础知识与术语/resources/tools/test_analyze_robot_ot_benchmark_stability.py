import copy
import json
import tempfile
import unittest
from pathlib import Path

from analyze_robot_ot_benchmark_stability import (
    analyze_reports,
    summarize_series,
)
from benchmark_robot_ot_poc import run_benchmark


class BenchmarkStabilityTests(unittest.TestCase):
    def test_robust_summary_reports_dispersion_without_removing_outlier(self):
        result = summarize_series([10.0, 10.1, 9.9, 10.0, 10.2, 9.8, 10.0, 11.0, 10.0, 100.0])
        self.assertEqual(result["sample_count"], 10)
        self.assertGreater(result["sample_standard_deviation"], 0)
        self.assertGreater(result["median_absolute_deviation"], 0)
        self.assertIn(10, result["potential_outlier_observation_indices_1_based"])
        self.assertEqual(result["observations_removed"], 0)
        self.assertEqual(result["screening_status"], "REVIEW_REQUIRED")

    def test_mad_zero_nonmedian_value_is_flagged_not_deleted(self):
        result = summarize_series([5.0, 5.0, 5.0, 5.0, 8.0], minimum_samples=5)
        self.assertEqual(result["outlier_rule"], "mad_zero_nonmedian_deviation")
        self.assertEqual(result["potential_outlier_observation_indices_1_based"], [5])
        self.assertEqual(result["observations_removed"], 0)

    def test_sample_count_below_internal_screening_minimum_is_explicit(self):
        result = summarize_series([1.0, 1.1, 0.9], minimum_samples=10)
        self.assertEqual(result["screening_status"], "INSUFFICIENT_SAMPLE")
        self.assertIn("SAMPLE_COUNT_BELOW_SCREENING_MINIMUM", result["flags"])

    def test_trend_is_reported_as_descriptive_slope(self):
        result = summarize_series([1.0, 2.0, 3.0, 4.0], minimum_samples=4)
        self.assertAlmostEqual(result["linear_slope_per_observation"], 1.0)
        self.assertAlmostEqual(result["linear_trend_percent_of_median_per_observation"], 40.0)

    def test_zero_median_does_not_emit_infinite_relative_metrics(self):
        result = summarize_series([0.0, 0.0, 0.0, 0.0], minimum_samples=4)
        self.assertIsNone(result["coefficient_of_variation_percent"])
        self.assertIsNone(result["robust_coefficient_of_variation_percent"])
        self.assertIsNone(result["relative_range_percent_of_median"])
        self.assertIsNone(result["linear_trend_percent_of_median_per_observation"])

    def test_optional_screening_limits_are_configurable_and_never_pass(self):
        result = summarize_series(
            [1.0, 2.0, 3.0, 4.0, 5.0],
            minimum_samples=5,
            max_robust_cv_pct=1.0,
            max_abs_trend_pct_per_observation=1.0,
        )
        self.assertIn("ROBUST_CV_EXCEEDS_CONFIGURED_SCREENING_LIMIT", result["flags"])
        self.assertIn("TREND_EXCEEDS_CONFIGURED_SCREENING_LIMIT", result["flags"])
        self.assertEqual(result["screening_status"], "REVIEW_REQUIRED")

    def test_invalid_samples_and_thresholds_are_rejected(self):
        for values in ([], [1.0, float("nan")], [1.0, -1.0], [True, 1.0]):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    summarize_series(values)
        with self.assertRaises(ValueError):
            summarize_series([1.0], minimum_samples=1)

    def test_multiple_reports_are_kept_as_sessions_not_flattened(self):
        baseline = run_benchmark(profile="ci_smoke", count=16, repetitions=3, warmup=0, seed=166)
        candidate = copy.deepcopy(baseline)
        candidate["execution"]["started_at_utc"] = "2026-12-08T10:00:00+00:00"
        with tempfile.TemporaryDirectory() as directory:
            paths = []
            for index, report in enumerate((baseline, candidate)):
                path = Path(directory) / ("report-" + str(index) + ".json")
                path.write_text(json.dumps(report), encoding="utf-8")
                paths.append(path)
            result = analyze_reports(paths, minimum_samples=10, minimum_sessions=5)
        self.assertEqual(result["session_count"], 2)
        self.assertEqual(len(result["sessions"]), 2)
        self.assertEqual(result["analysis_status"], "INSUFFICIENT_SAMPLE")
        self.assertEqual(result["sessions"][0]["repetition_count"], 3)
        self.assertIn("wall_seconds", result["sessions"][0]["metrics"])
        self.assertEqual(result["decision_policy"], "descriptive_only_no_automatic_stability_or_performance_pass")

    def test_workload_or_environment_drift_is_rejected(self):
        report_a = run_benchmark(profile="ci_smoke", count=12, repetitions=2, warmup=0, seed=167)
        report_b = copy.deepcopy(report_a)
        report_b["environment_fingerprint"] = "0" * 64
        with tempfile.TemporaryDirectory() as directory:
            paths = []
            for index, report in enumerate((report_a, report_b)):
                path = Path(directory) / ("report-" + str(index) + ".json")
                path.write_text(json.dumps(report), encoding="utf-8")
                paths.append(path)
            with self.assertRaisesRegex(ValueError, "environment fingerprint mismatch"):
                analyze_reports(paths)

    def test_code_revision_change_requires_a_separate_history_group(self):
        report_a = run_benchmark(profile="ci_smoke", count=12, repetitions=2, warmup=0, seed=168)
        report_b = copy.deepcopy(report_a)
        report_b["execution"]["code_revision"] = "different-revision"
        with tempfile.TemporaryDirectory() as directory:
            paths = []
            for index, report in enumerate((report_a, report_b)):
                path = Path(directory) / ("report-" + str(index) + ".json")
                path.write_text(json.dumps(report), encoding="utf-8")
                paths.append(path)
            with self.assertRaisesRegex(ValueError, "code revision mismatch"):
                analyze_reports(paths)

    def test_invalid_production_or_network_report_is_rejected(self):
        report = run_benchmark(profile="ci_smoke", count=12, repetitions=2, warmup=0, seed=168)
        report["production_performance_claim"] = True
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            path.write_text(json.dumps(report), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "must not claim production"):
                analyze_reports([path])

    def test_quality_and_scheduler_noise_observations_are_preserved(self):
        report = run_benchmark(profile="ci_smoke", count=12, repetitions=2, warmup=0, seed=169)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            path.write_text(json.dumps(report), encoding="utf-8")
            result = analyze_reports([path], minimum_samples=2, minimum_sessions=2)
        quality = result["sessions"][0]["quality_review"]
        self.assertEqual(quality["counters"]["pipeline_result"]["distinct_values"], ["passed"])
        self.assertEqual(len(result["sessions"][0]["system_noise_observations"]), 2)
        self.assertEqual(result["analysis_status"], "INSUFFICIENT_SAMPLE")


if __name__ == "__main__":
    unittest.main()
