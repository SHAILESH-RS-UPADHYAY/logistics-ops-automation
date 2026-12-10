"""Builds the A4 report from docs/report.md and the cost model.

The markdown holds the words. Each figure in it is a {{name}} filled from model.figures(), and
each long table is built here from the same data the XLSX cost model is checked against, so the
three cannot disagree. Edge prints the HTML to PDF twice: the first print gives the page of every
heading, the second fills in the contents page.
"""

from __future__ import annotations

import html
import re
import subprocess
import tempfile
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path
from typing import TYPE_CHECKING, Final

import markdown
from pypdf import PdfReader
from pypdf.generic import Destination

import charts
import model

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

DOCS: Final = Path(__file__).resolve().parent.parent
SOURCE: Final = DOCS / "report.md"
FONTS: Final = DOCS / "fonts"
EDGE: Final = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
WORK_DIR: Final = Path(tempfile.gettempdir()) / "slic-report"

# Each row: the repository, its licence, stars and last push as the GitHub API reported them on
# 11 Dec 2026, and its job in this design.
REPOS: Final = (
    ("ollama/ollama", "MIT", 189_855, "10 Dec 2026", "Serves the self-hosted model"),
    ("PaddlePaddle/PaddleOCR", "Apache-2.0", 94_155, "3 Dec 2026", "OCR for scanned licences"),
    ("apache/superset", "Apache-2.0", 75_877, "10 Dec 2026", "Reporting, if AGPL is ruled out"),
    ("docling-project/docling", "MIT", 71_803, "10 Dec 2026", "PDFs and spreadsheets to text"),
    ("BerriAI/litellm", "MIT, except enterprise folder", 64_909, "10 Dec 2026", "Model gateway"),
    ("metabase/metabase", "AGPL-3.0, except enterprise", 50_874, "10 Dec 2026", "Reporting"),
    ("microsoft/playwright-mcp", "Apache-2.0", 40_882, "10 Dec 2026", "Browser tool, last resort"),
    ("langfuse/langfuse", "MIT, except ee folders", 38_472, "10 Dec 2026", "Model traces"),
    ("pydantic/pydantic", "MIT", 29_937, "10 Dec 2026", "Schemas for model answers"),
    ("PrefectHQ/fastmcp", "Apache-2.0", 28_937, "10 Dec 2026", "MCP servers for the agent"),
    ("encode/httpx", "BSD-3-Clause", 16_077, "26 Nov 2026", "API calls in the adapters"),
    ("google/or-tools", "Apache-2.0", 14_534, "10 Dec 2026", "Allocation solver"),
    ("jd/tenacity", "Apache-2.0", 8_847, "1 Dec 2026", "Retries with backoff"),
    ("Project-OSRM/osrm-backend", "BSD-2-Clause", 8_282, "9 Dec 2026", "Road times"),
    ("rapidfuzz/RapidFuzz", "MIT", 4_245, "10 Dec 2026", "POD-to-job matching"),
    ("postgis/postgis", "GPL-2.0", 2_277, "10 Dec 2026", "Sites and geofences"),
    ("VROOM-Project/vroom", "BSD-2-Clause", 1_943, "10 Dec 2026", "Route optimisation"),
    ("dbos-inc/dbos-transact-py", "MIT", 1_738, "10 Dec 2026", "Durable jobs in PostgreSQL"),
    ("docling-project/docling-mcp", "MIT", 812, "8 Dec 2026", "Documents as an MCP tool"),
)

STYLE: Final = (Path(__file__).with_name("report.css")).read_text(encoding="utf-8")


@dataclass(frozen=True)
class Heading:
    level: int
    anchor: str
    label: str  # the text with its number, as it appears in the PDF outline
    appendix: bool


# Tables built from the model


