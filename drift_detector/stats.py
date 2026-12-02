# stats helpers. PSI = how big the shift is, p-values = is it real or noise
import math
from collections import Counter

import numpy as np
from scipy import stats

EPS = 1e-6  # empty bins -> log(0)


def psi_numeric(reference, current, bins=10):
    reference = np.asarray(reference, dtype=float)
    current = np.asarray(current, dtype=float)
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    ref_share = np.histogram(reference, edges)[0] / len(reference) + EPS
    cur_share = np.histogram(current, edges)[0] / len(current) + EPS
    return float(np.sum((cur_share - ref_share) * np.log(cur_share / ref_share)))


def psi_categorical(reference, current):
    ref_counts, cur_counts = Counter(reference), Counter(current)
    total = 0.0
    for cat in set(ref_counts) | set(cur_counts):
        r = ref_counts[cat] / len(reference) + EPS
        c = cur_counts[cat] / len(current) + EPS
        total += (c - r) * math.log(c / r)
    return total


def ks_pvalue(reference, current):
    return float(stats.ks_2samp(reference, current).pvalue)


def chi_square_pvalue(reference, current):
    cats = sorted(set(reference) | set(current))
    ref_counts, cur_counts = Counter(reference), Counter(current)
    table = np.array([[ref_counts[c] for c in cats], [cur_counts[c] for c in cats]]) + 1
    return float(stats.chi2_contingency(table)[1])


def null_rate_pvalue(ref_nulls, ref_n, cur_nulls, cur_n):
    p_pool = (ref_nulls + cur_nulls) / (ref_n + cur_n)
    if p_pool in (0.0, 1.0):
        return 1.0
    se = math.sqrt(p_pool * (1 - p_pool) * (1 / ref_n + 1 / cur_n))
    z = (cur_nulls / cur_n - ref_nulls / ref_n) / se
    return float(2 * stats.norm.sf(abs(z)))


# cusum on batch means, NOT raw values. raw version kept false alarming on
# distance_km because it's skewed (long right tail). averaging 25 values first
# makes it ~normal (CLT) and the false alarms went away
class Cusum:

    def __init__(self, ref_mean, ref_std, k=0.75, h=10.0, batch_size=25):
        self.ref_mean = ref_mean
        self.batch_se = (ref_std if ref_std > 0 else 1.0) / batch_size ** 0.5
        self.k = k
        self.h = h
        self.batch_size = batch_size
        self.reset()

    def reset(self):
        self.high = 0.0
        self.low = 0.0
        self._sum = 0.0
        self._count = 0

    def update(self, value):
        self._sum += value
        self._count += 1
        if self._count < self.batch_size:
            return None
        z = (self._sum / self._count - self.ref_mean) / self.batch_se
        self._sum, self._count = 0.0, 0
        self.high = max(0.0, self.high + z - self.k)
        self.low = max(0.0, self.low - z - self.k)
        if self.high > self.h:
            self.reset()
            return "increase"
        if self.low > self.h:
            self.reset()
            return "decrease"
        return None
