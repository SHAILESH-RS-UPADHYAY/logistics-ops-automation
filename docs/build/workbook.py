"""Writes the cost model workbook. Every input is a named, sourced cell; every result is a formula.

Excel recalculates the file in `office.ps1`; `check_against_model` then reads Excel's values back
and compares them with model.py, so the workbook and the report cannot drift apart.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.properties import PageSetupProperties

import model

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from openpyxl.worksheet.worksheet import Worksheet

FONT: Final = "Arial"
INPUT_BLUE: Final = "0000FF"
LINK_GREEN: Final = "008000"
REPLACE_FILL: Final = PatternFill("solid", fgColor="FFF2CC")
HEAD_FILL: Final = PatternFill("solid", fgColor="E7ECF2")
BAND_FILL: Final = PatternFill("solid", fgColor="F6F8FA")
TOTAL_FILL: Final = PatternFill("solid", fgColor="EEF2F7")
GRID: Final = Side(style="thin", color="D5DAE0")
INK: Final = Side(style="thin", color="5B6673")
CELL: Final = Border(left=GRID, right=GRID, top=GRID, bottom=GRID)
HEAD: Final = Border(left=GRID, right=GRID, top=GRID, bottom=INK)
TOTAL: Final = Border(left=GRID, right=GRID, top=INK, bottom=Side(style="double", color="5B6673"))
AUD: Final = '"A$"#,##0;("A$"#,##0);"-"'
AUD_CENTS: Final = '"A$"#,##0.00'
AUD_PRICE: Final = '"A$"#,##0.00##'
USD: Final = '"US$"#,##0.00'
USD_PRICE: Final = '"US$"#,##0.00##'
USD_CALL: Final = '"US$"0.00000'
INR: Final = r'[>=10000000]"₹"##\,##\,##\,##0;[>=100000]"₹"##\,##\,##0;"₹"##,##0'
HOURS: Final = "#,##0.0"
SHARE: Final = "0%"
FLAG: Final = "0"
MONTHS: Final = 24
FIRST_ROW: Final = 5
REPLACE_GROUPS: Final = ("Volumes per working day", "People")
TOLERANCE: Final = 1e-6
# Row heights in points: a header row, a data row, and what one more wrapped line adds.
HEAD_ROW: Final = 28.0
ROW: Final = 20.0
LINE: Final = 13.0


@dataclass(frozen=True)
class Column:
    header: str
    width: float
    number_format: str = "General"


def _lines(value: object, width: float) -> int:
    """Lines a wrapped value needs in a column this wide, at about one character a width unit."""
    return max(1, math.ceil(len(str(value)) / max(width - 2.0, 1.0)))


def _style_header(ws: Worksheet, row: int, columns: Sequence[Column]) -> None:
    tallest = 1
    for index, column in enumerate(columns, start=1):
        letter = get_column_letter(index)
        # A sheet with several tables keeps the widest setting for each column.
        seen = letter in ws.column_dimensions
        dimension = ws.column_dimensions[letter]
        dimension.width = max(column.width, dimension.width) if seen else column.width
        cell = ws.cell(row=row, column=index, value=column.header)
        cell.font = Font(name=FONT, bold=True, size=10)
        cell.fill = HEAD_FILL
        cell.border = HEAD
        cell.alignment = Alignment(wrap_text=True, vertical="center", indent=int(index == 1))
        tallest = max(tallest, _lines(column.header, dimension.width))
    ws.row_dimensions[row].height = max(HEAD_ROW, tallest * LINE + 9)


def _title(ws: Worksheet, title: str, note: str) -> None:
    ws["A1"] = title
    ws["A1"].font = Font(name=FONT, bold=True, size=14)
    ws["A2"] = note
    ws["A2"].font = Font(name=FONT, size=10, italic=True)
    for ref, height in (("A1", 26.0), ("A2", 18.0)):
        ws[ref].alignment = Alignment(vertical="center", indent=1)
        ws.row_dimensions[ws[ref].row].height = height
    ws.sheet_view.showGridLines = False
    ws.sheet_view.topLeftCell = "A1"


def _put(  # noqa: PLR0913 - one call a cell keeps the sheet code readable
    ws: Worksheet,
    ref: str,
    value: object,
    fmt: str = "General",
    *,
    colour: str = "000000",
    wrap: bool = False,
    bold: bool = False,
) -> None:
    cell = ws[ref]
    cell.value = value
    cell.number_format = fmt
    cell.font = Font(name=FONT, size=10, color=colour, bold=bold)
    cell.alignment = Alignment(vertical="center", wrap_text=wrap, indent=int(cell.column == 1))


def _dress(ws: Worksheet, head: int, last: int, columns: int, *, total: int = 0) -> None:
    """Borders, bands and row heights for the table under the header on row `head`.

    A row with wrapped text grows to fit it, and its cells then sit at the top. `total` is the
    row to rule off as the total.
    """
    for r in range(head + 1, last + 1):
        cells = [ws.cell(row=r, column=c) for c in range(1, columns + 1)]
        tallest = max(
            (
                _lines(cell.value, ws.column_dimensions[cell.column_letter].width)
                for cell in cells
                if cell.alignment.wrap_text
                and isinstance(cell.value, str)
                and not cell.value.startswith("=")
            ),
            default=1,
        )
        ws.row_dimensions[r].height = max(ROW, tallest * LINE + 7)
        for cell in cells:
            cell.border = TOTAL if r == total else CELL
            if r == total:
                cell.fill = TOTAL_FILL
                cell.font = Font(name=FONT, size=10, bold=True, color=cell.font.color)
            elif (r - head) % 2 == 0 and cell.fill.fill_type is None:
                cell.fill = BAND_FILL
            if tallest > 1:
                cell.alignment = Alignment(
                    vertical="top",
                    wrap_text=cell.alignment.wrap_text,
                    indent=cell.alignment.indent,
                    horizontal=cell.alignment.horizontal,
                )


def _name(wb: Workbook, name: str, sheet: str, ref: str) -> None:
    column, row = ref.rstrip("0123456789"), ref[len(ref.rstrip("0123456789")) :]
    wb.defined_names[name] = DefinedName(name, attr_text=f"'{sheet}'!${column}${row}")


def _card(  # noqa: PLR0913 - a small table is a title, its rows and where it goes
    wb: Workbook,
    ws: Worksheet,
    top: int,
    title: str,
    rows: Sequence[tuple[str, str, str, str]],
    *,
    span: int = 1,
) -> int:
    """A two-column table of (label, formula, number format, name); returns its last row.

    The label takes the first `span` columns merged into one, so the value sits beside it
    whatever the widths of the table above.
    """
    value = get_column_letter(span + 1)
    for r in range(top, top + len(rows) + 1):
        if span > 1:
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=span)
    for column, text in ((1, title), (span + 1, "Value")):
        cell = ws.cell(row=top, column=column, value=text)
        cell.font = Font(name=FONT, bold=True, size=10)
        cell.alignment = Alignment(vertical="center", indent=int(column == 1))
    for column in range(1, span + 2):
        ws.cell(row=top, column=column).fill = HEAD_FILL
        ws.cell(row=top, column=column).border = HEAD
    ws.row_dimensions[top].height = HEAD_ROW
    for r, (label, formula, fmt, name) in enumerate(rows, start=top + 1):
        _put(ws, f"A{r}", label)
        _put(ws, f"{value}{r}", formula, fmt)
        if name:
            _name(wb, name, ws.title, f"{value}{r}")
    last = top + len(rows)
    _dress(ws, top, last, span + 1)
    return last


def _print_setup(ws: Worksheet) -> None:
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.print_title_rows = "4:4"


# Sheets


def read_me(wb: Workbook) -> None:
    ws = wb.active
    if ws is None:  # a new Workbook always has one sheet; this narrows the type
        raise RuntimeError("new workbook has no sheet")
    ws.title = "Read me"
    _title(
        ws, "Logistics operations automation: cost model", "Belongs with the report of 11 Dec 2026."
    )
    lines = [
        "What it does: hours released by each automation, build cost, running cost and payback.",
        "How to use it: change the blue cells. Volumes, rates and prices are on Inputs, minutes",
        "and shares on Hours, scores on Matrix, what-ifs on Scenarios. The rest are formulas.",
        "Start with the yellow cells: the client's own volumes and SLIC's own people costs.",
        "Colours: blue text is an input, black text is a formula, green text reads another sheet.",
        "Money: A$ is the main currency. Rupees use the rate on Inputs (ECB, 10 Dec 2026).",
        "A$ amounts group their digits the way the computer that opens the file is set up.",
        "Sources: every input names its source. Inputs marked Assumption are estimates.",
        "Phase 0, the first two weeks of the project, replaces them with measured figures.",
        "Hours: each work item shows what its minutes cover and whether Phase 0 must confirm it.",
        "Scenarios: each row of the Scenarios sheet reruns the cash flow under one what-if.",
        "Upside: extra billing the automation finds is on its own sheet, outside the payback.",
    ]
    for row, text in enumerate(lines, start=4):
        _put(ws, f"A{row}", text)
        ws.row_dimensions[row].height = ROW
    ws.column_dimensions["A"].width = 104
    _print_setup(ws)


def _input_format(item: model.Input) -> str:
    whole = float(item.value).is_integer()
    if item.unit == "share":
        return "0%" if round(item.value * 100, 6).is_integer() else "0.0%"
    if item.unit.startswith("USD"):
        return USD_PRICE
    if item.unit == "INR per month":
        return INR
    if item.unit == "INR per AUD":
        return '"₹"#,##0.000'
    if item.unit.startswith("AUD"):
        return AUD_PRICE
    return "#,##0" if whole else "#,##0.0###"


def inputs(wb: Workbook) -> None:
    ws = wb.create_sheet("Inputs")
    _title(
        ws,
        "Inputs",
        "Blue cells are inputs. Yellow ones are the first to replace with real figures.",
    )
    columns = [
        Column("Key", 26),
        Column("Input", 52),
        Column("Value", 16),
        Column("Unit", 26),
        Column("Source", 96),
    ]
    _style_header(ws, 4, columns)
    row = FIRST_ROW
    group = ""
    group_rows = []
    for item in model.INPUTS:
        if item.group != group:
            group = item.group
            _put(ws, f"A{row}", group, bold=True)
            group_rows.append(row)
            row += 1
        _put(ws, f"A{row}", item.key)
        _put(ws, f"B{row}", item.label, wrap=True)
        _put(ws, f"C{row}", item.value, _input_format(item), colour=INPUT_BLUE)
        _put(ws, f"D{row}", item.unit)
        _put(ws, f"E{row}", item.source, wrap=True)
        if group in REPLACE_GROUPS:
            ws[f"C{row}"].fill = REPLACE_FILL
        _name(wb, item.key, "Inputs", f"C{row}")
        row += 1
    _dress(ws, 4, row - 1, len(columns))
    for r in group_rows:
        for c in range(1, len(columns) + 1):
            ws.cell(row=r, column=c).fill = TOTAL_FILL
    positive = DataValidation(
        type="decimal", operator="greaterThanOrEqual", formula1="0", allow_blank=False
    )
    ws.add_data_validation(positive)
    positive.add(f"C{FIRST_ROW}:C{row}")
    ws.freeze_panes = "A5"
    _print_setup(ws)


MATRIX_COLUMNS: Final = [
    Column("ID", 8),
    Column("Function", 20),
    Column("Area", 22),
    Column("Assumed today", 40),
    Column("How it is automated", 56),
    Column("Tier", 13),
    Column("Data it needs", 26),
    Column("Value (1 to 5)", 10),
    Column("Ease (1 to 5)", 10),
    Column("Score", 9),
    Column("A person approves", 30),
    Column("Phase", 9),
    Column("Business lines", 14),
    Column("Why it scores this way", 52),
]


def matrix(wb: Workbook) -> None:
    ws = wb.create_sheet("Matrix")
    _title(
        ws,
        "Opportunity matrix",
        "Score is value times ease. Business lines: R refrigerated, G general freight, "
        "L linehaul, D local distribution, W warehousing and storage.",
    )
    _style_header(ws, 4, MATRIX_COLUMNS)
    areas = model.load_matrix()
    for row, a in enumerate(areas, start=FIRST_ROW):
        values = [a.id, a.function, a.area, a.today, a.approach, a.tier, a.inputs, a.value, a.ease]
        for col, value in enumerate(values, start=1):
            _put(ws, f"{get_column_letter(col)}{row}", value, wrap=isinstance(value, str))
        for ref in (f"H{row}", f"I{row}"):
            ws[ref].font = Font(name=FONT, size=10, color=INPUT_BLUE)
        _put(ws, f"J{row}", f"=H{row}*I{row}")
        _put(ws, f"K{row}", a.person or "None", wrap=True)
        _put(ws, f"L{row}", a.phase, colour=INPUT_BLUE)
        _put(ws, f"M{row}", a.lines)
        _put(ws, f"N{row}", a.reason, wrap=True)
    last = FIRST_ROW + len(areas) - 1
    _dress(ws, 4, last, len(MATRIX_COLUMNS))
    ws.auto_filter.ref = f"A4:N{last}"
    ws.freeze_panes = "D5"
    counts = [
        (f"Areas handled by: {tier}", f'=COUNTIF($F${FIRST_ROW}:$F${last},"{tier}")', FLAG, "")
        for tier in model.TIERS
    ]
    _card(wb, ws, last + 2, "Areas by tier", counts, span=3)
    _print_setup(ws)


HOURS_COLUMNS: Final = [
    Column("Work", 58),
    Column("Matrix areas", 14),
    Column("Phase", 9),
    Column("Volume per day", 12),
    Column("Unit", 14),
    Column("Minutes per unit today", 13),
    Column("Share of time removed", 13),
    Column("Hours per day today", 12),
    Column("Hours per day released", 12),
    Column("A$ per month, offshore", 14),
    Column("A$ per month, in Australia", 14),
    Column("Phase 0 must confirm the check is done today (1 = yes)", 18),
    Column("What the minutes cover, and what stays with a person", 64),
]


def hours(wb: Workbook) -> None:
    ws = wb.create_sheet("Hours")
    _title(
        ws,
        "Hours released",
        "Share removed is net of review time. Minutes and shares are assumptions until Phase 0.",
    )
    _style_header(ws, 4, HOURS_COLUMNS)
    units = {item.key: item.unit for item in model.INPUTS}
    last = FIRST_ROW + len(model.WORK) - 1
    for row, item in enumerate(model.WORK, start=FIRST_ROW):
        _put(ws, f"A{row}", item.label)
        _put(ws, f"B{row}", item.areas)
        _put(ws, f"C{row}", item.phase, colour=INPUT_BLUE)
        _put(ws, f"D{row}", f"={item.driver}", "#,##0.0", colour=LINK_GREEN)
        _put(ws, f"E{row}", units[item.driver])
        _put(ws, f"F{row}", item.minutes, "#,##0.00", colour=INPUT_BLUE)
        _put(ws, f"G{row}", item.share, SHARE, colour=INPUT_BLUE)
        _put(ws, f"H{row}", f"=D{row}*F{row}/60", HOURS)
        _put(ws, f"I{row}", f"=H{row}*G{row}", HOURS)
        _put(ws, f"J{row}", f"=I{row}*working_days*offshore_hour", AUD)
        _put(ws, f"K{row}", f"=I{row}*working_days*onshore_hour", AUD)
        _put(ws, f"L{row}", int(item.to_confirm), FLAG, colour=INPUT_BLUE)
        _put(ws, f"M{row}", item.basis, wrap=True)
    total = last + 1
    _put(ws, f"A{total}", "Total")
    for col, fmt in (("H", HOURS), ("I", HOURS), ("J", AUD), ("K", AUD)):
        _put(ws, f"{col}{total}", f"=SUM({col}{FIRST_ROW}:{col}{last})", fmt)
    _dress(ws, 4, total, len(HOURS_COLUMNS), total=total)
    _name(wb, "hours_released", "Hours", f"I{total}")
    phase = f"$C${FIRST_ROW}:$C${last}"
    value = f"$J${FIRST_ROW}:$J${last}"
    confirm = f"$L${FIRST_ROW}:$L${last}"
    rows = [
        (
            "Hours released per day, in full-time people",
            f"=I{total}/shift_hours",
            HOURS,
            "people_released",
        ),
        (
            "Value of one back-office hour, offshore",
            "=backoffice_month_inr/(working_days*shift_hours)/aud_inr",
            AUD_CENTS,
            "offshore_hour",
        ),
        (
            "Value of one hour of the same work in Australia",
            "=onshore_award_hour*onshore_oncost",
            AUD_CENTS,
            "onshore_hour",
        ),
        *[
            (
                f"Phase {p} value per month at full benefit, offshore",
                f"=SUMIF({phase},{p},{value})",
                AUD,
                f"phase{p}_value",
            )
            for p in (1, 2, 3)
        ],
        *[
            (
                f"Phase {p} value per month without the checks to confirm",
                f"=SUMIFS({value},{phase},{p},{confirm},0)",
                AUD,
                f"phase{p}_confirmed",
            )
            for p in (1, 2, 3)
        ],
    ]
    _card(wb, ws, total + 2, "Used by the cash flow", rows)
    ws.freeze_panes = "B5"
    _print_setup(ws)


def build_cost(wb: Workbook) -> None:
    ws = wb.create_sheet("Build cost")
    _title(ws, "Build cost", "Eight months from discovery to the end of Phase 3.")
    columns = [
        Column("Line", 40),
        Column("People", 16),
        Column("₹ per person-month", 18),
        Column("Months", 10),
        Column("₹ total", 18),
        Column("A$ total", 16),
    ]
    _style_header(ws, 4, columns)
    for row, (label, people, rate) in enumerate(
        (
            ("Build team", "team_fte", "team_month_inr"),
            ("Back-office lead", "expert_fte", "backoffice_month_inr"),
        ),
        start=FIRST_ROW,
    ):
        _put(ws, f"A{row}", label)
        _put(ws, f"B{row}", f"={people}", "0.0", colour=LINK_GREEN)
        _put(ws, f"C{row}", f"={rate}", INR, colour=LINK_GREEN)
        _put(ws, f"D{row}", "=build_months", "0", colour=LINK_GREEN)
        _put(ws, f"E{row}", f"=B{row}*C{row}*D{row}", INR)
        _put(ws, f"F{row}", f"=E{row}/aud_inr", AUD)
    _put(ws, "A7", "Total")
    _put(ws, "E7", "=E5+E6", INR)
    _put(ws, "F7", "=F5+F6", AUD)
    _dress(ws, 4, 7, len(columns), total=7)
    _name(wb, "build_total_aud", "Build cost", "F7")
    rows = [
        ("Build team, A$ per month", "=B5*C5/aud_inr", AUD, "build_team_month"),
        ("Back-office lead, A$ per month", "=B6*C6/aud_inr", AUD, "build_expert_month"),
    ]
    _card(wb, ws, 9, "Cost of one build month", rows)
    _print_setup(ws)


RUN_TOTAL: Final = 10
CALLS_HEAD: Final = 15
CALL_ROWS: Final = (
    ("Booking emails, small model", "=bookings*message_ratio*working_days", "message", "small"),
    ("PODs, small model", "=deliveries*working_days", "pod", "small"),
    ("Compliance documents, small model", "=renewals*working_days", "document", "small"),
    (
        "Booking emails passed to the large model",
        f"=B{CALLS_HEAD + 1}*fallback_share",
        "message",
        "large",
    ),
    ("PODs passed to the large model", f"=B{CALLS_HEAD + 2}*fallback_share", "pod", "large"),
    ("Weekly management notes, large model", "=notes_month", "note", "large"),
    ("Agent pilot investigations, large model", "=agent_runs_month", "agent", "large"),
)


def running_cost(wb: Workbook) -> None:
    ws = wb.create_sheet("Running cost")
    _title(
        ws,
        "Running cost",
        "Azure Australia East, pay as you go. Model calls priced at the published rates.",
    )
    columns = [
        Column("Line", 48),
        Column("A$ per month", 16),
        Column("₹ per month", 16),
        Column("Worked out as", 34),
    ]
    _style_header(ws, 4, columns)
    lines = (
        ("Application server", "=app_server_hour*server_hours", "hourly price × server hours"),
        ("Database", "=database_hour*server_hours", "hourly price × server hours"),
        ("Storage, backups and logs", "=storage_month", "fixed estimate"),
        ("Model calls", "=model_calls_aud", "from the model calls table below"),
        (
            "Support, half a person",
            "=support_fte*team_month_inr/aud_inr",
            "people × rate ÷ exchange rate",
        ),
    )
    for row, (label, formula, how) in enumerate(lines, start=FIRST_ROW):
        _put(ws, f"A{row}", label)
        _put(ws, f"B{row}", formula, AUD)
        _put(ws, f"C{row}", f"=B{row}*aud_inr", INR)
        _put(ws, f"D{row}", how)
    _put(ws, f"A{RUN_TOTAL}", "Total once everything is live")
    _put(ws, f"B{RUN_TOTAL}", "=SUM(B5:B9)", AUD)
    _put(ws, f"C{RUN_TOTAL}", f"=B{RUN_TOTAL}*aud_inr", INR)
    _dress(ws, 4, RUN_TOTAL, len(columns), total=RUN_TOTAL)
    _name(wb, "run_total_aud", "Running cost", f"B{RUN_TOTAL}")
    _name(wb, "support_month", "Running cost", "B9")
    servers = [("Servers and storage only, A$ per month", "=SUM(B5:B7)", AUD, "infra_month")]
    _card(wb, ws, RUN_TOTAL + 2, "Used by the cash flow", servers)
    after_calls = _model_calls(wb, ws)
    _self_hosting(wb, ws, after_calls + 2)
    _print_setup(ws)


def _model_calls(wb: Workbook, ws: Worksheet) -> int:
    columns = [
        Column("Calls", 48),
        Column("Calls per month", 16),
        Column("Tokens in", 16),
        Column("Tokens out", 14),
        Column("Model", 12),
        Column("US$ per call", 14),
        Column("US$ per month", 15),
    ]
    _style_header(ws, CALLS_HEAD, columns)
    first = CALLS_HEAD + 1
    for row, (label, calls, kind, size) in enumerate(CALL_ROWS, start=first):
        _put(ws, f"A{row}", label)
        _put(ws, f"B{row}", calls, "#,##0")
        _put(ws, f"C{row}", f"={kind}_in", "#,##0", colour=LINK_GREEN)
        _put(ws, f"D{row}", f"={kind}_out", "#,##0", colour=LINK_GREEN)
        _put(ws, f"E{row}", size)
        _put(ws, f"F{row}", f"=(C{row}*{size}_in+D{row}*{size}_out)/1000000", USD_CALL)
        _put(ws, f"G{row}", f"=B{row}*F{row}", USD)
    total = first + len(CALL_ROWS)
    _put(ws, f"A{total}", "Total")
    _put(ws, f"G{total}", f"=SUM(G{first}:G{total - 1})", USD)
    _dress(ws, CALLS_HEAD, total, len(columns), total=total)
    # Rows first to first+4 grow with volume; the notes and the agent pilot do not.
    notes, agent = total - 2, total - 1
    rows = [
        ("Model calls, A$ per month", f"=G{total}*usd_aud", AUD_CENTS, "model_calls_aud"),
        (
            "Of which grows with volume",
            f"=SUM(G{first}:G{notes - 1})*usd_aud",
            AUD_CENTS,
            "model_var_aud",
        ),
        ("Of which fixed", f"=SUM(G{notes}:G{agent})*usd_aud", AUD_CENTS, "model_fixed_aud"),
        ("Weekly notes alone", f"=G{notes}*usd_aud", AUD_CENTS, "notes_aud"),
        ("Agent pilot alone", f"=G{agent}*usd_aud", AUD_CENTS, "agent_aud"),
        (
            "Small-model calls alone",
            f"=SUM(G{first}:G{first + 2})*usd_aud",
            AUD_CENTS,
            "small_calls_aud",
        ),
    ]
    return _card(wb, ws, total + 2, "Model calls in A$", rows)


def _self_hosting(wb: Workbook, ws: Worksheet, head: int) -> None:
    columns = [
        Column("Option: run the small model on our own server", 48),
        Column("Server, A$ per month", 16),
        Column("Calls no longer bought, A$", 16),
        Column("Change in running cost, A$ per month", 34),
    ]
    _style_header(ws, head, columns)
    options = (
        ("CPU server, D8s v5", "cpu_model_server_hour", "cpu_month"),
        ("GPU server, NC4as T4 v3", "gpu_model_server_hour", "gpu_month"),
    )
    for row, (label, price, name) in enumerate(options, start=head + 1):
        _put(ws, f"A{row}", label)
        _put(ws, f"B{row}", f"={price}*server_hours", AUD)
        _put(ws, f"C{row}", "=small_calls_aud", AUD)
        _put(ws, f"D{row}", f"=B{row}-C{row}", AUD)
        _name(wb, name, "Running cost", f"B{row}")
    _dress(ws, head, head + len(options), len(columns))


FLOW_COLUMNS: Final = [
    Column("Month", 10),
    Column("Build team", 13),
    Column("Back-office lead", 13),
    Column("Servers", 13),
    Column("Model calls, volume", 13),
    Column("Model calls, fixed", 13),
    Column("Support", 13),
    Column("Total cost", 13),
    Column("Phase 1 benefit", 13),
    Column("Phase 2 benefit", 13),
    Column("Phase 3 benefit", 13),
    Column("Total benefit", 13),
    Column("Net", 13),
    Column("Cumulative", 14),
]


def _live_share(month: str, live: str) -> str:
    """Excel for the share of a phase's value in a month: none, the first-month share, or all."""
    return f"IF({month}<{live},0,IF({month}={live},first_month_share,1))"


