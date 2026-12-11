"""The presentation, built with native PowerPoint shapes, tables and charts from the cost model.

Every number on a slide comes from model.figures() or the matrix, so the deck cannot drift from
the report and the workbook. PowerPoint itself embeds the fonts and exports the PDF (office.ps1).
"""

from __future__ import annotations

from datetime import UTC, datetime
from itertools import groupby
from typing import TYPE_CHECKING, Any, Final

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import (
    XL_CHART_TYPE,
    XL_LABEL_POSITION,
    XL_LEGEND_POSITION,
    XL_TICK_LABEL_POSITION,
)
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

import charts
import model
import report

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

SANS: Final = "IBM Plex Sans"
SERIF: Final = "IBM Plex Serif"
SEMI: Final = "IBM Plex Sans SemiBold"
WIDTH: Final = 13.333
HEIGHT: Final = 7.5
LEFT: Final = 0.6
FULL: Final = WIDTH - 2 * LEFT
TOP: Final = 1.8
NO_GRID_STYLE: Final = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"

Para = str | list[tuple[str, bool]]


def rgb(colour: str) -> RGBColor:
    value: RGBColor = RGBColor.from_string(colour.lstrip("#").upper())
    return value


INK: Final = rgb(charts.INK)
INK_2: Final = rgb(charts.INK_2)
GRID: Final = rgb(charts.GRID)
WASH: Final = rgb(charts.WASH)
PAPER: Final = rgb("#fcfcfc")
PHASE: Final = {p: rgb(c) for p, c in charts.PHASE.items()}
ON_PHASE: Final = {p: rgb(c) for p, c in charts.ON_PHASE.items()}


# The what-ifs shown on the payback slide, with labels short enough for one line each.
WHAT_IF_LABELS: Final = {
    "base": "Base case",
    "share": "Time saved 25% lower",
    "both": "Volumes and time saved lower",
    "late": "Two months late",
    "lag": "Released hours used three months late",
    "two_phases": "Stop after Phase 2",
    "onshore": "At Australian award rates",
}


