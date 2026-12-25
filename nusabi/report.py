"""The survey as a NusaBI report.

NusaBI is the business intelligence tool I built. It runs in the browser on DuckDB, with a data model, a measure language close
to DAX, and cross-filtering. This file writes the report the way NusaBI would save it: tables, measures, pages and the data. The
data are grouped figures. No row describes a person.

    python -m nusabi.report
"""

import base64
import gzip
import io
import json
from pathlib import Path

import pandas as pd
import pyarrow as pa

ROOT = Path(__file__).resolve().parent.parent
DATA, OUT = ROOT / "site" / "public" / "data", ROOT / "site" / "public" / "report"
TYPES = {"int64": ("BIGINT", "integer"), "double": ("DOUBLE", "decimal"), "string": ("VARCHAR", "text"), "large_string": ("VARCHAR", "text")}
INT, PCT, POINTS = {"kind": "number", "decimals": 0}, {"kind": "percent", "decimals": 0}, {"kind": "number", "decimals": 1}
SHOPS = "Avoided going to shops"
SEGMENTS = ["Careful even at home", "Careful outside", "Few precautions", "Clean hands, sees friends"]
CHECKS = {"rule": "Rule", "model": "AI model", "either": "Both", "taught_seen": "Trained, seen", "taught_unseen": "Trained, new"}
FAKES = {
    "random": "Random",
    "zigzag": "Up and down",
    "straight": "One answer",
    "toplines": "Topline bot",
    "copy": "Copycat",
    "persona": "Persona bot",
    "slips": "One answer +3",
}


def col(table: str, column: str) -> dict:
    return {"kind": "column", "tableId": table, "column": column}


def m(id_: str) -> dict:
    return {"kind": "measure", "measureId": id_}


def visual(id_: str, kind: str, at: tuple, title: str | None = None, options: dict | None = None, **fields) -> dict:
    x, y, w, h = at
    out = {"id": id_, "type": kind, "layout": {"x": x, "y": y, "w": w, "h": h}, "options": options or {}}
    out["fields"] = {k: v if isinstance(v, list) else [v] for k, v in fields.items() if k not in ("filters", "selection")}
    if title:
        out["title"] = title
    return out | {k: fields[k] for k in ("filters", "selection") if k in fields}


def text(id_: str, at: tuple, heading: str, body: str) -> dict:
    return visual(id_, "text", at, options={"text": {"heading": heading, "body": body}})


def only(id_: str, table: str, column: str, *values) -> dict:
    return {
        "id": id_,
        "field": {"tableId": table, "column": column},
        "filter": {"kind": "basic", "mode": "include", "values": list(values)},
        "locked": True,
        "hidden": True,
    }


def pick(value) -> dict:
    return {"kind": "in", "values": [value]}


def frames(results: dict, cube: dict) -> dict[str, pd.DataFrame]:
    track, groups = [], []
    kinds = {"gender": "Gender", "ages": "Age", "job": "Work"}
    for key, cell in cube["cells"].items():
        market, q = key.split("|")
        words = cube["questions"][q]
        for w, (p, e, n) in cell["wave"].items():
            track.append((market, int(w), words, p, max(0, p - 1.96 * e), min(1, p + 1.96 * e), n))
        for b, title in kinds.items():
            for g, (p, _, n) in cell[b].items():
                groups.append((market, title, g, words, p, n))
    kind = results["fakes"]["kinds"]
    fakes = [(FAKES[k], i, CHECKS[c], j, kind[k][c] / 100, kind[k]["words"]) for i, k in enumerate(FAKES) for j, c in enumerate(CHECKS)]
    signs = [
        (market, w, results["panel"]["by_wave"]["odd"][market][w - 1] / 100, results["panel"]["by_wave"]["retired"][market][w - 1] / 100)
        for market in cube["markets"]
        for w in range(1, 13)
    ]
    quota = [(market, c["cell"], c["have"], c["want"], c["filled"] / 100) for market, cells in results["quotas"].items() for c in cells]
    groups_of_people = [
        (name, order, market, when, key == "last" and 2 or 1, g[key][market] / 100)
        for order, (name, g) in enumerate(zip(SEGMENTS, results["segments"]["groups"], strict=True))
        for market in cube["markets"]
        for when, key in (("Wave 3, May", "first"), ("Wave 12, September", "last"))
    ]
    return {
        "track": pd.DataFrame(track, columns=["Market", "Wave", "Question", "Share", "Lowest", "Highest", "Interviews"]),
        "groups": pd.DataFrame(groups, columns=["Market", "Break", "Group", "Question", "Share", "Interviews"]),
        "fakes": pd.DataFrame(fakes, columns=["Fake", "Fake order", "Check", "Check order", "Caught", "What it does"]),
        "signs": pd.DataFrame(signs, columns=["Market", "Wave", "Odd interviews", "Retired and under 45"]),
        "quota": pd.DataFrame(quota, columns=["Market", "Cell", "Interviews", "Target", "Filled"]),
        "segments": pd.DataFrame(groups_of_people, columns=["Segment", "Segment order", "Market", "When", "When order", "Share"]),
    }