def _build_share(month: str, months: str) -> str:
    """Excel for how much of a month the build team works; the last build month can be a part."""
    return f"MAX(0,MIN(1,{months}-({month}-1)))"


def _flow_row(r: int, first: bool) -> list[tuple[str, str]]:
    m = f"$A{r}"
    share = _build_share(m, "build_months")
    return [
        ("A", "1" if first else f"=A{r - 1}+1"),
        ("B", f"=build_team_month*{share}"),
        ("C", f"=build_expert_month*{share}"),
        ("D", f"=IF({m}>=infra_from,infra_month,0)"),
        ("E", f"=IF({m}>=live_phase1,model_var_aud,0)"),
        ("F", f"=IF({m}>=live_phase1,model_fixed_aud,0)"),
        ("G", f"=support_month*(1-{share})"),
        ("H", f"=SUM(B{r}:G{r})"),
        *[
            (col, f"={_live_share(m, f'(live_phase{p}+benefit_lag)')}*phase{p}_value")
            for col, p in (("I", 1), ("J", 2), ("K", 3))
        ],
        ("L", f"=SUM(I{r}:K{r})"),
        ("M", f"=L{r}-H{r}"),
        ("N", f"=M{r}" if first else f"=N{r - 1}+M{r}"),
    ]


def _first_month_paid_back(col: str, top: int, bottom: int) -> str:
    # INDEX(range>=0,0) makes Excel test the whole column without an array formula.
    return (
        f"=IFERROR(INDEX($A${top}:$A${bottom},MATCH(TRUE,INDEX({col}{top}:{col}{bottom}>=0,0),0)),"
        '"not within 24 months")'
    )


