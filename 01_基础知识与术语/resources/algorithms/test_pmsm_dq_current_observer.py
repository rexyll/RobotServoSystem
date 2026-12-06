import unittest
from pmsm_dq_current_observer import (
    PMSMParameters, build_dq_model, discretize_euler, discretize_tustin,
    innovation, predict,
)


class PMSMDQObserverTests(unittest.TestCase):
    def setUp(self):
        self.p = PMSMParameters(0.35, 0.0012, 0.0015, 0.055)
        self.model = build_dq_model(self.p, 1000.0)

    def test_model_matrix(self):
        self.assertAlmostEqual(self.model.a[0][0], -0.35 / 0.0012)
        self.assertAlmostEqual(self.model.a[0][1], 1000.0 * 0.0015 / 0.0012)
        self.assertAlmostEqual(self.model.c[1], -1000.0 * 0.055 / 0.0015)

    def test_euler_discretization(self):
        d = discretize_euler(self.model, 0.0001)
        self.assertAlmostEqual(d.ad[0][0], 1.0 + self.model.a[0][0] * 0.0001)
        self.assertAlmostEqual(d.bd[0][0], 0.0001 / self.p.ld_h)

    def test_tustin_finite(self):
        d = discretize_tustin(self.model, 0.0001)
        self.assertTrue(all(abs(v) < 1e6 for row in d.ad for v in row))
        self.assertTrue(all(abs(v) < 1e6 for row in d.bd for v in row))

    def test_predict_zero_input(self):
        d = discretize_euler(self.model, 0.0001)
        result = predict(d, (0.0, 0.0), (0.0, 0.0))
        self.assertAlmostEqual(result[0], 0.0)
        self.assertAlmostEqual(result[1], d.cd[1])

    def test_innovation_sign(self):
        self.assertEqual(innovation((2.0, 1.0), (1.5, 1.25)), (0.5, -0.25))

    def test_invalid_parameters(self):
        with self.assertRaises(ValueError):
            build_dq_model(PMSMParameters(0.0, 0.001, 0.001, 0.05), 100.0)

    def test_invalid_sample_period(self):
        with self.assertRaises(ValueError):
            discretize_euler(self.model, 0.0)


if __name__ == "__main__":
    unittest.main()
