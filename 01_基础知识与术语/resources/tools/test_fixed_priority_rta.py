import unittest

from fixed_priority_rta import Task, analyze, example_tasks


class FixedPriorityRtaTests(unittest.TestCase):
    def test_illustrative_task_set_converges(self):
        results = {r.name: r for r in analyze(example_tasks())}
        self.assertEqual(results["servo_control"].response_time, 130)
        self.assertEqual(results["ethercat_exchange"].response_time, 208)
        self.assertEqual(results["trajectory_update"].response_time, 465)
        self.assertEqual(results["diagnostics"].response_time, 870)
        self.assertTrue(all(r.schedulable for r in results.values()))

    def test_deadline_miss_is_reported(self):
        tasks = [
            Task("high", 200, 1000, 1000, 2),
            Task("low", 900, 1000, 1000, 1),
        ]
        results = {r.name: r for r in analyze(tasks)}
        self.assertFalse(results["low"].schedulable)
        self.assertGreater(results["low"].response_time, 1000)

    def test_blocking_contributes_to_response_time(self):
        task = Task("single", 100, 1000, 1000, 1, blocking=25)
        result = analyze([task])[0]
        self.assertEqual(result.response_time, 125)

    def test_release_jitter_affects_nominal_deadline(self):
        task = Task("jittered", 100, 1000, 1000, 1, release_jitter=950)
        result = analyze([task])[0]
        self.assertFalse(result.schedulable)
        self.assertEqual(result.nominal_response_time, 1050)

    def test_higher_priority_release_jitter_adds_interference(self):
        tasks = [
            Task("high", 100, 1000, 1000, 2, release_jitter=100),
            Task("low", 100, 1000, 1000, 1),
        ]
        results = {r.name: r for r in analyze(tasks)}
        self.assertEqual(results["low"].response_time, 200)

    def test_iteration_limit_does_not_claim_schedulability(self):
        tasks = [
            Task("high", 300, 1000, 1000, 2),
            Task("low", 100, 1000, 1000, 1),
        ]
        result = {r.name: r for r in analyze(tasks, max_iterations=1)}["low"]
        self.assertFalse(result.schedulable)
        self.assertIsNone(result.response_time)
        self.assertIn("iteration limit", result.reason)

    def test_invalid_deadline_is_rejected(self):
        with self.assertRaises(ValueError):
            analyze([Task("bad", 100, 1000, 1200, 1)])

    def test_duplicate_priorities_are_rejected(self):
        with self.assertRaises(ValueError):
            analyze([
                Task("a", 10, 100, 100, 1),
                Task("b", 10, 100, 100, 1),
            ])


if __name__ == "__main__":
    unittest.main()
