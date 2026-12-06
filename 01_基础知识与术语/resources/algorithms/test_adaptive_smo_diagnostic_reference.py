import unittest
from adaptive_smo_diagnostic_reference import (
    AdaptiveGain, GainConfig, ResidualMonitor, ThresholdConfig,
    DiagnosticState, robust_location_scale, evaluate_detection
)


class AdaptiveSmoDiagnosticTests(unittest.TestCase):
    def test_gain_increases_for_large_error_and_is_bounded(self):
        g = AdaptiveGain(GainConfig())
        for _ in range(1000):
            g.update(10.0)
        self.assertLessEqual(g.gain, 8.0)
        self.assertGreater(g.gain, 2.0)

    def test_gain_leaks_down_in_deadband(self):
        g = AdaptiveGain(GainConfig(initial_gain=5.0))
        before = g.gain
        for _ in range(100):
            g.update(0.0)
        self.assertLess(g.gain, before)
        self.assertGreaterEqual(g.gain, g.config.gain_min)

    def test_gain_freezes_when_disabled(self):
        g = AdaptiveGain(GainConfig())
        before = g.gain
        for _ in range(20):
            g.update(3.0, enabled=False)
        self.assertEqual(g.gain, before)

    def test_robust_scale_resists_single_outlier(self):
        center, scale = robust_location_scale([0.0, 0.01, -0.01, 0.0, 0.02, 20.0])
        self.assertAlmostEqual(center, 0.005)
        self.assertLess(scale, 0.1)

    def test_threshold_monitor_confirms_persistent_fault(self):
        m = ResidualMonitor([0.0, 0.01, -0.01, 0.0, 0.005],
                            ThresholdConfig(threshold_floor=0.02, confirm_count=3))
        self.assertEqual(m.update(0.2), DiagnosticState.SUSPECT)
        m.update(0.2)
        self.assertEqual(m.update(0.2), DiagnosticState.CONFIRMED)

    def test_single_spike_does_not_confirm(self):
        m = ResidualMonitor([0.0, 0.01, -0.01, 0.0, 0.005],
                            ThresholdConfig(threshold_floor=0.02, confirm_count=3))
        m.update(0.2)
        self.assertEqual(m.update(0.0), DiagnosticState.HEALTHY)

    def test_hysteresis_and_recovery(self):
        m = ResidualMonitor([0.0, 0.01, -0.01, 0.0, 0.005],
                            ThresholdConfig(threshold_floor=0.02, confirm_count=1,
                                            recovery_count=2))
        m.update(0.2)
        m.update(0.2)
        self.assertEqual(m.state, DiagnosticState.CONFIRMED)
        m.update(0.0)
        self.assertEqual(m.state, DiagnosticState.CONFIRMED)
        self.assertEqual(m.update(0.0), DiagnosticState.RECOVERY)

    def test_detection_metrics(self):
        result = evaluate_detection(
            [DiagnosticState.HEALTHY, DiagnosticState.CONFIRMED,
             DiagnosticState.HEALTHY, DiagnosticState.CONFIRMED],
            [False, True, True, False])
        self.assertEqual(result["true_positive"], 1)
        self.assertEqual(result["false_positive"], 1)
        self.assertEqual(result["false_negative"], 1)
        self.assertEqual(result["true_negative"], 1)

    def test_invalid_configuration_rejected(self):
        with self.assertRaises(ValueError):
            AdaptiveGain(GainConfig(gain_min=0.0))
        with self.assertRaises(ValueError):
            ResidualMonitor([0.0, 0.0], ThresholdConfig())


if __name__ == "__main__":
    unittest.main()