def cash_flow(wb: Workbook) -> None:
    ws = wb.create_sheet("Cash flow")
    _title(
        ws,
        "Cash flow, base case (A$)",
        "Benefit valued at the offshore cost of the hours released.",
    )
    _style_header(ws, 4, FLOW_COLUMNS)
    for r in range(FIRST_ROW, FIRST_ROW + MONTHS):
        for col, formula in _flow_row(r, r == FIRST_ROW):
            _put(
                ws,
                f"{col}{r}",
                int(formula) if formula.isdigit() else formula,
                "0" if col == "A" else AUD,
            )
    last = FIRST_ROW + MONTHS - 1
    _dress(ws, 4, last, len(FLOW_COLUMNS))
    rows = [
        ("Payback month", _first_month_paid_back("N", FIRST_ROW, last), "0", "payback_month"),
        ("Net after 24 months", f"=N{last}", AUD, "net_24"),
    ]
    _card(wb, ws, last + 2, "Result", rows, span=3)
    ws.freeze_panes = "B5"
    _print_setup(ws)


SCENARIO_COLUMNS: Final = [
    Column("What-if", 80),
    Column("Volumes ×", 13),
    Column("Time saved ×", 13),
    Column("Value of an hour ×", 13),
    Column("Running costs ×", 13),
    Column("Build cost ×", 13),
    Column("Hours at the Australian rate (1 = yes)", 14),
    Column("Months late", 13),
    Column("Months before released hours are used", 14),
    Column("Phases built", 13),
    Column("Small model in the tenancy (1 = yes)", 14),
    Column("Only work confirmed as done today (1 = yes)", 15),
    Column("Payback month", 13),
    Column("Net after 24 months", 15),
]
WORKED_COLUMNS: Final = [
    Column("What-if", 80),
    Column("Benefit ×", 13),
    Column("Build months", 13),
    Column("Phase 1 value a month", 13),
    Column("Phase 2 value a month", 13),
    Column("Phase 3 value a month", 13),
    Column("Build, a month", 14),
    Column("Support, a month", 13),
    Column("Servers, a month", 14),
    Column("Model calls, a month", 13),
]
# The full plan's what-ifs, then the same ones on the plan stopped after Phase 2.
SCENARIO_ROWS: Final = model.SCENARIOS + model.TWO_PHASE_SCENARIOS
PAYBACK_COL: Final = "M"
NET_COL: Final = "N"