NAMES = {"track": "Tracking", "groups": "Groups", "fakes": "Planted fakes", "signs": "Panel by wave", "quota": "Quota", "segments": "Segments"}


SORT = {"fakes": {"Fake": "Fake order", "Check": "Check order"}, "segments": {"Segment": "Segment order", "When": "When order"}}


def pack(id_: str, frame: pd.DataFrame) -> tuple[dict, dict]:
    arrow = pa.Table.from_pandas(frame, preserve_index=False).replace_schema_metadata(None)
    arrow = arrow.cast(pa.schema([(f.name, pa.string() if str(f.type) == "large_string" else f.type) for f in arrow.schema]))
    columns = [{"name": f.name, "sqlType": TYPES[str(f.type)][0], "dataType": TYPES[str(f.type)][1]} for f in arrow.schema]
    stream = io.BytesIO()
    with pa.ipc.new_stream(stream, arrow.schema) as writer:
        writer.write_table(arrow.combine_chunks())
    table = {
        "id": id_,
        "name": NAMES[id_],
        "sqlName": f"tbl_{id_}",
        "rowCount": 0,
        "source": {"format": "parquet", "fileName": f"{id_}.parquet"},
        "columns": columns,
    }
    if id_ in SORT:
        table["sortBy"], table["hiddenColumns"] = SORT[id_], list(SORT[id_].values())
    payload = base64.b64encode(gzip.compress(stream.getvalue(), 9, mtime=0)).decode()
    return table, {"encoding": "arrow-ipc-stream+gzip+base64", "rows": arrow.num_rows, "payload": payload}


def measures() -> list[dict]:
    rows = [
        ("share", "Often or always", "track", "AVERAGE(Tracking[Share])", PCT, "Weighted share that answers frequently or always."),
        ("low", "Lowest", "track", "AVERAGE(Tracking[Lowest])", PCT, "Lower end of the 95% interval."),
        ("high", "Highest", "track", "AVERAGE(Tracking[Highest])", PCT, "Upper end of the 95% interval."),
        ("people", "Interviews", "track", "SUM(Tracking[Interviews])", INT, "Interviews behind the figure."),
        ("last", "Wave 12", "track", "CALCULATE([Often or always], Tracking[Wave] = 12)", PCT, "18 to 30 September 2020."),
        ("first", "Wave 3", "track", "CALCULATE([Often or always], Tracking[Wave] = 3)", PCT, "13 to 21 May 2020, the first wave that can be compared."),
        ("change", "Change since wave 3, points", "track", "100 * ([Wave 12] - [Wave 3])", POINTS, "In percentage points."),
        *[
            (f"last_{k}", f"Wave 12, {n}", "track", f'CALCULATE([Wave 12], Tracking[Market] = "{n}")', PCT, "")
            for k, n in (("uae", "UAE"), ("ksa", "Saudi Arabia"), ("idn", "Indonesia"))
        ],
        *[
            (f"first_{k}", f"Wave 3, {n}", "track", f'CALCULATE([Wave 3], Tracking[Market] = "{n}")', PCT, "")
            for k, n in (("uae", "UAE"), ("ksa", "Saudi Arabia"), ("idn", "Indonesia"))
        ],
        ("group", "Often or always, by group", "groups", "AVERAGE(Groups[Share])", PCT, "Waves 10 to 12 together, weighted."),
        ("group_n", "Interviews in the group", "groups", "SUM(Groups[Interviews])", INT, "Fewer than 100 is thin."),
        ("caught", "Caught", "fakes", "AVERAGE('Planted fakes'[Caught])", PCT, "Share of 1,500 planted fakes that the check finds."),
        (
            "odd",
            "Odd interviews",
            "signs",
            "AVERAGE('Panel by wave'[Odd interviews])",
            PCT,
            "Share above the limit of the AI model. The limit is 5% over all waves.",
        ),
        (
            "retired",
            "Retired and under 45",
            "signs",
            "AVERAGE('Panel by wave'[Retired and under 45])",
            {"kind": "percent", "decimals": 1},
            "Rare in real life.",
        ),
        ("have", "Interviews done", "quota", "SUM(Quota[Interviews])", INT, "Wave 12."),
        ("want", "Target", "quota", "SUM(Quota[Target])", INT, "Weighted gender and age mix of the market."),
        ("filled", "Quota filled", "quota", "DIVIDE([Interviews done], [Target])", PCT, "Below 100% the cell is short."),
        ("size", "Share of adults", "segments", "AVERAGE(Segments[Share])", PCT, "Weighted size of the segment."),
    ]
    return [{"id": i, "name": n, "tableId": t, "expression": e, "format": f, "description": d} for i, n, t, e, f, d in rows]