def table(
    header: Sequence[str],
    rows: Iterable[Sequence[str]],
    numeric: Iterable[int] = (),
    *,
    total: bool = False,
    nowrap: Iterable[int] = (),
) -> str:
    """One-line HTML table; numeric columns align right, and with total the last row is a total."""
    classes = dict.fromkeys(numeric, "num") | dict.fromkeys(nowrap, "nowrap")

    def cell(tag: str, i: int, value: str) -> str:
        attr = f' class="{classes[i]}"' if i in classes else ""
        return f"<{tag}{attr}>{value}</{tag}>"

    def cells(tag: str, values: Sequence[str]) -> str:
        return "".join(cell(tag, i, value) for i, value in enumerate(values))

    lines = [f"<tr>{cells('td', row)}</tr>" for row in rows]
    if total:
        lines[-1] = lines[-1].replace("<tr>", '<tr class="total">', 1)
    head = f"<thead><tr>{cells('th', header)}</tr></thead>"
    return f"<table>{head}<tbody>{''.join(lines)}</tbody></table>"


def esc(value: object) -> str:
    return html.escape(str(value))


def money(amount: float) -> str:
    return f"{amount:,.0f}"


def input_value(item: model.Input) -> str:
    v, unit = item.value, item.unit
    formats = {
        "share": f"{v * 100:g}%",
        "INR per month": f"₹{model.indian(v)} a month",
        "AUD per hour": f"A${v:g} an hour",
        "AUD per month": f"A${v:,g} a month",
        "AUD": f"A${v:,g}",
        "USD per million tokens": f"US${v:.2f} per million tokens",
        "multiplier": f"{v:g} times",
        "INR per AUD": f"₹{v:g} to A$1",
        "AUD per USD": f"A${v:g} to US$1",
        "month": f"month {v:g}",
    }
    return formats.get(unit, f"{v:,g} {unit}")


def volumes_table() -> str:
    rows = [
        (esc(i.label), esc(f"{i.value:,g} {i.unit}"))
        for i in model.INPUTS
        if i.group == "Volumes per working day"
    ]
    return table(("What is counted", "A working day"), rows)


def functions_table(areas: list[model.Area]) -> str:
    rows = []
    for function, group in groupby(areas, key=lambda a: a.function):
        items = list(group)
        by_tier = [
            "<br>".join(f"{a.id} {esc(a.area)}" for a in items if a.tier == t) for t in model.TIERS
        ]
        phases = ", ".join(str(p) for p in sorted({a.phase for a in items}))
        rows.append((esc(function), *by_tier, phases))
    return table(("Function", "Rule", "Solver", "Small model", "Large model", "Phase"), rows, (5,))


def calls_table(v: dict[str, float]) -> str:
    calls = model.model_calls_month(v)
    usd = model.model_usd_month(v)
    small, large = "Claude Haiku 5.5", "Claude Sonnet 5.5"

    def cost(n: float, tokens: str, prices: str) -> str:
        each = model.call_usd(
            v[f"{tokens}_in"], v[f"{tokens}_out"], v[f"{prices}_in"], v[f"{prices}_out"]
        )
        return f"{n * each:.2f}"

    def tokens(key: str) -> str:
        return f"{v[f'{key}_in']:,g} / {v[f'{key}_out']:,g}"

    fallback_calls = v["fallback_share"] * (calls["messages"] + calls["pods"])
    rows = [
        (
            "Booking messages (B2, B3)",
            money(calls["messages"]),
            small,
            tokens("message"),
            cost(calls["messages"], "message", "small"),
        ),
        (
            "POD photos and scans (P1)",
            money(calls["pods"]),
            small,
            tokens("pod"),
            cost(calls["pods"], "pod", "small"),
        ),
        (
            "Licences and certificates (K1)",
            money(calls["documents"]),
            small,
            tokens("document"),
            cost(calls["documents"], "document", "small"),
        ),
        (
            f"Fallback: {v['fallback_share']:.0%} of messages and PODs",
            money(fallback_calls),
            large,
            "as above",
            f"{usd['large model, fallback']:.2f}",
        ),
        (
            "Weekly notes (M2)",
            f"{v['notes_month']:g}",
            large,
            tokens("note"),
            cost(v["notes_month"], "note", "large"),
        ),
        (
            "Agent pilot (Phase 3)",
            f"{v['agent_runs_month']:g}",
            large,
            tokens("agent"),
            cost(v["agent_runs_month"], "agent", "large"),
        ),
        ("Total", "", "", "", f"{sum(usd.values()):.2f}"),
    ]
    header = ("Job", "Calls a month", "Model", "Tokens in / out per call", "US$ a month")
    return table(header, [[esc(c) for c in row] for row in rows], (1, 3, 4), total=True)


