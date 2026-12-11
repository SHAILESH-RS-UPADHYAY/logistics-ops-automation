"""Figures for the report and the deck, drawn as SVG from the same data as the cost model.

Colours: one blue ramp for the three phases (one hue, steps far enough apart to tell apart
in greyscale, light end above 2:1 on white), grey for everything else. Text never takes a
data colour, except a label set inside a filled chip.
"""

from __future__ import annotations

import html
import math
from itertools import groupby
from typing import TYPE_CHECKING, Final, NamedTuple

import model

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

INK: Final = "#1c2430"
INK_2: Final = "#566170"
GRID: Final = "#e3e7ec"
AXIS: Final = "#b8c0ca"
WASH: Final = "#f1f3f6"
SURFACE: Final = "#ffffff"
PHASE: Final = {0: "#a3adb8", 1: "#104880", 2: "#3f78bb", 3: "#8db6e2"}
ON_PHASE: Final = {0: INK, 1: "#fcfcfc", 2: "#fcfcfc", 3: "#10233a"}
MINUS: Final = "−"

STYLE: Final = f"""<style>
svg.viz text {{ font-family: 'IBM Plex Sans', sans-serif; font-size: 12px; fill: {INK}; }}
svg.viz .v-s {{ fill: {INK_2}; }}
svg.viz .v-b {{ font-weight: 600; }}
svg.viz .v-end {{ text-anchor: end; }}
svg.viz .v-mid {{ text-anchor: middle; }}
svg.viz .v-sm {{ font-size: 10.5px; }}
svg.viz .v-grid {{ stroke: {GRID}; stroke-width: 1; fill: none; }}
svg.viz .v-axis {{ stroke: {AXIS}; stroke-width: 1; fill: none; }}
</style>"""


def text(x: float, y: float, value: str, attrs: str = "") -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" {attrs}>{html.escape(value)}</text>'


def rect(x: float, y: float, w: float, h: float, attrs: str) -> str:
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" {attrs}/>'


def line(x1: float, y1: float, x2: float, y2: float, attrs: str) -> str:
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" {attrs}/>'


def svg(width: float, height: float, title: str, parts: Iterable[str]) -> str:
    return (
        f'<svg class="viz" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label="{html.escape(title)}"><title>{html.escape(title)}</title>'
        + STYLE
        + "".join(parts)
        + "</svg>"
    )


def bar_right(x: float, y: float, length: float, height: float, fill: str) -> str:
    """Horizontal bar, square at the baseline, 4px round at the data end."""
    r = min(4.0, length / 2, height / 2)
    end = x + length
    d = (
        f"M{x:.1f},{y:.1f} H{end - r:.1f} Q{end:.1f},{y:.1f} {end:.1f},{y + r:.1f} "
        f"V{y + height - r:.1f} Q{end:.1f},{y + height:.1f} {end - r:.1f},{y + height:.1f} "
        f"H{x:.1f} Z"
    )
    return f'<path d="{d}" fill="{fill}"/>'


def phase_legend(x: float, y: float, phases: Iterable[int] = (1, 2, 3)) -> list[str]:
    parts = []
    for p in phases:
        parts.append(rect(x, y - 10, 12, 12, f'rx="3" fill="{PHASE[p]}"'))
        parts.append(text(x + 18, y, f"Phase {p}"))
        x += 82
    return parts


def money(value: float) -> str:
    sign = MINUS if value < 0 else ""
    return f"{sign}A${abs(value):,.0f}"


def id_ranges(ids: list[str]) -> str:
    """B1 B2 B3 O3 -> 'B1 to B3, O3'. Keeps the order the areas come in."""
    out = []
    for letter, group in groupby(ids, key=lambda i: i[0]):
        numbers = [int(i[1:]) for i in group]
        start = prev = numbers[0]
        for n in [*numbers[1:], None]:
            if n is not None and n == prev + 1:
                prev = n
                continue
            span = prev - start
            # Three or more in a row read better as a range.
            if span >= 2:
                out.append(f"{letter}{start} to {letter}{prev}")
            else:
                out.extend(f"{letter}{k}" for k in range(start, prev + 1))
            if n is not None:
                start = prev = n
    return ", ".join(out)


# Figure: where the 30 areas sit on value and ease


