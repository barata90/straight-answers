"""The analysis, one function per question. Each returns plain numbers that the site, the workbook and the tests share."""

import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.cluster import KMeans
from sklearn.decomposition import FactorAnalysis
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import adjusted_rand_score

from .checks import ALLOWED, FEATURES, NAMES, Checks
from .data import AGES, GRID, ITEMS
from .fakes import KINDS, plant
from .stats import gap, holm, interviews_needed, share
from .weights import design_effect, margins, rake

FIRST = 3  # the first wave that can be compared with the later ones, see `panel_changed`
RECENT = (10, 12)
MATTERS = 5.0  # a move of fewer points would not change a decision
SHOPS = "q16"
WORK = {"Full time employment": "Full time", "Part time employment": "Part time", "Full time student": "Student"}


def prepare(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    frame["job"] = frame["work"].map(WORK).fillna("Not in work")
    frame["cell"] = frame["gender"] + " " + frame["ages"]
    return frame


def often(frame: pd.DataFrame, question: str, weight: str = "weight"):
    """Share that says "Frequently" or "Always", among those the question applies to."""
    asked = frame[frame[question].notna()]
    return share(asked[question] >= 3, asked[weight])


def as_points(s) -> dict:
    return {"value": 100 * s.value, "low": 100 * s.low, "high": 100 * s.high, "people": s.people, "worth": s.worth}


def tracking(frame: pd.DataFrame, question: str = SHOPS) -> dict:
    lines, moves = {}, []
    for market in NAMES:
        by = {w: often(p, question) for w, p in frame[frame["market"] == market].groupby("wave")}
        lines[market] = [{"wave": int(w), **as_points(s)} for w, s in by.items()]
        for w in range(2, 13):
            g = gap(by[w - 1], by[w])
            moves.append({"market": market, "from": w - 1, "to": w, "points": 100 * g.value, "p": g.p})
        g = gap(by[FIRST], by[12])
        lines[market + " change"] = {"points": 100 * g.value, "low": 100 * g.low, "high": 100 * g.high, "p": g.p}
    for move, p in zip(moves, holm([m["p"] for m in moves]), strict=True):
        move |= {"p_corrected": float(p), "significant": bool(p < 0.05), "matters": abs(move["points"]) >= MATTERS}
    return {"lines": lines, "moves": moves}


def panel_changed(frame: pd.DataFrame, looks: pd.DataFrame) -> dict:
    """In the UAE nearly every answer moves at once between waves 2 and 3. Is it the country or the panel?"""
    basics = (frame[["q1", "q2", "q3", "q4", "q5", "q14", "q15"]] <= 1).sum(axis=1) >= 4
    signs = {
        "retired": (frame["work"] == "Retired") & (frame["age"] < 45),
        "part": frame["work"] == "Part time employment",
        "refuses": basics,
        "odd": looks["odd"],
    }
    out = {"signs": {}, "jump": {}}
    for market in NAMES:
        here = frame["market"] == market
        early, late = here & (frame["wave"] < FIRST), here & (frame["wave"] >= FIRST)
        out["signs"][market] = {}
        for k, v in signs.items():
            g = gap(share(v[early], np.ones(early.sum())), share(v[late], np.ones(late.sum())))
            out["signs"][market][k] = {"early": 100 * v[early].mean(), "late": 100 * v[late].mean(), "p": g.p}
        waves = {w: frame[here & (frame["wave"] == w)] for w in (2, 3)}
        out["jump"][market] = [100 * gap(often(waves[2], q), often(waves[3], q)).value for q in GRID]
    out["by_wave"] = {
        k: {m: (100 * v.groupby([frame["market"], frame["wave"]]).mean())[m].tolist() for m in NAMES} for k, v in signs.items() if k in ("retired", "odd")
    }
    return out


def household(frame: pd.DataFrame, looks: pd.DataFrame) -> dict:
    """More children than the household has room for: a bad interview, or a question that was read another way?"""
    known = frame["household"].notna() & frame["children"].notna()
    impossible = known & (frame["children"] >= frame["household"])
    out = {}
    for market in NAMES:
        here = (frame["market"] == market) & known
        a, b = here & impossible, here & ~impossible
        g = gap(share(looks["odd"][b], np.ones(b.sum())), share(looks["odd"][a], np.ones(a.sum())))
        out[market] = {
            "asked": int(here.sum()),
            "impossible": 100 * a.sum() / here.sum(),
            "odd_if_impossible": 100 * looks["odd"][a].mean(),
            "odd_if_possible": 100 * looks["odd"][b].mean(),
            "difference": [100 * g.low, 100 * g.high],
            "household_of_two": 100 * (frame["household"][here] == 2).mean(),
        }
    return out


def catch(frame: pd.DataFrame, checks: Checks, each: int = 500, seed: int = 11) -> dict:
    """Plant fakes in all three markets and count how many each check finds."""
    rng = np.random.default_rng(seed)
    real = checks.real[FEATURES].copy()
    late = frame["wave"].to_numpy() > 6
    kinds, planted = {}, []
    for kind in KINDS:
        for m in range(len(NAMES)):
            pool = checks.grid[checks.market == m]
            grid = plant(kind, pool, each, rng)
            half = rng.integers(0, 2, each)
            looks = checks.look(grid, np.full(each, m), half)
            straight, odd = checks.flags(looks, np.full(each, m))
            planted.append(looks.assign(kind=kind, straight=straight, odd=odd, late=rng.random(each) < 0.5))
    planted = pd.concat(planted, ignore_index=True)

    def learned(train_kinds: list[str], test_kind: str) -> float:
        """A classifier that is taught with examples of fakes. The limit is again 5% of real interviews."""
        lessons = planted[planted["kind"].isin(train_kinds) & ~planted["late"]]
        x = pd.concat([real[~late], lessons[FEATURES]])
        y = np.r_[np.zeros((~late).sum()), np.ones(len(lessons))]
        judge = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06, class_weight="balanced", random_state=0).fit(x, y)
        limit = np.quantile(judge.predict_proba(real[late])[:, 1], 1 - ALLOWED)
        exam = planted[(planted["kind"] == test_kind) & planted["late"]]
        return 100 * float((judge.predict_proba(exam[FEATURES])[:, 1] > limit).mean())

    for kind, words in KINDS.items():
        part = planted[planted["kind"] == kind]
        kinds[kind] = {
            "words": words,
            "rule": 100 * part["straight"].mean(),
            "model": 100 * part["odd"].mean(),
            "either": 100 * (part["straight"] | part["odd"]).mean(),
            "taught_seen": learned(list(KINDS), kind),
            "taught_unseen": learned([k for k in KINDS if k != kind], kind),
        }
    flags = checks.real[["straight", "odd"]]
    return {
        "each": each * len(NAMES),
        "kinds": kinds,
        "real": {
            m: {
                "rule": 100 * flags["straight"][frame["market"] == m].mean(),
                "model": 100 * flags["odd"][frame["market"] == m].mean(),
                "either": 100 * flags[frame["market"] == m].any(axis=1).mean(),
            }
            for m in NAMES
        },
    }


