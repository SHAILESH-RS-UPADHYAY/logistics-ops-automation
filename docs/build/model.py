"""The numbers behind the proposal.

Every input lives in INPUTS with its unit and its source. Everything else is computed from them,
so the report, the deck and the workbook quote the same figures. `python model.py` logs the
headline results.
"""

from __future__ import annotations

import csv
import logging
import math
from dataclasses import dataclass, replace
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Final

DATA: Final = Path(__file__).resolve().parent.parent / "data"
MINUTES_PER_HOUR: Final = 60
TOKENS_PER_MILLION: Final = 1_000_000
HORIZON_MONTHS: Final = 24
LAKH: Final = 100_000

ASSUMED: Final = "Assumption"
MEASURE: Final = "Assumption, to be measured in the Phase 0 time study"
PRICE_PAGE: Final = "platform.claude.com/docs/en/about-claude/pricing, 11 Dec 2026"
AZURE: Final = "Azure retail prices API, Australia East, pay as you go, Linux, 11 Dec 2026"
ECB: Final = "ECB reference rate for 10 Dec 2026, via api.frankfurter.dev"


@dataclass(frozen=True)
class Input:
    key: str
    label: str
    value: float
    unit: str
    source: str
    group: str


@dataclass(frozen=True)
class WorkItem:
    key: str
    label: str
    areas: str
    phase: int
    driver: str
    minutes: float
    share: float


@dataclass(frozen=True)
class Area:
    id: str
    function: str
    area: str
    today: str
    approach: str
    tier: str
    inputs: str
    value: int
    ease: int
    person: str
    phase: int
    lines: str

    @property
    def score(self) -> int:
        return self.value * self.ease


def _inputs(group: str, *rows: tuple[str, str, float, str, str]) -> list[Input]:
    return [
        Input(key, label, value, unit, source, group) for key, label, value, unit, source in rows
    ]


