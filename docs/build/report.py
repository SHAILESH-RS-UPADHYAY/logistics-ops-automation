"""Builds the A4 report from docs/report.md and the cost model.

The markdown holds the words. Each figure in it is a {{name}} filled from model.figures(), and
each long table is built here from the same data the XLSX cost model is checked against, so the
three cannot disagree. Edge prints the HTML to PDF twice: the first print gives the page of every
heading, the second fills in the contents page.
"""

from __future__ import annotations

import base64
import html
import json
import re
import subprocess
import tempfile
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import markdown
from pypdf import PdfReader, PdfWriter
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
    ("ollama/ollama", "MIT", 189_861, "10 Dec 2026", "Serves the self-hosted model"),
    ("fastapi/fastapi", "MIT", 105_335, "10 Dec 2026", "Operations screen and its API"),
    ("PaddlePaddle/PaddleOCR", "Apache-2.0", 94_160, "3 Dec 2026", "The OCR models RapidOCR runs"),
    ("apache/superset", "Apache-2.0", 75_876, "10 Dec 2026", "Reporting, if AGPL is ruled out"),
    ("docling-project/docling", "MIT", 71_808, "10 Dec 2026", "PDFs and spreadsheets to text"),
    ("BerriAI/litellm", "MIT, except enterprise folder", 64_918, "10 Dec 2026", "Model gateway"),
    ("metabase/metabase", "AGPL-3.0, except enterprise", 50_874, "10 Dec 2026", "Reporting"),
    ("microsoft/playwright-mcp", "Apache-2.0", 40_886, "10 Dec 2026", "Left out of the pilot"),
    ("langfuse/langfuse", "MIT, except ee folders", 38_475, "10 Dec 2026", "Model traces"),
    ("pydantic/pydantic", "MIT", 29_942, "10 Dec 2026", "Schemas for model answers"),
    ("PrefectHQ/fastmcp", "Apache-2.0", 28_938, "10 Dec 2026", "MCP servers for the agent"),
    ("google/or-tools", "Apache-2.0", 14_535, "10 Dec 2026", "Allocation solver"),
    ("jd/tenacity", "Apache-2.0", 8_847, "1 Dec 2026", "Retries with backoff"),
    ("RapidAI/RapidOCR", "Apache-2.0", 8_772, "10 Dec 2026", "OCR for PODs and licences"),
    ("anthropics/claude-agent-sdk-python", "MIT", 8_769, "10 Dec 2026", "Agent harness, pilot"),
    ("Project-OSRM/osrm-backend", "BSD-2-Clause", 8_282, "9 Dec 2026", "Road times"),
    ("osm-search/Nominatim", "GPL-3.0", 4_590, "10 Dec 2026", "Geocoding sites and addresses"),
    ("rapidfuzz/RapidFuzz", "MIT", 4_245, "10 Dec 2026", "POD-to-job matching"),
    ("postgis/postgis", "GPL-2.0", 2_277, "10 Dec 2026", "Sites and geofences"),
    ("VROOM-Project/vroom", "BSD-2-Clause", 1_943, "10 Dec 2026", "Route optimisation"),
    ("dbos-inc/dbos-transact-py", "MIT", 1_738, "10 Dec 2026", "Durable jobs in PostgreSQL"),
    ("pydantic/httpx2", "BSD-3-Clause", 1_720, "10 Dec 2026", "API calls in the adapters"),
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
            "as its small-model call",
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
            tokens("agent") + ", all turns of one investigation",
            cost(v["agent_runs_month"], "agent", "large"),
        ),
        ("Total", "", "", "", f"{sum(usd.values()):.2f}"),
    ]
    header = ("Job", "Calls a month", "Model", "Tokens in / out", "US$ a month")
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
            "Text only, so POD photos go through OCR first",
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
    """Each what-if on the full plan and on the plan stopped after Phase 2, side by side."""
    results = model.scenario_results(v)
    short_plan = model.scenario_results(v, model.TWO_PHASE_SCENARIOS)
    two = {s.key: (paid, net) for s, paid, net in short_plan}
    # The base case of the short plan is the "Stop after Phase 2" row, which the columns replace.
    two["base_two"] = next((paid, net) for s, paid, net in results if s.key == "two_phases")
    rows = []
    shown = ""
    for scenario, payback, net in results:
        if scenario.key == "two_phases":
            continue
        group, shown = ("" if scenario.group == shown else scenario.group), scenario.group
        short_paid, short_net = two[f"{scenario.key}_two"]
        rows.append(
            (
                esc(group),
                esc(scenario.name),
                str(payback) if payback else "after 24",
                money(net),
                str(short_paid) if short_paid else "after 24",
                money(short_net),
            )
        )
    header = (
        "",
        "What-if",
        "Full plan, payback month",
        "Full plan, net A$",
        "Phases 0 to 2, payback month",
        "Phases 0 to 2, net A$",
    )
    return table(header, rows, (2, 3, 4, 5))


