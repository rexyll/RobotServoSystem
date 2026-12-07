import math
import unittest

from servo_safety_markov_ctmc import (
    Transition,
    absorbing_failure_summary,
    transient_distribution,
)


class CtmcTests(unittest.TestCase):
    def test_no_transitions_preserves_initial_state(self):
        result = transient_distribution(["A", "F"], [], "A", 100.0)
        self.assertEqual(result["A"], 1.0)
        self.assertEqual(result["F"], 0.0)

    def test_single_channel_exponential_failure_matches_closed_form(self):
        lam = 2.5e-5
        mission = 1200.0
        result = transient_distribution(
            ["OK", "FAIL"], [Transition("OK", "FAIL", lam)], "OK", mission
        )
        expected = 1.0 - math.exp(-lam * mission)
        self.assertAlmostEqual(result["FAIL"], expected, places=12)
        self.assertAlmostEqual(sum(result.values()), 1.0, places=12)

    def test_independent_dual_channel_no_diagnostics_matches_closed_form(self):
        lam = 1.0e-6
        mission = 1500.0
        transitions = [
            Transition("H0", "H1", 2.0 * lam),
            Transition("H1", "F", lam),
        ]
        result = transient_distribution(["H0", "H1", "F"], transitions, "H0", mission)
        expected = (1.0 - math.exp(-lam * mission)) ** 2
        self.assertAlmostEqual(result["F"], expected, places=12)

    def test_absorbing_failure_summary_uses_mission_average(self):
        mission = 1000.0
        result = absorbing_failure_summary(
            ["OK", "F"], [Transition("OK", "F", 1.0e-6)], "OK", ["F"], mission
        )
        self.assertAlmostEqual(
            result["mission_average_frequency_per_hour"],
            result["mission_end_dangerous_failure_probability"] / mission,
            places=15,
        )

    def test_rejects_negative_rate(self):
        with self.assertRaises(ValueError):
            transient_distribution(
                ["A", "F"], [Transition("A", "F", -1.0)], "A", 1.0
            )

    def test_rejects_nonabsorbing_danger_state(self):
        with self.assertRaises(ValueError):
            absorbing_failure_summary(
                ["A", "F"],
                [Transition("A", "F", 1.0e-6), Transition("F", "A", 1.0e-4)],
                "A",
                ["F"],
                1000.0,
            )

    def test_demo_model_probability_is_bounded_and_conserved(self):
        lam = 1.0e-7
        beta = 0.02
        mission = 20.0 * 365.0 * 24.0
        states = ["H0", "H1", "F"]
        transitions = [
            Transition("H0", "H1", 2.0 * (1.0 - beta) * lam),
            Transition("H0", "F", beta * lam),
            Transition("H1", "F", lam),
        ]
        result = transient_distribution(states, transitions, "H0", mission)
        self.assertTrue(all(0.0 <= p <= 1.0 for p in result.values()))
        self.assertAlmostEqual(sum(result.values()), 1.0, places=11)
        self.assertGreater(result["F"], 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
