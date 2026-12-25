"""Load the respondent files of the Imperial College London YouGov tracker.

The microdata stay on the computer that downloads them. YouGov Plc holds the copyright and offers the files for education and
academic research, so this repository contains the code and grouped results, never a respondent.
"""

from pathlib import Path
from urllib.request import urlretrieve

import numpy as np
import pandas as pd

SOURCE = "https://raw.githubusercontent.com/YouGov-Data/covid-19-tracker/master/data"
FOLDER = Path(__file__).resolve().parent.parent / "data"
MARKETS = {"united-arab-emirates": "UAE", "saudi-arabia": "Saudi Arabia", "indonesia": "Indonesia"}
SCALE = ["Not at all", "Rarely", "Sometimes", "Frequently", "Always"]
ITEMS = {
    1: "Worn a face mask outside your home",
    2: "Washed hands with soap and water",
    3: "Used hand sanitiser",
    4: "Covered your nose and mouth when sneezing or coughing",
    5: "Avoided contact with people who may have been exposed",
    6: "Avoided going out in general",
    7: "Avoided going to hospital or other healthcare settings",
    8: "Avoided taking public transport",
    9: "Avoided working outside your home",
    10: "Avoided letting your children go to school or university",
    11: "Avoided having guests to your home",
    12: "Avoided small social gatherings (not more than 2 people)",
    13: "Avoided medium-sized social gatherings (3 to 10 people)",
    14: "Avoided large social gatherings (more than 10 people)",
    15: "Avoided crowded areas",
    16: "Avoided going to shops",
    17: "Slept in separate bedrooms at home",
    18: "Eaten separately at home",
    19: "Cleaned frequently touched surfaces in the home",
    20: "Avoided touching objects in public",
}
GRID = [f"q{i}" for i in ITEMS]
AGES = ["18-24", "25-34", "35-44", "45-54", "55+"]


def fetch() -> None:
    FOLDER.mkdir(exist_ok=True)
    for name in MARKETS:
        target = FOLDER / f"{name}.csv"
        if not target.exists():
            urlretrieve(f"{SOURCE}/{name}.csv", target)


def _count(column: pd.Series, top: str) -> pd.Series:
    """'8 or more' becomes 8. 'Don't know' and 'Prefer not to say' become missing."""
    return pd.to_numeric(column.str.strip().replace({f"{top} or more": top}), errors="coerce")


def load(folder: Path = FOLDER) -> pd.DataFrame:
    """One row per interview: market, wave, who the person is, the weight and the twenty answers from 0 to 4."""
    parts = []
    for name, market in MARKETS.items():
        raw = pd.read_csv(folder / f"{name}.csv", encoding="utf-8-sig", low_memory=False)
        raw = raw[raw["qweek"].str.startswith("week")]
        grid = {f"q{i}": raw[f"i12_health_{i}"].str.strip().map({a: v for v, a in enumerate(SCALE)}) for i in ITEMS}
        region = raw["UAEEmirates"] if "UAEEmirates" in raw else raw["region"] if "region" in raw else "All"
        parts.append(
            pd.DataFrame(
                {
                    "market": market,
                    "wave": raw["qweek"].str[5:].astype(int),
                    "ended": pd.to_datetime(raw["endtime"], dayfirst=True),
                    "gender": raw["gender"].str.strip(),
                    "age": raw["age"],
                    "ages": pd.cut(raw["age"], [17, 24, 34, 44, 54, 120], labels=AGES).astype(str),
                    "region": region,
                    "work": raw["employment_status"].str.strip(),
                    "household": _count(raw["household_size"], "8"),
                    "children": _count(raw["household_children"], "5"),
                    "weight": raw["weight"].astype(float),
                    **grid,
                }
            )
        )
    return pd.concat(parts, ignore_index=True)


def answers(frame: pd.DataFrame) -> np.ndarray:
    """The grid as whole numbers, with -1 where the question did not apply."""
    return frame[GRID].fillna(-1).to_numpy(np.int64)
