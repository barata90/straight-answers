"""The statistics are compared with other people's code. None of these tests needs the survey files."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.power import NormalIndPower

from panel import fakes, stats, weights
from panel.checks import features, speeding

ROOT = Path(__file__).resolve().parent.parent
rng = np.random.default_rng(0)


def test_share_equals_a_weighted_regression_with_robust_errors():
    y, w = rng.integers(0, 2, 800), rng.gamma(2, 0.5, 800)
    fit = sm.WLS(y, np.ones(800), weights=w).fit(cov_type="HC1")
    s = stats.share(y, w)
    assert s.value == pytest.approx(fit.params[0]) and s.error == pytest.approx(fit.bse[0], rel=1e-6)


def test_share_covers_the_truth_with_uneven_weights():
    """Draw 600 samples in which older people are rare and answer differently. About 95% of the intervals must hold the truth."""
    hits = 0
    for _ in range(600):
        old = rng.random(700) < 0.1
        y = rng.random(700) < np.where(old, 0.7, 0.4)
        s = stats.share(y, np.where(old, 3.0, 0.7 / 0.9))
        hits += s.low <= 0.3 * 0.7 + 0.7 * 0.4 <= s.high
    assert 0.92 <= hits / 600 <= 0.98


def test_holm_and_sample_size_match_statsmodels():
    p = rng.random(33) ** 3
    assert np.allclose(stats.holm(p), multipletests(p, method="holm")[1])
    a, b = 0.55, 0.50
    effect = (a - b) / np.sqrt((a * (1 - a) + b * (1 - b)) / 2)
    assert stats.interviews_needed(a, b) == pytest.approx(NormalIndPower().solve_power(effect, power=0.8, alpha=0.05), abs=1)


def test_raking_reaches_every_margin_and_stays_near_the_start():
    frame = pd.DataFrame({"g": rng.choice(["a", "b"], 900, p=[0.7, 0.3]), "r": rng.choice(["x", "y", "z"], 900)})
    goal = {"g": pd.Series({"a": 0.5, "b": 0.5}), "r": pd.Series({"x": 0.2, "y": 0.3, "z": 0.5})}
    frame["w"] = weights.rake(frame, goal)
    for k, target in weights.margins(frame, ["g", "r"], "w").items():
        assert np.allclose(target.sort_index(), goal[k], atol=1e-7)
    assert np.allclose(weights.rake(frame, goal, frame["w"].to_numpy()), frame["w"])
    assert weights.design_effect(np.ones(50)) == 1


def test_fakes_look_the_way_they_should():
    real = np.where(rng.random((400, 20)) < 0.03, -1, rng.integers(0, 5, (400, 1)).clip(1, 4))
    for kind in fakes.KINDS:
        grid = fakes.plant(kind, real, 100, rng)
        assert grid.shape == (100, 20) and grid.min() >= -1 and grid.max() <= 4
    asked = lambda g: [r[r >= 0] for r in g]  # noqa: E731
    assert all(len(set(r)) == 1 for r in asked(fakes.plant("straight", real, 50, rng)))
    assert all((np.abs(np.diff(r)) == 1).all() for r in fakes.plant("zigzag", np.zeros((10, 20), int), 50, rng))
    slips = fakes.plant("slips", real, 50, rng)
    assert all(np.bincount(r).max() == len(r) - 3 for r in asked(slips))


def test_features_and_speeding():
    grid = np.array([[4] * 20, [0, 4] * 10])
    f = features(grid, np.ones((2, 20)))
    assert f["distinct"].tolist() == [1, 2] and f["step"].tolist() == [0, 4]
    seconds, market = pd.Series([100, 300, 310, 290, 60, 200, 210, 190]), pd.Series(list("aaaabbbb"))
    assert speeding(seconds, market).tolist() == [True, False, False, False, True, False, False, False]


def test_nothing_published_describes_a_person():
    cube = json.loads((ROOT / "site/public/data/cube.json").read_text())
    for cell in cube["cells"].values():
        groups = [cell["total"], *cell["wave"].values(), *(g for b in cube["breaks"] for g in cell[b].values())]
        assert all(people >= 50 for _, _, people in groups)
    assert not [p for p in (ROOT / "site").rglob("*.csv") if "report/assets" not in p.as_posix() and "node_modules" not in p.as_posix()]