PHASE_NAMES: Final = tuple((row[0], row[1]) for row in charts.ROADMAP[1:])


def phases_table(v: dict[str, float]) -> str:
    cost = model.build_by_phase(v)
    hour = model.offshore_hour_aud(v)
    rows = [("0 Discovery", str(model.PHASE_WEEKS[0]), money(cost[0]), "", "", "")]
    for phase, name in PHASE_NAMES:
        hours = sum(model.hours_released(w, v) for w in model.WORK if w.phase == phase)
        value = model.phase_value_month(phase, v, model.WORK, hour)
        rows.append(
            (
                f"{phase} {name}",
                str(model.PHASE_WEEKS[phase]),
                money(cost[phase]),
                model.one_decimal(hours),
                money(value),
                f"{cost[phase] / value:.0f}",
            )
        )
    rows.append(
        (
            "Total",
            str(sum(model.PHASE_WEEKS.values())),
            money(sum(cost.values())),
            model.one_decimal(sum(model.hours_released(w, v) for w in model.WORK)),
            money(sum(model.phase_value_month(p, v, model.WORK, hour) for p in (1, 2, 3))),
            "",
        )
    )
    header = (
        "Phase",
        "Weeks",
        "Build cost, A$",
        "Hours released a day",
        "Value a month, A$",
        "Months of its own value to repay its build",
    )
    return table(header, rows, (1, 2, 3, 4, 5), total=True)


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
        "Assumed today",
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


def scores_table(areas: list[model.Area]) -> str:
    """Two areas to a row, so the 30 reasons fit under the matrix on one landscape page."""
    cells = [(a.id, esc(a.area), str(a.value), str(a.ease), esc(a.reason)) for a in areas]
    half = (len(cells) + 1) // 2
    rows = [(*left, *right) for left, right in zip(cells[:half], cells[half:], strict=True)]
    header = ("ID", "Area", "V", "E", "Why it scores this way")
    return table((*header, *header), rows, (2, 3, 7, 8), nowrap=(1, 6))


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
                esc(w.label + (" †" if w.to_confirm else "")),
                esc(w.areas),
                str(w.phase),
                esc(f"{v[w.driver]:,g} {units[w.driver]}"),
                "" if per_hour else f"{w.minutes:g}",
                model.one_decimal(model.hours_today(w, v)),
                f"{w.share:.0%}",
                model.one_decimal(model.hours_released(w, v)),
                esc(w.basis),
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
            "",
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
        "What the minutes cover, and what stays with a person",
    )
    return table(header, rows, (2, 4, 5, 6, 7), total=True, nowrap=(1,))


def repos_table() -> str:
    rows = [
        (esc(name), esc(licence), f"{stars:,}", esc(pushed), esc(job))
        for name, licence, stars, pushed, job in REPOS
    ]
    return table(("Repository on GitHub", "Licence", "Stars", "Last push", "Job here"), rows, (2,))


# The proof of concept's measured results, read from the files its two runners write


POC: Final = DOCS.parent / "backend" / "poc"
PILOT_MODEL: Final = "qwen3:4b"
VERDICTS: Final = (
    "booked right",
    "booked wrong",
    "held, could have been booked",
    "held, as it should be",
    "booked, should have been held",
)
SECONDS_IN_MONTH: Final = 730 * 3600


