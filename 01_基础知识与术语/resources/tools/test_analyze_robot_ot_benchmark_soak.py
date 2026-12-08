import unittest

from analyze_robot_ot_benchmark_soak import analyze_report


def make_report():
    cycles = []
    for index, (rss, eps) in enumerate(((100, 100.0), (150, 95.0), (220, 80.0)), 1):
        before = {
            "process": {"status": {"vm_rss_kb": rss - 10}, "io": {"read_bytes": index * 100, "write_bytes": index * 200}},
            "cgroup_v2": {"cpu_stat": {"throttled_usec": index * 10},
                          "memory_events": {"oom": 0, "oom_kill": 0}},
        }
        after = {
            "process": {"status": {"vm_rss_kb": rss, "vm_hwm_kb": rss + 5},
                        "io": {"read_bytes": index * 100 + 10, "write_bytes": index * 200 + 20}},
            "cgroup_v2": {"memory_current_bytes": rss * 1024, "memory_peak_bytes": rss * 1024 + 10,
                          "cpu_stat": {"throttled_usec": index * 10 + 2},
                          "memory_events": {"oom": 0, "oom_kill": 0}},
            "system_psi": {"cpu": {"some": {"avg10": 0.1}},
                           "memory": {"some": {"avg10": 0.0}, "full": {"avg10": 0.0}},
                           "io": {"some": {"avg10": 0.0}}},
        }
        cycles.append({
            "cycle_index": index, "elapsed_seconds": float(index * 10),
            "received_events_per_second": eps + 2, "accepted_events_per_second": eps,
            "accepted_events": 10, "partial_events": 0, "rejected_events": 0,
            "duplicates": 0, "dropped_queue_full": 0, "sequence_gaps": 0,
            "pipeline_result": "ok",
            "resource_observations": {"before": before, "after": after},
        })
    return {
        "classification": "SYNTHETIC", "evidence_class": "synthetic", "data_origin": "synthetic",
        "measurement_scope": "local_process_microbenchmark_soak", "production_performance_claim": False,
        "network_calls": 0, "control_write_count": 0,
        "execution": {"started_at_utc": "2026-12-08T00:00:00+00:00",
                      "ended_at_utc": "2026-12-08T00:01:00+00:00",
                      "actual_duration_seconds": 30, "code_revision": "abc"},
        "conditions": {"fingerprint_drift_cycles": []},
        "workload_fingerprint": "a" * 64, "environment_fingerprint": "b" * 64,
        "cycles": cycles,
    }


class BenchmarkSoakAnalysisTests(unittest.TestCase):
    def test_insufficient_sample_is_explicit(self):
        result = analyze_report(make_report(), minimum_cycles=5)
        self.assertEqual(result["analysis_status"], "INSUFFICIENT_SAMPLE")
        self.assertEqual(result["decision"], "REVIEW_REQUIRED")

    def test_sampled_report_remains_review_required(self):
        result = analyze_report(make_report(), minimum_cycles=3)
        self.assertEqual(result["analysis_status"], "REVIEW_REQUIRED")
        self.assertEqual(result["decision"], "REVIEW_REQUIRED")

    def test_memory_and_throughput_trends_are_reported(self):
        result = analyze_report(make_report(), minimum_cycles=3)
        rss = result["metrics"]["process_vm_rss_kb"]
        self.assertEqual(rss["first"], 100)
        self.assertEqual(rss["last"], 220)
        self.assertGreater(rss["growth_percent"], 0)
        eps = result["metrics"]["accepted_events_per_second"]
        self.assertLess(eps["growth_percent"], 0)
        self.assertEqual(result["counter_totals"]["process_read_bytes_delta"]["total"], 30)
        self.assertEqual(result["counter_totals"]["cgroup_cpu_throttled_usec_delta"]["total"], 6)
        self.assertIsNone(result["counter_totals"]["cgroup_cpu_throttled_usec_local_delta"]["total"])

    def test_configured_screening_limits_only_add_review_flags(self):
        result = analyze_report(make_report(), minimum_cycles=2,
                                max_rss_growth_pct=10, max_abs_throughput_drop_pct=5)
        codes = {flag["code"] for flag in result["review_flags"]}
        self.assertIn("RSS_GROWTH_SCREEN_EXCEEDED", codes)
        self.assertIn("ACCEPTED_THROUGHPUT_DROP_SCREEN_EXCEEDED", codes)
        self.assertNotEqual(result["decision"], "PASS")

    def test_rejects_production_scope_or_nonzero_network_activity(self):
        report = make_report()
        report["measurement_scope"] = "production"
        with self.assertRaises(ValueError):
            analyze_report(report)
        report = make_report()
        report["network_calls"] = 1
        with self.assertRaises(ValueError):
            analyze_report(report)

    def test_passed_pipeline_cycles_are_not_flagged_as_failures(self):
        report = make_report()
        report["cycles"][0]["pipeline_result"] = "passed"
        result = analyze_report(report, minimum_cycles=3)
        codes = {flag["code"] for flag in result["review_flags"]}
        self.assertNotIn("PIPELINE_NON_OK_CYCLE", codes)

    def test_flags_loss_and_fingerprint_drift_without_erasing_samples(self):
        report = make_report()
        report["cycles"][1]["dropped_queue_full"] = 2
        report["conditions"]["fingerprint_drift_cycles"] = [2]
        result = analyze_report(report, minimum_cycles=2)
        codes = {flag["code"] for flag in result["review_flags"]}
        self.assertIn("QUEUE_DROPS_OBSERVED", codes)
        self.assertIn("FINGERPRINT_DRIFT", codes)
        self.assertEqual(result["sample_count"], 3)


if __name__ == "__main__":
    unittest.main()
