import unittest

from pmsm_alpha_beta_sliding_current_observer import (
    AlphaBetaModel, SlidingCurrentObserver,
)


class SlidingCurrentObserverTests(unittest.TestCase):
    def setUp(self):
        self.model = AlphaBetaModel(0.5, 0.002, 0.0001)

    def test_prediction_without_injection(self):
        obs = SlidingCurrentObserver(self.model, (1.0, -2.0), 0.0)
        out = obs.step((2.0, 3.0), (0.5, 0.5), (1.0, -2.0))
        self.assertAlmostEqual(out.predicted[0], 1.075)
        self.assertAlmostEqual(out.predicted[1], -1.925)
        self.assertEqual(out.corrected, out.predicted)

    def test_residual_is_pre_correction(self):
        obs = SlidingCurrentObserver(self.model, (0.0, 0.0), 1000.0, 0.1)
        out = obs.step((0.0, 0.0), (0.0, 0.0), (1.0, -1.0))
        self.assertEqual(out.residual, (1.0, -1.0))
        self.assertEqual(out.corrected, (0.1, -0.1))

    def test_saturation_bounds_injection(self):
        obs = SlidingCurrentObserver(self.model, (0.0, 0.0), 1000.0, 0.1)
        out = obs.step((0.0, 0.0), (0.0, 0.0), (100.0, -100.0))
        self.assertEqual(out.corrected, (0.1, -0.1))

    def test_sensor_offset_appears_in_residual(self):
        obs = SlidingCurrentObserver(self.model, (0.0, 0.0), 0.0)
        out = obs.step((0.0, 0.0), (0.0, 0.0), (0.25, -0.25))
        self.assertEqual(out.residual, (0.25, -0.25))

    def test_reject_invalid_parameters(self):
        with self.assertRaises(ValueError):
            AlphaBetaModel(0.0, 0.002, 0.0001).validate()
        with self.assertRaises(ValueError):
            SlidingCurrentObserver(self.model, injection_gain_a_per_s=-1)

    def test_reject_non_finite_measurement(self):
        obs = SlidingCurrentObserver(self.model)
        with self.assertRaises(ValueError):
            obs.step((0.0, float("nan")), (0.0, 0.0), (0.0, 0.0))


if __name__ == "__main__":
    unittest.main()