def poc_json(name: str) -> Any:
    return json.loads((POC / name).read_text(encoding="utf-8"))


def words(count: int) -> str:
    """A small count as running text writes it."""
    return NUMBER_WORDS[count] if count < len(NUMBER_WORDS) else f"{count:,}"


def all_of(part: int, whole: int) -> str:
    """'all 1,103' when every one counts, and '1,100 of the 1,103' when some do not."""
    return f"all {whole:,}" if part == whole else f"{part:,} of the {whole:,}"


NUMBER_WORDS: Final = (
    "none",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
)
# Short names for the per-model counts the text quotes.
MODEL_KEYS: Final = {"qwen3:4b": "qwen", "llama3.2": "llama", "qwen3:0.6b": "tiny"}


def _run(results: Any, model_name: str, *, on_cpu: bool) -> Any:
    return next(r for r in results["runs"] if r["model"] == model_name and r["on_cpu"] == on_cpu)


# Ollama's tags, and the names the report uses for the same models.
MODEL_NAMES: Final = {
    "qwen3:4b": "Qwen3-4B",
    "llama3.2": "Llama 3.2 3B",
    "qwen3:0.6b": "Qwen3-0.6B",
}


def poc_extraction_table() -> str:
    rows = []
    for label, results in (
        ("First run", poc_json("results/extraction_first_run.json")),
        ("With the rules", poc_json("results/extraction.json")),
    ):
        for run in results["runs"]:
            found = run["summary"]["verdicts"]
            rows.append(
                (
                    label,
                    MODEL_NAMES[run["model"]],
                    "CPU" if run["on_cpu"] else "GPU",
                    *[str(found.get(verdict, 0)) for verdict in VERDICTS],
                    f"{run['summary']['median_seconds']:.1f}",
                )
            )
            label = ""
    header = (
        "",
        "Model",
        "On",
        "Booked right",
        "Booked wrong",
        "Held, could have been booked",
        "Held, as it should be",
        "Booked, should have been held",
        "Median seconds",
    )
    return table(header, rows, (3, 4, 5, 6, 7, 8), nowrap=(0, 1))


def poc_rules_table() -> str:
    rows = []
    for rule_set in poc_json("results/rules.json")["rule_sets"]:
        for result in rule_set["results"]:
            if "planted" not in result:
                continue
            rows.append(
                (
                    esc(result["check"]),
                    str(result["planted"]),
                    str(result["found"]),
                    str(len(result["missed"])),
                    str(len(result["not_planted"])),
                )
            )
    header = ("Check", "Planted", "Found", "Missed", "Raised and not planted")
    return table(header, rows, (1, 2, 3, 4))