def pages() -> list[dict]:
    def question(i: str, table: str, at: tuple) -> dict:
        look = {"slicerMode": "dropdown", "singleSelect": True}
        return visual(i, "slicer", at, "Question", look, field=col(table, "Question"), selection=pick(SHOPS))

    def kpi(i: str, name: str, at: tuple, k: str) -> dict:
        return visual(i, "kpi", at, name, {"compare": "against", "compareLabel": "in wave 3"}, values=m(f"last_{k}"), target=m(f"first_{k}"))

    return [
        {"id": "tracking", "name": "Tracking", "visuals": [
            text("t_text", (0, 0, 9, 4), "How often do people still hold back?", "Pick a question. The figures at the top compare the last wave, in September, with wave 3 in May."),
            kpi("t_uae", "UAE", (9, 0, 5, 4), "uae"), kpi("t_ksa", "Saudi Arabia", (14, 0, 5, 4), "ksa"), kpi("t_idn", "Indonesia", (19, 0, 5, 4), "idn"),
            question("t_q", "track", (0, 4, 12, 3)),
            visual("t_m", "slicer", (12, 4, 12, 3), "Market", {"slicerMode": "dropdown"}, field=col("track", "Market")),
            visual("t_line", "line", (0, 7, 24, 11), "Often or always, wave by wave", {"subtitle": "Weighted share. In the UAE the panel probably changed between waves 2 and 3, so start reading at wave 3.", "endLabels": True, "sort": "axisAsc", "maxCategories": 20}, axis=col("track", "Wave"), legend=col("track", "Market"), values=m("share"), tooltips=[m("low"), m("high"), m("people")]),
            visual("t_heat", "matrix", (0, 18, 24, 9), "The same question in numbers", {"totals": False}, rows=[col("track", "Market")], values=[m("first"), m("last"), m("change"), m("people")]),
        ]},
        {"id": "groups", "name": "Who holds back", "visuals": [
            text("g_text", (0, 0, 24, 2), "Women, men, ages and work, side by side", "Waves 10 to 12 together. A group with fewer than 50 interviews is left out."),
            question("g_q", "groups", (0, 2, 12, 3)),
            visual("g_m", "slicer", (12, 2, 12, 3), "Market", {"slicerMode": "dropdown", "singleSelect": True}, field=col("groups", "Market"), selection=pick("UAE")),
            *[visual(f"g_{b}", "bar", (8 * i, 5, 8, 10), b, {"dataLabels": True, "showLegend": False, "sort": "axisAsc"}, axis=col("groups", "Group"), values=m("group"), tooltips=[m("group_n")], filters=[only(f"f_{b}", "groups", "Break", b)]) for i, b in enumerate(("Gender", "Age", "Work"))],
            visual("g_seg", "column", (0, 15, 24, 10), "Four kinds of people, and how their share moved", {"subtitle": "Average of the three markets. Factor analysis, then k-means. Four groups came back most reliably when people were drawn again.", "dataLabels": True, "stacking": "clustered", "sort": "axisAsc"}, axis=col("segments", "Segment"), legend=col("segments", "When"), values=m("size")),
        ]},
        {"id": "quality", "name": "Interview quality", "visuals": [
            text("q_text", (0, 0, 24, 3), "Lazy fakes are easy. A bot with good statistics is not.", "1,500 fakes of each kind were planted among real interviews. Topline bots know how each question is usually answered, persona bots also know how the answers hang together. The AI checks may point at 5% of the real interviews. The rule points at 4% to 9%."),
            visual("q_heat", "heatmap", (0, 3, 24, 11), "Share of planted fakes that each check finds", {"colorScale": "palette", "dataLabels": True, "sort": "axisAsc"}, rows=col("fakes", "Fake"), columns=col("fakes", "Check"), values=m("caught")),
            visual("q_odd", "line", (0, 14, 12, 10), "The first two UAE waves have twice as many odd interviews", {"subtitle": "Share above the limit of the AI model", "endLabels": True, "sort": "axisAsc", "highlight": ["UAE"]}, axis=col("signs", "Wave"), legend=col("signs", "Market"), values=m("odd")),
            visual("q_ret", "line", (12, 14, 12, 10), "And ten times as many pensioners under 45", {"subtitle": "Share of interviews", "endLabels": True, "sort": "axisAsc", "highlight": ["UAE"]}, axis=col("signs", "Wave"), legend=col("signs", "Market"), values=m("retired")),
        ]},
        {"id": "fieldwork", "name": "Fieldwork", "visuals": [
            text("f_text", (0, 0, 12, 3), "Who is still missing?", "The table a fieldwork team reads while a wave is open. This is wave 12."),
            visual("f_m", "slicer", (12, 0, 12, 3), "Market", {"slicerMode": "dropdown", "singleSelect": True}, field=col("quota", "Market"), selection=pick("UAE")),
            visual("f_bar", "bar", (0, 3, 14, 13), "Quota filled", {"subtitle": "Interviews against the target of each cell", "sort": "valueAsc", "dataLabels": True, "showLegend": False}, axis=col("quota", "Cell"), values=m("filled")),
            visual("f_table", "table", (14, 3, 10, 13), "Interviews and targets", {"totals": True}, columns=[col("quota", "Cell")], values=[m("have"), m("want")]),
        ]},
    ]  # fmt: skip


