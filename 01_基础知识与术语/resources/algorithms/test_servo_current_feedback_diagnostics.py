import unittest
from math import sqrt
from servo_current_feedback_diagnostics import (
    AdaptiveThreshold, DiagnosticState, EWMANormalizer, PersistenceDetector,
    clarke, current_sum_residual, dq_features, isolate_phase_by_observer,
    park, sliding_window_rms,
)


class DiagnosticPrimitiveTests(unittest.TestCase):
    def test_balanced_clarke(self):
        a, b = clarke(1.0, -0.5, -0.5)
        self.assertAlmostEqual(a, 1.0)
        self.assertAlmostEqual(b, 0.0)

    def test_park_zero_angle(self):
        self.assertEqual(park(2.0, 3.0, 0.0), (2.0, 3.0))

    def test_kcl_residual(self):
        self.assertAlmostEqual(current_sum_residual(1.0, -0.4, -0.6), 0.0)

    def test_observer_isolation(self):
        phase, residuals, valid = isolate_phase_by_observer(
            (3.0, -1.0, -2.0), (1.0, -1.0, -2.0), 0.5
        )
        self.assertEqual(phase, "A")
        self.assertEqual(residuals, (2.0, 0.0, 0.0))
        self.assertTrue(valid)

    def test_ambiguous_isolation(self):
        phase, _, valid = isolate_phase_by_observer(
            (2.0, -2.0, 0.0), (1.0, -1.0, 0.0), 0.5
        )
        self.assertEqual(phase, "UNKNOWN")
        self.assertFalse(valid)

    def test_ewma_freezes_on_suspicion(self):
        n = EWMANormalizer(alpha=0.5)
        n.update(1.0, healthy=True)
        mean = n.mean
        n.update(100.0, healthy=False)
        self.assertEqual(n.mean, mean)
        self.assertGreaterEqual(AdaptiveThreshold().value(n), 3.0)

    def test_persistence_confirmation_and_clear(self):
        d = PersistenceDetector(5.0, 2.0, 3, 2)
        self.assertEqual(d.step(6.0), DiagnosticState.SUSPECT)
        d.step(6.0)
        self.assertEqual(d.step(6.0), DiagnosticState.CONFIRMED)
        d.step(0.0)
        self.assertEqual(d.step(0.0), DiagnosticState.HEALTHY)

    def test_dq_and_rms(self):
        d, q = dq_features((1.0, -0.5, -0.5), 0.0)
        self.assertAlmostEqual(d, 1.0)
        self.assertAlmostEqual(q, 0.0)
        self.assertAlmostEqual(sliding_window_rms((3.0, 4.0)), sqrt(12.5))


if __name__ == "__main__":
    unittest.main()