def poc_figures(v: dict[str, float]) -> dict[str, str]:
    emails = poc_json("bookings.json")
    first_results = poc_json("results/extraction_first_run.json")
    first = _run(first_results, PILOT_MODEL, on_cpu=False)
    after = poc_json("results/extraction.json")
    ocr = poc_json("results/pod_ocr.json")
    gpu, cpu = (_run(after, PILOT_MODEL, on_cpu=flag) for flag in (False, True))
    rules = poc_json("results/rules.json")
    styles = poc_json("results/prompt_styles.json")["styles"]
    clipped, full = styles["clipped"], styles["full sentences"]
    day = rules["the_day"]
    checks = {r["check"]: r for s in rules["rule_sets"] for r in s["results"]}
    pods = checks["PODs matched to their job"]
    hosting = model.self_hosting(v)
    server_items = SECONDS_IN_MONTH / cpu["summary"]["median_seconds"]
    gpu_items = SECONDS_IN_MONTH / gpu["summary"]["median_seconds"]
    found = {
        "poc_emails": str(len(emails)),
        "poc_to_book": str(sum("expect" in e for e in emails)),
        "poc_for_a_person": str(sum("needs_a_person_because" in e for e in emails)),
        "poc_duplicates": str(sum("duplicate_of" in e for e in emails)),
        "poc_by_parser": str(gpu["summary"]["settled_by"].get("parser", 0)),
        "poc_model_calls": str(gpu["summary"]["model_calls"]),
        "poc_no_model": str(len(emails) - gpu["summary"]["model_calls"]),
        "poc_tokens_in": str(gpu["summary"]["mean_tokens_in"]),
        "poc_tokens_out": str(gpu["summary"]["mean_tokens_out"]),
        "poc_seconds_gpu": f"{gpu['summary']['median_seconds']:.2f}",
        "poc_seconds_cpu": f"{cpu['summary']['median_seconds']:.2f}",
        "poc_tokens_a_second_cpu": f"{cpu['summary']['output_tokens_a_second']:.0f}",
        "poc_gpu_share": f"{gpu['share_of_model_on_gpu']:.0%}",
        "poc_usd_per_1000": f"US${gpu['summary']['usd_per_1000_calls_at_haiku_prices']:.3f}",
        "poc_server_items": model.about(server_items),
        "poc_server_item_aud": f"A${hosting['cpu'] / server_items:.4f}",
        "poc_api_item_aud": (
            f"A${gpu['summary']['usd_per_1000_calls_at_haiku_prices'] / 1000 * v['usd_aud']:.4f}"
        ),
        "poc_gpu_server_items": model.about(gpu_items),
        "poc_gpu_item_aud": f"A${hosting['gpu'] / gpu_items:.4f}",
        "poc_emails_less_repeat": str(len(emails) - sum("duplicate_of" in e for e in emails)),
        "poc_ocr_photos": f"{ocr['photos']:,}",
        "poc_ocr_clear": f"{ocr['by_kind']['clear']['photos']:,}",
        "poc_ocr_clear_read": f"{ocr['by_kind']['clear']['docket_read'].get('right', 0):,}",
        "poc_ocr_covered": str(ocr["by_kind"]["covered"]["photos"]),
        "poc_ocr_covered_matched": str(ocr["by_kind"]["covered"]["matched"].get("right job", 0)),
        "poc_ocr_unreadable": str(ocr["by_kind"]["unreadable"]["photos"]),
        "poc_ocr_to_person": str(ocr["matched"].get("to a person", 0)),
        "poc_ocr_wrong_words": words(len(ocr["wrong"])),
        "poc_ocr_seconds": f"{ocr['median_seconds_a_photo']:.1f}",
        "poc_ocr_minutes": f"{ocr['total_minutes']:.0f}",
        "poc_readings": f"{day['reefer_readings']:,}",
        "poc_loads": str(day["refrigerated_loads"]),
        "poc_quiet": str(day["door_openings_and_defrosts_that_must_stay_quiet"]),
        "poc_deliveries": f"{day['deliveries']:,}",
        "poc_pods": f"{pods['pods']:,}",
        "poc_pods_by_docket": f"{pods['matched_by_docket_number']:,}",
        "poc_pods_no_docket": str(pods["no_docket_number_read"]),
        "poc_pods_by_name": str(pods["of_those_matched_by_name_and_address"]),
        "poc_pods_to_person": str(pods["of_those_sent_to_a_person"]),
        "poc_pods_wrong": str(len(pods["matched_to_the_wrong_job"])),
        "poc_pods_unreadable": str(pods["unreadable_and_sent_to_a_person"]),
        "poc_rules_ms": f"{sum(s['milliseconds'] for s in rules['rule_sets']):.0f}",
        "poc_clipped_in": str(styles["clipped"]["mean_tokens_in"]),
        "poc_clipped_cut": f"{1 - clipped['mean_tokens_in'] / full['mean_tokens_in']:.0%}",
        "poc_clipped_usd": f"US${styles['clipped']['usd_per_1000_calls_at_haiku_prices']:.3f}",
        "poc_full_usd": f"US${styles['full sentences']['usd_per_1000_calls_at_haiku_prices']:.3f}",
        "poc_clipped_wrong": str(len(styles["clipped"]["not_as_the_answer_key"])),
        "poc_faults": str(sum(r["planted"] for r in checks.values() if "planted" in r)),
        "poc_faults_found": str(sum(r["found"] for r in checks.values() if "planted" in r)),
        "poc_false_alarms": str(
            sum(len(r["not_planted"]) for r in checks.values() if "planted" in r)
        ),
    }
    for name, run in (("first", first), ("after", gpu)):
        for verdict in VERDICTS:
            key = verdict.replace(",", "").replace(" ", "_")
            found[f"poc_{name}_{key}"] = str(run["summary"]["verdicts"].get(verdict, 0))
    found |= _model_counts(first_results, after) | _deployed_figures()
    for key in ("poc_false_alarms", "poc_pods_wrong", "poc_duplicates", "poc_clipped_wrong"):
        found[f"{key}_words"] = words(int(found[key]))
    for part, whole in (
        ("poc_ocr_clear_read", "poc_ocr_clear"),
        ("poc_ocr_covered_matched", "poc_ocr_covered"),
        ("poc_faults_found", "poc_faults"),
    ):
        found[f"{part}_of"] = all_of(*(int(found[k].replace(",", "")) for k in (part, whole)))
    return found


