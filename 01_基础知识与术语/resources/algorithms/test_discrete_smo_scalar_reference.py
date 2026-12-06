import unittest

from discrete_smo_scalar_reference import DiscreteSMO, simulate


class DiscreteSMOTests(unittest.TestCase):
    def test_zero_disturbance_converges_without_delay(self):
        obs = DiscreteSMO(0.001, 10.0, 0.1, error=0.08)
        trace = simulate(obs, [0.0] * 500)
        self.assertLess(abs(trace[-1]), 1e-4)

    def test_constant_disturbance_remains_bounded(self):
        obs = DiscreteSMO(0.001, 10.0, 0.1, error=0.0)
        trace = simulate(obs, [0.2] * 2000)
        self.assertLess(max(abs(x) for x in trace[-200:]), 0.01)

    def test_one_sample_delay_is_explicit_and_finite(self):
        obs = DiscreteSMO(0.001, 10.0, 0.1, delay_samples=1, error=0.08)
        trace = simulate(obs, [0.0] * 500)
        self.assertTrue(all(abs(x) < 1.0 for x in trace))
        self.assertLess(abs(trace[-1]), 0.01)

    def test_quantization_is_applied_to_measurement(self):
        obs = DiscreteSMO(0.001, 10.0, 0.1, error=0.013)
        obs.step(quantization_step=0.01)
        self.assertAlmostEqual(obs.previous_measured_error, 0.01)

    def test_reject_invalid_configuration(self):
        with self.assertRaises(ValueError):
            DiscreteSMO(0.0, 10.0, 0.1)
        with self.assertRaises(ValueError):
            DiscreteSMO(0.001, 10.0, 0.1, delay_samples=2)

    def test_reject_non_finite_or_negative_quantization(self):
        obs = DiscreteSMO(0.001, 10.0, 0.1)
        with self.assertRaises(ValueError):
            obs.step(disturbance=float("nan"))
        with self.assertRaises(ValueError):
            obs.step(quantization_step=-0.1)


if __name__ == "__main__":
    unittest.main()