def hosting_table(v: dict[str, float]) -> str:
    hosting = model.self_hosting(v)
    api = hosting["api_aud"]
    rows = [
        (
            f"Claude Haiku 5.5 through the API, {hosting['items']:,.0f} calls",
            money(api),
            "1",
            "Charged per call; reads text and images",
        ),
        (
            "Qwen3-4B on a CPU server, D8s v5",
            money(hosting["cpu"]),
            f"{hosting['cpu'] / api:.0f}",
            "Text only, so POD photos need OCR first; speed measured in the PoC",
        ),
        (
            "Qwen3-VL-4B on a GPU server, NC4as T4 v3",
            money(hosting["gpu"]),
            f"{hosting['gpu'] / api:.0f}",
            "Reads text and images",
        ),
    ]
    header = ("Option", "A$ a month", "Times the API cost", "Note")
    return table(header, [[esc(c) for c in row] for row in rows], (1, 2))


def running_table(v: dict[str, float]) -> str:
    run = model.run_costs_month(v)
    usd = sum(model.model_usd_month(v).values())
    basis = {
        "Application server": (
            f"D8s v5 (8 vCPU, 32 GB) at A${v['app_server_hour']:g} an hour, 730 hours"
        ),
        "Database": (
            f"PostgreSQL flexible server, D2ds v5, at A${v['database_hour']:g} an hour, 730 hours"
        ),
        "Storage, backups and logs": "Assumption",
        "Model calls": f"US${usd:.2f} at A${v['usd_aud']:g} to US$1",
        "Support, half a person": f"Half a person at ₹{model.indian(v['team_month_inr'])} a month",
    }
    rows = [(esc(name), esc(basis[name]), money(cost)) for name, cost in run.items()]
    rows.append(("Total", "", money(sum(run.values()))))
    return table(("Item", "Basis", "A$ a month"), rows, (2,), total=True)


def scenarios_table(v: dict[str, float]) -> str:
    rows = [
        (esc(name), str(payback) if payback else "after month 24", money(net))
        for name, payback, net in model.scenario_results(v)
    ]
    return table(("What-if", "Paid back in month", "Net after 24 months, A$"), rows, (1, 2))


def upside_table(v: dict[str, float]) -> str:
    upside = model.upside_month(v)
    basis = {
        "Waiting time billed": (
            f"{v['waiting_share']:.0%} of runs wait {v['waiting_hours'] * 60:.0f} minutes past "
            f"the free time, charged at A${v['waiting_rate']:g} an hour; "
            f"{v['waiting_unbilled']:.0%} of it is not billed today"
        ),
        "Unbilled deliveries found": (
            f"{v['unbilled_jobs'] * 100:g}% of deliveries are never invoiced, "
            f"at an average charge of A${v['job_charge']:g}"
        ),
    }
    rows = [(esc(name), esc(basis[name]), money(amount)) for name, amount in upside.items()]
    rows.append(("Total", "", money(sum(upside.values()))))
    return table(("Item", "Basis (all assumptions)", "A$ a month"), rows, (2,), total=True)


