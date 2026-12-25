"""Raking: move the weights until the sample matches known totals on every margin at once."""

import numpy as np
import pandas as pd


def margins(frame: pd.DataFrame, by: list[str], weight: str = "weight") -> dict[str, pd.Series]:
    return {k: frame.groupby(k)[weight].sum() / frame[weight].sum() for k in by}


def rake(frame: pd.DataFrame, targets: dict[str, pd.Series], start: np.ndarray | None = None, rounds: int = 200, close: float = 1e-9) -> np.ndarray:
    """Weights with mean 1, as near to `start` as the targets allow. Stops when every margin is within `close` of its target."""
    w = np.ones(len(frame)) if start is None else np.asarray(start, float).copy()
    codes = {k: frame[k].map({c: i for i, c in enumerate(t.index)}).to_numpy(int) for k, t in targets.items()}
    for _ in range(rounds):
        worst = 0.0
        for k, target in targets.items():
            now = np.bincount(codes[k], w, len(target)) / w.sum()
            worst = max(worst, np.abs(now - target.to_numpy()).max())
            w *= np.divide(target.to_numpy(), now, out=np.ones(len(target)), where=now > 0)[codes[k]]
        if worst < close:
            break
    return w / w.mean()


def design_effect(w: np.ndarray) -> float:
    """Kish: how many times more interviews the weights ask for."""
    return float(len(w) * (w**2).sum() / w.sum() ** 2)
