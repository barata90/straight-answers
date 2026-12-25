"""The workbook a market-research client expects: banner tables with letters, a tracking sheet, and the open cells of the quota."""

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .checks import NAMES
from .data import AGES, GRID, ITEMS
from .stats import gap
from .story import RECENT, often, quotas

BANNER = [
    ("Total", None, None),
    *[(g, "gender", g) for g in ("Female", "Male")],
    *[(a, "ages", a) for a in AGES],
    *[(j, "job", j) for j in ("Full time", "Part time", "Student", "Not in work")],
]
SMALL = 100
HEAD, THIN = PatternFill("solid", fgColor="1D2B64"), Side(style="thin", color="C9CED8")
WHITE, GREY = Font(name="Calibri", color="FFFFFF", bold=True), Font(name="Calibri", color="5B6478", italic=True)


def letters() -> dict[str, str]:
    return {name: "" if group is None else chr(64 + i) for i, (name, group, _) in enumerate(BANNER)}


def _title(sheet, title: str, note: str) -> int:
    sheet["A1"], sheet["A2"] = title, note
    sheet["A1"].font, sheet["A2"].font = Font(name="Calibri", size=14, bold=True, color="1D2B64"), GREY
    sheet.sheet_view.showGridLines = False
    return 4


def _head(sheet, row: int, names: list[str]) -> None:
    for i, name in enumerate(names, 1):
        cell = sheet.cell(row, i, name)
        cell.fill, cell.font = HEAD, WHITE
        cell.alignment = Alignment(horizontal="left" if i == 1 else "center", vertical="center", wrap_text=True)
    sheet.row_dimensions[row].height = 32


def banner(sheet, frame: pd.DataFrame, market: str) -> None:
    part = frame[(frame["market"] == market) & frame["wave"].between(*RECENT)]
    letter = letters()
    top = _title(
        sheet,
        f"{market}: does this frequently or always, waves {RECENT[0]} to {RECENT[1]}",
        "Weighted. A letter means: significantly higher than the column with that letter in the same group (95%, two-sided, not corrected for many comparisons).",
    )
    _head(sheet, top, ["Question", *[f"{n}\n({letter[n]})" if letter[n] else n for n, *_ in BANNER]])
    row = top + 1
    sheet.cell(row, 1, "Interviews, unweighted").font = GREY
    bases = [len(part) if group is None else int((part[group] == value).sum()) for _, group, value in BANNER]
    for i, n in enumerate(bases, 2):
        cell = sheet.cell(row, i, n)
        cell.number_format, cell.font, cell.alignment = "#,##0", GREY, Alignment(horizontal="center")
        if n < SMALL:
            cell.fill = PatternFill("solid", fgColor="FFE9A8")
    for q, words in zip(GRID, ITEMS.values(), strict=True):
        row += 2
        sheet.cell(row, 1, words).alignment = Alignment(wrap_text=True, vertical="top")
        shares = {n: often(part if group is None else part[part[group] == value], q) for n, group, value in BANNER}
        for i, (name, group, _) in enumerate(BANNER, 2):
            enough = shares[name].people >= 50
            cell = sheet.cell(row, i, shares[name].value if enough else "n/a")
            cell.number_format, cell.alignment = "0%", Alignment(horizontal="center")
            higher = "".join(
                letter[other]
                for other, g, _ in BANNER
                if enough
                and group
                and g == group
                and other != name
                and shares[other].people >= 50
                and (d := gap(shares[other], shares[name])).p < 0.05
                and d.value > 0
            )
            mark = sheet.cell(row + 1, i, higher or None)
            mark.alignment, mark.font = Alignment(horizontal="center"), Font(name="Calibri", size=9, bold=True, color="B3261E")
        for i in range(1, len(BANNER) + 2):
            sheet.cell(row + 1, i).border = Border(bottom=THIN)
    sheet.column_dimensions["A"].width = 52
    for i in range(2, len(BANNER) + 2):
        sheet.column_dimensions[get_column_letter(i)].width = 11
    sheet.freeze_panes = sheet.cell(top + 1, 2)


