"""python -m panel.build: from the downloaded files to everything the site shows."""

import base64
import json
import warnings
from pathlib import Path

import numpy as np

from . import model, story, tables
from .checks import NAMES, Checks
from .data import fetch, load

SITE = Path(__file__).resolve().parent.parent / "site"
OUT = SITE / "public" / "data"


def rounded(o, digits: int = 4):
    if isinstance(o, dict):
        return {str(k): rounded(v, digits) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [rounded(v, digits) for v in o]
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (float, np.floating)):
        return round(float(o), digits)
    return int(o) if isinstance(o, np.integer) else o


def export_model(checks: Checks, path: Path) -> None:
    """The model for the browser, trained on everybody, as 16-bit numbers. The limits come from the halves."""
    whole = model.train(checks.grid, checks.market, steps=1500, seed=3)
    layers = {k: v.numpy().astype("<f2") for k, v in whole.state_dict().items()}
    sample = checks.grid[:: len(checks.grid) // 40][:40]
    where = checks.market[:: len(checks.market) // 40][:40]
    rng = np.random.default_rng(1)
    probe = rng.integers(0, 5, sample.shape)  # made-up rows, so that the test file holds no respondent
    for k, v in whole.state_dict().items():
        v.copy_(v.new_tensor(layers[k].astype("float32")))
    path.write_text(
        json.dumps(
            {
                "markets": NAMES,
                "limits": [round(float(x), 4) for x in checks.limit],
                "histogram": {  # surprise of the real interviews, share per step of 0.1 bits
                    "step": 0.1,
                    "shares": [
                        rounded((np.histogram(checks.real["surprise"][checks.market == m], np.arange(0, 4.3, 0.1))[0] / (checks.market == m).sum()).tolist())
                        for m in range(3)
                    ],
                },
                "layers": {k: {"shape": list(v.shape), "data": base64.b64encode(v.tobytes()).decode()} for k, v in layers.items()},
            }
        )
    )
    expected = np.nanmean(model.surprise(whole, probe, where), axis=1)
    (SITE / "tests").mkdir(exist_ok=True)
    (SITE / "tests" / "model-cases.json").write_text(json.dumps({"grid": probe.tolist(), "market": where.tolist(), "surprise": rounded(expected.tolist(), 5)}))


def main() -> None:
    warnings.filterwarnings("ignore", category=UserWarning)
    fetch()
    frame = story.prepare(load())
    checks = Checks(frame)
    looks = checks.real
    results = {
        "interviews": len(frame),
        "by_market": frame["market"].value_counts().to_dict(),
        "tracking": story.tracking(frame),
        "panel": story.panel_changed(frame, looks),
        "household": story.household(frame, looks),
        "fakes": story.catch(frame, checks),
        "without": story.without_flagged(frame, looks),
        "weights": story.weighting(frame),
        "quotas": story.quotas(frame),
        "who": story.who_stays_away(frame),
        "gaps": story.gaps_over_time(frame),
        "drivers": story.drivers(frame),
        "segments": story.segments(frame, looks),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(rounded(results), indent=1))
    (OUT / "cube.json").write_text(json.dumps(rounded(story.cube(frame), 5)))
    export_model(checks, OUT / "model.json")
    tables.write(frame, OUT / "straight-answers-tables.xlsx")
    print({p.name: f"{p.stat().st_size / 1000:.0f} kB" for p in OUT.iterdir()})


if __name__ == "__main__":
    main()
