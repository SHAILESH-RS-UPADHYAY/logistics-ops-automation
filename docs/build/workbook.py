"""Writes the cost model workbook. Every input is a named, sourced cell; every result is a formula.

Excel recalculates the file in `office.ps1`; `check_against_model` then reads Excel's values back
and compares them with model.py, so the workbook and the report cannot drift apart.
"""

from __future__ import annotations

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
    from pathlib import Path

    from openpyxl.worksheet.worksheet import Worksheet

FONT: Final = "Arial"
INPUT_BLUE: Final = "0000FF"
LINK_GREEN: Final = "008000"
REPLACE_FILL: Final = PatternFill("solid", fgColor="FFF2CC")
HEAD_FILL: Final = PatternFill("solid", fgColor="E7ECF2")
RULE: Final = Border(bottom=Side(style="thin", color="8A96A3"))
AUD: Final = '#,##0;(#,##0);"-"'
INR: Final = r"[>=10000000]##\,##\,##\,##0;[>=100000]##\,##\,##0;##,##0"
HOURS: Final = "#,##0.0"
SHARE: Final = "0%"
PRICE: Final = "#,##0.00##"
MONTHS: Final = 24
FIRST_ROW: Final = 5
REPLACE_GROUPS: Final = ("Volumes per working day", "People")
TOLERANCE: Final = 1e-6
TOP: Final = Alignment(vertical="top")
WRAP: Final = Alignment(vertical="top", wrap_text=True)


@dataclass(frozen=True)
class Column:
    header: str
    width: float
    number_format: str = "General"


def _style_header(ws: Worksheet, row: int, columns: list[Column]) -> None:
    for index, column in enumerate(columns, start=1):
        cell = ws.cell(row=row, column=index, value=column.header)
        cell.font = Font(name=FONT, bold=True, size=10)
        cell.fill = HEAD_FILL
        cell.border = RULE
        cell.alignment = Alignment(wrap_text=True, vertical="bottom")
        ws.column_dimensions[get_column_letter(index)].width = column.width


def _title(ws: Worksheet, title: str, note: str) -> None:
    ws["A1"] = title
    ws["A1"].font = Font(name=FONT, bold=True, size=14)
    ws["A2"] = note
    ws["A2"].font = Font(name=FONT, size=10, italic=True)
    ws.sheet_view.showGridLines = False


def _put(
    ws: Worksheet,
    ref: str,
    value: object,
    fmt: str = "General",
    *,
    colour: str = "000000",
) -> None:
    cell = ws[ref]
    cell.value = value
    cell.number_format = fmt
    cell.font = Font(name=FONT, size=10, color=colour)
    cell.alignment = TOP


def _name(wb: Workbook, name: str, sheet: str, ref: str) -> None:
    column, row = ref.rstrip("0123456789"), ref[len(ref.rstrip("0123456789")) :]
    wb.defined_names[name] = DefinedName(name, attr_text=f"'{sheet}'!${column}${row}")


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
        "How to use it: change the blue cells on Inputs. Every other number is a formula.",
        "Start with the yellow cells: the client's own volumes and SLIC's own people costs.",
        "Colours: blue text is an input, black text is a formula, green text reads another sheet.",
        "Money: A$ is the main currency. Rupees use the rate on Inputs (ECB, 10 Dec 2026).",
        "Sources: every input names its source. Inputs marked Assumption are estimates.",
        "Phase 0, the first two weeks of the project, replaces them with measured figures.",
        "Scenarios: the Scenarios sheet reruns the cash flow with seven what-ifs side by side.",
        "Upside: extra billing the automation finds is on its own sheet, outside the payback.",
    ]
    for row, text in enumerate(lines, start=4):
        _put(ws, f"A{row}", text)
    ws.column_dimensions["A"].width = 100
    _print_setup(ws)


def _input_format(item: model.Input) -> str:
    if item.unit == "share":
        return "0%" if round(item.value * 100, 6).is_integer() else "0.0%"
    if item.unit.startswith(("USD per", "AUD per hour")):
        return PRICE
    return "#,##0" if float(item.value).is_integer() else "#,##0.0###"