def matrix_table(areas: list[model.Area]) -> str:
    header = (
        "ID",
        "Area",
        "Done by hand today",
        "How it is automated",
        "Tier",
        "Data from",
        "V",
        "E",
        "Score",
        "Phase",
        "A person approves",
        "Lines",
    )
    rows = [
        (
            a.id,
            esc(a.area),
            esc(a.today),
            esc(a.approach),
            esc(a.tier),
            esc(a.inputs),
            str(a.value),
            str(a.ease),
            str(a.score),
            str(a.phase),
            esc(a.person) or "None",
            esc(a.lines),
        )
        for a in areas
    ]
    return table(header, rows, (6, 7, 8, 9), nowrap=(11,))


def assumptions_table() -> str:
    rows = []
    shown = ""
    for item in model.INPUTS:
        if not item.source.startswith(model.ASSUMED):
            continue
        note = item.source.removeprefix(model.ASSUMED).lstrip(":, ")
        group, shown = ("" if item.group == shown else item.group), item.group
        rows.append(
            (
                esc(group),
                esc(item.label),
                esc(input_value(item)),
                esc(note[:1].upper() + note[1:]),
            )
        )
    return table(("Group", "Input", "Value", "Note"), rows)


def prices_table() -> str:
    rows = [
        (esc(item.label), esc(input_value(item)), esc(item.source))
        for item in model.INPUTS
        if not item.source.startswith(model.ASSUMED)
    ]
    return table(("Input", "Value", "Source"), rows)


def work_table(v: dict[str, float]) -> str:
    units = {i.key: i.unit for i in model.INPUTS}
    rows = []
    for w in model.WORK:
        per_hour = units[w.driver] == "hours"
        rows.append(
            (
                esc(w.label),
                esc(w.areas),
                str(w.phase),
                esc(f"{v[w.driver]:,g} {units[w.driver]}"),
                "" if per_hour else f"{w.minutes:g}",
                model.one_decimal(model.hours_today(w, v)),
                f"{w.share:.0%}",
                model.one_decimal(model.hours_released(w, v)),
            )
        )
    total_today = sum(model.hours_today(w, v) for w in model.WORK)
    total_released = sum(model.hours_released(w, v) for w in model.WORK)
    rows.append(
        (
            "Total",
            "",
            "",
            "",
            "",
            model.one_decimal(total_today),
            "",
            model.one_decimal(total_released),
        )
    )
    header = (
        "Work item",
        "Areas",
        "Phase",
        "Volume a day",
        "Minutes each",
        "Hours today",
        "Share released",
        "Hours released",
    )
    return table(header, rows, (2, 4, 5, 6, 7), total=True, nowrap=(1,))


def repos_table() -> str:
    rows = [
        (esc(name), esc(licence), f"{stars:,}", esc(pushed), esc(job))
        for name, licence, stars, pushed, job in REPOS
    ]
    return table(
        ("Repository on GitHub", "Licence", "Stars", "Last commit", "Job here"), rows, (2,)
    )


def blocks(v: dict[str, float]) -> dict[str, str]:
    areas = model.load_matrix()
    return {
        "table:volumes": volumes_table(),
        "table:functions": functions_table(areas),
        "table:calls": calls_table(v),
        "table:hosting": hosting_table(v),
        "table:running": running_table(v),
        "table:scenarios": scenarios_table(v),
        "table:upside": upside_table(v),
        "table:matrix": matrix_table(areas),
        "table:assumptions": assumptions_table(),
        "table:prices": prices_table(),
        "table:work": work_table(v),
        "table:repos": repos_table(),
    }


def phase_figures() -> dict[str, str]:
    areas = model.load_matrix()
    found = {}
    for phase, _, build_weeks, shadow, live in charts.ROADMAP:
        if shadow is None:
            found[f"weeks_p{phase}"] = f"{build_weeks[0]} to {build_weeks[1]}"
            continue
        ids = [a.id for a in areas if a.phase == phase]
        found[f"areas_p{phase}"] = charts.id_ranges(ids)
        found[f"count_p{phase}"] = str(len(ids))
        found[f"weeks_p{phase}"] = (
            f"Build {build_weeks[0]} to {build_weeks[1]}, "
            f"shadow run {shadow[0]} to {shadow[1]}, live from {live}"
        )
    return found