def main() -> None:
    results, cube = (json.loads((DATA / f"{n}.json").read_text()) for n in ("results", "cube"))
    packed = {k: pack(k, f) for k, f in frames(results, cube).items()}
    report = {
        "format": "nusabi-report", "version": 11, "app": "NusaBI 0.1.0", "savedAt": "2026-12-25T09:00:00.000Z", "name": "Straight Answers",
        "model": {"tables": [t for t, _ in packed.values()], "relationships": [], "measures": measures()},
        "report": {"pages": pages(), "theme": {"mode": "light", "paletteId": "doha"}, "bookmarks": [], "geo": [], "filters": []},
        "data": {k: d for k, (_, d) in packed.items()},
    }  # fmt: skip
    (OUT / "data").mkdir(parents=True, exist_ok=True)
    (OUT / "data" / "survey.nusabi.json").write_text(json.dumps(report, ensure_ascii=False, separators=(",", ":")))
    publish = {
        "report": "data/survey.nusabi.json",
        "title": "Straight Answers, the live report",
        "lang": "en",
        "home": {"label": "Back to the site", "href": "/"},
    }
    (OUT / "publish.json").write_text(json.dumps(publish, indent=2) + "\n")
    page = (OUT / "index.html").read_text()
    if "theme.css" not in page:
        page = page.replace("</head>", '    <link rel="stylesheet" href="/report/theme.css" />\n  </head>')
    page = page.replace("Sunday to Thursday", "Straight Answers").replace("data/week.nusabi.json", "data/survey.nusabi.json")
    (OUT / "index.html").write_text(page)
    print(len(report["report"]["pages"]), "pages,", len(report["model"]["measures"]), "measures,", len(packed), "tables")


if __name__ == "__main__":
    main()