def inputs(wb: Workbook) -> None:
    ws = wb.create_sheet("Inputs")
    _title(
        ws,
        "Inputs",
        "Blue cells are inputs. Yellow ones are the first to replace with real figures.",
    )
    columns = [
        Column("Key", 22),
        Column("Input", 46),
        Column("Value", 14),
        Column("Unit", 22),
        Column("Source", 90),
    ]
    _style_header(ws, 4, columns)
    row = FIRST_ROW
    group = ""
    for item in model.INPUTS:
        if item.group != group:
            group = item.group
            _put(ws, f"A{row}", group)
            ws[f"A{row}"].font = Font(name=FONT, bold=True, size=10)
            row += 1
        _put(ws, f"A{row}", item.key)
        _put(ws, f"B{row}", item.label)
        _put(ws, f"C{row}", item.value, _input_format(item), colour=INPUT_BLUE)
        _put(ws, f"D{row}", item.unit)
        _put(ws, f"E{row}", item.source)
        if group in REPLACE_GROUPS:
            ws[f"C{row}"].fill = REPLACE_FILL
        _name(wb, item.key, "Inputs", f"C{row}")
        row += 1
    positive = DataValidation(
        type="decimal", operator="greaterThanOrEqual", formula1="0", allow_blank=False
    )
    ws.add_data_validation(positive)
    positive.add(f"C{FIRST_ROW}:C{row}")
    ws.freeze_panes = "A5"
    _print_setup(ws)


