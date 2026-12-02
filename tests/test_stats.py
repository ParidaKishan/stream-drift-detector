import unittest

import numpy as np

from drift_detector import stats


class TestStats(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(0)

    def test_psi_same_dist(self):
        a, b = self.rng.normal(0, 1, 5000), self.rng.normal(0, 1, 5000)
        self.assertLess(stats.psi_numeric(a, b), 0.02)

    def test_psi_shifted(self):
        a, b = self.rng.normal(0, 1, 5000), self.rng.normal(1, 1, 5000)
        self.assertGreater(stats.psi_numeric(a, b), 0.25)

    def test_categorical(self):
        ref = ["a"] * 700 + ["b"] * 300
        cur = ["a"] * 300 + ["b"] * 700
        self.assertGreater(stats.psi_categorical(ref, cur), 0.25)
        self.assertLess(stats.chi_square_pvalue(ref, cur), 0.001)

    def test_null_rate(self):
        self.assertGreater(stats.null_rate_pvalue(20, 1000, 22, 1000), 0.05)   # 2% vs 2.2%: nothing
        self.assertLess(stats.null_rate_pvalue(20, 1000, 300, 1000), 0.001)   # 2% vs 30%: obvious

    def test_cusum(self):
        c = stats.Cusum(ref_mean=0.0, ref_std=1.0)
        # 20k values of pure noise shouldn't fire
        self.assertFalse(any(c.update(x) for x in self.rng.normal(0, 1, 20000)))
        # a 0.6 std shift should fire within a few hundred values
        hit = next(i for i, x in enumerate(self.rng.normal(0.6, 1, 5000)) if c.update(x))
        self.assertLess(hit, 500)


if __name__ == "__main__":
    unittest.main()