def _model_counts(first_results: Any, after: Any) -> dict[str, str]:
    """Each model's counts on the GPU in both runs, written out for the running text."""
    found = {}
    for name, results in (("first", first_results), ("after", after)):
        for run in results["runs"]:
            if run["on_cpu"]:
                continue
            short = f"poc_{name}_{MODEL_KEYS[run['model']]}"
            for verdict in VERDICTS:
                key = verdict.replace(",", "").replace(" ", "_")
                found[f"{short}_{key}_words"] = words(run["summary"]["verdicts"].get(verdict, 0))
            found[f"{short}_seconds"] = f"{run['summary']['median_seconds']:.1f}"
    return found


def _deployed_figures() -> dict[str, str]:
    """The service in Docker, read over HTTP: once with the model on the GPU, once on the CPU."""
    found = {}
    for device, name in (("gpu", "deployed"), ("cpu", "deployed_cpu")):
        summary = poc_json(f"results/{name}.json")["summary"]
        found[f"poc_deployed_{device}_booked"] = str(summary["verdicts"].get("booked right", 0))
        found[f"poc_deployed_{device}_held"] = str(
            summary["verdicts"].get("held, as it should be", 0)
        )
        found[f"poc_deployed_{device}_seconds"] = (
            f"{summary['median_seconds_with_a_model_call']:.1f}"
        )
        found[f"poc_deployed_{device}_ms"] = f"{summary['median_milliseconds_without']:.1f}"
        found[f"poc_deployed_{device}_cold"] = f"{summary['first_request_seconds_after_start']:.1f}"
    return found