def without_flagged(frame: pd.DataFrame, looks: pd.DataFrame) -> dict:
    """Does the answer survive when every flagged interview leaves and the margins are restored?"""
    keep = ~(looks["straight"] | looks["odd"])
    out = {}
    for market in NAMES:
        rows = []
        for wave, all_of in frame[frame["market"] == market].groupby("wave"):
            left = all_of[keep[all_of.index]].copy()
            left["again"] = rake(left, margins(all_of, ["cell", "region"]), left["weight"].to_numpy())
            rows.append({"wave": int(wave), "all": 100 * often(all_of, SHOPS).value, "kept": 100 * often(left, SHOPS, "again").value, "left": len(left)})
        out[market] = rows
    return out


def weighting(frame: pd.DataFrame) -> dict:
    out = {}
    for market in NAMES:
        part = frame[frame["market"] == market]
        effect = design_effect(part["weight"].to_numpy())
        out[market] = {
            "effect": effect,
            "worth_of_1000": 1000 / effect,
            "largest": part["weight"].max(),
            "women": [100 * (part["gender"] == "Female").mean(), 100 * margins(part, ["gender"])["gender"]["Female"]],
            "ages": {a: [100 * (part["ages"] == a).mean(), 100 * margins(part, ["ages"])["ages"][a]] for a in AGES},
            "needed": interviews_needed(0.55, 0.50, effect),
            "needed_plain": interviews_needed(0.55, 0.50),
        }
    return out