# Markdown to HTML


def split_front_matter(text: str) -> tuple[dict[str, str], str]:
    _, head, body = text.split("---\n", 2)
    meta = dict(line.split(": ", 1) for line in head.strip().splitlines())
    return meta, body


def fill(text: str, values: dict[str, str]) -> str:
    """Swaps each {{name}} for its value; an unknown name raises KeyError, which is the check."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    return re.sub(r"\{\{([a-z0-9_:-]+)\}\}", lambda m: values[m.group(1)], text)


def number_captions(body: str) -> str:
    count = {"table": 0, "figure": 0}
    svgs = {
        name: path.read_text(encoding="utf-8")
        for name, path in charts.write_all(WORK_DIR / "figures").items()
    }

    def table_caption(match: re.Match[str]) -> str:
        count["table"] += 1
        label = f'<span class="label">Table {count["table"]}.</span>'
        return f"<table><caption>{label} {match.group(1)}</caption>"

    def figure(match: re.Match[str]) -> str:
        count["figure"] += 1
        label = f'<span class="label">Figure {count["figure"]}.</span>'
        caption = f"<figcaption>{label} {match.group(1)}</figcaption>"
        return f"<figure>{svgs[match.group(2)]}{caption}</figure>"

    body = re.sub(r"<p>Table: (.*?)</p>\s*<table>", table_caption, body)
    return re.sub(r'<p><img alt="([^"]*)" src="figure:([a-z-]+)" ?/?></p>', figure, body)


def keep_short_tables(body: str, most_rows: int = 20) -> str:
    """Short tables stay on one page; longer ones may break between rows."""

    def keep(match: re.Match[str]) -> str:
        whole = match.group(0)
        if whole.count("<tr") > most_rows:
            return whole
        return whole.replace("<table>", '<table class="keep">', 1)

    return re.sub(r"<table>.*?</table>", keep, body, flags=re.DOTALL)


def number_headings(body: str) -> tuple[str, list[Heading]]:
    headings: list[Heading] = []
    section = sub = 0

    def number(match: re.Match[str]) -> str:
        nonlocal section, sub
        level, attrs, words = int(match.group(1)), match.group(2), match.group(3)
        anchor = re.search(r'id="([^"]+)"', attrs)
        appendix = "appendix" in attrs
        if appendix:
            prefix = ""
        elif level == 2:  # noqa: PLR2004 (h2 is a section)
            section, sub = section + 1, 0
            prefix = str(section)
        else:
            sub += 1
            prefix = f"{section}.{sub}"
        text = html.unescape(re.sub(r"<[^>]+>", "", words))
        label = f"{prefix} {text}" if prefix else text
        headings.append(Heading(level, anchor.group(1) if anchor else "", label, appendix))
        # The space makes the PDF bookmark read "3 Opportunity matrix"; the contents match on it.
        shown = f'<span class="num">{prefix}</span> {words}' if prefix else words
        return f"<h{level}{attrs}>{shown}</h{level}>"

    body = re.sub(r"<h([23])([^>]*)>(.*?)</h\1>", number, body)
    return body, headings


def wrap_sections(body: str) -> str:
    """Puts each h2 and what follows it in a section with the h2's classes, for the page rules."""
    parts = re.split(r"(?=<h2)", body)
    wrapped = [parts[0]]
    for part in parts[1:]:
        classes = re.match(r'<h2[^>]*?class="([^"]*)"', part)
        wrapped.append(f'<section class="{classes.group(1) if classes else ""}">{part}</section>')
    return "".join(wrapped)