def blocks(v: dict[str, float]) -> dict[str, str]:
    areas = model.load_matrix()
    return {
        "table:volumes": volumes_table(),
        "table:functions": functions_table(areas),
        "table:calls": calls_table(v),
        "table:hosting": hosting_table(v),
        "table:running": running_table(v),
        "table:scenarios": scenarios_table(v),
        "table:phases": phases_table(v),
        "table:scores": scores_table(areas),
        "table:poc-extraction": poc_extraction_table(),
        "table:poc-rules": poc_rules_table(),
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


def number_sources(text: str) -> str:
    """Numbers the sources in the order the text first cites them, and lists them in that order.

    A citation is [[key]] and a source is a line "- [[key]]: ...". A citation with no source,
    or a source that is never cited, stops the build.
    """
    body, heading, listing = text.partition("\n## Sources")
    entries = dict(re.findall(r"^- \[\[([a-z]+)\]\]: (.+)$", listing, flags=re.MULTILINE))
    order = list(dict.fromkeys(re.findall(r"\[\[([a-z]+)\]\]", body)))
    if set(order) != set(entries):
        raise SystemExit(f"Sources and citations differ: {sorted(set(order) ^ set(entries))}")
    number = {key: str(i) for i, key in enumerate(order, start=1)}
    body = re.sub(r"\[\[([a-z]+)\]\]", lambda m: f"[{number[m.group(1)]}]", body)
    listed = "\n".join(f"{number[key]}. {entries[key]}" for key in order)
    return f"{body}{heading}{listing.split(chr(10), 1)[0]}\n\n{listed}\n"


def split_front_matter(text: str) -> tuple[dict[str, str], str]:
    _, head, body = text.split("---\n", 2)
    meta = dict(line.split(": ", 1) for line in head.strip().splitlines())
    return meta, body


def fill(text: str, values: dict[str, str]) -> str:
    """Swaps each {{name}} for its value; an unknown name raises KeyError, which is the check."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    return re.sub(r"\{\{([a-z0-9_:-]+)\}\}", lambda m: values[m.group(1)], text)


def pod_samples() -> str:
    """Three drawn POD photos side by side, as the OCR test read them."""
    parts = []
    for i, name in enumerate(("clear", "covered", "unreadable")):
        photo = (POC / "results" / "pod_samples" / f"{name}.jpg").read_bytes()
        data = base64.b64encode(photo).decode("ascii")
        parts.append(
            f'<image x="{i * 220}" y="0" width="200" height="260" '
            f'preserveAspectRatio="xMidYMid meet" href="data:image/jpeg;base64,{data}"/>'
        )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 260" role="img" '
        f'aria-label="Three drawn POD photos">{"".join(parts)}</svg>'
    )


def number_captions(body: str) -> str:
    """Numbers tables and figures in order, then swaps each @t-name or @f-name for its number."""
    count = {"table": 0, "figure": 0}
    labels: dict[str, str] = {}
    svgs = {
        name: path.read_text(encoding="utf-8")
        for name, path in charts.write_all(WORK_DIR / "figures").items()
    }
    svgs["pod-samples"] = pod_samples()

    def table_caption(match: re.Match[str]) -> str:
        count["table"] += 1
        labels[match.group(1)] = f"Table {count['table']}"
        label = f'<span class="label">Table {count["table"]}.</span>'
        return f"<table><caption>{label} {match.group(2)}</caption>"

    def figure(match: re.Match[str]) -> str:
        count["figure"] += 1
        labels[f"f-{match.group(2)}"] = f"Figure {count['figure']}"
        label = f'<span class="label">Figure {count["figure"]}.</span>'
        caption = f"<figcaption>{label} {match.group(1)}</figcaption>"
        return f"<figure>{svgs[match.group(2)]}{caption}</figure>"

    body = re.sub(r'<p id="(t-[a-z0-9-]+)">Table: (.*?)</p>\s*<table>', table_caption, body)
    body = re.sub(r'<p><img alt="([^"]*)" src="figure:([a-z-]+)" ?/?></p>', figure, body)
    return re.sub(r"@([tf]-[a-z0-9-]+)", lambda m: labels[m.group(1)], body)


def keep_together(body: str) -> str:
    """Stops a line breaking between a word such as Phase or Table and its number."""
    words = "Phase|Phases|Table|Figure|section|Appendix|month|months|week|weeks|step"

    def joined(match: re.Match[str]) -> str:
        return re.sub(rf"\b({words}) (\d+|[A-F])\b", r"\1&nbsp;\2", match.group(0))

    return re.sub(r"<(td|p|li)\b[^>]*>.*?</\1>", joined, body, flags=re.DOTALL)


def keep_short_tables(body: str, most_rows: int = 12) -> str:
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
        "The Phase 0 time study replaces them with measured numbers.</p>"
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
    values = model.figures(v) | phase_figures() | poc_figures(v) | blocks(v)
    converter = markdown.Markdown(extensions=["tables", "attr_list", "toc", "sane_lists"])
    body = converter.convert(number_sources(fill(text, values)))
    body, headings = number_headings(keep_short_tables(keep_together(number_captions(body))))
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
    # Edge leaves the author empty and names itself as the creator.
    writer = PdfWriter(clone_from=pdf)
    writer.add_metadata(
        {"/Title": meta["title"], "/Author": "Shailesh Upadhyay", "/Creator": "", "/Producer": ""}
    )
    writer.write(pdf)