def quotas(frame: pd.DataFrame, wave: int = 12) -> dict:
    """The table a fieldwork team needs while a wave is open: who is short, and by how many interviews."""
    out = {}
    for market in NAMES:
        part = frame[(frame["market"] == market) & (frame["wave"] == wave)]
        target = margins(frame[frame["market"] == market], ["cell"])["cell"]
        rows = []
        for cell, want in target.items():
            have = int((part["cell"] == cell).sum())
            rows.append({"cell": cell, "have": have, "want": round(float(want) * len(part)), "filled": 100 * have / (want * len(part))})
        out[market] = sorted(rows, key=lambda r: r["filled"])
    return out


def cube(frame: pd.DataFrame) -> dict:
    """Every question, market and break as grouped figures. No cell has fewer than 50 interviews."""
    recent = frame[frame["wave"].between(*RECENT)]
    breaks = {"gender": ["Female", "Male"], "ages": AGES, "job": ["Full time", "Part time", "Student", "Not in work"]}
    cells = {}
    for market in NAMES:
        for q in GRID:
            cell = {"wave": {}, "total": None}
            for w, part in frame[frame["market"] == market].groupby("wave"):
                s = often(part, q)
                cell["wave"][str(w)] = [s.value, s.error, s.people]
            here = recent[recent["market"] == market]
            s = often(here, q)
            cell["total"] = [s.value, s.error, s.people]
            for b, groups in breaks.items():
                cell[b] = {}
                for g in groups:
                    s = often(here[here[b] == g], q)
                    if s.people >= 50:
                        cell[b][g] = [s.value, s.error, s.people]
            cells[f"{market}|{q}"] = cell
    return {"questions": {f"q{i}": t for i, t in ITEMS.items()}, "markets": NAMES, "breaks": breaks, "recent": list(RECENT), "cells": cells}


def who_stays_away(frame: pd.DataFrame) -> dict:
    """Weighted linear probability model, robust errors. Each figure is in points, with the other traits held equal."""
    out = {}
    for market in NAMES:
        part = frame[(frame["market"] == market) & (frame["wave"] >= FIRST)]
        x = pd.DataFrame({"Women, against men": (part["gender"] == "Female").astype(float)})
        for a in AGES:
            if a != "25-34":
                x[f"Aged {a}, against 25-34"] = (part["ages"] == a).astype(float)
        for j in ("Part time", "Student", "Not in work"):
            x[f"{j}, against full time"] = (part["job"] == j).astype(float)
        x["One wave later"] = part["wave"].astype(float)
        fit = sm.WLS((part[SHOPS] >= 3).astype(float), sm.add_constant(x), weights=part["weight"]).fit(cov_type="HC1")
        ci = fit.conf_int()
        out[market] = [{"term": t, "points": 100 * fit.params[t], "low": 100 * ci.loc[t, 0], "high": 100 * ci.loc[t, 1]} for t in x]
    return out


PERIODS = {"May and June": (3, 5), "July and early August": (6, 9), "Late August and September": (10, 12)}


def gaps_over_time(frame: pd.DataFrame) -> dict:
    """An average over ten waves can hide that a difference is gone. So the two main ones are followed over three periods."""
    sides = {"women": frame["gender"] == "Female", "older": frame["age"] >= 45}
    out = {}
    for name, inside in sides.items():
        out[name] = {}
        for market in NAMES:
            out[name][market] = []
            for period, waves in PERIODS.items():
                part = (frame["market"] == market) & frame["wave"].between(*waves)
                g = gap(often(frame[part & ~inside], SHOPS), often(frame[part & inside], SHOPS))
                out[name][market].append({"period": period, "points": 100 * g.value, "low": 100 * g.low, "high": 100 * g.high, "p": g.p})
    return out