def contents(headings: list[Heading], pages: dict[str, int]) -> str:
    links = []
    for h in headings:
        page = pages.get(h.label, "")
        links.append(
            f'<a class="h{h.level}" href="#{h.anchor}"><span>{esc(h.label)}</span>'
            f'<span class="leader"></span><span>{page}</span></a>'
        )
    return f'<nav class="contents"><p class="title">Contents</p>{"".join(links)}</nav>'


def cover(meta: dict[str, str]) -> str:
    return (
        '<div class="cover"><div class="top">'
        f'<h1>{esc(meta["title"])}</h1><p class="subtitle">{esc(meta["subtitle"])}</p>'
        '<div class="rule"></div></div><dl>'
        f"<dt>Prepared for</dt><dd>{esc(meta['prepared_for'])}</dd>"
        f"<dt>Prepared by</dt><dd>{esc(meta['prepared_by'])}</dd>"
        f"<dt>Date</dt><dd>{esc(meta['date'])}</dd>"
        '<p class="note">Volumes, times and rates marked as assumptions are listed in Appendix B. '
        "The Phase 0 time study and the proof of concept replace them with measured numbers.</p>"
        "</dl></div>"
    )


def font_faces() -> str:
    faces = []
    for path in sorted(FONTS.glob("IBMPlex*.ttf")):
        family, _, style = path.stem.partition("-")
        weight = {
            "Regular": 400,
            "Italic": 400,
            "Medium": 500,
            "SemiBold": 600,
            "SemiBoldItalic": 600,
            "Bold": 700,
        }
        name = family.replace("IBMPlex", "IBM Plex ")
        italic = "italic" if "Italic" in style else "normal"
        faces.append(
            f"@font-face {{ font-family: '{name}'; src: url('{path.as_uri()}'); "
            f"font-weight: {weight[style]}; font-style: {italic}; }}"
        )
    return "\n".join(faces)


def document(meta: dict[str, str], body: str, nav: str) -> str:
    return (
        '<!doctype html><html lang="en-AU"><head><meta charset="utf-8">'
        f"<title>{esc(meta['title'])}</title><style>{font_faces()}{STYLE}</style></head>"
        f"<body>{cover(meta)}{nav}{body}</body></html>"
    )


# Printing


def print_pdf(page: Path, pdf: Path) -> None:
    command = [
        str(EDGE),
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        "--generate-pdf-document-outline",
        f"--user-data-dir={WORK_DIR / 'edge-profile'}",
        f"--print-to-pdf={pdf}",
        page.as_uri(),
    ]
    # Fixed command built from our own paths; no outside input reaches it.
    subprocess.run(command, check=True, capture_output=True)  # noqa: S603


def outline_pages(pdf: Path) -> dict[str, int]:
    """Page number (from 1) of every bookmark Edge wrote for a heading."""
    reader = PdfReader(pdf)
    pages: dict[str, int] = {}

    def walk(items: Iterable[object]) -> None:
        for item in items:
            if isinstance(item, list):
                walk(item)
            elif isinstance(item, Destination):
                number = reader.get_destination_page_number(item)
                if number is not None:
                    pages[str(item.title)] = number + 1

    walk(reader.outline)
    return pages


def build(pdf: Path) -> None:
    v = model.base_values()
    meta, text = split_front_matter(SOURCE.read_text(encoding="utf-8"))
    values = model.figures(v) | phase_figures() | blocks(v)
    converter = markdown.Markdown(extensions=["tables", "attr_list", "toc", "sane_lists"])
    body = converter.convert(fill(text, values))
    body, headings = number_headings(keep_short_tables(number_captions(body)))
    body = wrap_sections(body)
    WORK_DIR.mkdir(exist_ok=True)
    page = WORK_DIR / "report.html"
    pages: dict[str, int] = {}
    for _ in range(2):
        page.write_text(document(meta, body, contents(headings, pages)), encoding="utf-8")
        print_pdf(page, pdf)
        pages = outline_pages(pdf)
    missing = [h.label for h in headings if h.label not in pages]
    if missing:
        raise SystemExit(f"Headings with no page in the PDF outline: {missing}")