INPUTS: Final[tuple[Input, ...]] = (
    *_inputs(
        "Rates and calendar",
        ("aud_inr", "Rupees per Australian dollar", 61.088, "INR per AUD", ECB),
        ("usd_aud", "Australian dollars per US dollar", 1.5187, "AUD per USD", ECB),
        ("working_days", "Working days in a month", 22, "days", ASSUMED),
        ("shift_hours", "Paid hours in a working day", 8, "hours", ASSUMED),
        (
            "server_hours",
            "Server hours in a month",
            730,
            "hours",
            "Average month used by Azure's calculator",
        ),
    ),
    *_inputs(
        "Volumes per working day",
        ("bookings", "Bookings that arrive by email", 300, "bookings", MEASURE),
        ("deliveries", "Deliveries, one POD each", 1200, "deliveries", MEASURE),
        ("runs", "Runs", 150, "runs", MEASURE),
        ("reefer_runs", "Refrigerated runs", 60, "runs", MEASURE),
        ("drivers", "Drivers on shift", 180, "drivers", MEASURE),
        ("renewals", "Compliance documents renewed", 3, "documents", MEASURE),
        ("watch_hours", "Time spent watching telematics screens", 8, "hours", MEASURE),
        ("register_hours", "Time spent keeping the expiry register", 0.4, "hours", MEASURE),
        ("planner_hours", "Allocator time on planning", 6, "hours", MEASURE),
        ("report_hours", "Time spent building reports", 1.6, "hours", MEASURE),
    ),
    *_inputs(
        "People",
        (
            "backoffice_month_inr",
            "Loaded cost of one back-office person",
            45_000,
            "INR per month",
            "Assumption: salary plus office, IT and supervision; replace with SLIC's own figure",
        ),
        (
            "onshore_award_hour",
            "Award minimum for a clerk in Australia",
            29.45,
            "AUD per hour",
            "Clerks Private Sector Award 2020 [MA000002], clause 16.1, Level 2 year 1, "
            "from 1 Jul 2026",
        ),
        (
            "onshore_oncost",
            "On-costs on top of the award rate",
            1.30,
            "multiplier",
            "Assumption: 12% superannuation guarantee plus payroll tax, insurance and leave",
        ),
        (
            "team_fte",
            "Build team",
            4.5,
            "people",
            "Assumption: lead AI engineer, two integration engineers, a full-stack engineer, "
            "a tester half time",
        ),
        (
            "team_month_inr",
            "Loaded cost of one build team member",
            120_000,
            "INR per month",
            "Assumption: blended rate; replace with SLIC's rate card",
        ),
        (
            "expert_fte",
            "Back-office lead on the project",
            0.5,
            "people",
            "Assumption: design, labelling test data and acceptance testing",
        ),
        ("support_fte", "Support after the build", 0.5, "people", ASSUMED),
    ),
    *_inputs(
        "Hosting",
        (
            "app_server_hour",
            "Application server, D8s v5 (8 vCPU, 32 GB)",
            0.7233,
            "AUD per hour",
            AZURE,
        ),
        ("database_hour", "PostgreSQL flexible server, D2ds v5", 0.3677, "AUD per hour", AZURE),
        ("storage_month", "Disks, backups, file storage and logs", 80, "AUD per month", ASSUMED),
        (
            "cpu_model_server_hour",
            "Model server option, D8s v5, CPU only",
            0.7233,
            "AUD per hour",
            AZURE,
        ),
        (
            "gpu_model_server_hour",
            "Model server option, NC4as T4 v3, one T4 GPU",
            1.0307,
            "AUD per hour",
            AZURE,
        ),
    ),
    *_inputs(
        "Model calls",
        (
            "message_ratio",
            "Inbox messages per booking",
            1.3,
            "messages",
            "Assumption: changes and queries arrive in the same inbox",
        ),
        (
            "message_in",
            "Tokens sent per message",
            2600,
            "tokens",
            "Assumption: cleaned email and attachment text plus 600 tokens of instructions; "
            "measured in the PoC",
        ),
        (
            "message_out",
            "Tokens returned per message",
            350,
            "tokens",
            "Assumption: the filled booking schema",
        ),
        (
            "pod_in",
            "Tokens sent per POD",
            1900,
            "tokens",
            "Assumption: one photo of about 1,500 tokens plus instructions",
        ),
        ("pod_out", "Tokens returned per POD", 150, "tokens", ASSUMED),
        ("document_in", "Tokens sent per compliance document", 2500, "tokens", ASSUMED),
        ("document_out", "Tokens returned per compliance document", 250, "tokens", ASSUMED),
        (
            "fallback_share",
            "Messages and PODs passed on to the large model",
            0.10,
            "share",
            ASSUMED,
        ),
        ("notes_month", "Weekly management notes", 4.33, "notes per month", "One a week"),
        ("note_in", "Tokens sent per note", 8000, "tokens", ASSUMED),
        ("note_out", "Tokens returned per note", 1200, "tokens", ASSUMED),
        (
            "agent_runs_month",
            "Exception investigations by the Phase 3 agent",
            87,
            "runs per month",
            "Assumption: 20 a week in the pilot",
        ),
        ("agent_in", "Tokens sent per investigation", 40_000, "tokens", ASSUMED),
        ("agent_out", "Tokens returned per investigation", 3000, "tokens", ASSUMED),
    ),
    *_inputs(
        "Model prices",
        (
            "small_in",
            "Small model input, Claude Haiku 5.5",
            0.10,
            "USD per million tokens",
            PRICE_PAGE,
        ),
        (
            "small_out",
            "Small model output, Claude Haiku 5.5",
            0.50,
            "USD per million tokens",
            PRICE_PAGE,
        ),
        (
            "large_in",
            "Large model input, Claude Sonnet 5.5",
            2.00,
            "USD per million tokens",
            PRICE_PAGE,
        ),
        (
            "large_out",
            "Large model output, Claude Sonnet 5.5",
            10.00,
            "USD per million tokens",
            PRICE_PAGE,
        ),
    ),
    *_inputs(
        "Timeline",
        (
            "build_months",
            "Build, from discovery to the end of Phase 3",
            8,
            "months",
            "Roadmap, 35 weeks",
        ),
        (
            "infra_from",
            "Servers running from",
            3,
            "month",
            "Roadmap: Phase 1 shadow run, weeks 12 and 13",
        ),
        ("live_phase1", "Phase 1 live from", 4, "month", "Roadmap, week 14"),
        ("live_phase2", "Phase 2 live from", 6, "month", "Roadmap, week 23"),
        ("live_phase3", "Phase 3 live from", 9, "month", "Roadmap, week 36"),
        ("first_month_share", "Benefit in the first live month", 0.5, "share", ASSUMED),
    ),
    *_inputs(
        "Upside, not counted in payback",
        ("waiting_share", "Runs that wait past the free time", 0.10, "share", MEASURE),
        ("waiting_hours", "Average wait past the free time", 0.75, "hours", MEASURE),
        (
            "waiting_rate",
            "Waiting time charge",
            90,
            "AUD per hour",
            "Assumption: to be read from the rate cards",
        ),
        ("waiting_unbilled", "Waiting time not billed today", 0.5, "share", MEASURE),
        ("unbilled_jobs", "Delivered jobs never invoiced", 0.003, "share", MEASURE),
        (
            "job_charge",
            "Average charge per delivery",
            110,
            "AUD",
            "Assumption: to be read from the invoices",
        ),
    ),
)

