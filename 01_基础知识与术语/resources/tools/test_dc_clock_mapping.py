import unittest

from dc_clock_mapping import HALF_WRAP, WRAP, Sample, fit_affine, unwrap


class ClockMappingTests(unittest.TestCase):
    def test_wrap_is_unwrapped(self):
        samples = [
            Sample(0, 10, WRAP - 20),
            Sample(100, 110, 80),
            Sample(200, 210, 180),
        ]
        pts = unwrap(samples, 1_000_000)
        self.assertEqual([p[1] for p in pts], [WRAP - 20, WRAP + 80, WRAP + 180])

    def test_interval_at_or_above_half_wrap_rejected(self):
        samples = [
            Sample(0, 1, 100),
            Sample(HALF_WRAP, HALF_WRAP + 1, 200),
        ]
        with self.assertRaises(ValueError):
            unwrap(samples, HALF_WRAP - 1)

    def test_affine_fit_recovers_rate(self):
        samples = []
        for i in range(10):
            m = i * 1_000_000
            dc = int(1.0001 * m + 123_000)
            samples.append(Sample(m, m + 10, dc & 0xFFFFFFFF))
        pts = unwrap(samples, 2_000_000)
        fit = fit_affine(pts)
        self.assertAlmostEqual(fit.slope, 1.0001, places=7)
        self.assertEqual(fit.sample_count, 10)

    def test_bad_bracket_rejected(self):
        with self.assertRaises(ValueError):
            unwrap([Sample(5, 5, 1)], 1_000_000)


if __name__ == "__main__":
    unittest.main()
