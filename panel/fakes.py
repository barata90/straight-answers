"""Seven ways to fill in the grid without being a respondent, from lazy to clever.

Nobody can say for sure which real interviews are bad. So known fakes are planted next to the real ones, and every check is
measured on something whose truth is known.
"""

import numpy as np
from scipy import stats

KINDS = {
    "random": "Clicks at random",
    "straight": "Gives one answer to everything",
    "slips": "One answer to everything, with three changes to hide it",
    "zigzag": "Walks up and down the scale",
    "copy": "Copies a real interview and changes three answers",
    "toplines": "Bot that knows how each question is usually answered",
    "persona": "Bot that also knows how the answers hang together",
}


def _change(row: np.ndarray, count: int, rng: np.random.Generator) -> np.ndarray:
    """Give `count` of the asked questions another answer."""
    row = row.copy()
    for q in rng.choice(np.flatnonzero(row >= 0), count, replace=False):
        row[q] = rng.choice([a for a in range(5) if a != row[q]])
    return row


def _draw(like: np.ndarray, count: int, rng: np.random.Generator, joined: bool) -> np.ndarray:
    """Answers with the right share of each option. With `joined` the questions also keep their rank correlation."""
    questions = like.shape[1]
    noise = rng.standard_normal((count, questions))
    if joined:
        filled = np.where(like < 0, np.nan, like)
        ranks = np.column_stack([stats.rankdata(c, nan_policy="omit") / (np.sum(~np.isnan(c)) + 1) for c in filled.T])
        z = stats.norm.ppf(ranks)
        z[np.isnan(z)] = 0
        values, vectors = np.linalg.eigh(np.corrcoef(z, rowvar=False))
        noise = noise @ (vectors * np.sqrt(values.clip(1e-6))).T
        noise /= noise.std(axis=0)
    share = stats.norm.cdf(noise)
    out = np.empty((count, questions), int)
    for q in range(questions):
        asked = np.sort(like[like[:, q] >= 0, q])
        out[:, q] = asked[(share[:, q] * len(asked)).astype(int).clip(0, len(asked) - 1)]
    return out


def plant(kind: str, real: np.ndarray, count: int, rng: np.random.Generator) -> np.ndarray:
    """`count` fakes of one kind that imitate the interviews in `real` (one market)."""
    source = real[rng.integers(0, len(real), count)]
    asked = source >= 0
    if kind == "random":
        out = rng.integers(0, 5, source.shape)
    elif kind in ("straight", "slips"):
        # Real straight-liners mostly say "Always". The fakes do the same, which makes them harder to tell apart.
        out = np.repeat(rng.choice(5, (count, 1), p=[0.08, 0.02, 0.12, 0.08, 0.70]), source.shape[1], axis=1)
    elif kind == "zigzag":
        walk = np.array([0, 1, 2, 3, 4, 3, 2, 1])
        out = walk[(rng.integers(0, 8, (count, 1)) + np.arange(source.shape[1])) % 8]
    elif kind == "copy":
        return np.array([_change(row, 3, rng) for row in source])
    elif kind in ("toplines", "persona"):
        out = _draw(real, count, rng, joined=kind == "persona")
    else:
        raise ValueError(kind)
    out = np.where(asked, out, -1)
    return np.array([_change(row, 3, rng) for row in out]) if kind == "slips" else out