WORK: Final[tuple[WorkItem, ...]] = (
    WorkItem("intake", "Booking intake", "B1 to B4", 1, "bookings", 5.0, 0.70),
    WorkItem("pods", "POD reading, matching and chasing", "P1 to P4", 1, "deliveries", 1.5, 0.80),
    WorkItem("temperature", "Temperature records", "R1, R3", 1, "reefer_runs", 8.0, 0.90),
    WorkItem("watching", "Watching for exceptions", "O3, R2", 1, "watch_hours", 60, 0.60),
    WorkItem("expiry", "Expiry register and reminders", "K2, K3", 1, "register_hours", 60, 0.80),
    WorkItem("reconciliation", "Run reconciliation", "I1", 2, "runs", 6.0, 0.85),
    WorkItem("charges", "Charge checks and unbilled work", "I2, I3", 2, "deliveries", 0.75, 0.75),
    WorkItem("driver_hours", "Driver hours and attendance", "D1 to D3", 2, "drivers", 3.0, 0.80),
    WorkItem("site_times", "Arrival, departure and waiting time", "L1, L2", 2, "runs", 2.0, 0.90),
    WorkItem("driver_messages", "Run sheets and change messages", "O1", 2, "runs", 3.0, 0.80),
    WorkItem("paperwork", "Paperwork checks", "O2", 2, "runs", 2.0, 0.70),
    WorkItem("documents", "Compliance document entry", "K1", 2, "renewals", 10.0, 0.70),
    WorkItem("dispatch_checks", "Pre-dispatch checks", "T2", 2, "runs", 1.5, 0.80),
    WorkItem("planning", "Allocation and routing", "T1, T3", 3, "planner_hours", 60, 0.25),
    WorkItem("reports", "Report building", "M1, M2", 3, "report_hours", 60, 0.80),
)


TIERS: Final = ("rule", "solver", "small model", "large model")


def base_values() -> dict[str, float]:
    return {item.key: item.value for item in INPUTS}


