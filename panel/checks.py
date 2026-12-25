"""What each interview looks like to a fieldwork team, to a rule and to the model."""

import numpy as np
import pandas as pd

from . import model
from .data import MARKETS, answers

NAMES = list(MARKETS.values())
ALLOWED = 0.05  # share of real interviews that the model may point at, per market
FEATURES = ["surprise", "worst", "uneven", "distinct", "level", "spread", "most", "step", "ones", "backwards"]


def codes(frame: pd.DataFrame) -> np.ndarray:
    return frame["market"].map({n: i for i, n in enumerate(NAMES)}).to_numpy(np.int64).copy()


def features(grid: np.ndarray, bits: np.ndarray) -> pd.DataFrame:
    """`bits` is the model's surprise per answer. The rest is arithmetic on the row."""
    rows = [r[r >= 0] for r in grid]
    return pd.DataFrame(
        {
            "surprise": np.nanmean(bits, axis=1),
            "worst": np.nanmax(bits, axis=1),
            "uneven": np.nanstd(bits, axis=1),
            "distinct": [len(np.unique(r)) for r in rows],
            "level": [r.mean() for r in rows],
            "spread": [r.std() for r in rows],
            "most": [np.bincount(r).max() / len(r) for r in rows],
            "step": [np.abs(np.diff(r)).mean() for r in rows],
            "ones": [(np.abs(np.diff(r)) == 1).mean() for r in rows],
            # Avoids meeting two people far more often than meeting a crowd of ten or more.
            "backwards": [max(r[11] - r[13], 0) if r[11] >= 0 and r[13] >= 0 else 0 for r in grid],
        }
    )


def speeding(seconds: pd.Series, by: pd.Series, limit: float = 0.4) -> pd.Series:
    """True for interviews that took less than `limit` of the median time in their own market or language.

    The published file has only the end of each interview, so this check is ready but not used on it. Medians are taken per
    group because Arabic, English and Indonesian texts do not take equally long to read.
    """
    return seconds < limit * seconds.groupby(by).transform("median")


class Checks:
    """Two models, each trained on one half of the interviews. Everybody is judged by the model that never saw them."""

    def __init__(self, frame: pd.DataFrame, steps: int = 1500, seed: int = 5):
        self.grid, self.market = answers(frame).copy(), codes(frame)
        self.half = np.random.default_rng(seed).integers(0, 2, len(frame))
        self.models = [model.train(self.grid[self.half != h], self.market[self.half != h], steps=steps) for h in (0, 1)]
        self.real = self.look(self.grid, self.market, self.half)
        self.limit = self.real["surprise"].groupby(self.market).quantile(1 - ALLOWED).to_numpy()
        self.real["straight"], self.real["odd"] = self.flags(self.real, self.market)

    def look(self, grid: np.ndarray, market: np.ndarray, half: np.ndarray) -> pd.DataFrame:
        bits = np.empty(grid.shape)
        for h in (0, 1):
            bits[half == h] = model.surprise(self.models[h], grid[half == h], market[half == h])
        return features(grid, bits)

    def flags(self, looks: pd.DataFrame, market: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        return (looks["distinct"] == 1).to_numpy(), looks["surprise"].to_numpy() > self.limit[market]