def drivers(frame: pd.DataFrame) -> dict:
    """What moves together with "Avoided going out in general"? Johnson's relative weights, which share out what is common."""
    parts = {"q16": "Shops", "q8": "Public transport", "q15": "Crowded areas", "q11": "Guests at home", "q13": "Meeting 3 to 10 people", "q7": "Hospitals"}
    out = {}
    for market in NAMES:
        part = frame[(frame["market"] == market) & (frame["wave"] >= FIRST)]
        data, w = part[[*parts, "q6"]].to_numpy(float), part["weight"].to_numpy()
        r = np.cov(data, rowvar=False, aweights=w)
        r /= np.sqrt(np.outer(np.diag(r), np.diag(r)))
        values, vectors = np.linalg.eigh(r[:-1, :-1])
        root = vectors * np.sqrt(values) @ vectors.T
        importance = root**2 @ np.linalg.solve(root, r[:-1, -1]) ** 2
        out[market] = {
            "explained": 100 * importance.sum(),
            "parts": sorted(
                ({"name": n, "share": 100 * i / importance.sum()} for n, i in zip(parts.values(), importance, strict=True)), key=lambda d: -d["share"]
            ),
        }
    return out


def segments(frame: pd.DataFrame, looks: pd.DataFrame, seed: int = 0) -> dict:
    """Factor analysis first, then groups of people on the factors. The number of groups is the one that comes back when people
    are drawn again."""
    used = [q for q in GRID if q not in ("q9", "q10")]  # these two do not apply to everybody
    part = frame[(frame["wave"] >= FIRST) & ~(looks["straight"] | looks["odd"])]
    x = part[used].to_numpy(float)
    x = (x - x.mean(axis=0)) / x.std(axis=0)
    rng = np.random.default_rng(seed)
    values = np.linalg.eigvalsh(np.corrcoef(x.T))[::-1]
    chance = np.mean([np.linalg.eigvalsh(np.corrcoef(rng.permuted(x, axis=0).T))[::-1] for _ in range(20)], axis=0)
    factors = int((values > chance).cumprod().sum())
    fit = FactorAnalysis(factors, rotation="varimax").fit(x)
    sign = np.sign(fit.components_.sum(axis=1))
    scores = fit.transform(x) * sign
    scores /= scores.std(axis=0)
    stability = {}
    for k in range(2, 7):
        base = KMeans(k, n_init=5, random_state=seed).fit(scores)
        again = []
        for b in range(10):
            draw = rng.integers(0, len(scores), len(scores))
            again.append(adjusted_rand_score(base.labels_, KMeans(k, n_init=3, random_state=b).fit(scores[draw]).predict(scores)))
        stability[k] = float(np.mean(again))
    best = max(stability, key=stability.get)
    group = KMeans(best, n_init=10, random_state=seed).fit(scores).labels_
    w = part["weight"].to_numpy()
    rows = []
    for g in range(best):
        inside = group == g
        rows.append(
            {
                "size": {m: 100 * w[inside & (part["market"] == m)].sum() / w[part["market"] == m].sum() for m in NAMES},
                "first": {
                    m: 100 * w[inside & (part["market"] == m) & (part["wave"] == FIRST)].sum() / w[(part["market"] == m) & (part["wave"] == FIRST)].sum()
                    for m in NAMES
                },
                "last": {
                    m: 100 * w[inside & (part["market"] == m) & (part["wave"] == 12)].sum() / w[(part["market"] == m) & (part["wave"] == 12)].sum()
                    for m in NAMES
                },
                "answers": {q: 100 * float(np.average(part[q].to_numpy()[inside] >= 3, weights=w[inside])) for q in used},
                "factors": scores[inside].mean(axis=0).tolist(),
            }
        )
    rows.sort(key=lambda r: -r["answers"][SHOPS])
    return {
        "people": len(part),
        "eigenvalues": values[:6].tolist(),
        "chance": chance[:6].tolist(),
        "factors": factors,
        "loadings": {q: (fit.components_[:, i] * sign).tolist() for i, q in enumerate(used)},
        "stability": stability,
        "groups": rows,
    }