def scenarios(wb: Workbook) -> None:
    ws = wb.create_sheet("Scenarios")
    _title(
        ws,
        "Scenarios",
        "Each row reruns the cash flow with the blue settings shown. Edit the blue cells.",
    )
    count = len(SCENARIO_ROWS)
    worked_head = FIRST_ROW + count + 2
    grid_head = worked_head + count + 3
    _style_header(ws, 4, SCENARIO_COLUMNS)
    _style_header(ws, worked_head, WORKED_COLUMNS)
    _put(ws, f"A{worked_head - 1}", "Monthly values each what-if uses (A$)", bold=True)
    _put(ws, f"A{grid_head - 1}", "Cumulative net by month (A$), one column per what-if", bold=True)
    for i, s in enumerate(SCENARIO_ROWS):
        r, w = FIRST_ROW + i, worked_head + 1 + i
        _put(ws, f"A{r}", s.name)
        settings = (
            (s.volume, "0.00"),
            (s.share, "0.00"),
            (s.rate, "0.00"),
            (s.run, "0.00"),
            (s.build, "0.00"),
            (int(s.onshore), FLAG),
            (s.late, FLAG),
            (s.lag, FLAG),
            (s.phases, FLAG),
            (int(s.in_tenancy), FLAG),
            (int(s.confirmed_only), FLAG),
        )
        for col, (value, fmt) in zip("BCDEFGHIJKL", settings, strict=True):
            _put(ws, f"{col}{r}", value, fmt, colour=INPUT_BLUE)
        _put(ws, f"A{w}", f"=A{r}")
        _put(ws, f"B{w}", f"=B{r}*C{r}*IF(G{r}=1,onshore_hour/offshore_hour,D{r})", "0.00")
        _put(
            ws,
            f"C{w}",
            f"=IF(J{r}<3,build_months*build_weeks_two_phases/build_weeks,build_months)+H{r}",
            "0.00",
        )
        for col, p in (("D", 1), ("E", 2), ("F", 3)):
            worth = f"B{w}*IF(L{r}=1,phase{p}_confirmed,phase{p}_value)"
            _put(ws, f"{col}{w}", f"=IF(J{r}<{p},0,{worth})", AUD)
        _put(ws, f"G{w}", f"=F{r}*build_team_month+build_expert_month", AUD)
        _put(ws, f"H{w}", f"=E{r}*F{r}*support_month", AUD)
        _put(ws, f"I{w}", f"=E{r}*infra_month+K{r}*gpu_month", AUD)
        _put(
            ws,
            f"J{w}",
            f"=B{r}*model_var_aud*(1-K{r})+IF(J{r}<3,0,notes_aud+IF(K{r}=1,0,agent_aud))",
            AUD,
        )
        _grid_column(ws, i, r, w, grid_head)
    _dress(ws, 4, FIRST_ROW + count - 1, len(SCENARIO_COLUMNS))
    _dress(ws, worked_head, worked_head + count, len(WORKED_COLUMNS))
    names = [Column("Month", SCENARIO_COLUMNS[0].width)] + [
        Column(s.name, 13) for s in SCENARIO_ROWS
    ]
    _style_header(ws, grid_head, names)
    _dress(ws, grid_head, grid_head + MONTHS, len(names))
    ws.freeze_panes = "B5"
    _print_setup(ws)