MATRIX_COLUMNS: Final = [
    Column("ID", 6),
    Column("Function", 18),
    Column("Area", 20),
    Column("Today", 38),
    Column("How it is automated", 52),
    Column("Tier", 12),
    Column("Data it needs", 24),
    Column("Value (1 to 5)", 9),
    Column("Ease (1 to 5)", 9),
    Column("Score", 8),
    Column("A person approves", 26),
    Column("Phase", 7),
    Column("Business lines", 13),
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
            ref = f"{get_column_letter(col)}{row}"
            _put(ws, ref, value)
            if isinstance(value, str):
                ws[ref].alignment = WRAP
        for ref in (f"H{row}", f"I{row}"):
            ws[ref].font = Font(name=FONT, size=10, color=INPUT_BLUE)
        _put(ws, f"J{row}", f"=H{row}*I{row}")
        _put(ws, f"K{row}", a.person or "None")
        ws[f"K{row}"].alignment = WRAP
        _put(ws, f"L{row}", a.phase)
        _put(ws, f"M{row}", a.lines)
    last = FIRST_ROW + len(areas) - 1
    ws.auto_filter.ref = f"A4:M{last}"
    ws.freeze_panes = "D5"
    row = last + 2
    for tier in model.TIERS:
        _put(ws, f"E{row}", f"Areas handled by: {tier}")
        _put(ws, f"F{row}", f'=COUNTIF($F${FIRST_ROW}:$F${last},"{tier}")')
        row += 1
    _print_setup(ws)


HOURS_COLUMNS: Final = [
    Column("Work", 34),
    Column("Matrix areas", 13),
    Column("Phase", 7),
    Column("Volume per day", 11),
    Column("Unit", 13),
    Column("Minutes per unit today", 12),
    Column("Share of time removed", 12),
    Column("Hours per day today", 11),
    Column("Hours per day released", 11),
    Column("A$ per month, offshore", 13),
    Column("A$ per month, in Australia", 13),
]


def hours(wb: Workbook) -> None:
    ws = wb.create_sheet("Hours")
    _title(
        ws,
        "Hours released",
        "Share of time removed is net of the time people still spend reviewing.",
    )
    _style_header(ws, 4, HOURS_COLUMNS)
    units = {item.key: item.unit for item in model.INPUTS}
    last = FIRST_ROW + len(model.WORK) - 1
    for row, item in enumerate(model.WORK, start=FIRST_ROW):
        _put(ws, f"A{row}", item.label)
        _put(ws, f"B{row}", item.areas)
        _put(ws, f"C{row}", item.phase)
        _put(ws, f"D{row}", f"={item.driver}", "#,##0.0", colour=LINK_GREEN)
        _put(ws, f"E{row}", units[item.driver])
        _put(ws, f"F{row}", item.minutes, "#,##0.00", colour=INPUT_BLUE)
        _put(ws, f"G{row}", item.share, SHARE, colour=INPUT_BLUE)
        _put(ws, f"H{row}", f"=D{row}*F{row}/60", HOURS)
        _put(ws, f"I{row}", f"=H{row}*G{row}", HOURS)
        _put(ws, f"J{row}", f"=I{row}*working_days*offshore_hour", AUD)
        _put(ws, f"K{row}", f"=I{row}*working_days*onshore_hour", AUD)
    total = last + 1
    _put(ws, f"A{total}", "Total")
    for col, fmt in (("H", HOURS), ("I", HOURS), ("J", AUD), ("K", AUD)):
        _put(ws, f"{col}{total}", f"=SUM({col}{FIRST_ROW}:{col}{last})", fmt)
        ws[f"{col}{total}"].font = Font(name=FONT, size=10, bold=True)
    _name(wb, "hours_released", "Hours", f"I{total}")
    rows = [
        (
            "Hours released per day, in full-time people",
            f"=I{total}/shift_hours",
            HOURS,
            "people_released",
        ),
        (
            "Value of one back-office hour, offshore (A$)",
            "=backoffice_month_inr/(working_days*shift_hours)/aud_inr",
            "0.00",
            "offshore_hour",
        ),
        (
            "Value of one hour of the same work in Australia (A$)",
            "=onshore_award_hour*onshore_oncost",
            "0.00",
            "onshore_hour",
        ),
        *[
            (
                f"Phase {p} value per month at full benefit, offshore (A$)",
                f"=SUMIF($C${FIRST_ROW}:$C${last},{p},$J${FIRST_ROW}:$J${last})",
                AUD,
                f"phase{p}_value",
            )
            for p in (1, 2, 3)
        ],
    ]
    for row, (label, formula, fmt, name) in enumerate(rows, start=total + 2):
        _put(ws, f"A{row}", label)
        _put(ws, f"D{row}", formula, fmt)
        _name(wb, name, "Hours", f"D{row}")
    _print_setup(ws)


def build_cost(wb: Workbook) -> None:
    ws = wb.create_sheet("Build cost")
    _title(ws, "Build cost", "Eight months from discovery to the end of Phase 3.")
    columns = [
        Column("Line", 34),
        Column("People", 9),
        Column("₹ per person-month", 16),
        Column("Months", 9),
        Column("₹ total", 16),
        Column("A$ total", 14),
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
    _name(wb, "build_total_aud", "Build cost", "F7")
    _put(ws, "A9", "Build team, A$ per month")
    _put(ws, "F9", "=B5*C5/aud_inr", AUD)
    _name(wb, "build_team_month", "Build cost", "F9")
    _put(ws, "A10", "Back-office lead, A$ per month")
    _put(ws, "F10", "=B6*C6/aud_inr", AUD)
    _name(wb, "build_expert_month", "Build cost", "F10")
    _print_setup(ws)


CALL_ROWS: Final = (
    ("Booking emails, small model", "=bookings*message_ratio*working_days", "message", "small"),
    ("PODs, small model", "=deliveries*working_days", "pod", "small"),
    ("Compliance documents, small model", "=renewals*working_days", "document", "small"),
    ("Booking emails passed to the large model", "=B14*fallback_share", "message", "large"),
    ("PODs passed to the large model", "=B15*fallback_share", "pod", "large"),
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
    _style_header(
        ws,
        4,
        [
            Column("Line", 44),
            Column("A$ per month", 14),
            Column("₹ per month", 14),
            Column("Worked out as", 14),
            Column("", 10),
            Column("", 12),
            Column("", 13),
        ],
    )
    lines = (
        ("Application server", "=app_server_hour*server_hours", "hourly price × server hours"),
        ("Database", "=database_hour*server_hours", "hourly price × server hours"),
        ("Storage, backups and logs", "=storage_month", "fixed estimate"),
        ("Model calls", "=G22", "from the table below"),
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
    _put(ws, "A10", "Total once everything is live")
    _put(ws, "B10", "=SUM(B5:B9)", AUD)
    _put(ws, "C10", "=B10*aud_inr", INR)
    for ref in ("A10", "B10", "C10"):
        ws[ref].font = Font(name=FONT, size=10, bold=True)
    _name(wb, "run_total_aud", "Running cost", "B10")
    _name(wb, "support_month", "Running cost", "B9")
    _put(ws, "A11", "Servers and storage only")
    _put(ws, "B11", "=SUM(B5:B7)", AUD)
    _name(wb, "infra_month", "Running cost", "B11")
    _model_calls(wb, ws)
    _self_hosting(ws)
    _print_setup(ws)


def _model_calls(wb: Workbook, ws: Worksheet) -> None:
    _style_header(
        ws,
        13,
        [
            Column("Calls", 44),
            Column("Calls per month", 14),
            Column("Tokens in", 14),
            Column("Tokens out", 14),
            Column("Model", 10),
            Column("US$ per call", 12),
            Column("US$ per month", 13),
        ],
    )
    for row, (label, calls, kind, size) in enumerate(CALL_ROWS, start=14):
        _put(ws, f"A{row}", label)
        _put(ws, f"B{row}", calls, "#,##0")
        _put(ws, f"C{row}", f"={kind}_in", "#,##0", colour=LINK_GREEN)
        _put(ws, f"D{row}", f"={kind}_out", "#,##0", colour=LINK_GREEN)
        _put(ws, f"E{row}", size)
        ws[f"E{row}"].alignment = Alignment(horizontal="center", vertical="top")
        _put(ws, f"F{row}", f"=(C{row}*{size}_in+D{row}*{size}_out)/1000000", "0.00000")
        _put(ws, f"G{row}", f"=B{row}*F{row}", "#,##0.00")
    _put(ws, "A21", "Total, US$ per month")
    _put(ws, "G21", "=SUM(G14:G20)", "#,##0.00")
    _put(ws, "A22", "Total, A$ per month")
    _put(ws, "G22", "=G21*usd_aud", "#,##0.00")
    _put(ws, "A23", "Of which grows with volume, A$ per month")
    _put(ws, "G23", "=SUM(G14:G18)*usd_aud", "#,##0.00")
    _name(wb, "model_var_aud", "Running cost", "G23")
    _put(ws, "A24", "Of which fixed, A$ per month")
    _put(ws, "G24", "=SUM(G19:G20)*usd_aud", "#,##0.00")
    _name(wb, "model_fixed_aud", "Running cost", "G24")


def _self_hosting(ws: Worksheet) -> None:
    _style_header(
        ws,
        27,
        [
            Column("Option: run the small model on our own server", 44),
            Column("Server, A$ per month", 14),
            Column("Calls no longer bought, A$", 14),
            Column("Change in running cost, A$ per month", 14),
        ],
    )
    options = (
        ("CPU server, D8s v5", "cpu_model_server_hour"),
        ("GPU server, NC4as T4 v3", "gpu_model_server_hour"),
    )
    for row, (label, price) in enumerate(options, start=28):
        _put(ws, f"A{row}", label)
        _put(ws, f"B{row}", f"={price}*server_hours", AUD)
        _put(ws, f"C{row}", "=SUM(G14:G16)*usd_aud", AUD)
        _put(ws, f"D{row}", f"=B{row}-C{row}", AUD)


FLOW_COLUMNS: Final = [
    Column("Month", 7),
    Column("Build team", 11),
    Column("Back-office lead", 11),
    Column("Servers", 10),
    Column("Model calls, volume", 10),
    Column("Model calls, fixed", 10),
    Column("Support", 10),
    Column("Total cost", 11),
    Column("Phase 1 benefit", 11),
    Column("Phase 2 benefit", 11),
    Column("Phase 3 benefit", 11),
    Column("Total benefit", 11),
    Column("Net", 11),
    Column("Cumulative", 12),
]


def _flow_row(r: int, first: bool) -> list[tuple[str, str]]:
    m = f"$A{r}"
    share = "IF({m}<live_phase{p},0,IF({m}=live_phase{p},first_month_share,1))*phase{p}_value"
    return [
        ("A", "1" if first else f"=A{r - 1}+1"),
        ("B", f"=IF({m}<=build_months,build_team_month,0)"),
        ("C", f"=IF({m}<=build_months,build_expert_month,0)"),
        ("D", f"=IF({m}>=infra_from,infra_month,0)"),
        ("E", f"=IF({m}>=live_phase1,model_var_aud,0)"),
        ("F", f"=IF({m}>=live_phase1,model_fixed_aud,0)"),
        ("G", f"=IF({m}>build_months,support_month,0)"),
        ("H", f"=SUM(B{r}:G{r})"),
        *[(col, "=" + share.format(m=m, p=p)) for col, p in (("I", 1), ("J", 2), ("K", 3))],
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
    _put(ws, f"A{last + 2}", "Payback month")
    _put(ws, f"D{last + 2}", _first_month_paid_back("N", FIRST_ROW, last), "0")
    _name(wb, "payback_month", "Cash flow", f"D{last + 2}")
    _put(ws, f"A{last + 3}", "Net after 24 months (A$)")
    _put(ws, f"D{last + 3}", f"=N{last}", AUD)
    _name(wb, "net_24", "Cash flow", f"D{last + 3}")
    ws.freeze_panes = "B5"
    _print_setup(ws)


SCENARIO_COLUMNS: Final = [
    Column("Scenario", 40),
    Column("Volumes ×", 10),
    Column("Time saved ×", 10),
    Column("Value of an hour ×", 10),
    Column("Running costs ×", 10),
    Column("Build cost ×", 10),
    Column("Work done in Australia (1 = yes)", 12),
    Column("Benefit ×", 10),
    Column("Payback month", 11),
    Column("Net after 24 months (A$)", 14),
]
GRID_TOP: Final = 16


def scenarios(wb: Workbook) -> None:
    ws = wb.create_sheet("Scenarios")
    _title(
        ws,
        "Scenarios",
        "Each row reruns the base cash flow with the multipliers shown. Edit the blue cells.",
    )
    _style_header(ws, 4, SCENARIO_COLUMNS)
    for i, s in enumerate(model.SCENARIOS):
        r = FIRST_ROW + i
        _put(ws, f"A{r}", s.name)
        for col, value in zip(
            "BCDEFG", (s.volume, s.share, s.rate, s.run, s.build, int(s.onshore)), strict=True
        ):
            _put(ws, f"{col}{r}", value, "0" if col == "G" else "0.00", colour=INPUT_BLUE)
        _put(ws, f"H{r}", f"=B{r}*C{r}*IF(G{r}=1,onshore_hour/offshore_hour,D{r})", "0.00")
        _grid_column(ws, i, r)
    _put(ws, f"A{GRID_TOP - 2}", "Cumulative net by month (A$), one column per scenario")
    ws[f"A{GRID_TOP - 2}"].font = Font(name=FONT, size=10, bold=True)
    grid_head = [Column("Month", SCENARIO_COLUMNS[0].width)] + [
        Column(s.name, SCENARIO_COLUMNS[1 + i].width) for i, s in enumerate(model.SCENARIOS)
    ]
    _style_header(ws, GRID_TOP - 1, grid_head)
    _print_setup(ws)


def _grid_column(ws: Worksheet, i: int, r: int) -> None:
    col = get_column_letter(2 + i)
    f = "'Cash flow'!"
    for m in range(MONTHS):
        g = GRID_TOP + m
        flow = FIRST_ROW + m
        prev = "" if m == 0 else f"{col}{g - 1}+"
        cost = (
            f"$F${r}*{f}B{flow}+{f}C{flow}+$F${r}*$E${r}*{f}G{flow}"
            f"+$E${r}*{f}D{flow}+$B${r}*{f}E{flow}+{f}F{flow}"
        )
        _put(ws, f"A{g}", m + 1, "0")
        _put(ws, f"{col}{g}", f"={prev}$H${r}*{f}L{flow}-({cost})", AUD)
    top, bottom = GRID_TOP, GRID_TOP + MONTHS - 1
    _put(ws, f"I{r}", _first_month_paid_back(col, top, bottom), "0")
    _put(ws, f"J{r}", f"={col}{bottom}", AUD)


def upside(wb: Workbook) -> None:
    ws = wb.create_sheet("Upside, not counted")
    _title(
        ws,
        "Upside, not counted in the payback",
        "Every input here is an assumption until Phase 0 "
        "measures it from three months of runs and invoices.",
    )
    _style_header(
        ws, 4, [Column("Line", 34), Column("A$ per month", 14), Column("Worked out as", 90)]
    )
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
    _print_setup(ws)


def write(path: Path) -> None:
    wb = Workbook()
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
    for i, (name, payback, net) in enumerate(model.scenario_results(v)):
        r = FIRST_ROW + i
        problems.append(_close(f"{name}, payback", sheet[f"I{r}"].value, float(payback or 0)))
        problems.append(_close(f"{name}, net", sheet[f"J{r}"].value, net))
    errors = [
        f"{ws.title}!{cell.coordinate}: {cell.value}"
        for ws in wb.worksheets
        for row in ws.iter_rows()
        for cell in row
        if isinstance(cell.value, str) and cell.value.startswith("#")
    ]
    return [p for p in problems if p] + errors