def opportunity_grid() -> str:
    areas = model.load_matrix()
    eases, values = [2, 3, 4, 5], [5, 4, 3]
    width, left, top, cell_w, cell_h = 680, 64, 40, 150, 104
    height = top + cell_h * len(values) + 48
    parts = phase_legend(left, 20)
    parts.append(text(width - 6, 20, "Number in a cell: score, value × ease", 'class="v-s v-end"'))
    for r, value in enumerate(values):
        for c, ease in enumerate(eases):
            x, y = left + c * cell_w, top + r * cell_h
            parts.append(rect(x, y, cell_w, cell_h, 'class="v-grid"'))
            inside = sorted(
                (a for a in areas if a.value == value and a.ease == ease),
                key=lambda a: (a.phase, a.id),
            )
            if inside:
                parts.append(text(x + 8, y + 16, str(value * ease), 'class="v-s v-sm"'))
            for k, area in enumerate(inside):
                chip_x, chip_y = x + 8 + (k % 3) * 46, y + 24 + (k // 3) * 26
                parts.append(rect(chip_x, chip_y, 40, 20, f'rx="4" fill="{PHASE[area.phase]}"'))
                parts.append(
                    text(
                        chip_x + 20,
                        chip_y + 14.5,
                        area.id,
                        f'class="v-mid v-b" style="fill:{ON_PHASE[area.phase]}"',
                    )
                )
    bottom = top + cell_h * len(values)
    for c, ease in enumerate(eases):
        parts.append(text(left + c * cell_w + cell_w / 2, bottom + 18, str(ease), 'class="v-mid"'))
    parts.append(
        text(left + cell_w * 2, bottom + 40, "Ease, from 2 (hard) to 5 (easy)", 'class="v-mid v-s"')
    )
    for r, value in enumerate(values):
        parts.append(
            text(left - 12, top + r * cell_h + cell_h / 2 + 4, str(value), 'class="v-end"')
        )
    mid_y = top + cell_h * len(values) / 2
    parts.append(
        f'<text class="v-mid v-s" transform="translate(20,{mid_y:.1f}) rotate(-90)">'
        "Value, from 3 to 5</text>"
    )
    return svg(width, height, "Thirty areas placed by value and ease, coloured by phase", parts)


# Figure: hours released per working day, by work item


def hours_bars() -> str:
    v = model.base_values()
    items = sorted(model.WORK, key=lambda w: model.hours_released(w, v), reverse=True)
    width, label_w, right, top, row_h, bar_h = 680, 214, 44, 44, 17, 11
    top_value = math.ceil(max(model.hours_released(w, v) for w in items) / 5) * 5
    scale = (width - label_w - right) / top_value
    height = top + row_h * len(items) + 44
    parts = phase_legend(label_w, 18)
    plot_bottom = top + row_h * len(items)
    for tick in range(0, top_value + 1, 5):
        x = label_w + tick * scale
        parts.append(line(x, top - 6, x, plot_bottom, 'class="v-grid"'))
        parts.append(text(x, plot_bottom + 16, str(tick), 'class="v-mid v-s"'))
    parts.append(
        text(
            label_w + (width - label_w - right) / 2,
            plot_bottom + 36,
            "Hours a working day",
            'class="v-mid v-s"',
        )
    )
    for i, item in enumerate(items):
        y = top + i * row_h + (row_h - bar_h) / 2
        hours = model.hours_released(item, v)
        parts.append(text(label_w - 10, y + bar_h - 2, item.label, 'class="v-end"'))
        parts.append(bar_right(label_w, y, hours * scale, bar_h, PHASE[item.phase]))
        parts.append(text(label_w + hours * scale + 6, y + bar_h - 2, model.one_decimal(hours)))
    parts.append(line(label_w, top - 6, label_w, plot_bottom, 'class="v-axis"'))
    return svg(width, height, "Hours released per working day by work item", parts)


# Figure: cumulative cash position over 24 months


def cash_flow_chart() -> str:
    v = model.base_values()
    base = [m.cumulative for m in model.cash_flow(v)]
    what_ifs = [s for s in model.SCENARIOS if s.group == model.ONE_INPUT]
    runs = [[m.cumulative for m in model.cash_flow(*model.apply(s, v))] for s in what_ifs]
    low = [min(run[i] for run in runs) for i in range(len(base))]
    high = [max(run[i] for run in runs) for i in range(len(base))]
    both = next(s for s in model.SCENARIOS if s.key == "both")
    worst = [m.cumulative for m in model.cash_flow(*model.apply(both, v))]
    width, height, left, right, top, bottom = 680, 330, 64, 104, 20, 44
    step = 20_000
    y_min = math.floor(min(worst) / step) * step
    y_max = math.ceil(max(base) / step) * step
    plot_w, plot_h = width - left - right, height - top - bottom
    months = len(base)

    def px(month: float) -> float:
        return left + (month - 0.5) / months * plot_w

    def py(amount: float) -> float:
        return top + (y_max - amount) / (y_max - y_min) * plot_h

    build_end = v["build_months"]
    parts = [rect(px(0.5), top, px(build_end + 0.5) - px(0.5), plot_h, f'fill="{WASH}"')]
    parts.append(text(px(0.5) + 8, top + 16, f"Build, months 1 to {build_end:.0f}", 'class="v-s"'))
    for amount in range(y_min, y_max + 1, step):
        y = py(amount)
        parts.append(
            line(left, y, left + plot_w, y, 'class="v-axis"' if amount == 0 else 'class="v-grid"')
        )
        label = "0" if amount == 0 else f"{MINUS if amount < 0 else ''}{abs(amount) // 1000}K"
        parts.append(text(left - 8, y + 4, label, 'class="v-end v-s"'))
    parts.append(
        f'<text class="v-mid v-s" transform="translate(16,{top + plot_h / 2:.1f}) rotate(-90)">'
        "A$, cumulative</text>"
    )
    parts += [
        text(px(m), top + plot_h + 18, str(m), 'class="v-mid v-s"') for m in range(3, months + 1, 3)
    ]
    parts.append(text(left + plot_w / 2, top + plot_h + 38, "Month", 'class="v-mid v-s"'))
    band = [f"{px(i + 1):.1f},{py(h):.1f}" for i, h in enumerate(high)]
    band += [f"{px(i + 1):.1f},{py(lo):.1f}" for i, lo in reversed(list(enumerate(low)))]
    parts.append(f'<polygon points="{" ".join(band)}" fill="{PHASE[1]}" fill-opacity="0.12"/>')
    for run, dashes in ((worst, ' stroke-dasharray="5 4" stroke-width="1.4"'), (base, "")):
        path = " ".join(
            f"{'M' if i == 0 else 'L'}{px(i + 1):.1f},{py(c):.1f}" for i, c in enumerate(run)
        )
        parts.append(
            f'<path d="{path}" fill="none" stroke="{PHASE[1]}" stroke-width="2" '
            f'stroke-linejoin="round" stroke-linecap="round"{dashes}/>'
        )
    deepest = min(range(months), key=lambda i: base[i])
    paid = next(i for i, c in enumerate(base) if c >= 0)
    parts += [
        f'<circle cx="{px(i + 1):.1f}" cy="{py(base[i]):.1f}" r="4" fill="{PHASE[1]}" '
        f'stroke="{SURFACE}" stroke-width="2"/>'
        for i in (deepest, paid, months - 1)
    ]
    # The what-if lines pass under the lowest point, so its label sits in the clear corner above.
    parts.append(
        text(
            px(0.5) + 8,
            top + 32,
            f"Lowest point {money(base[deepest])}, month {deepest + 1}",
            'class="v-s"',
        )
    )
    parts.append(
        text(
            px(paid + 1) - 10,
            py(base[paid]) - 12,
            f"Paid back in month {paid + 1}",
            'class="v-end v-b"',
        )
    )
    parts.append(text(px(months) + 10, py(base[-1]) + 4, money(base[-1]), 'class="v-b"'))
    band_mid = py((low[-1] + high[-1]) / 2)
    parts.append(text(px(months) + 10, band_mid - 2, "Range when one", 'class="v-s"'))
    parts.append(text(px(months) + 10, band_mid + 13, "input moves", 'class="v-s"'))
    parts.append(text(px(months) + 10, py(worst[-1]) - 4, "Volumes and time", 'class="v-s"'))
    parts.append(text(px(months) + 10, py(worst[-1]) + 11, "saved both lower", 'class="v-s"'))
    return svg(
        width, height, "Cumulative cash position over 24 months, base case and what-ifs", parts
    )


# Figure: the roadmap by week


ROADMAP: Final = (
    # Each row: the phase, its name, build weeks, shadow-run weeks, the week it goes live.
    (0, "Discovery and time study", (1, 2), None, None),
    (1, "Intake, PODs, cold chain", (3, 11), (12, 13), 14),
    (2, "Runs, drivers, invoices", (14, 20), (21, 22), 23),
    (3, "Planning and reporting", (23, 33), (34, 35), 36),
)
CHART_WEEKS: Final = 40


def roadmap() -> str:
    areas = model.load_matrix()
    v = model.base_values()
    width, label_w, right, top, row_h = 680, 176, 16, 40, 62
    height = top + row_h * len(ROADMAP) + 40
    scale = (width - label_w - right) / CHART_WEEKS

    def wx(week: float) -> float:
        return label_w + week * scale

    parts = [rect(label_w, 6, 22, 12, f'rx="3" fill="{INK_2}"'), text(label_w + 28, 16, "Build")]
    parts += [
        rect(
            label_w + 84.75,
            6.75,
            20.5,
            10.5,
            f'rx="3" fill="{SURFACE}" stroke="{INK_2}" stroke-width="1.5"',
        ),
        text(label_w + 112, 16, "Shadow run beside the current process"),
        line(label_w + 368, 12, label_w + 392, 12, f'stroke="{INK_2}" stroke-width="2"'),
        text(label_w + 398, 16, "Live"),
    ]
    plot_bottom = top + row_h * len(ROADMAP)
    for week in range(0, CHART_WEEKS + 1, 4):
        parts.append(line(wx(week), top - 4, wx(week), plot_bottom, 'class="v-grid"'))
        parts.append(text(wx(week), plot_bottom + 16, str(week), 'class="v-mid v-s"'))
    parts.append(text(wx(CHART_WEEKS / 2), plot_bottom + 34, "Week", 'class="v-mid v-s"'))
    for i, (phase, name, build, shadow, live) in enumerate(ROADMAP):
        y = top + i * row_h + 10
        colour = PHASE[phase]
        ids = [a.id for a in areas if a.phase == phase]
        parts.append(text(8, y + 11, f"Phase {phase}", 'class="v-b"'))
        parts.append(text(8, y + 27, name, 'class="v-s"'))
        parts.append(
            rect(
                wx(build[0] - 1),
                y,
                (build[1] - build[0] + 1) * scale,
                16,
                f'rx="3" fill="{colour}"',
            )
        )
        if shadow:
            parts.append(
                rect(
                    wx(shadow[0] - 1) + 1.75,
                    y + 0.75,
                    (shadow[1] - shadow[0] + 1) * scale - 2.5,
                    14.5,
                    f'rx="3" fill="{SURFACE}" stroke="{colour}" stroke-width="1.5"',
                )
            )
        if live:
            parts.append(
                line(
                    wx(live - 1),
                    y + 8,
                    wx(CHART_WEEKS),
                    y + 8,
                    f'stroke="{colour}" stroke-width="2"',
                )
            )
            parts.append(
                f'<circle cx="{wx(live - 1):.1f}" cy="{y + 8:.1f}" r="4" fill="{colour}" '
                f'stroke="{SURFACE}" stroke-width="2"/>'
            )
            month = (live - 1) * 12 // 52 + 1
            if month != v[f"live_phase{phase}"]:
                raise ValueError(f"Phase {phase}: roadmap says month {month}, cost model disagrees")
            note = f"{len(ids)} areas: {id_ranges(ids)}. Live from week {live} (month {month})"
            if phase == model.LAST_PHASE:
                note += f". Go-ahead decided at week {build[0] - 1}"
        else:
            note = "Access, samples and the time study. No shadow run"
        parts.append(text(wx(0), y + 34, note, 'class="v-s v-sm"'))
    return svg(width, height, "Roadmap: Phase 0 and three build phases over 35 weeks", parts)


# Figure: the architecture, one layer per row


class Box(NamedTuple):
    x: float
    y: float
    w: float
    h: float


def box(b: Box, lines: list[str], *, title: bool = True) -> list[str]:
    """A grey box with its lines of text; the first line is bold when it is a title."""
    parts = [rect(b.x, b.y, b.w, b.h, f'rx="4" fill="{WASH}"')]
    for i, words in enumerate(lines):
        attrs = 'class="v-b v-sm"' if title and i == 0 else 'class="v-sm"'
        parts.append(text(b.x + 8, b.y + 16 + i * 14, words, attrs))
    return parts


def arrow_down(x: float, y1: float, y2: float) -> str:
    return (
        f'<path d="M{x:.1f},{y1:.1f} V{y2 - 5:.1f} M{x - 4:.1f},{y2 - 7:.1f} L{x:.1f},{y2:.1f} '
        f'L{x + 4:.1f},{y2 - 7:.1f}" fill="none" stroke="{INK_2}" stroke-width="1.2"/>'
    )


def row_of_boxes(b: Box, cells: list[list[str]], *, title: bool = True) -> list[str]:
    gap = 6
    w = (b.w - gap * (len(cells) - 1)) / len(cells)
    parts = []
    for i, lines in enumerate(cells):
        parts += box(Box(b.x + i * (w + gap), b.y, w, b.h), lines, title=title)
    return parts


def architecture() -> str:
    counts = {tier: sum(a.tier == tier for a in model.load_matrix()) for tier in model.TIERS}
    width, x0 = 680, 96
    full = width - x0
    rows = [
        ("Sources", 0, 44),
        ("Adapters", 62, 44),
        ("Store and run", 124, 58),
        ("Decide", 200, 86),
        ("People", 304, 44),
        ("Out", 366, 58),
    ]
    parts = [text(0, y + 17, name, 'class="v-b"') for name, y, _ in rows]
    parts += row_of_boxes(
        Box(x0, 0, full, 44),
        [
            ["Bookings", "inbox"],
            ["TMS"],
            ["Telematics,", "reefer units"],
            ["Drivers'", "phones, SMS"],
            ["POD photos", "and scans"],
            ["Rate cards,", "invoices"],
            ["Licences,", "certificates"],
            ["Rosters,", "registers"],
        ],
        title=False,
    )
    parts += box(
        Box(x0, 62, full, 44),
        [
            "Adapters in Python, one for each source",
            "Pull or receive the data, keep the raw copy, drop duplicates by content hash,"
            " retry with backoff on a timeout",
        ],
    )
    parts += row_of_boxes(
        Box(x0, 124, full, 58),
        [
            [
                "PostgreSQL with PostGIS",
                "Bookings, runs, stops, readings,",
                "PODs, invoices, the audit log",
            ],
            ["File store (Azure Blob)", "Emails, POD images and", "documents as they arrived"],
            ["Job runner (DBOS)", "Schedules, retries and a", "dead-letter queue, same database"],
        ],
    )
    parts += row_of_boxes(
        Box(x0, 200, full, 86),
        [
            [
                "Rules in Python",
                f"{counts['rule']} areas: limits, dates,",
                "matching, sequences,",
                "reconciliation",
            ],
            [
                "Solvers",
                f"{counts['solver']} areas: OR-Tools for",
                "allocation, VROOM with",
                "OSRM for routes",
            ],
            [
                "Model gateway (LiteLLM)",
                f"{counts['small model'] + counts['large model']} areas: small model,",
                "large one when a check",
                "fails. The hosted API is",
                "outside the tenancy",
            ],
            [
                "Agent pilot (Phase 3)",
                "Reads records through",
                "read-only MCP tools and",
                "writes up an exception",
            ],
        ],
    )
    people_w = full * 0.7
    parts += box(
        Box(x0, 304, people_w, 44),
        [
            "Review queue on the operations screen",
            "Failed checks, rule exceptions, failed jobs: a person approves, corrects or rejects",
        ],
    )
    side = x0 + people_w + 14
    parts.append(text(side + 14, 320, "Straight through", 'class="v-s v-sm"'))
    parts.append(text(side + 14, 334, "when every check", 'class="v-s v-sm"'))
    parts.append(text(side + 14, 348, "passes", 'class="v-s v-sm"'))
    parts.append(arrow_down(side + 4, 288, 364))
    parts += row_of_boxes(
        Box(x0, 366, full, 58),
        [
            ["Run sheets", "and messages", "to drivers"],
            ["Alerts by", "email, Teams", "or SMS"],
            ["Temperature", "records for", "customers"],
            ["Invoice", "checks for", "accounts"],
            ["Bookings", "created in", "the TMS"],
            ["Dashboards", "and weekly", "pack (Metabase)"],
        ],
        title=False,
    )
    centre = x0 + full / 2
    parts += [
        arrow_down(centre, 45, 61),
        arrow_down(centre, 107, 123),
        arrow_down(centre, 183, 199),
    ]
    parts += [arrow_down(x0 + people_w / 2, 287, 303), arrow_down(x0 + people_w / 2, 349, 365)]
    return svg(width, 426, "Architecture: sources, adapters, store, decide, people, outputs", parts)


def write_all(folder: Path) -> dict[str, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    figures = {
        "opportunity-grid": opportunity_grid(),
        "hours-released": hours_bars(),
        "cash-flow": cash_flow_chart(),
        "roadmap": roadmap(),
        "architecture": architecture(),
    }
    paths = {}
    for name, body in figures.items():
        path = folder / f"{name}.svg"
        path.write_text(body, encoding="utf-8")
        paths[name] = path
    return paths