def _grid_column(ws: Worksheet, i: int, r: int, w: int, grid_head: int) -> None:
    """One what-if's cumulative net: benefit from its phase values, less its monthly costs."""
    col = get_column_letter(2 + i)
    top, bottom = grid_head + 1, grid_head + MONTHS
    for g in range(top, bottom + 1):
        m = f"$A{g}"
        prev = "" if g == top else f"{col}{g - 1}+"
        benefit = "+".join(
            f"{_live_share(m, f'(live_phase{p}+benefit_lag+$H${r}+$I${r})')}*${value}${w}"
            for p, value in ((1, "D"), (2, "E"), (3, "F"))
        )
        share = _build_share(m, f"$C${w}")
        cost = (
            f"$G${w}*{share}+$H${w}*(1-{share})"
            f"+IF({m}>=infra_from+$H${r},$I${w},0)"
            f"+IF({m}>=live_phase1+$H${r},$J${w},0)"
        )
        _put(ws, f"A{g}", g - grid_head, "0")
        _put(ws, f"{col}{g}", f"={prev}{benefit}-({cost})", AUD)
    _put(ws, f"{PAYBACK_COL}{r}", _first_month_paid_back(col, top, bottom), "0")
    _put(ws, f"{NET_COL}{r}", f"={col}{bottom}", AUD)