def tracker(sheet, frame: pd.DataFrame) -> None:
    top = _title(
        sheet,
        "Tracking: does this frequently or always, wave by wave",
        "Weighted share. Waves 1 and 2 in the UAE are in grey, because the panel probably changed after them. See the site, chapter one.",
    )
    _head(sheet, top, ["Question", "Market", *[f"Wave {w}" for w in range(1, 13)], "Change, wave 3 to 12 (points)"])
    row = top
    for q, words in zip(GRID, ITEMS.values(), strict=True):
        for market in NAMES:
            row += 1
            sheet.cell(row, 1, words)
            sheet.cell(row, 2, market)
            part = frame[frame["market"] == market]
            for w in range(1, 13):
                cell = sheet.cell(row, 2 + w, often(part[part["wave"] == w], q).value)
                cell.number_format, cell.alignment = "0%", Alignment(horizontal="center")
                if market == "UAE" and w < 3:
                    cell.font = Font(name="Calibri", color="9AA1B0", italic=True)
            change = sheet.cell(row, 15, f"=100*(N{row}-E{row})")
            change.number_format, change.alignment = "+0;-0;0", Alignment(horizontal="center")
    sheet.column_dimensions["A"].width, sheet.column_dimensions["B"].width, sheet.column_dimensions["O"].width = 52, 14, 18
    sheet.freeze_panes = sheet.cell(top + 1, 3)
    sheet.auto_filter.ref = f"A{top}:O{row}"


def fieldwork(sheet, frame: pd.DataFrame) -> None:
    top = _title(sheet, "Quota monitor, wave 12", "Target: the weighted gender and age mix of the market over all waves. Sorted by the emptiest cell.")
    _head(sheet, top, ["Cell", "Market", "Interviews", "Target", "Filled", "Still needed"])
    row = top
    for market, cells in quotas(frame).items():
        for c in cells:
            row += 1
            for i, v in enumerate([c["cell"], market, c["have"], c["want"]], 1):
                sheet.cell(row, i, v)
            sheet.cell(row, 5, f"=C{row}/D{row}").number_format = "0%"
            sheet.cell(row, 6, f"=MAX(0,D{row}-C{row})")
    for i, w in enumerate([22, 16, 12, 10, 10, 14], 1):
        sheet.column_dimensions[get_column_letter(i)].width = w
    sheet.freeze_panes = sheet.cell(top + 1, 1)
    sheet.auto_filter.ref = f"A{top}:F{row}"


def write(frame: pd.DataFrame, path: Path) -> None:
    book = Workbook()
    first = book.active
    first.title = "Read me"
    lines = [
        ("Straight Answers: tables", Font(name="Calibri", size=16, bold=True, color="1D2B64")),
        ("Online panel survey in the UAE, Saudi Arabia and Indonesia, 12 waves, April to September 2020, 35,512 interviews.", None),
        (
            "Source: Jones, Sarah P., Imperial College London Big Data Analytical Unit and YouGov Plc. 2020, Imperial College London YouGov Covid Data Hub, v1.0.",
            None,
        ),
        ("The figures are my own analysis of that file. Neither YouGov nor Imperial College London has checked them.", None),
        ("", None),
        ("How to read the banner tables", Font(name="Calibri", bold=True)),
        ("Each column has a letter. A red letter under a figure says that the figure is significantly higher than the one in that column.", None),
        ("Columns are compared only inside their group: women with men, ages with ages, work with work.", None),
        (f"A yellow base has fewer than {SMALL} interviews. Read that column with care. n/a: fewer than 50 people were asked this question.", None),
        ("Each market has 20 questions and 17 pairs per question. At 95%, about 17 letters would appear by chance alone.", None),
    ]
    for i, (words, font) in enumerate(lines, 1):
        first.cell(i, 1, words).font = font or Font(name="Calibri")
    first.column_dimensions["A"].width = 130
    first.sheet_view.showGridLines = False
    for market in NAMES:
        banner(book.create_sheet(market), frame, market)
    tracker(book.create_sheet("Tracking"), frame)
    fieldwork(book.create_sheet("Quota monitor"), frame)
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)