def load_matrix() -> list[Area]:
    with (DATA / "matrix.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    numbers = ("value", "ease", "phase")
    return [
        Area(
            id=row["id"],
            function=row["function"],
            area=row["area"],
            today=row["today"],
            approach=row["approach"],
            tier=row["tier"],
            inputs=row["inputs"],
            person=row["person"],
            lines=row["lines"],
            **{key: int(row[key]) for key in numbers},
        )
        for row in rows
    ]


# Hours and their value


def hours_today(item: WorkItem, v: dict[str, float]) -> float:
    return v[item.driver] * item.minutes / MINUTES_PER_HOUR


def hours_released(item: WorkItem, v: dict[str, float]) -> float:
    return hours_today(item, v) * item.share


def offshore_hour_aud(v: dict[str, float]) -> float:
    return v["backoffice_month_inr"] / (v["working_days"] * v["shift_hours"]) / v["aud_inr"]


def onshore_hour_aud(v: dict[str, float]) -> float:
    return v["onshore_award_hour"] * v["onshore_oncost"]


def phase_value_month(
    phase: int, v: dict[str, float], work: tuple[WorkItem, ...], hour_aud: float
) -> float:
    daily = sum(hours_released(item, v) for item in work if item.phase == phase)
    return daily * v["working_days"] * hour_aud


# Costs


def model_calls_month(v: dict[str, float]) -> dict[str, float]:
    days = v["working_days"]
    return {
        "messages": v["bookings"] * v["message_ratio"] * days,
        "pods": v["deliveries"] * days,
        "documents": v["renewals"] * days,
    }


def call_usd(tokens_in: float, tokens_out: float, price_in: float, price_out: float) -> float:
    return (tokens_in * price_in + tokens_out * price_out) / TOKENS_PER_MILLION


def model_usd_month(v: dict[str, float]) -> dict[str, float]:
    calls = model_calls_month(v)
    small = (
        calls["messages"]
        * call_usd(v["message_in"], v["message_out"], v["small_in"], v["small_out"])
        + calls["pods"] * call_usd(v["pod_in"], v["pod_out"], v["small_in"], v["small_out"])
        + calls["documents"]
        * call_usd(v["document_in"], v["document_out"], v["small_in"], v["small_out"])
    )
    fallback = v["fallback_share"] * (
        calls["messages"]
        * call_usd(v["message_in"], v["message_out"], v["large_in"], v["large_out"])
        + calls["pods"] * call_usd(v["pod_in"], v["pod_out"], v["large_in"], v["large_out"])
    )
    notes = v["notes_month"] * call_usd(v["note_in"], v["note_out"], v["large_in"], v["large_out"])
    agent = v["agent_runs_month"] * call_usd(
        v["agent_in"], v["agent_out"], v["large_in"], v["large_out"]
    )
    return {
        "small model": small,
        "large model, fallback": fallback,
        "weekly notes": notes,
        "agent pilot": agent,
    }


def run_costs_month(v: dict[str, float]) -> dict[str, float]:
    """Monthly running cost in AUD once everything is live."""
    return {
        "Application server": v["app_server_hour"] * v["server_hours"],
        "Database": v["database_hour"] * v["server_hours"],
        "Storage, backups and logs": v["storage_month"],
        "Model calls": sum(model_usd_month(v).values()) * v["usd_aud"],
        "Support, half a person": v["support_fte"] * v["team_month_inr"] / v["aud_inr"],
    }


def build_month_aud(v: dict[str, float]) -> float:
    team = v["team_fte"] * v["team_month_inr"] + v["expert_fte"] * v["backoffice_month_inr"]
    return team / v["aud_inr"]


# Cash flow


@dataclass(frozen=True)
class Month:
    number: int
    cost: float
    benefit: float
    cumulative: float


def _live_share(month: int, live_from: float, v: dict[str, float]) -> float:
    if month < live_from:
        return 0.0
    return v["first_month_share"] if month == live_from else 1.0


def _cost_in_month(month: int, v: dict[str, float]) -> float:
    run = run_costs_month(v)
    cost = build_month_aud(v) if month <= v["build_months"] else run["Support, half a person"]
    if month >= v["infra_from"]:
        cost += run["Application server"] + run["Database"] + run["Storage, backups and logs"]
    if month >= v["live_phase1"]:
        cost += run["Model calls"]
    return cost


def cash_flow(
    v: dict[str, float], work: tuple[WorkItem, ...] = WORK, hour_aud: float | None = None
) -> list[Month]:
    rate = offshore_hour_aud(v) if hour_aud is None else hour_aud
    full = {phase: phase_value_month(phase, v, work, rate) for phase in (1, 2, 3)}
    months: list[Month] = []
    total = 0.0
    for number in range(1, HORIZON_MONTHS + 1):
        benefit = sum(_live_share(number, v[f"live_phase{p}"], v) * full[p] for p in full)
        cost = _cost_in_month(number, v)
        total += benefit - cost
        months.append(Month(number, cost, benefit, total))
    return months


def payback_month(months: list[Month]) -> int | None:
    return next((m.number for m in months if m.cumulative >= 0), None)


# Scenarios


@dataclass(frozen=True)
class Scenario:
    name: str
    volume: float = 1.0
    share: float = 1.0
    build: float = 1.0
    run: float = 1.0
    rate: float = 1.0
    onshore: bool = False


SCENARIOS: Final[tuple[Scenario, ...]] = (
    Scenario("Base case"),
    Scenario("Volumes 20% lower", volume=0.8),
    Scenario("Time saved 25% lower", share=0.75),
    Scenario("Value of an hour 10% lower", rate=0.9),
    Scenario("Running costs 15% higher", run=1.15),
    Scenario("Build 30% dearer", build=1.3),
    Scenario("Work done in Australia at award rates", onshore=True),
)

VOLUME_KEYS: Final = (
    "bookings",
    "deliveries",
    "runs",
    "reefer_runs",
    "drivers",
    "renewals",
    "watch_hours",
    "register_hours",
    "planner_hours",
    "report_hours",
)
RUN_KEYS: Final = ("app_server_hour", "database_hour", "storage_month", "support_fte")


def apply(
    scenario: Scenario, base: dict[str, float]
) -> tuple[dict[str, float], tuple[WorkItem, ...], float]:
    v = dict(base)
    for key in VOLUME_KEYS:
        v[key] *= scenario.volume
    for key in RUN_KEYS:
        v[key] *= scenario.run
    v["team_month_inr"] *= scenario.build
    work = tuple(replace(item, share=item.share * scenario.share) for item in WORK)
    rate = onshore_hour_aud(v) if scenario.onshore else offshore_hour_aud(v) * scenario.rate
    return v, work, rate


def scenario_results(base: dict[str, float]) -> list[tuple[str, int | None, float]]:
    rows = []
    for scenario in SCENARIOS:
        v, work, rate = apply(scenario, base)
        months = cash_flow(v, work, rate)
        rows.append((scenario.name, payback_month(months), months[-1].cumulative))
    return rows


def upside_month(v: dict[str, float]) -> dict[str, float]:
    days = v["working_days"]
    waiting = (
        v["runs"]
        * v["waiting_share"]
        * v["waiting_hours"]
        * v["waiting_rate"]
        * v["waiting_unbilled"]
        * days
    )
    unbilled = v["deliveries"] * v["unbilled_jobs"] * v["job_charge"] * days
    return {"Waiting time billed": waiting, "Unbilled deliveries found": unbilled}


# Figures quoted in the report and the deck, formatted once here


def one_decimal(amount: float) -> str:
    """Rounds half up, as Excel does, so the report and the workbook show the same digit."""
    return str(Decimal(str(round(amount, 6))).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def indian(amount: float) -> str:
    """Whole rupees grouped the Indian way: 1,20,000."""
    whole = f"{amount:.0f}"
    head, tail = whole[:-3], whole[-3:]
    groups: list[str] = []
    while len(head) > 2:  # noqa: PLR2004 (above the thousands, Indian grouping is in twos)
        groups.insert(0, head[-2:])
        head = head[:-2]
    return ",".join([head, *groups, tail] if head else [*groups, tail])


def aud(amount: float, decimals: int = 0) -> str:
    sign = "−" if amount < 0 else ""
    return f"{sign}A${abs(amount):,.{decimals}f}"


def inr(amount_aud: float, v: dict[str, float]) -> str:
    rupees = amount_aud * v["aud_inr"]
    if rupees >= LAKH:
        lakh = rupees / LAKH
        return f"₹{lakh:.1f} lakh" if lakh >= 10 else f"₹{lakh:.2f} lakh"  # noqa: PLR2004
    return f"₹{rupees:,.0f}"


def self_hosting(v: dict[str, float]) -> dict[str, float]:
    """What a model server costs against the small-model calls it would replace."""
    calls = model_calls_month(v)
    items = calls["messages"] + calls["pods"] + calls["documents"]
    api_aud = model_usd_month(v)["small model"] * v["usd_aud"]
    per_item = api_aud / items
    cpu = v["cpu_model_server_hour"] * v["server_hours"]
    gpu = v["gpu_model_server_hour"] * v["server_hours"]
    return {
        "items": items,
        "api_aud": api_aud,
        "cpu": cpu,
        "gpu": gpu,
        "cpu_break_even": cpu / per_item,
        "gpu_break_even": gpu / per_item,
    }


def running_break_even_hours(v: dict[str, float]) -> float:
    """Hours released a day at which the value covers the monthly running cost."""
    run = run_costs_month(v)
    usd = model_usd_month(v)
    released = sum(hours_released(item, v) for item in WORK)
    variable = (usd["small model"] + usd["large model, fallback"]) * v["usd_aud"]
    fixed = sum(run.values()) - variable
    per_hour = offshore_hour_aud(v) - variable / (released * v["working_days"])
    return fixed / (per_hour * v["working_days"])


def figures(v: dict[str, float]) -> dict[str, str]:
    released_by_phase = {
        p: sum(hours_released(w, v) for w in WORK if w.phase == p) for p in (1, 2, 3)
    }
    today = sum(hours_today(w, v) for w in WORK)
    released = sum(released_by_phase.values())
    flow = cash_flow(v)
    deepest = min(flow, key=lambda m: m.cumulative)
    run = run_costs_month(v)
    usd = model_usd_month(v)
    calls = model_calls_month(v)
    build = build_month_aud(v) * v["build_months"]
    value = sum(phase_value_month(p, v, WORK, offshore_hour_aud(v)) for p in (1, 2, 3))
    onshore = cash_flow(v, WORK, onshore_hour_aud(v))
    what_ifs = [p for name, p, _ in scenario_results(v)[1:-1] if p is not None]
    upside = upside_month(v)
    hosting = self_hosting(v)
    tiers = {tier: sum(a.tier == tier for a in load_matrix()) for tier in TIERS}
    value_after_running = (value - sum(run.values())) / value
    paybacks = {s.name: p for s, (_, p, _) in zip(SCENARIOS, scenario_results(v), strict=True)}
    f = {
        "aud_inr": f"{v['aud_inr']:.3f}",
        "usd_aud": f"{v['usd_aud']:.4f}",
        "hours_today": one_decimal(today),
        "hours_released": one_decimal(released),
        "share_released": f"{released / today:.0%}",
        "people_released": one_decimal(released / v["shift_hours"]),
        "offshore_hour": aud(offshore_hour_aud(v), 2),
        "offshore_hour_inr": inr(offshore_hour_aud(v), v),
        "onshore_hour": aud(onshore_hour_aud(v), 2),
        "value_month": aud(value),
        "value_month_inr": inr(value, v),
        "value_month_onshore": aud(value * onshore_hour_aud(v) / offshore_hour_aud(v)),
        "build_total": aud(build),
        "build_total_inr": inr(build, v),
        "build_month": aud(build_month_aud(v)),
        "build_months": f"{v['build_months']:.0f}",
        "run_total": aud(sum(run.values())),
        "run_total_inr": inr(sum(run.values()), v),
        "run_app": aud(run["Application server"]),
        "run_db": aud(run["Database"]),
        "run_storage": aud(run["Storage, backups and logs"]),
        "run_servers": aud(
            run["Application server"] + run["Database"] + run["Storage, backups and logs"]
        ),
        "run_models": aud(run["Model calls"]),
        "run_models_usd": f"US${sum(usd.values()):.2f}",
        "run_support": aud(run["Support, half a person"]),
        "usd_small": f"US${usd['small model']:.2f}",
        "usd_fallback": f"US${usd['large model, fallback']:.2f}",
        "usd_notes": f"US${usd['weekly notes']:.2f}",
        "usd_agent": f"US${usd['agent pilot']:.2f}",
        "calls_messages": f"{calls['messages']:,.0f}",
        "calls_pods": f"{calls['pods']:,.0f}",
        "calls_documents": f"{calls['documents']:,.0f}",
        "payback": str(payback_month(flow)),
        "payback_range": f"{min(what_ifs)} to {max(what_ifs)}",
        "payback_onshore": str(payback_month(onshore)),
        "net_24": aud(flow[-1].cumulative),
        "net_24_inr": inr(flow[-1].cumulative, v),
        "net_24_onshore": aud(onshore[-1].cumulative),
        "deepest": aud(-deepest.cumulative),
        "deepest_inr": inr(-deepest.cumulative, v),
        "deepest_month": str(deepest.number),
        "upside_waiting": aud(upside["Waiting time billed"]),
        "upside_unbilled": aud(upside["Unbilled deliveries found"]),
        "upside_total": aud(sum(upside.values())),
        "upside_ratio": f"{sum(upside.values()) / value:.1f}",
        "api_small_aud": aud(hosting["api_aud"]),
        "cpu_server": aud(hosting["cpu"]),
        "gpu_server": aud(hosting["gpu"]),
        "cpu_ratio": f"{hosting['cpu'] / hosting['api_aud']:.0f}",
        "gpu_ratio": f"{hosting['gpu'] / hosting['api_aud']:.0f}",
        "cpu_break_even": f"{hosting['cpu_break_even'] / 1e6:.1f} million",
        "gpu_break_even": f"{hosting['gpu_break_even'] / 1e6:.1f} million",
        "small_items": f"{hosting['items']:,.0f}",
        "break_even_hours": str(math.ceil(running_break_even_hours(v))),
        "tier_rule": str(tiers["rule"]),
        "tier_solver": str(tiers["solver"]),
        "tier_small": str(tiers["small model"]),
        "tier_large": str(tiers["large model"]),
        "tier_no_model": str(tiers["rule"] + tiers["solver"]),
        "tier_model": str(tiers["small model"] + tiers["large model"]),
        "backoffice_month_inr": f"₹{indian(v['backoffice_month_inr'])}",
        "team_fte": f"{v['team_fte']:g}",
        "team_month_inr": f"₹{indian(v['team_month_inr'])}",
        "reefer_runs": f"{v['reefer_runs']:g}",
        "fallback_share": f"{v['fallback_share']:.0%}",
        "agent_runs": f"{v['agent_runs_month']:g}",
        "value_kept": f"{value_after_running:.0%}",
        "payback_share": str(paybacks["Time saved 25% lower"]),
    }
    for p, hours in released_by_phase.items():
        f[f"hours_p{p}"] = one_decimal(hours)
    return f


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    values = base_values()
    released = sum(hours_released(item, values) for item in WORK)
    flow = cash_flow(values)
    logging.info(
        "Hours released per day: %.1f of %.1f", released, sum(hours_today(i, values) for i in WORK)
    )
    logging.info(
        "Offshore hour: A$%.2f, onshore hour: A$%.2f",
        offshore_hour_aud(values),
        onshore_hour_aud(values),
    )
    logging.info(
        "Build per month: A$%.0f, run per month: %s",
        build_month_aud(values),
        run_costs_month(values),
    )
    logging.info("Model calls per month, USD: %s", model_usd_month(values))
    logging.info(
        "Payback month: %s, 24-month net: A$%.0f", payback_month(flow), flow[-1].cumulative
    )
    for row in scenario_results(values):
        logging.info("%s", row)