class Deck:
    def __init__(self) -> None:
        self.prs = Presentation()
        self.prs.slide_width = Inches(WIDTH)
        self.prs.slide_height = Inches(HEIGHT)
        # The default template names Calibri as its theme font; anything left unstyled would use it.
        theme = self.prs.slide_master.part.part_related_by(RT.THEME)
        theme._blob = theme.blob.replace(b'typeface="Calibri"', f'typeface="{SANS}"'.encode())
        self.v = model.base_values()
        self.f = model.figures(self.v) | report.poc_figures(self.v)
        self.areas = model.load_matrix()

    # Building blocks

    def text(  # noqa: PLR0913
        self,
        slide: Any,
        box: tuple[float, float, float, float],
        paras: list[Para],
        *,
        size: float = 14,
        font: str = SANS,
        colour: RGBColor = INK,
        align: Any = PP_ALIGN.LEFT,
        anchor: Any = MSO_ANCHOR.TOP,
        after: float = 6,
    ) -> Any:
        shape = slide.shapes.add_textbox(*(Inches(n) for n in box))
        frame = shape.text_frame
        frame.word_wrap = True
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        frame.vertical_anchor = anchor
        fill_frame(frame, paras, size=size, font=font, colour=colour, align=align, after=after)
        return shape

    def block(  # noqa: PLR0913
        self,
        slide: Any,
        box: tuple[float, float, float, float],
        paras: list[Para],
        *,
        fill: RGBColor = WASH,
        colour: RGBColor = INK,
        size: float = 12,
        align: Any = PP_ALIGN.LEFT,
    ) -> Any:
        """A filled, slightly rounded box with text in it."""
        shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, *(Inches(n) for n in box))
        shape.adjustments[0] = min(0.06 / min(box[2], box[3]), 0.5)
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
        shape.line.fill.background()
        shape.shadow.inherit = False
        frame = shape.text_frame
        frame.word_wrap = True
        frame.margin_left = frame.margin_right = Inches(0.1)
        frame.margin_top = frame.margin_bottom = Inches(0.05)
        frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        fill_frame(frame, paras, size=size, font=SANS, colour=colour, align=align, after=2)
        return shape

    def chip(self, slide: Any, x: float, y: float, area_id: str, phase: int) -> None:
        self.block(
            slide,
            (x, y, 0.56, 0.3),
            [[(area_id, True)]],
            fill=PHASE[phase],
            colour=ON_PHASE[phase],
            size=11,
            align=PP_ALIGN.CENTER,
        ).text_frame.margin_left = 0

    def legend(self, slide: Any, x: float, y: float, phases: tuple[int, ...] = (1, 2, 3)) -> None:
        for i, phase in enumerate(phases):
            self.block(slide, (x + i * 1.2, y + 0.03, 0.2, 0.2), [""], fill=PHASE[phase])
            self.text(slide, (x + i * 1.2 + 0.28, y, 0.9, 0.26), [f"Phase {phase}"], size=11)

    def arrow(self, slide: Any, start: tuple[float, float], end: tuple[float, float]) -> None:
        line = slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT, *(Inches(n) for n in (*start, *end))
        )
        line.shadow.inherit = False
        line.line.color.rgb = INK_2
        line.line.width = Pt(1)
        ln = line.line._get_or_add_ln()
        etree.SubElement(ln, qn("a:tailEnd"), type="triangle", w="med", len="med")

    def table(  # noqa: PLR0913
        self,
        slide: Any,
        box: tuple[float, float, float],
        widths: tuple[float, ...],
        header: tuple[str, ...],
        rows: Sequence[tuple[str, ...]],
        *,
        size: float = 12,
        numeric: tuple[int, ...] = (),
        row_height: float = 0.34,
        bold_last: bool = False,
        wide_header: bool = False,
    ) -> None:
        x, y, w = box
        shape = slide.shapes.add_table(
            len(rows) + 1,
            len(header),
            Inches(x),
            Inches(y),
            Inches(w),
            Inches(row_height * (len(rows) + 1)),
        )
        table = shape.table
        shape._element.graphic.graphicData.tbl[0][-1].text = NO_GRID_STYLE
        table.first_row = table.horz_banding = False
        if wide_header:
            table.cell(0, 0).merge(table.cell(0, len(header) - 1))
        scale = w / sum(widths)
        for i, width in enumerate(widths):
            table.columns[i].width = Inches(width * scale)
        for r, cells in enumerate([header, *rows]):
            table.rows[r].height = Inches(row_height)
            for c, value in enumerate(cells):
                cell = table.cell(r, c)
                border = etree.Element(qn("a:lnB"), w="6350")
                fill = etree.SubElement(border, qn("a:solidFill"))
                etree.SubElement(fill, qn("a:srgbClr"), val=str(GRID))
                cell._tc.get_or_add_tcPr().insert(0, border)
                cell.margin_left = 0 if c == 0 else Inches(0.08)
                cell.margin_right = Inches(0.08)
                cell.margin_top = cell.margin_bottom = Inches(0.04)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                bold = r == 0 or (bold_last and r == len(rows))
                fill_frame(
                    cell.text_frame,
                    [[(value, bold)]],
                    size=size,
                    font=SANS,
                    colour=INK_2 if r == 0 else INK,
                    align=PP_ALIGN.RIGHT if c in numeric else PP_ALIGN.LEFT,
                    after=0,
                )

    def slide(self, title: str, notes: str, source: str = "") -> Any:
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[5])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = PAPER
        head = slide.shapes.title
        head.left, head.top, head.width, head.height = (Inches(n) for n in (LEFT, 0.45, FULL, 1.15))
        frame = head.text_frame
        frame.word_wrap = True
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        frame.vertical_anchor = MSO_ANCHOR.TOP
        fill_frame(frame, [title], size=26, font=SEMI, colour=INK, align=PP_ALIGN.LEFT, after=0)
        number = len(self.prs.slides)
        if source:
            self.text(slide, (LEFT, 6.92, FULL - 0.8, 0.4), [source], size=10, colour=INK_2)
        self.text(
            slide,
            (WIDTH - LEFT - 0.6, 6.92, 0.6, 0.3),
            [str(number)],
            size=10,
            colour=INK_2,
            align=PP_ALIGN.RIGHT,
        )
        slide.notes_slide.notes_text_frame.text = notes
        return slide

    def chart(
        self,
        slide: Any,
        kind: Any,
        box: tuple[float, float, float, float],
        data: CategoryChartData,
        *,
        size: float = 11,
    ) -> Any:
        chart = slide.shapes.add_chart(kind, *(Inches(n) for n in box), data).chart
        chart.font.name = SANS
        chart.font.size = Pt(size)
        chart.font.color.rgb = INK
        chart.has_legend = False
        chart.has_title = False
        for axis in (chart.category_axis, chart.value_axis):
            axis.format.line.color.rgb = rgb(charts.AXIS)
            axis.tick_labels.font.size = Pt(size)
        chart.category_axis.has_major_gridlines = False
        chart.value_axis.major_gridlines.format.line.color.rgb = GRID
        return chart

    # Slides

    def cover(self) -> None:
        meta, _ = report.split_front_matter(report.SOURCE.read_text(encoding="utf-8"))
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[5])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = PAPER
        head = slide.shapes.title
        head.left, head.top, head.width, head.height = (Inches(n) for n in (LEFT, 2.0, 7.4, 2.0))
        frame = head.text_frame
        frame.word_wrap = True
        frame.margin_left = frame.margin_top = 0
        frame.vertical_anchor = MSO_ANCHOR.BOTTOM
        fill_frame(
            frame, [meta["title"]], size=36, font=SEMI, colour=INK, align=PP_ALIGN.LEFT, after=0
        )
        self.text(
            slide, (LEFT, 4.2, 7.4, 0.8), [meta["subtitle"]], size=18, font=SERIF, colour=INK_2
        )
        self.text(
            slide,
            (LEFT, 6.1, 7.4, 0.9),
            [
                "Prepared for SLIC (Saileela Infotech Consultancy), Surat",
                f"{meta['prepared_by']}, {meta['date']}",
            ],
            size=12,
            colour=INK_2,
            after=2,
        )
        # The thirty areas, one row for each function, shaded by roadmap phase.
        x0, y0 = 8.0, 1.05
        for r, (function, group) in enumerate(groupby(self.areas, key=lambda a: a.function)):
            y = y0 + r * 0.5
            self.text(slide, (x0, y + 0.03, 2.2, 0.3), [function], size=11, colour=INK_2)
            for c, area in enumerate(group):
                self.chip(slide, x0 + 2.25 + c * 0.62, y, area.id, area.phase)
        self.legend(slide, x0, y0 + 10 * 0.5 + 0.1)
        slide.notes_slide.notes_text_frame.text = (
            "This deck goes with the written report and the cost model. The report holds the full "
            "matrix, every assumption and the sources. On the right are the thirty areas from the "
            "brief, one row for each of the ten functions. The shade shows the phase each area is "
            "built in. The same chips come back on the later slides."
        )

    def summary(self) -> None:
        f = self.f
        slide = self.slide(
            f"Commit to the {f['weeks_first_two']} weeks that release {f['share_first_two']} of "
            f"the hours and pay back in month {f['payback_two_phases']}",
            f"Discovery and Phases 1 and 2 cost {f['build_first_two']} and cover booking intake, "
            "PODs and the cold chain, then runs, driver hours and invoices. If one input moves "
            f"they pay back in months {f['payback_range_two_phases']}, and the cash flow is lowest, "
            f"at {f['deepest_two_phases']}, in month {f['deepest_month_two_phases']}. Phase 3, "
            f"planning and reporting, costs {f['build_p3']} more and "
            f"releases {f['hours_p3']} hours a day, so it is decided at week "
            f"{f['weeks_first_two']}, on the time Phase 1 saved in its first live month and on "
            f"Phase 2's shadow run. Use plain code for {f['tier_no_model']} of the 30 areas and a "
            f"model for the other {f['tier_model']}: four read free text or images and one writes the weekly note. The hours are valued "
            f"at the cost of a back-office person in India, {f['offshore_hour']} an hour, which is "
            "the lower of the two rates. At the Australian award rate for a clerk the full plan pays back in "
            f"month {f['payback_onshore']}. The volumes behind these figures are assumptions, and "
            "Phase 0, a two-week time study, replaces those it can time before the build phases "
            "start.",
            "Source: cost model (XLSX), base case and the plan stopped after Phase 2. Volumes and "
            "minutes per item are assumptions until Phase 0 measures them. "
            f"A$1 = ₹{f['aud_inr']}, ECB reference rate, 10 December 2026.",
        )
        self.text(
            slide,
            (LEFT, TOP + 0.1, 5.3, 4.5),
            [
                "Start with booking intake, PODs and the cold chain, then runs, driver hours and "
                f"invoices. Decide planning and reporting at week {f['weeks_first_two']}.",
                f"Use plain code where the work follows a rule. Of the 30 areas, {f['tier_rule']} "
                f"are rules and {report.words(int(f['tier_solver']))} are solver jobs. A language "
                f"model is needed in {report.words(int(f['tier_model']))} areas: four read free "
                "text or images, and one writes the weekly note.",
                "A person approves any booking that fails a check, each changed charge and each "
                "vehicle plan. A run that breaks a legal limit is refused.",
            ],
            size=16,
            font=SERIF,
            after=14,
        )
        rows = [
            (
                f"Hours released a day, of about {f['hours_today_about']} today",
                f"About {f['hours_first_two_about']}",
                f"About {f['hours_released_about']}",
            ),
            ("Build cost", f["build_first_two"], f["build_total"]),
            ("Build cost in rupees", f["build_first_two_inr"], f["build_total_inr"]),
            ("Running cost a month once live", f["run_two_phases"], f["run_total"]),
            ("Of which model calls", f["run_models_two_phases"], f["run_models"]),
            ("Payback", f"Month {f['payback_two_phases']}", f"Month {f['payback']}"),
            (
                "Payback when one input moves",
                f"Months {f['payback_range_two_phases']}",
                f"Months {f['payback_range']}",
            ),
            ("Lowest point of the cash flow", f["deepest_two_phases"], f["deepest"]),
            ("Net after 24 months", f["net_two_phases"], f["net_24"]),
        ]
        self.table(
            slide,
            (6.6, TOP + 0.05, WIDTH - LEFT - 6.6),
            (2.9, 1.6, 1.6),
            ("The case in figures", "Phases 0 to 2", "All three"),
            rows,
            size=14,
            numeric=(1, 2),
            row_height=0.46,
        )

    def grid(self) -> None:
        slide = self.slide(
            "Phase 1 builds the top-scoring area and six of the nine that score 20",
            "Phase 1 takes P4, missing POD detection, the only area to score 25, and six of the "
            "nine areas that score 20. Each area is scored from 1 to 5 on value and on ease, and "
            "the priority is value times ease. Value weighs the hours and the money at stake, and "
            "ease weighs how structured the input is and whether the data already sits in one system. T2 "
            "waits for the driver hours that Phase 2 records, and I1 and I3 wait for Phase 1's "
            "PODs matched to jobs. Allocation and route optimisation score lowest: they need clean "
            "history, and the allocators have to trust the suggestions first.",
            "The scores are the author's judgment from the brief, to be scored again with "
            "operations in Phase 0. UiPath's Automation Hub assesses ideas on the same two sides "
            "(report, section 3). Full matrix with all 30 rows: report, Appendix A.",
        )
        eases, values = [2, 3, 4, 5], [5, 4, 3]
        x0, y0, cw, ch = 1.3, TOP + 0.35, 2.0, 1.38
        self.legend(slide, x0, TOP - 0.05)
        for r, value in enumerate(values):
            self.text(
                slide, (x0 - 0.35, y0 + r * ch + ch / 2 - 0.15, 0.25, 0.3), [str(value)], size=12
            )
            for c, ease in enumerate(eases):
                x, y = x0 + c * cw, y0 + r * ch
                cell = slide.shapes.add_shape(
                    MSO_SHAPE.RECTANGLE, *(Inches(n) for n in (x, y, cw, ch))
                )
                cell.fill.background()
                cell.line.color.rgb = GRID
                cell.line.width = Pt(0.75)
                cell.shadow.inherit = False
                inside = sorted(
                    (a for a in self.areas if a.value == value and a.ease == ease),
                    key=lambda a: (a.phase, a.id),
                )
                if inside:
                    self.text(
                        slide,
                        (x + 0.1, y + 0.06, 0.5, 0.25),
                        [str(value * ease)],
                        size=10,
                        colour=INK_2,
                    )
                for k, area in enumerate(inside):
                    self.chip(
                        slide,
                        x + 0.1 + (k % 3) * 0.62,
                        y + 0.33 + (k // 3) * 0.34,
                        area.id,
                        area.phase,
                    )
        bottom = y0 + len(values) * ch
        for c, ease in enumerate(eases):
            self.text(
                slide,
                (x0 + c * cw, bottom + 0.06, cw, 0.25),
                [str(ease)],
                size=12,
                align=PP_ALIGN.CENTER,
            )
        self.text(
            slide,
            (x0, bottom + 0.34, 4 * cw, 0.25),
            [
                "Ease, from 2 (hard) to 5 (easy). Rows: value, from 3 to 5. Corner number: value × ease"
            ],
            size=11,
            colour=INK_2,
            align=PP_ALIGN.CENTER,
        )
        names = {a.id: a.area for a in self.areas}
        self.text(
            slide,
            (9.75, y0, WIDTH - LEFT - 9.75, 4.2),
            [
                [("Score 25", True)],
                f"P4 {names['P4']}",
                [("Score 20, Phase 1", True)],
                ", ".join(a.id for a in self.areas if a.score == 20 and a.phase == 1),
                [("Score 20, Phase 2", True)],
                "T2 needs the driver hours D1 to D3 record in Phase 2. I1 and I3 need Phase 1's "
                "PODs matched to jobs.",
                [("Lowest", True)],
                "T3 (6) and T1 (8). Planning needs clean data and the allocators' trust.",
            ],
            size=13,
            after=5,
        )

    def tiers(self) -> None:
        f = self.f
        slide = self.slide(
            f"A rule or a solver handles {f['tier_no_model']} of the 30 areas",
            f"Only {f['tier_model']} of the 30 areas need a model. Each area gets the simplest "
            "tool that does the job, tried in this order: a rule in code, a solver, a small model, "
            f"a large model. Rules cover {f['tier_rule']} areas, among them temperature limits, "
            "expiry dates, geofences, dwell time, docket sequences, rate cards and fatigue limits. "
            "Code does them the same way each time and adds no model cost. Solvers take "
            f"{f['tier_solver']}, allocation and routing. A small model reads the input in "
            f"{f['tier_small']}, because it is an email, a POD photo or a scanned licence. The "
            "large model writes the weekly insights note, and only around figures that SQL has "
            "already worked out.",
            "Source: opportunity matrix, tier column (report, section 3 and Appendix A).",
        )
        columns = [
            ("rule", "Rule in code", 0.0, 6),
            ("solver", "Solver", 4.15, 2),
            ("small model", "Small model", 5.75, 2),
            ("large model", "Large model", 7.35, 2),
        ]
        for tier, label, dx, per_row in columns:
            inside = [a for a in self.areas if a.tier == tier]
            x = LEFT + dx
            self.text(
                slide,
                (x, TOP, 3.9, 0.7),
                [[(str(len(inside)), True)], label],
                size=14,
                after=0,
            ).text_frame.paragraphs[0].runs[0].font.size = Pt(28)
            for k, area in enumerate(inside):
                self.chip(
                    slide,
                    x + (k % per_row) * 0.62,
                    TOP + 0.95 + (k // per_row) * 0.36,
                    area.id,
                    area.phase,
                )
        self.legend(slide, LEFT, TOP + 2.65)
        reads = {
            "B2": "labels booking emails the sender rules cannot",
            "B3": "fills the booking schema from free text and PDFs",
            "K1": "reads licences and certificates",
            "P1": "reads POD photos and scans",
            "M2": "writes a weekly note around figures from SQL",
        }
        names = {a.id: a.area for a in self.areas}
        self.table(
            slide,
            (9.35, TOP + 0.05, WIDTH - LEFT - 9.35),
            (0.5, 2.9),
            ("", "What the model does"),
            [(i, f"{names[i]}: {what}") for i, what in reads.items()],
            size=12,
            row_height=0.5,
        )
        self.text(
            slide,
            (LEFT, TOP + 3.25, 8.4, 1.2),
            [
                f"Of the other {f['tier_no_model']} areas, {f['tier_rule']} come down to "
                "arithmetic, lookups and comparisons, and "
                f"{report.words(int(f['tier_solver']))} are solver jobs. A person approves "
                "each step where a wrong action would cost money or spoil a load, and a plan that "
                "breaks a legal limit is refused."
            ],
            size=15,
            font=SERIF,
        )

    def architecture(self) -> None:
        counts = {t: sum(a.tier == t for a in self.areas) for t in model.TIERS}
        slide = self.slide(
            "Each source system feeds one PostgreSQL database and one file store through its own "
            "adapter",
            "One adapter for each source system brings the data in. Records land in PostgreSQL, and "
            "the raw emails, POD images and documents in Azure Blob Storage, kept as they arrived "
            "so a fixed parser can be run again over old data. The job runner, DBOS, keeps its "
            "state in the same database, so there is no second system to run and back up. Rules, "
            "solvers and the model gateway make the decisions. Outside the Phase 3 agent pilot, a "
            "model is one step in a workflow and never the controller: code calls it with a fixed "
            "schema and checks the answer. Anything that fails a check goes to the review queue. "
            "Every decision is logged with its input, the rule or model version, the tokens, the "
            "cost and the approver.",
            "Source: report, section 4. The design reads from and writes to the TMS and telematics "
            "already in place; it replaces neither.",
        )
        x0, w = LEFT + 1.45, FULL - 1.45
        rows = [("Sources", 0.0, 0.6), ("Adapters", 0.78, 0.6), ("Store and run", 1.56, 0.72)]
        rows += [("Decide", 2.46, 0.9), ("People", 3.54, 0.6), ("Out", 4.32, 0.6)]
        for name, dy, h in rows:
            self.text(
                slide, (LEFT, TOP + dy, 1.4, h), [[(name, True)]], size=13, anchor=MSO_ANCHOR.MIDDLE
            )

        def row(
            dy: float, h: float, cells: list[list[Para]], x: float = x0, width: float = w
        ) -> None:
            gap = 0.08
            cw = (width - gap * (len(cells) - 1)) / len(cells)
            for i, paras in enumerate(cells):
                self.block(slide, (x + i * (cw + gap), TOP + dy, cw, h), paras, size=11)

        row(
            0.0,
            0.6,
            [
                ["Bookings inbox"],
                ["TMS"],
                ["Telematics, reefer units"],
                ["Drivers' phone channel, SMS"],
                ["POD photos and scans"],
                ["Rate cards, invoices"],
                ["Licences, certificates"],
                ["Registers in spreadsheets"],
            ],
        )
        row(
            0.78,
            0.6,
            [
                [
                    [("Adapters in Python, one for each source", True)],
                    "Pull or receive the data, keep the raw copy, drop duplicates by content hash, "
                    "retry with backoff on a timeout",
                ]
            ],
        )
        row(
            1.56,
            0.72,
            [
                [
                    [("PostgreSQL with PostGIS", True)],
                    "Bookings, runs, stops, readings, GPS pings, POD records, invoices, audit log",
                ],
                [
                    [("File store (Azure Blob)", True)],
                    "Emails, POD images and documents as they arrived",
                ],
                [
                    [("Job runner (DBOS, same database)", True)],
                    "Schedules, timers, retries, dead-letter queue",
                ],
            ],
        )
        row(
            2.46,
            0.9,
            [
                [
                    [("Rules in Python", True)],
                    f"{counts['rule']} areas: limits, dates, matching, sequences, reconciliation",
                ],
                [
                    [("Solvers", True)],
                    f"{counts['solver']} areas: OR-Tools for allocation, VROOM with OSRM for routes",
                ],
                [
                    [("Model gateway (LiteLLM)", True)],
                    f"{counts['small model'] + counts['large model']} areas: small model first, "
                    "large model when an answer fails a check, tokens and cost logged",
                ],
            ],
        )
        people = w * 0.72
        row(
            3.54,
            0.6,
            [
                [
                    [("Review queue on the operations screen", True)],
                    "Failed checks, rule exceptions, failed jobs: a person approves, corrects or rejects",
                ]
            ],
            width=people,
        )
        self.text(
            slide,
            (x0 + people + 0.45, TOP + 3.54, w - people - 0.45, 0.6),
            ["Straight through when every check passes"],
            size=11,
            colour=INK_2,
            anchor=MSO_ANCHOR.MIDDLE,
        )
        row(
            4.32,
            0.6,
            [
                ["Run sheets and messages to drivers"],
                ["Alerts by email, Teams or SMS"],
                ["Temperature records for customers"],
                ["Invoice checks for accounts"],
                ["Bookings created in the TMS"],
                ["Dashboards and weekly pack"],
            ],
        )
        centre = x0 + w / 2
        for a, b in ((0.6, 0.78), (1.38, 1.56), (2.28, 2.46)):
            self.arrow(slide, (centre, TOP + a), (centre, TOP + b))
        for a, b in ((3.36, 3.54), (4.14, 4.32)):
            self.arrow(slide, (x0 + people / 2, TOP + a), (x0 + people / 2, TOP + b))
        self.arrow(slide, (x0 + people + 0.25, TOP + 3.36), (x0 + people + 0.25, TOP + 4.32))

    def agent(self) -> None:
        f = self.f
        slide = self.slide(
            "An agent is piloted in Phase 3 for open-ended exception checks only",
            "All 30 areas are built as workflows, because their steps can be written down in "
            "advance. Anthropic's guide to building agents calls a system a workflow "
            "when code fixes the order of its steps, and an agent when the model chooses its own "
            "steps, and it advises starting with the simplest option that works. Investigating an "
            "unclear exception has no fixed steps: what a person looks at next depends on what each "
            "screen shows, so an agent fits there. The pilot gets read-only tools and "
            "writes up what it found for the person handling the exception. At "
            f"{f['agent_runs']} investigations a month it costs {f['usd_agent']} in model calls.",
            "Source: Anthropic, Building effective agents, December 2024 (report, section 4.3). "
            "Assumption: 20 investigations a week, 40,000 tokens in and 3,000 out for each.",
        )
        half = (FULL - 0.5) / 2
        columns = [
            (
                LEFT,
                "Workflow: code fixes the steps",
                [
                    ("Used for", "All 30 areas in the matrix"),
                    (
                        "Steps",
                        "Written down in advance. Code calls a rule, a solver or a model at a known point",
                    ),
                    (
                        "The model's part",
                        "One step. It fills a fixed schema, and code checks the answer",
                    ),
                    ("Tools", "Adapters and rules, called by code"),
                    ("Testing", "A test for each rule and each failure case"),
                    (
                        "Cost",
                        f"{f['usd_small']} a month on the small model, {f['usd_fallback']} on fallback",
                    ),
                ],
            ),
            (
                LEFT + half + 0.5,
                "Agent: the model chooses the steps",
                [
                    ("Used for", "A late run or an exception with no obvious reason"),
                    (
                        "Steps",
                        "Not known in advance. It reads the TMS, telematics, the POD and the messages",
                    ),
                    (
                        "The model's part",
                        "It decides what to read next and writes up what it found",
                    ),
                    (
                        "Tools",
                        "Four MCP servers (TMS and telematics, PODs, PostgreSQL, checks) and three skills",
                    ),
                    ("Limits", "Read-only tools. It cannot change a record or message anyone"),
                    ("Cost", f"{f['usd_agent']} a month at {f['agent_runs']} investigations"),
                ],
            ),
        ]
        for x, heading, rows in columns:
            self.table(
                slide,
                (x, TOP + 0.1, half),
                (1.6, 4.2),
                (heading, ""),
                rows,
                size=13,
                row_height=0.64,
                wide_header=True,
            )

    def stack(self) -> None:
        slide = self.slide(
            "The application, the database and the files run in the company's Azure tenancy",
            "The tenancy is in Australia East, under the company's own sign-in and backups. Three "
            "things go outside it: model calls, addresses that the geocoding fallback places, and "
            "run sheets sent through the SMS gateway. The design assumes the company is on Microsoft 365 and Azure, and it runs "
            "the same way on AWS or Google Cloud. The last column lists the alternative that was turned down for each choice. "
            "PostgreSQL holds the "
            "operations data, the geofences and the job state, so there is one database to back "
            "up, and Azure Blob Storage holds the files. "
            "DBOS keeps workflows in that same database; Temporal would need a cluster of its own, "
            "and n8n is under a licence that is not open source. Qwen2.5-3B was ruled out because "
            "its licence does not allow commercial use.",
            "Source: report, section 5 and Appendix E (licences from the GitHub API, or the LICENSE "
            "file where it names none, 11 December 2026). Assumption: the company is on Microsoft "
            "365 and Azure.",
        )
        rows = [
            (
                "Adapters",
                "Python, httpx2, tenacity",
                "PSF, BSD-3-Clause, Apache-2.0",
                "Low-code integration platform",
            ),
            (
                "Store",
                "PostgreSQL with PostGIS, Azure flexible server; Azure Blob for files",
                "PostgreSQL, GPL-2.0; Azure service",
                "Time-series database; files in the database",
            ),
            (
                "Durable jobs",
                "DBOS Transact",
                "MIT",
                "Temporal (own cluster); n8n (licence)",
            ),
            ("Rules", "Python functions with pytest", "Our code; pytest is MIT", "A rules engine"),
            (
                "Geocoding",
                "Nominatim, self-hosted; an API as fallback",
                "GPL-3.0; commercial",
                "A geocoding API for every address",
            ),
            ("Schemas, matching", "Pydantic, RapidFuzz", "MIT", "Parsing free-text answers"),
            (
                "Documents",
                "docling; RapidOCR with PaddleOCR models",
                "MIT, Apache-2.0",
                "Cloud OCR charged per page",
            ),
            (
                "Model gateway",
                "LiteLLM",
                "MIT, except enterprise folder",
                "Each provider's SDK called directly",
            ),
            (
                "Small model",
                "Claude Haiku 5.5 by API; Qwen3 under Ollama",
                "Commercial; Apache-2.0, MIT",
                "Qwen2.5-3B (non-commercial licence)",
            ),
            ("Large model", "Claude Sonnet 5.5", "Commercial", "Claude Opus 5.5 (twice the price)"),
            (
                "Solvers",
                "OR-Tools; VROOM with OSRM",
                "Apache-2.0, BSD-2-Clause",
                "Routing API charged per request",
            ),
            (
                "Reporting",
                "Metabase, open-source edition",
                "AGPL-3.0",
                "Superset, if the AGPL is a concern",
            ),
            (
                "Agent tools",
                "FastMCP servers, docling-mcp",
                "Apache-2.0, MIT",
                "Archived reference Postgres MCP server",
            ),
        ]
        self.table(
            slide,
            (LEFT, TOP - 0.05, FULL),
            (1.7, 4.4, 2.9, 3.6),
            ("Layer", "Choice", "Licence", "Turned down"),
            rows,
            size=12,
            row_height=0.34,
        )

    def models(self) -> None:
        f = self.f
        usd = model.model_usd_month(self.v)
        hosting = model.self_hosting(self.v)
        slide = self.slide(
            f"Hosting the small model in the tenancy would cost {f['cpu_ratio']} to {f['gpu_ratio']} times the API calls it replaces",
            f"Model calls cost {f['run_models_usd']} a month, and the fallback is the largest "
            f"line: it assumes {f['fallback_share']} of messages and PODs go on to "
            f"the large model, and that tenth costs {f['usd_fallback']}, twice what the small model "
            "costs for everything else. The log records the fallback rate per customer from the "
            "first day, so it can be brought down. The right chart compares the small-model calls through the API with a self-hosted server. A CPU server matches the API at about "
            f"{f['cpu_break_even']} items a month and a GPU server at {f['gpu_break_even']}. The "
            f"forecast is {f['small_items']}. So the API is the choice at these volumes, and the "
            "self-hosted path stays ready for data that may not leave the tenancy. One server "
            "reading one email at a time could not get near that many. The proof of concept read a "
            f"short email in "
            f"{f['poc_seconds_cpu']} seconds on a laptop CPU, which is about {f['poc_server_items']} "
            "a month for a server of that speed.",
            "Sources: Anthropic list prices and Azure Australia East list prices, 11 December 2026 "
            "(report, section 6). Token counts per call are assumptions sized for real mail. The "
            f"proof of concept measured {f['poc_tokens_in']} in and {f['poc_tokens_out']} out on "
            "short test emails.",
        )
        half = (FULL - 0.6) / 2
        order = ["large model, fallback", "small model", "agent pilot", "weekly notes"]
        labels = ["Fallback to Sonnet 5.5", "Haiku 5.5, first pass", "Agent pilot", "Weekly notes"]
        data = CategoryChartData()
        data.categories = labels[::-1]
        data.add_series("US$ a month", [round(usd[k], 2) for k in order][::-1])
        self.text(
            slide, (LEFT, TOP, half, 0.3), [[("Model calls by job, US$ a month", True)]], size=13
        )
        left = self.chart(slide, XL_CHART_TYPE.BAR_CLUSTERED, (LEFT, TOP + 0.35, half, 3.3), data)
        data = CategoryChartData()
        options = [
            ("Haiku 5.5 through the API", hosting["api_aud"]),
            ("Qwen3-4B, CPU server (D8s v5)", hosting["cpu"]),
            ("Qwen3-VL-4B, GPU server (T4)", hosting["gpu"]),
        ]
        data.categories = [name for name, _ in options][::-1]
        data.add_series("A$ a month", [round(cost) for _, cost in options][::-1])
        x = LEFT + half + 0.6
        self.text(
            slide,
            (x, TOP, half, 0.3),
            [[(f"Small model for {f['small_items']} items, A$ a month", True)]],
            size=13,
        )
        right = self.chart(slide, XL_CHART_TYPE.BAR_CLUSTERED, (x, TOP + 0.35, half, 3.3), data)
        right.value_axis.maximum_scale = 900
        for chart, number_format in ((left, "0.00"), (right, "#,##0")):
            plot = chart.plots[0]
            plot.gap_width = 60
            plot.series[0].format.fill.solid()
            plot.series[0].format.fill.fore_color.rgb = PHASE[1]
            plot.has_data_labels = True
            plot.data_labels.number_format = number_format
            plot.data_labels.number_format_is_linked = False
            plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
            plot.data_labels.font.size = Pt(12)
            chart.value_axis.visible = False
            chart.value_axis.has_major_gridlines = False
        self.text(
            slide,
            (LEFT, TOP + 3.85, FULL, 0.9),
            [
                f"Break-even for self-hosting: about {f['cpu_break_even']} items a month on a CPU "
                f"server and {f['gpu_break_even']} on a GPU server, against {f['small_items']} "
                "forecast. Use the API, and keep the self-hosted path for data that may not leave "
                "the tenancy."
            ],
            size=15,
            font=SERIF,
        )

    def tokens(self) -> None:
        f = self.f
        slide = self.slide(
            "Token use stays low: rules need no model, and a model call sends clean text and gets JSON back",
            "Sending each message and POD to the small model first, with a tenth "
            f"going on to the large one, costs {f['usd_routed']} a month against "
            f"{f['usd_all_large']} if the large model read everything. The input is cleaned and the "
            "answer is a fixed JSON schema, because output tokens cost five times as much as input "
            "tokens on both models. Caching and the Batch API are worth cents at this volume: "
            f"{f['usd_cache_saving']} and {f['usd_batch_saving']} a month. The caveman skill makes "
            "the model answer in clipped words; its own "
            "tests put that 3% shorter than a plain instruction to be concise. The project's proxy trims tool "
            "output before the model reads it, and on its own benchmark, 32 tasks run once each, "
            "sessions cost 42.9% less. Our extraction calls gain little from either, because the "
            "input is already cleaned and the answer is short JSON. The agent pilot is the one "
            "place it could matter, and the pilot measures it before it is kept.",
            "Sources: Anthropic pricing, 11 December 2026; "
            "J. Brussee, caveman (report, section 6).",
        )
        rows = [
            (
                "1",
                "No model call where a rule will do",
                "Rules and solvers spend no tokens",
            ),
            (
                "2",
                "Clean input",
                "Fewer tokens in: signatures, quoted replies, disclaimers and HTML are removed",
            ),
            (
                "3",
                "A fixed JSON schema for the answer",
                "Short answers, and output tokens cost five times as much as input",
            ),
            (
                "4",
                "Small model first, large on a failed check",
                f"{f['usd_routed']} a month against {f['usd_all_large']} with the large model alone",
            ),
        ]
        self.table(
            slide,
            (LEFT, TOP, FULL),
            (0.4, 3.7, 8.0),
            ("", "Rule", "Effect"),
            rows,
            size=14,
            row_height=0.56,
        )
        self.text(
            slide,
            (LEFT, TOP + 3.2, FULL, 1.6),
            [
                f"Caching and the Batch API would save {f['usd_cache_saving']} and "
                f"{f['usd_batch_saving']} a month at this volume, since only the instructions "
                "repeat and only the weekly notes and licences can wait.",
                f"Clipped instructions, tested on the {f['poc_emails']} emails: "
                f"{f['poc_tokens_in']} tokens in fell to {f['poc_clipped_in']}, and "
                f"{f['poc_clipped_wrong_words']} email asking for two deliveries became a single "
                "booking. The instructions stay in full sentences.",
            ],
            size=14,
            font=SERIF,
            colour=INK_2,
        )

    def outcomes(self) -> None:
        f = self.f
        slide = self.slide(
            f"On the assumed volumes the system releases about {f['hours_released_about']} of "
            f"{f['hours_today_about']} back-office hours a day",
            "POD handling and booking intake release the most hours, followed by run "
            "reconciliation and charge checks. The bars show hours a working day for each of the "
            "fifteen work items: grey is today and blue is what the system releases. Planning "
            "releases little, because the model assumes allocators keep three quarters of their "
            f"planning time to check and accept each plan. In total about {f['hours_released_about']} "
            f"hours a day, the work of about {float(f['people_released']):.0f} people on an "
            "eight-hour day. The brief also "
            "asks for accuracy and visibility. Each gets a measure on the right, with a starting "
            "value from Phase 0 or the shadow run, counted again after go-live.",
            "Source: cost model, sheet Hours (report, Appendix D). Assumption: volumes, minutes "
            "per item and the share released, measured in Phase 0 and again in each phase's first "
            "live month.",
        )
        items = sorted(model.WORK, key=lambda w: model.hours_released(w, self.v))
        data = CategoryChartData()
        data.categories = [w.label for w in items]
        data.add_series(
            "Released", [float(model.one_decimal(model.hours_released(w, self.v))) for w in items]
        )
        data.add_series(
            "Today", [float(model.one_decimal(model.hours_today(w, self.v))) for w in items]
        )
        chart = self.chart(
            slide, XL_CHART_TYPE.BAR_CLUSTERED, (LEFT, TOP - 0.2, 7.3, 5.0), data, size=10
        )
        plot = chart.plots[0]
        plot.gap_width = 40
        plot.overlap = -10
        for series, colour in zip(plot.series, (PHASE[1], PHASE[0]), strict=True):
            series.format.fill.solid()
            series.format.fill.fore_color.rgb = colour
        chart.has_legend = True
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(11)
        axis_title(chart.value_axis, "Hours a working day")
        rows = [
            ("Efficiency", "Bookings created in the TMS with no one touching them, as a share"),
            ("Accuracy", "Booking fields corrected after creation, per 100 bookings"),
            ("Accuracy", "Invoice lines that differ from the rate card, found before sending"),
            ("Visibility", "Minutes from a temperature excursion to the alert reaching its owner"),
            ("Visibility", "Hours from delivery to POD attached in the TMS"),
            ("Compliance", "Runs allocated over the hours limit or with an expired licence: none"),
        ]
        self.table(
            slide,
            (8.2, TOP, WIDTH - LEFT - 8.2),
            (1.1, 3.4),
            ("Outcome", "Measure"),
            rows,
            size=12,
            row_height=0.66,
        )

    def payback(self) -> None:
        f = self.f
        late = {s.key: month for s, month, _ in model.scenario_results(self.v)}
        slide = self.slide(
            f"Stopping after Phase 2 pays back in month {f['payback_two_phases']}, against month {f['payback']} for all three phases",
            "The lines are cumulative cash over 24 months for the two plans. Phase 3 is a separate "
            f"decision because it moves payback from month {f['payback_two_phases']} to month "
            f"{f['payback']}. The full build runs for {f['build_months']} "
            f"months at {f['build_month']} a month, so the lowest point is {f['deepest']} in month "
            f"{f['deepest_month']}. That is the cash needed before the system pays for itself. "
            f"After that the running cost is {f['run_total']} a month against {f['value_month']} of "
            f"released hours. The running cost alone is covered once {f['break_even_hours']} hours "
            "a day are released. The table shows the what-ifs that move the answer most. If every "
            f"work item saves a quarter less than assumed, payback moves to month "
            f"{f['payback_share']}, and if volumes are lower as well it reaches month "
            f"{late['both']}. That is why the time study is repeated in the first live month of "
            "each phase, before the next one goes live. A two-month delay, or three months before "
            f"the released hours are put to use, moves it to month {late['late']} or "
            f"{late['lag']}. "
            f"Two things are left out of payback: waiting time never billed and deliveries never "
            f"invoiced. On assumed rates they are worth {f['upside_total']} a month.",
            f"Source: cost model (XLSX), sheets Cash flow and Scenarios. Hours valued at "
            f"{f['offshore_hour']} ({f['offshore_hour_inr']}), the cost of a back-office person in "
            "India. Build team and rates are assumptions (report, Appendix B).",
        )
        months = model.cash_flow(self.v)
        stop = next(s for s in model.SCENARIOS if s.key == "two_phases")
        two = model.cash_flow(*model.apply(stop, self.v))
        data = CategoryChartData()
        data.categories = [str(i) for i in range(1, len(months) + 1)]
        data.add_series("All three phases", [round(m.cumulative / 1000, 1) for m in months])
        data.add_series("Stop after Phase 2", [round(m.cumulative / 1000, 1) for m in two])
        chart = self.chart(slide, XL_CHART_TYPE.LINE, (LEFT, TOP - 0.1, 7.0, 4.6), data)
        # The two plans differ by dash as well as colour, so they read apart in grey print.
        for series, colour, dash in zip(
            chart.plots[0].series,
            (PHASE[1], PHASE[3]),
            (MSO_LINE.SOLID, MSO_LINE.DASH),
            strict=True,
        ):
            series.smooth = False
            series.format.line.color.rgb = colour
            series.format.line.width = Pt(2.25)
            series.format.line.dash_style = dash
        chart.has_legend = True
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(11)
        chart.value_axis.tick_labels.number_format = '0;"−"0'
        chart.value_axis.tick_labels.number_format_is_linked = False
        chart.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
        chart.category_axis.tick_labels.font.size = Pt(10)
        axis_title(chart.value_axis, "A$ thousand, cumulative")
        axis_title(chart.category_axis, "Month")
        rows = [
            (
                WHAT_IF_LABELS[scenario.key],
                f"month {month}" if month else "after 24",
                charts.money(net),
            )
            for scenario, month, net in model.scenario_results(self.v)
            if scenario.key in WHAT_IF_LABELS
        ]
        self.table(
            slide,
            (8.0, TOP, WIDTH - LEFT - 8.0),
            (2.25, 0.95, 1.53),
            ("What-if", "Payback", "Net at 24 months"),
            rows,
            size=12,
            numeric=(1, 2),
            row_height=0.44,
        )
        self.text(
            slide,
            (8.0, TOP + 4.0, WIDTH - LEFT - 8.0, 0.9),
            [
                f"All three phases clear zero in month {f['payback']} by {f['payback_margin']}. "
                f"With team rates 30% higher, the stand-in for a build over budget, payback is month "
                f"{late['build']}. The lowest point is "
                f"{f['deepest']} in month {f['deepest_month']}, or {f['deepest_two_phases']} "
                f"in month {f['deepest_month_two_phases']} if stopped after Phase 2."
            ],
            size=13,
            font=SERIF,
        )

    def roadmap(self) -> None:
        f = self.f
        phase_one = report.phase_figures()["count_p1"]
        live_week = charts.ROADMAP[1][4]
        slide = self.slide(
            "A build phase goes live only after two weeks of running beside the team",
            "Each phase is tested by a shadow run: for two weeks the system works beside the team on live "
            "work, its output is compared with what the team did, and the phase goes live only "
            "when the agreed accuracy is met. Phase 0 is two weeks of discovery and a time "
            "study that replaces the assumed volumes it can time. Phase 1 is intake, PODs and the "
            f"cold chain, {phase_one} areas that go live in week {live_week}. It comes first "
            "because its areas score highest. It reads the mailbox, the POD store, the telematics "
            "platforms and the compliance register, and it writes bookings to the TMS. Phase 2 is "
            "runs, drivers and invoices. It needs driver times and rate cards as data, and "
            "it uses the PODs that Phase 1 matches to jobs. Phase 3 is planning and reporting, "
            f"with the agent pilot, and its go-ahead is decided at week {f['weeks_first_two']}, on "
            "Phase 1's repeat time study and Phase 2's shadow run. Time saved is measured by "
            "repeating the time study in each phase's first live month.",
            "Source: report, section 9. Hours released are from the cost model and rest on the "
            "assumed volumes.",
        )
        label_w, weeks = 2.6, charts.CHART_WEEKS
        x0 = LEFT + label_w
        scale = (FULL - label_w - 3.5) / weeks
        row_h, y0 = 0.92, TOP + 0.35
        for i, (label, phase, shade) in enumerate(
            (("Build", 1, False), ("Shadow run beside the team", 1, True), ("Live", 1, None))
        ):
            lx = x0 + (0, 1.0, 3.6)[i]
            if shade is None:
                self.block(slide, (lx, TOP + 0.02, 0.3, 0.04), [""], fill=PHASE[phase])
            else:
                bar = self.block(slide, (lx, TOP - 0.05, 0.3, 0.18), [""], fill=PHASE[phase])
                if shade:
                    outline(bar, PHASE[phase])
            self.text(slide, (lx + 0.38, TOP - 0.1, 2.4, 0.26), [label], size=11)
        bottom = y0 + row_h * len(charts.ROADMAP)
        for week in range(0, weeks + 1, 4):
            tick = slide.shapes.add_connector(
                MSO_CONNECTOR.STRAIGHT,
                *(Inches(n) for n in (x0 + week * scale, y0 - 0.05, x0 + week * scale, bottom)),
            )
            tick.shadow.inherit = False
            tick.line.color.rgb = GRID
            tick.line.width = Pt(0.75)
            self.text(
                slide,
                (x0 + week * scale - 0.3, bottom + 0.04, 0.6, 0.24),
                [str(week)],
                size=10,
                colour=INK_2,
                align=PP_ALIGN.CENTER,
            )
        self.text(
            slide,
            (x0, bottom + 0.3, weeks * scale, 0.24),
            ["Week"],
            size=11,
            colour=INK_2,
            align=PP_ALIGN.CENTER,
        )
        hours = {1: f["hours_p1"], 2: f["hours_p2"], 3: f["hours_p3"]}
        for i, (phase, name, build, shadow, live) in enumerate(charts.ROADMAP):
            y = y0 + i * row_h
            ids = [a.id for a in self.areas if a.phase == phase]
            self.text(
                slide,
                (LEFT, y, label_w - 0.2, 0.6),
                [[(f"Phase {phase}", True)], name],
                size=12,
                after=0,
            )
            self.block(
                slide,
                (x0 + (build[0] - 1) * scale, y + 0.06, (build[1] - build[0] + 1) * scale, 0.26),
                [""],
                fill=PHASE[phase],
            )
            if shadow:
                bar = self.block(
                    slide,
                    (
                        x0 + (shadow[0] - 1) * scale + 0.02,
                        y + 0.06,
                        (shadow[1] - shadow[0] + 1) * scale - 0.02,
                        0.26,
                    ),
                    [""],
                    fill=PHASE[phase],
                )
                outline(bar, PHASE[phase])
            if live:
                run = slide.shapes.add_connector(
                    MSO_CONNECTOR.STRAIGHT,
                    *(
                        Inches(n)
                        for n in (x0 + (live - 1) * scale, y + 0.19, x0 + weeks * scale, y + 0.19)
                    ),
                )
                run.shadow.inherit = False
                run.line.color.rgb = PHASE[phase]
                run.line.width = Pt(2)
                decided = f". Go-ahead decided at week {build[0] - 1}"
                note = f"{len(ids)} areas: {charts.id_ranges(ids)}" + (
                    decided if phase == model.LAST_PHASE else ""
                )
                right: list[Para] = [
                    [(f"Live from week {live}", True)],
                    f"{hours[phase]} hours a day released",
                ]
            else:
                note = "Time study, and baselines from past data"
                right = [[("Weeks 1 and 2", True)], "Access, sample data, time study"]
            self.text(slide, (x0, y + 0.4, weeks * scale, 0.3), [note], size=11, colour=INK_2)
            self.text(slide, (x0 + weeks * scale + 0.35, y, 3.1, 0.7), right, size=12, after=0)

    def poc(self) -> None:
        f = self.f
        alarms = int(f["poc_false_alarms"])
        false_alarms = "no false alarms" if alarms == 0 else f"{alarms:,} false alarms"
        slide = self.slide(
            f"A 4B open model on a laptop booked {f['poc_to_book']} of {f['poc_to_book']} good "
            f"test emails and held all {f['poc_for_a_person']} that needed a person",
            "The proof of concept ran on test data written for it, so the counts show that the "
            "code works and say nothing yet about the client's mail. "
            f"The rules read one day of {f['poc_readings']} reefer readings and "
            f"{f['poc_deliveries']} deliveries in {f['poc_rules_ms']} milliseconds and found "
            f"{f['poc_faults_found_of']} planted faults, and "
            f"{f['poc_false_alarms_words']} of the {f['poc_quiet']} door openings and defrosts "
            f"that must stay quiet raised an alert. Of {f['poc_pods']} PODs, "
            f"{f['poc_pods_by_docket']} matched by docket number and {f['poc_pods_by_name']} by "
            f"name and address, with {f['poc_pods_wrong_words']} matched to the wrong job. The "
            f"booking test is {f['poc_emails']} emails: {f['poc_to_book']} to book, "
            f"{f['poc_for_a_person']} that need a person and {f['poc_duplicates_words']} "
            f"duplicate, so the table counts the {f['poc_emails_less_repeat']} left after the "
            "repeat. On the first run Qwen3-4B booked "
            f"{f['poc_first_qwen_booked_should_have_been_held_words']} emails it should have held, and "
            "Llama 3.2 3B invented a pickup suburb in "
            f"{f['poc_first_llama_booked_wrong_words']}. Each fault was fixed with a rule in code "
            "and the prompt was left alone, so the rules were tuned on these same emails. The "
            "table is the run with those rules: no model booked an email wrongly, and the smaller "
            "models hold more mail for a person. The same pipeline runs as a service in Docker, on "
            "the CPU alone or with the GPU, with the same outcome. An open OCR model read a drawn "
            "photo of each POD in the sample day on the CPU.",
            "Source: backend/poc/results in the repository, runs of 10 and 11 December 2026 on an "
            "RTX 3050 Ti laptop with Ollama and RapidOCR (report, section 10). Test data written "
            "for this task; no client data.",
        )
        after = report.poc_json("results/extraction.json")
        rows = []
        for run in after["runs"]:
            found = run["summary"]["verdicts"]
            rows.append(
                (
                    report.MODEL_NAMES[run["model"]],
                    "CPU" if run["on_cpu"] else "GPU",
                    str(found.get("booked right", 0)),
                    str(
                        found.get("booked wrong", 0) + found.get("booked, should have been held", 0)
                    ),
                    str(found.get("held, could have been booked", 0)),
                    str(found.get("held, as it should be", 0)),
                    f"{run['summary']['median_seconds']:.1f}",
                )
            )
        self.table(
            slide,
            (LEFT, TOP, FULL),
            (2.6, 1.3, 1.7, 1.7, 2.2, 1.9, 1.7),
            (
                "Model",
                "Runs on",
                "Booked right",
                "Booked wrong",
                "Held needlessly",
                "Held rightly",
                "Median seconds",
            ),
            rows,
            size=14,
            numeric=(2, 3, 4, 5, 6),
            row_height=0.5,
        )
        self.text(
            slide,
            (LEFT, TOP + 2.9, FULL - 1.6, 1.6),
            [
                "The booking rules that fixed the first run were written on these same emails.",
                f"The rules found {f['poc_faults_found_of']} planted faults with {false_alarms}, "
                f"in {f['poc_rules_ms']} ms for the day. Of {f['poc_pods']} PODs, "
                f"{f['poc_pods_by_docket']} matched by docket number and {f['poc_pods_by_name']} "
                f"by name, {f['poc_pods_wrong_words']} to the wrong job.",
                f"One of the {f['poc_emails']} booking emails is a repeat, so the table counts "
                f"{f['poc_emails_less_repeat']}. No model call was needed for {f['poc_no_model']} "
                f"of the {f['poc_emails']}. The rest averaged {f['poc_tokens_in']} tokens in and "
                f"{f['poc_tokens_out']} out, {f['poc_usd_per_1000']} per 1,000 calls at Haiku 5.5 "
                "prices.",
                f"In Docker on the CPU alone the outcome was the same, at "
                f"{f['poc_deployed_cpu_seconds']} s for an email that needed the model. OCR read "
                f"{f['poc_ocr_clear_read_of']} clear docket numbers on {f['poc_ocr_photos']} drawn "
                f"POD photos (one is shown at the right), {f['poc_ocr_wrong_words']} to the wrong "
                f"job, at {f['poc_ocr_seconds']} s a photo.",
            ],
            size=13,
            font=SERIF,
            colour=INK_2,
            after=10,
        )
        slide.shapes.add_picture(
            str(report.POC / "results" / "pod_samples" / "clear.jpg"),
            Inches(LEFT + FULL - 1.35),
            Inches(TOP + 2.9),
            height=Inches(1.7),
        )

    def risks(self) -> None:
        f = self.f
        slide = self.slide(
            "The first decision is where personal data may be processed",
            "Booking emails and PODs carry names, addresses and signatures, so privacy is settled "
            "before any data is shared. Under APP 8.1 the company must take reasonable steps "
            "before personal information goes to an overseas recipient, and under section 16C the "
            "recipient's acts can be treated as the company's own. So the data is stored in "
            "Australia East, and before any sample data is shared the company decides, for each "
            "kind of data, between the model API under contract terms and the self-hosted model "
            f"inside the tenancy, which costs {f['cpu_server']} to {f['gpu_server']} a month more. "
            "A person who schedules a driver's work is a party in the chain of responsibility "
            "under the Heavy Vehicle National Law, so the constraint checks test every suggested "
            "plan against the driver's hours and licence before an allocator sees it, and a plan "
            "that breaks a legal limit is refused with no override. The slide shows the main "
            "risks, and the report has all fourteen.",
            "Sources: Privacy Act 1988, APP 8.1 and section 16C; Heavy Vehicle National Law, sections 5 "
            "and 26C; Fatigue Management National Regulation, Schedule 1; AFGC Food Cold Chain "
            "Logistics Guidelines 2017 (report, section 11).",
        )
        rows = [
            (
                "Personal information sent overseas (APP 8.1)",
                "Data stored in Australia East. For each kind of data the company chooses the API "
                "under contract terms, or the self-hosted model in the tenancy",
            ),
            (
                "Chain of responsibility and fatigue limits",
                "Every suggested plan is tested before it is shown, and a legal breach is refused "
                "with no override. The standard hours are a table with a test for each row",
            ),
            (
                "A missed temperature excursion",
                "An alert is a level and a duration for each sensor. A chilled load below 0 °C "
                "and a gap in readings raise alerts of their own",
            ),
            (
                "Wrong extraction creates a wrong booking",
                "Schema and master-data checks. The proof of concept's first run booked "
                f"{f['poc_first_qwen_booked_should_have_been_held_words']} emails it should have held, "
                "and rules in code now hold them",
            ),
            (
                "Released hours are not taken up",
                "A plan for the hours before each go-live, and the time study repeated in each "
                "phase's first live month, before the next phase goes live",
            ),
        ]
        self.table(
            slide,
            (LEFT, TOP, FULL),
            (3.9, 8.2),
            ("Risk", "Control"),
            rows,
            size=13,
            row_height=0.74,
        )

    def start(self) -> None:
        slide = self.slide(
            "Phase 0 needs a privacy decision, system access and past data from the company",
            "Phase 0 takes two weeks: it checks the access, collects the sample data and runs the "
            "time study, so the assumed volumes and minutes it can time are replaced by measured "
            "ones before the build phases start. It also measures two things left out of payback: "
            "waiting time that is never billed and deliveries that are never invoiced. Of the items "
            "in the table, the privacy decision needs a senior person, because where personal "
            "information may be processed decides between the API and the self-hosted model.",
            "Source: report, section 9.",
        )
        rows = [
            ("Privacy", "A decision on where personal information may be processed"),
            ("Bookings mailbox", "Read access through Microsoft Graph or IMAP"),
            ("TMS", "API documentation and a test account that can create bookings"),
            ("Telematics and reefer platforms", "API access"),
            ("Driver messages", "The channel drivers use, and an account that can send through it"),
            (
                "Sample data",
                "Two weeks of booking emails, POD images, reefer readings, invoices and allocations",
            ),
            (
                "History",
                "Three months of TMS jobs and changes, invoices and credit notes; GPS history at "
                "five sites",
            ),
            ("Rates", "Rate cards and contracts, with the free time allowed at each site"),
            ("Registers", "The compliance register and customer master data"),
            ("People", "A back-office lead for half their time"),
        ]
        self.table(
            slide,
            (LEFT, TOP - 0.1, 7.6),
            (2.6, 5.0),
            ("From the company", "What is needed"),
            rows,
            size=12,
            row_height=0.44,
        )
        self.text(
            slide,
            (8.8, TOP + 0.1, WIDTH - LEFT - 8.8, 4.0),
            [
                [("What Phase 0 gives back", True)],
                "Measured volumes and minutes for the items it can time in two weeks.",
                "Baselines for the measures that have past data.",
                "The size of the unbilled waiting time and the uninvoiced deliveries.",
                "A check that the TMS and telematics APIs cover every step.",
            ],
            size=14,
            font=SERIF,
            after=10,
        )

    def divider(self) -> None:
        slide = self.slide(
            "Appendix: backup slides for questions",
            "These backup slides answer the likely questions: one booking from email to TMS, the "
            "cost detail, the assumptions that move payback, the open-source projects with their "
            "licences, and the MCP servers and skills for the agent pilot.",
        )
        self.text(
            slide,
            (LEFT, TOP, 8.0, 2.0),
            [
                "A1  One booking from email to TMS, and what happens when a step fails",
                "A2  Build and running cost in detail",
                "A3  The assumptions behind the hours",
                "A4  Open-source projects the design uses or weighed",
                "A5  MCP servers and skills for the agent pilot",
            ],
            size=16,
            font=SERIF,
            after=10,
        )

    def booking(self) -> None:
        slide = self.slide(
            "A1. A booking email becomes a TMS job in six steps",
            "A person sees a new booking only when a check fails or its customer is new, and "
            "changes and cancellations always go to a person. The "
            "adapter reads the mailbox and skips a message it has seen. Rules label most messages, "
            "and the small model labels the rest. A known customer's spreadsheet goes through a "
            "parser written for that customer; free text and PDFs go to the small model, which "
            "fills a fixed schema. The booking is checked against master data. An answer that "
            "fails a check goes to the large model once, and a booking that passes is created in "
            "the TMS. One that still fails waits in the review queue with the failed check named. "
            "Until extraction is proven for a customer, a person confirms each booking from them.",
            "Source: report, sections 4.1 and 4.2.",
        )
        steps = [
            ("1 Read", "Adapter reads the mailbox, stores the message, skips a repeat", "Rule"),
            (
                "2 Classify",
                "Booking, several bookings, change, cancellation or query",
                "Rule, then small model",
            ),
            (
                "3 Extract",
                "Parser for known formats; model fills a fixed JSON schema",
                "Parser, small model",
            ),
            (
                "4 Validate",
                "Account, address, service, temperature class, capacity, duplicates",
                "Rule",
            ),
            (
                "5 Create or queue",
                "Created in the TMS, or held in the review queue",
                "Rule, large model once, a person for exceptions",
            ),
            ("6 Log", "Decision, model, tokens and cost", "Rule"),
        ]
        gap = 0.22
        w = (FULL - gap * (len(steps) - 1)) / len(steps)
        for i, (name, what, who) in enumerate(steps):
            x = LEFT + i * (w + gap)
            step = self.block(slide, (x, TOP, w, 1.55), [[(name, True)], what], size=12)
            step.text_frame.vertical_anchor = MSO_ANCHOR.TOP
            self.text(slide, (x, TOP + 1.62, w, 0.5), [who], size=11, colour=INK_2)
            if i:
                self.arrow(slide, (x - gap + 0.02, TOP + 0.78), (x - 0.02, TOP + 0.78))
        rows = [
            (
                "The same email arrives twice",
                "Message ID or content hash matches",
                "Logged and skipped",
            ),
            (
                "Model returns a wrong value",
                "Schema check, then the master-data checks",
                "One retry on the large model, then the review queue",
            ),
            (
                "TMS API times out",
                "Timeout or server error",
                "Retries with backoff, then a dead-letter queue on the review screen",
            ),
            (
                "POD photo blurred or unsigned",
                "No docket number, no matching job, or no signature",
                "Driver is asked to retake it; job stays on the missing-POD list",
            ),
        ]
        self.table(
            slide,
            (LEFT, TOP + 2.35, FULL),
            (3.0, 3.3, 5.8),
            ("When it fails", "How it is caught", "What happens"),
            rows,
            size=12,
            row_height=0.42,
        )

    def costs(self) -> None:
        f = self.f
        run = model.run_costs_month(self.v)
        slide = self.slide(
            f"A2. Support is half of the {f['run_total']} a month the system costs to run",
            f"Once all three phases are live the running cost is two Azure servers, storage, the model calls and half a support person. The build team is {f['team_fte']} people at a "
            f"blended {f['team_month_inr']} a month each, with half of a back-office lead, which "
            f"comes to {f['build_month']} a month for {f['build_months']} months. These rates are "
            "assumptions, to be replaced with the build team's actual rates.",
            "Source: cost model (XLSX). Azure Australia East pay-as-you-go list prices, "
            "11 December 2026. Assumption: storage, team size and team rates.",
        )
        basis = {
            "Application server": "D8s v5, 8 vCPU and 32 GB, 730 hours",
            "Database": "Flexible server D2ds v5, 730 hours",
            "Storage, backups and logs": "Assumption",
            "Model calls": f"{f['run_models_usd']} at A${f['usd_aud']} to US$1",
            "Support, half a person": f"Half a person at {f['team_month_inr']} a month",
        }
        rows = [(name, basis[name], charts.money(cost)) for name, cost in run.items()]
        rows.append(("Total", "", f["run_total"]))
        self.table(
            slide,
            (LEFT, TOP, 7.4),
            (2.6, 3.6, 1.2),
            ("Running cost", "Basis", "A$ a month"),
            rows,
            size=13,
            numeric=(2,),
            row_height=0.5,
            bold_last=True,
        )
        self.table(
            slide,
            (8.4, TOP, WIDTH - LEFT - 8.4),
            (2.45, 1.88),
            ("Build", "Base case"),
            [
                ("Team", f"{f['team_fte']} people"),
                ("Blended rate a person", f"{f['team_month_inr']} a month"),
                ("Back-office lead, half time", f"half of {f['backoffice_month_inr']} a month"),
                ("Build cost a month", f["build_month"]),
                (f"Total over {f['build_months']} months", f["build_total"]),
            ],
            size=13,
            numeric=(1,),
            row_height=0.5,
            bold_last=True,
        )

    def assumptions(self) -> None:
        f = self.f
        slide = self.slide(
            "A3. The hours rest on assumed volumes and minutes that Phase 0 times where it can",
            "The hours come from volume a day times minutes per item, times the share the system "
            "releases. None of these volumes comes from the company. They are working figures, "
            "and the cost model holds each one in its own cell so it can be "
            "changed. The report lists all of them in Appendix B and the full table of fifteen "
            "work items in Appendix D.",
            "Source: cost model (XLSX), sheets Inputs and Hours (report, Appendices B and D).",
        )
        top = sorted(model.WORK, key=lambda w: model.hours_today(w, self.v), reverse=True)[:8]
        volumes = {i.key: i for i in model.INPUTS}
        rows = []
        for w in top:
            volume = volumes[w.driver]
            rows.append(
                (
                    w.label,
                    f"{volume.value:,g} {volume.unit}",
                    "" if volume.unit == "hours" else f"{w.minutes:g}",
                    model.one_decimal(model.hours_today(w, self.v)),
                    f"{w.share:.0%}",
                    model.one_decimal(model.hours_released(w, self.v)),
                )
            )
        self.table(
            slide,
            (LEFT, TOP, FULL),
            (3.9, 2.4, 1.3, 1.3, 1.3, 1.5),
            (
                "Work item (largest eight of 15)",
                "Volume a day",
                "Minutes each",
                "Hours today",
                "Share released",
                "Hours released",
            ),
            rows,
            size=13,
            numeric=(2, 3, 4, 5),
            row_height=0.46,
        )
        self.text(
            slide,
            (LEFT, TOP + 4.35, FULL, 0.5),
            [f"All 15 work items: {f['hours_today']} hours today, {f['hours_released']} released."],
            size=14,
            font=SERIF,
        )

    def repos(self) -> None:
        slide = self.slide(
            "A4. The design uses or weighed 23 maintained open-source projects, and the twelve largest are shown",
            "All twelve had a push in December 2026. Stars and last push are as the GitHub API "
            "reported them on 11 December 2026, and the licence is the API's, or the LICENSE "
            "file's where the API names none. LiteLLM and Langfuse are MIT outside their enterprise folders, and "
            "Metabase is AGPL-3.0 outside its enterprise folder, and Superset is the Apache-2.0 "
            "alternative if the AGPL is a concern.",
            "Source: GitHub REST API, repository records, 11 December 2026 (report, Appendix E).",
        )
        rows = [
            (repo, licence, f"{stars:,}", pushed, job)
            for repo, licence, stars, pushed, job in report.REPOS[:12]
        ]
        self.table(
            slide,
            (LEFT, TOP - 0.1, FULL),
            (3.2, 3.2, 1.0, 1.6, 3.1),
            ("Repository on GitHub", "Licence", "Stars", "Last push", "Job here"),
            rows,
            size=12,
            numeric=(2,),
            row_height=0.37,
        )

    def mcp(self) -> None:
        slide = self.slide(
            "A5. The agent reaches the systems through four read-only MCP servers",
            "An MCP server publishes named tools that any MCP client can call, so the tools are "
            "written once. The TMS and telematics server sits over the adapters the workflows "
            "already use and has read tools only. The PostgreSQL server is the one to be careful "
            "with. In August 2025 Datadog Security Labs showed that the reference Postgres MCP "
            "server, which wrapped each query in a read-only transaction, would run COMMIT "
            "followed by any other statement. So the limit is set in the database, through a role that holds SELECT on a set of views and their tables and nothing else, with row-level security on the tables. "
            "The harness is the Claude Agent SDK with every built-in tool off except the one "
            "that loads skills, so the agent has no shell. A browser tool is left out until the "
            "TMS offers a read-only login. The skills say which tools to call and what the "
            "write-up must hold. The checks are the workflows' own tested code, and the agent "
            "does no arithmetic itself.",
            "Sources: Datadog Security Labs, 21 August 2025; PostgreSQL documentation; Agent "
            "Skills specification; Claude Agent SDK documentation (report, Appendix F).",
        )
        servers = [
            (
                "TMS and telematics",
                "FastMCP, over our adapters",
                "Runs, stops, positions, reefer readings",
                "Read tools only",
            ),
            (
                "POD and documents",
                "docling-mcp, own POD tool",
                "POD image, fields already read, document text",
                "No new model call",
            ),
            (
                "PostgreSQL",
                "FastMCP, one query tool",
                "SELECT on reporting views",
                "Database role with SELECT only, and row-level security",
            ),
            (
                "Checks",
                "FastMCP, over the rule functions",
                "Excursion check, docket sequence audit, run reconciliation",
                "Work on data already read; reach no system",
            ),
        ]
        self.table(
            slide,
            (LEFT, TOP - 0.1, FULL),
            (2.2, 2.8, 4.0, 4.6),
            ("MCP server", "Built with", "What it exposes", "Limit"),
            servers,
            size=12,
            row_height=0.42,
        )
        skills = [
            (
                "Cold-chain excursion check",
                "Read one load's readings, run the excursion check, report each excursion with its length and peak",
            ),
            (
                "POD sequence audit",
                "For a driver and day, run the docket sequence audit and list gaps and stops out of order",
            ),
            (
                "Run reconciliation",
                "For one run, run the reconciliation and list a missing POD, a missing invoice line or a charge off the rate card",
            ),
        ]
        self.table(
            slide,
            (LEFT, TOP + 2.5, FULL),
            (3.0, 10.6),
            ("Skill", "What it tells the agent to do"),
            skills,
            size=12,
            row_height=0.42,
        )


def axis_title(axis: Any, title: str) -> None:
    axis.has_title = True
    axis.axis_title.text_frame.text = title
    font = axis.axis_title.text_frame.paragraphs[0].runs[0].font
    font.name, font.size, font.bold = SANS, Pt(11), False
    font.color.rgb = INK_2


def outline(shape: Any, colour: RGBColor) -> None:
    """A shadow run is drawn as an empty box in the phase colour, so it reads apart from the build."""
    shape.fill.solid()
    shape.fill.fore_color.rgb = PAPER
    shape.line.color.rgb = colour
    shape.line.width = Pt(1.5)


def fill_frame(  # noqa: PLR0913
    frame: Any,
    paras: list[Para],
    *,
    size: float,
    font: str,
    colour: RGBColor,
    align: Any,
    after: float,
) -> None:
    for i, para in enumerate(paras):
        p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        p.alignment = align
        p.space_after = Pt(after)
        for words, bold in [(para, False)] if isinstance(para, str) else para:
            run = p.add_run()
            run.text = words
            # A named SemiBold face embeds and prints the same everywhere; the bold flag would
            # ask PowerPoint to pick or fake a weight.
            run.font.name = SEMI if bold and font == SANS else font
            run.font.size = Pt(size)
            run.font.color.rgb = colour


def build(path: Path) -> None:
    deck = Deck()
    deck.cover()
    for make in (
        deck.summary,
        deck.grid,
        deck.tiers,
        deck.architecture,
        deck.agent,
        deck.stack,
        deck.models,
        deck.tokens,
        deck.outcomes,
        deck.payback,
        deck.roadmap,
        deck.poc,
        deck.risks,
        deck.start,
        deck.divider,
        deck.booking,
        deck.costs,
        deck.assumptions,
        deck.repos,
        deck.mcp,
    ):
        make()
    deck.prs.core_properties.title = (
        "Automating the back office of a transport and logistics operation"
    )
    deck.prs.core_properties.author = "Shailesh Upadhyay"
    deck.prs.core_properties.comments = ""
    deck.prs.core_properties.created = datetime.now(UTC)
    deck.prs.save(str(path))
