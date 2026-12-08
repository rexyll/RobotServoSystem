import unittest

from run_robot_ot_benchmark_soak import run_soak


class BenchmarkSoakTests(unittest.TestCase):
    def test_bounded_soak_records_each_cycle_and_resource_observations(self):
        report = run_soak(profile="ci_smoke", duration_seconds=20, max_cycles=2,
                          count=12, seed=167)
        self.assertEqual(report["classification"], "SYNTHETIC")
        self.assertEqual(report["measurement_scope"], "local_process_microbenchmark_soak")
        self.assertFalse(report["production_performance_claim"])
        self.assertEqual(report["network_calls"], 0)
        self.assertEqual(report["control_write_count"], 0)
        self.assertEqual(report["execution"]["cycle_count"], 2)
        self.assertEqual(report["execution"]["termination_reason"], "max_cycles")
        self.assertEqual(len(report["cycles"]), 2)
        self.assertEqual(report["cycles"][0]["cycle_index"], 1)
        self.assertIn("resource_observations", report["cycles"][0])
        self.assertIn("before", report["cycles"][0]["resource_observations"])
        self.assertEqual(report["workload_fingerprint"], report["cycles"][1].get("workload_fingerprint",
                         report["workload_fingerprint"]))

    def test_duration_must_be_positive_and_finite(self):
        for value in (0, -1, float("inf"), float("nan")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    run_soak(duration_seconds=value, max_cycles=1, count=2)

    def test_interval_must_not_be_negative(self):
        with self.assertRaises(ValueError):
            run_soak(duration_seconds=1, interval_seconds=-0.1, max_cycles=1, count=2)

    def test_max_cycles_must_be_positive_integer(self):
        for value in (0, -1, 1.5, True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    run_soak(duration_seconds=1, max_cycles=value, count=2)


if __name__ == "__main__":
    unittest.main()