def upside(wb: Workbook) -> None:
    ws = wb.create_sheet("Upside, not counted")
    _title(
        ws,
        "Upside, not counted in the payback",
        "Its inputs are on the Inputs sheet, and each is an assumption until Phase 0 "
        "measures it from three months of runs and invoices.",
    )
    columns = [Column("Line", 40), Column("A$ per month", 16), Column("Worked out as", 96)]
    _style_header(ws, 4, columns)
    rows = (
        (
            "Waiting time billed",
            "=runs*waiting_share*waiting_hours*waiting_rate*waiting_unbilled*working_days",
            "runs × share that wait × hours past free time × rate × share not billed today"
            " × working days",
        ),
        (
            "Unbilled deliveries found",
            "=deliveries*unbilled_jobs*job_charge*working_days",
            "deliveries × share never invoiced × average charge × working days",
        ),
    )
    for row, (label, formula, how) in enumerate(rows, start=FIRST_ROW):
        _put(ws, f"A{row}", label)
        _put(ws, f"B{row}", formula, AUD)
        _put(ws, f"C{row}", how)
    total = FIRST_ROW + len(rows)
    _put(ws, f"A{total}", "Total")
    _put(ws, f"B{total}", f"=SUM(B{FIRST_ROW}:B{total - 1})", AUD)
    _dress(ws, 4, total, len(columns), total=total)
    _print_setup(ws)


