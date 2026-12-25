"""Weighted estimates with design-based standard errors, comparisons, and sample sizes."""

from dataclasses import dataclass
from math import ceil, sqrt

import numpy as np
from scipy.stats import norm

Z = norm.ppf(0.975)


@dataclass(frozen=True)
class Share:
    value: float
    error: float
    people: int
    worth: float  # interviews after the design effect of the weights (Kish)

    @property
    def low(self) -> float:
        return max(0.0, self.value - Z * self.error)

    @property
    def high(self) -> float:
        return min(1.0, self.value + Z * self.error)


def share(yes: np.ndarray, weight: np.ndarray) -> Share:
    """Weighted share. The standard error comes from Taylor linearisation, so uneven weights widen it."""
    y, w = np.asarray(yes, float), np.asarray(weight, float)
    n, total = len(y), w.sum()
    if n < 2:  # a question that did not apply to anybody in this group
        return Share(float("nan"), float("nan"), n, 0.0)
    p = (w * y).sum() / total
    spread = (w * (y - p)) ** 2
    return Share(p, sqrt(n / (n - 1) * spread.sum()) / total, n, total**2 / (w**2).sum())


@dataclass(frozen=True)
class Gap:
    value: float
    low: float
    high: float
    p: float


def gap(a: Share, b: Share) -> Gap:
    """b minus a, for two groups of different people."""
    d, e = b.value - a.value, sqrt(a.error**2 + b.error**2)
    return Gap(d, d - Z * e, d + Z * e, float(2 * norm.sf(abs(d) / e)) if e else 1.0)


def holm(p: np.ndarray) -> np.ndarray:
    """P-values corrected for the number of comparisons."""
    p = np.asarray(p, float)
    order = np.argsort(p)
    raised = np.maximum.accumulate((len(p) - np.arange(len(p))) * p[order])
    out = np.empty_like(p)
    out[order] = raised.clip(max=1)
    return out


def interviews_needed(before: float, after: float, design: float = 1.0, power: float = 0.8, level: float = 0.05) -> int:
    """Interviews in each of two waves to notice a move from `before` to `after`."""
    z = norm.ppf(1 - level / 2) + norm.ppf(power)
    return ceil(design * z**2 * (before * (1 - before) + after * (1 - after)) / (after - before) ** 2)
