import unittest

from benchmark_robot_ot_poc import calculate_capacity, percentile, run_benchmark


class BenchmarkTests(unittest.TestCase):
    def test_percentile_uses_nearest_rank_and_handles_empty(self):
        self.assertEqual(percentile([4, 1, 3, 2], 0.95), 4)
        self.assertIsNone(percentile([], 0.95))

    def test_capacity_calculation_uses_decimal_units(self):
        result = calculate_capacity(100, 200, 1000, 30, 1.5, 2, 0.70, 4, 1.25, 1.2, service_eps=150)
        self.assertAlmostEqual(result["raw_daily_gb"], 8.64)
        self.assertAlmostEqual(result["retained_storage_gb"], 1110.857142857143)
        self.assertAlmostEqual(result["outage_buffer_gb"], 1.8)
        self.assertAlmostEqual(result["peak_bandwidth_mbps"], 1.92)
        self.assertTrue(result["recovery_feasible_at_measured_service_rate"])
        self.assertAlmostEqual(result["queue_drain_seconds_after_recovery"], 28800)

    def test_capacity_recovery_is_infeasible_without_spare_service_rate(self):
        result = calculate_capacity(100, 100, 1000, 1, 1, 1, 0.8, 1, 1.2, 1.1, service_eps=100)
        self.assertFalse(result["recovery_feasible_at_measured_service_rate"])
        self.assertIsNone(result["queue_drain_seconds_after_recovery"])

    def test_capacity_rejects_invalid_units_or_nonfinite_inputs(self):
        for arguments in (dict(avg_eps=-1), dict(payload_bytes=0), dict(disk_utilization=1.2),
                          dict(storage_factor=float("nan")), dict(replicas=0), dict(cache_headroom=0.9)):
            base = dict(avg_eps=1, peak_eps=1, payload_bytes=100, retention_days=1, storage_factor=1,
                        replicas=1, disk_utilization=0.8, offline_hours=1, cache_headroom=1.2, protocol_overhead=1.1)
            base.update(arguments)
            with self.assertRaises(ValueError):
                calculate_capacity(**base)

    def test_synthetic_smoke_benchmark_reports_scope_and_provenance(self):
        report = run_benchmark(profile="ci_smoke", count=12, repetitions=2, warmup=0, seed=7)
        self.assertEqual(report["classification"], "SYNTHETIC")
        self.assertEqual(report["evidence_class"], "synthetic")
        self.assertEqual(report["measurement_scope"], "local_process_microbenchmark")
        self.assertFalse(report["production_performance_claim"])
        self.assertEqual(report["network_calls"], 0)
        self.assertEqual(report["control_write_count"], 0)
        self.assertEqual(report["generated_event_count"], 12)
        self.assertEqual(report["pipeline"]["accepted"], 12)
        self.assertGreaterEqual(report["pipeline"]["received_events_per_second_mean"], 0)
        self.assertEqual(report["single_event_validation_latency_ns"]["sample_count"], 12)
        self.assertEqual(report["benchmark_version"], "1.2")
        self.assertEqual(len(report["workload_fingerprint"]), 64)
        self.assertEqual(len(report["environment_fingerprint"]), 64)
        self.assertIn("python_implementation", report["environment"])
        self.assertIn("cpu_affinity_count", report["environment"])
        self.assertIn("code_revision", report["execution"])
        self.assertTrue(report["execution"]["started_at_utc"].endswith("+00:00"))
        self.assertEqual(len(report["run_measurements"]), 2)
        self.assertEqual(report["run_measurements"][0]["run_index"], 1)
        self.assertIn("system_noise", report["run_measurements"][0])
        self.assertIn("context_switch_delta", report["run_measurements"][0]["system_noise"])
        self.assertIn("resource_observations", report["run_measurements"][0])
        observations = report["run_measurements"][0]["resource_observations"]
        self.assertIn("before", observations)
        self.assertIn("after", observations)
        self.assertEqual(report["resource_observation_schema"], "1.0")

    def test_same_workload_has_stable_fingerprint(self):
        first = run_benchmark(profile="ci_smoke", count=12, repetitions=2, warmup=0, seed=77)
        second = run_benchmark(profile="ci_smoke", count=12, repetitions=2, warmup=0, seed=77)
        self.assertEqual(first["workload_fingerprint"], second["workload_fingerprint"])
        self.assertEqual(first["environment_fingerprint"], second["environment_fingerprint"])


    def test_duplicate_scenario_is_visible_in_benchmark_summary(self):
        report = run_benchmark(profile="ci_smoke", count=10, repetitions=1, warmup=0, scenario="duplicate", seed=9)
        self.assertGreater(report["pipeline"]["duplicates"], 0)
        self.assertEqual(report["classification"], "SYNTHETIC")

    def test_queue_saturation_is_reported_not_hidden(self):
        report = run_benchmark(profile="ci_smoke", count=20, repetitions=1, warmup=0,
                               queue_capacity=1, outage_start=2, outage_count=10)
        self.assertGreater(report["pipeline"]["dropped_queue_full"], 0)
        self.assertEqual(report["pipeline"]["result"], "partial")


if __name__ == "__main__":
    unittest.main()