def write(path: Path) -> None:
    wb = Workbook()
    wb.properties.creator = "Shailesh Upadhyay"
    wb.properties.title = "Logistics operations automation: cost model"
    for sheet in (
        read_me,
        inputs,
        matrix,
        hours,
        build_cost,
        running_cost,
        cash_flow,
        scenarios,
        upside,
    ):
        sheet(wb)
    wb.save(path)


# Check after Excel has recalculated the file


def _close(name: str, got: object, want: float) -> str | None:
    if not isinstance(got, int | float):
        return f"{name}: workbook has {got!r}, model has {want}"
    if abs(float(got) - want) > TOLERANCE * max(1.0, abs(want)):
        return f"{name}: workbook {got}, model {want}"
    return None


def check_against_model(path: Path) -> list[str]:
    """Return every difference between Excel's recalculated values and model.py."""
    wb = load_workbook(path, data_only=True)
    v = model.base_values()
    flow = model.cash_flow(v)

    def named(name: str) -> object:
        sheet, ref = next(iter(wb.defined_names[name].destinations))
        return wb[sheet][ref.replace("$", "")].value

    wanted = {
        "hours_released": sum(model.hours_released(item, v) for item in model.WORK),
        "build_total_aud": model.build_month_aud(v) * v["build_months"],
        "run_total_aud": sum(model.run_costs_month(v).values()),
        "payback_month": float(model.payback_month(flow) or 0),
        "net_24": flow[-1].cumulative,
    }
    problems = [_close(name, named(name), want) for name, want in wanted.items()]
    sheet = wb["Scenarios"]
    for i, (scenario, payback, net) in enumerate(model.scenario_results(v, SCENARIO_ROWS)):
        r = FIRST_ROW + i
        paid = sheet[f"{PAYBACK_COL}{r}"].value
        problems.append(_close(f"{scenario.name}, payback", paid, float(payback or 0)))
        problems.append(_close(f"{scenario.name}, net", sheet[f"{NET_COL}{r}"].value, net))
    errors = [
        f"{ws.title}!{cell.coordinate}: {cell.value}"
        for ws in wb.worksheets
        for row in ws.iter_rows()
        for cell in row
        if isinstance(cell.value, str) and cell.value.startswith("#")
    ]
    return [p for p in problems if p] + errors
