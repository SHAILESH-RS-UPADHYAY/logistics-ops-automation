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
NIGHTS_A_MONTH: Final = 365 / 12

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
    # What the minutes cover, and what stays with a person after the automation.
    basis: str
    # The brief lists the area but does not say the check is made today, so Phase 0 confirms it.
    to_confirm: bool = False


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
    reason: str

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
        (
            "working_days",
            "Working days in a month",
            22,
            "days",
            "Assumption: weekdays only; weekend work would add volume and bring payback forward",
        ),
        ("shift_hours", "Paid hours in a working day", 8, "hours", "Assumption: one full shift"),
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
        (
            "support_fte",
            "Support after the build",
            0.5,
            "people",
            "Assumption: fixes, new customer parsers and model checks in working hours",
        ),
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
        (
            "storage_month",
            "Disks, backups, file storage and logs",
            80,
            "AUD per month",
            "Assumption: sized in Phase 0 from the POD images and emails kept",
        ),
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
            "Assumption sized for real mail: cleaned email and attachment text plus 600 tokens "
            "of instructions. The PoC's short test emails used far fewer (report, section 6)",
        ),
        (
            "instruction_tokens",
            "Instruction tokens in each booking call",
            600,
            "tokens",
            "Assumption: part of the 2,600 above; the PoC's instructions are shorter",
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
        ("pod_out", "Tokens returned per POD", 150, "tokens", "Assumption: five short fields"),
        (
            "document_in",
            "Tokens sent per compliance document",
            2500,
            "tokens",
            "Assumption: one scanned page as an image plus instructions",
        ),
        (
            "document_out",
            "Tokens returned per compliance document",
            250,
            "tokens",
            "Assumption: holder, type, number and two dates",
        ),
        (
            "fallback_share",
            "Messages and PODs passed on to the large model",
            0.10,
            "share",
            "Assumption: logged per customer from the first day",
        ),
        ("notes_month", "Weekly management notes", 4.33, "notes per month", "One a week"),
        (
            "note_in",
            "Tokens sent per note",
            8000,
            "tokens",
            "Assumption: a week of totals from SQL as a table",
        ),
        ("note_out", "Tokens returned per note", 1200, "tokens", "Assumption: about one page"),
        (
            "agent_runs_month",
            "Exception investigations by the Phase 3 agent",
            87,
            "investigations per month",
            "Assumption: 20 a week in the pilot",
        ),
        (
            "agent_in",
            "Tokens sent per investigation",
            40_000,
            "tokens",
            "Assumption: all turns of one investigation added up; measured in the pilot",
        ),
        (
            "agent_out",
            "Tokens returned per investigation",
            3000,
            "tokens",
            "Assumption: tool calls and the write-up; measured in the pilot",
        ),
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
            "small_cache_read",
            "Small model cached input, Claude Haiku 5.5",
            0.01,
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
        (
            "build_weeks",
            "Build weeks, from discovery to the end of Phase 3",
            35,
            "weeks",
            "Roadmap",
        ),
        (
            "build_weeks_two_phases",
            "Build weeks to the end of Phase 2's shadow run",
            22,
            "weeks",
            "Roadmap",
        ),
        ("live_phase1", "Phase 1 live from", 4, "month", "Roadmap, week 14"),
        ("live_phase2", "Phase 2 live from", 6, "month", "Roadmap, week 23"),
        ("live_phase3", "Phase 3 live from", 9, "month", "Roadmap, week 36"),
        (
            "first_month_share",
            "Benefit in the first live month",
            0.5,
            "share",
            "Assumption: the team works both ways for part of the month",
        ),
        (
            "benefit_lag",
            "Months from go-live until the released hours are put to other work",
            0,
            "months",
            "Assumption: none in the base case; three months in one what-if",
        ),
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

# Assumption: the minutes a person takes to confirm a booking the system filled in. It only
# explains the intake share in the report (section 8), and Phase 0 times it.
CONFIRM_MINUTES: Final = 2.0

WORK: Final[tuple[WorkItem, ...]] = (
    WorkItem(
        "intake",
        "Booking intake",
        "B1 to B4",
        1,
        "bookings",
        5.0,
        0.70,
        "Reading and keying one booking. Failed checks and new customers stay with a person",
    ),
    WorkItem(
        "pods",
        "POD reading, matching and chasing",
        "P1 to P4",
        1,
        "deliveries",
        1.5,
        0.80,
        "Opening, reading and attaching one POD. Unclear images stay with a person",
    ),
    WorkItem(
        "temperature",
        "Temperature records",
        "R1, R3",
        1,
        "reefer_runs",
        8.0,
        0.90,
        "Exporting one log and building the record. Reading the exceptions stays",
        to_confirm=True,
    ),
    WorkItem(
        "watching",
        "Watching for exceptions",
        "O3, R2",
        1,
        "watch_hours",
        60,
        0.60,
        "Alerts replace watching the screens. Acting on each alert stays",
    ),
    WorkItem(
        "expiry",
        "Expiry register and reminders",
        "K2, K3",
        1,
        "register_hours",
        60,
        0.80,
        "The list and the reminders build themselves. Chasing renewals stays",
    ),
    WorkItem(
        "reconciliation",
        "Run reconciliation",
        "I1",
        2,
        "runs",
        6.0,
        0.85,
        "Matching a run to its PODs and invoice lines. Mismatches stay with accounts",
    ),
    WorkItem(
        "charges",
        "Charge checks and unbilled work",
        "I2, I3",
        2,
        "deliveries",
        0.75,
        0.75,
        "Checking one line against the rate card. A person approves every changed charge",
        to_confirm=True,
    ),
    WorkItem(
        "driver_hours",
        "Driver hours and attendance",
        "D1 to D3",
        2,
        "drivers",
        3.0,
        0.80,
        "Adding up one driver's hours and comparing the roster. A supervisor resolves flags",
    ),
    WorkItem(
        "site_times",
        "Arrival, departure and waiting time",
        "L1, L2",
        2,
        "runs",
        2.0,
        0.90,
        "Noting a run's site times from calls and sheets. Charge lines are approved",
    ),
    WorkItem(
        "driver_messages",
        "Run sheets and change messages",
        "O1",
        2,
        "runs",
        3.0,
        0.80,
        "Sending one run sheet and its changes. Calls about exceptions stay",
    ),
    WorkItem(
        "paperwork",
        "Paperwork checks",
        "O2",
        2,
        "runs",
        2.0,
        0.70,
        "Checking one load's papers. Missing papers are still chased by a person",
    ),
    WorkItem(
        "documents",
        "Compliance document entry",
        "K1",
        2,
        "renewals",
        10.0,
        0.70,
        "Typing one licence or certificate. Every first capture is confirmed by a person",
    ),
    WorkItem(
        "dispatch_checks",
        "Pre-dispatch checks",
        "T2",
        2,
        "runs",
        1.5,
        0.80,
        "Checking one run against hours, licence and vehicle. Warnings stay with the allocator",
        to_confirm=True,
    ),
    WorkItem(
        "planning",
        "Allocation and routing",
        "T1, T3",
        3,
        "planner_hours",
        60,
        0.25,
        "Allocators keep three quarters of the time to check and change every plan",
    ),
    WorkItem(
        "reports",
        "Report building",
        "M1, M2",
        3,
        "report_hours",
        60,
        0.80,
        "Exports and spreadsheets. Reading and questioning the pack stays",
    ),
)
# Build weeks by phase, from the roadmap: weeks 1 to 2, 3 to 13, 14 to 22 and 23 to 35.
PHASE_WEEKS: Final = {0: 2, 1: 11, 2: 9, 3: 13}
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
            reason=row["reason"],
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


def build_by_phase(v: dict[str, float]) -> dict[int, float]:
    """The build cost shared out by the weeks each phase takes on the roadmap."""
    week = build_month_aud(v) * v["build_months"] / sum(PHASE_WEEKS.values())
    return {phase: weeks * week for phase, weeks in PHASE_WEEKS.items()}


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


def build_share(month: int, v: dict[str, float]) -> float:
    """How much of a month the build team works. A plan cut short can end part way through one."""
    return min(1.0, max(0.0, v["build_months"] - (month - 1)))


def _cost_in_month(month: int, v: dict[str, float]) -> float:
    run = run_costs_month(v)
    share = build_share(month, v)
    cost = build_month_aud(v) * share + run["Support, half a person"] * (1 - share)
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
        benefit = sum(
            _live_share(number, v[f"live_phase{p}"] + v["benefit_lag"], v) * full[p] for p in full
        )
        cost = _cost_in_month(number, v)
        total += benefit - cost
        months.append(Month(number, cost, benefit, total))
    return months


def payback_month(months: list[Month]) -> int | None:
    return next((m.number for m in months if m.cumulative >= 0), None)


# Scenarios


ONE_INPUT: Final = "One input moves"
SEVERAL: Final = "More than one input moves, or the timing moves"
OTHER_PLAN: Final = "A different plan or valuation"


@dataclass(frozen=True)
class Scenario:
    key: str
    name: str
    group: str = ""
    volume: float = 1.0
    share: float = 1.0
    build: float = 1.0
    run: float = 1.0
    rate: float = 1.0
    onshore: bool = False
    # Months by which the build and every go-live slip.
    late: int = 0
    # Months after go-live before the released hours are put to other work.
    lag: int = 0
    phases: int = 3
    in_tenancy: bool = False
    confirmed_only: bool = False


SCENARIOS: Final[tuple[Scenario, ...]] = (
    Scenario("base", "Base case"),
    Scenario("volume", "Volumes 20% lower", ONE_INPUT, volume=0.8),
    Scenario("share", "Time saved 25% lower", ONE_INPUT, share=0.75),
    Scenario("rate", "Value of an hour 10% lower", ONE_INPUT, rate=0.9),
    Scenario("run", "Running costs 15% higher", ONE_INPUT, run=1.15),
    Scenario("build", "Team rates 30% higher", ONE_INPUT, build=1.3),
    Scenario("both", "Volumes 20% lower and time saved 25% lower", SEVERAL, volume=0.8, share=0.75),
    Scenario("late", "The build and every go-live two months late", SEVERAL, late=2),
    Scenario("lag", "Released hours put to other work three months late", SEVERAL, lag=3),
    Scenario(
        "unconfirmed", "Three checks found not to be done today", SEVERAL, confirmed_only=True
    ),
    Scenario("tenancy", "Small model on a GPU server in the tenancy", OTHER_PLAN, in_tenancy=True),
    Scenario("two_phases", "Stop after Phase 2", OTHER_PLAN, phases=2),
    Scenario(
        "onshore",
        "Hours valued at the Australian award rate plus on-costs",
        OTHER_PLAN,
        onshore=True,
    ),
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
TIMELINE_KEYS: Final = ("build_months", "infra_from", "live_phase1", "live_phase2", "live_phase3")
LAST_PHASE: Final = 3


def apply(
    scenario: Scenario, base: dict[str, float]
) -> tuple[dict[str, float], tuple[WorkItem, ...], float]:
    v = dict(base)
    for key in VOLUME_KEYS:
        v[key] *= scenario.volume
    for key in RUN_KEYS:
        v[key] *= scenario.run
    v["team_month_inr"] *= scenario.build
    if scenario.phases < LAST_PHASE:
        # The build ends with Phase 2's shadow run, and the Phase 3 model work never starts.
        v["build_months"] *= v["build_weeks_two_phases"] / v["build_weeks"]
        v["notes_month"] = v["agent_runs_month"] = 0
    # A slip adds the same months to a short plan as to the full one, so it comes after the cut.
    for key in TIMELINE_KEYS:
        v[key] += scenario.late
    v["benefit_lag"] += scenario.lag
    if scenario.in_tenancy:
        # The GPU server runs beside the application server from the same month. No booking,
        # POD or document goes to the API, so there is no fallback and no agent pilot. The
        # weekly notes are written from totals and stay on the API.
        v["app_server_hour"] += v["gpu_model_server_hour"]
        v["small_in"] = v["small_out"] = v["fallback_share"] = v["agent_runs_month"] = 0
    work = tuple(
        replace(item, share=item.share * scenario.share)
        for item in WORK
        if item.phase <= scenario.phases and not (scenario.confirmed_only and item.to_confirm)
    )
    rate = onshore_hour_aud(v) if scenario.onshore else offshore_hour_aud(v) * scenario.rate
    return v, work, rate


# The same what-ifs on the plan the report recommends, stopped after Phase 2.
TWO_PHASE_SCENARIOS: Final[tuple[Scenario, ...]] = tuple(
    replace(s, key=f"{s.key}_two", name=f"{s.name}, stopped after Phase 2", phases=2)
    for s in SCENARIOS
    if s.phases == LAST_PHASE and s.key != "base"
)


def scenario_results(
    base: dict[str, float], scenarios: tuple[Scenario, ...] = SCENARIOS
) -> list[tuple[Scenario, int | None, float]]:
    rows = []
    for scenario in scenarios:
        months = cash_flow(*apply(scenario, base))
        rows.append((scenario, payback_month(months), months[-1].cumulative))
    return rows


def benefit_floor(flow: list[Month]) -> float:
    """The share of a plan's benefit at which 24 months of benefit equal 24 months of cost."""
    return sum(m.cost for m in flow) / sum(m.benefit for m in flow)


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


def about(amount: float) -> str:
    """Two significant figures, for the text. Tables and the workbook keep the exact value."""
    digits = len(f"{abs(amount):.0f}")
    return f"{round(amount, 2 - digits):,.0f}"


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
    results = scenario_results(v)
    one_input = [p for s, p, _ in results if s.group == ONE_INPUT and p is not None]
    two_results = scenario_results(v, TWO_PHASE_SCENARIOS)
    two_one_input = [p for s, p, _ in two_results if s.group == ONE_INPUT and p is not None]
    by_phase = build_by_phase(v)
    phase_value = {p: phase_value_month(p, v, WORK, offshore_hour_aud(v)) for p in (1, 2, 3)}
    unconfirmed = [w for w in WORK if w.to_confirm]
    documents = model_calls_month(v)["documents"] * call_usd(
        v["document_in"], v["document_out"], v["small_in"], v["small_out"]
    )
    # Messages and PODs only, to compare with sending those same items to the large model.
    routed = usd["small model"] - documents + usd["large model, fallback"]
    # The Batch API halves the price of the calls that can wait: the notes and the documents.
    batch_saving = (
        usd["weekly notes"]
        + calls["documents"]
        * call_usd(v["document_in"], v["document_out"], v["small_in"], v["small_out"])
    ) / 2
    cached_tokens = calls["messages"] * v["instruction_tokens"] / TOKENS_PER_MILLION
    upside = upside_month(v)
    hosting = self_hosting(v)
    two = apply(next(s for s in SCENARIOS if s.key == "two_phases"), v)
    two_flow = cash_flow(*two)
    two_deepest = min(two_flow, key=lambda m: m.cumulative)
    # Eight hours every night of the year, staffed by people who each work the usual days.
    night_people = NIGHTS_A_MONTH / v["working_days"]
    two_run = run_costs_month(two[0])
    two_value = phase_value[1] + phase_value[2]
    intake = next(w for w in WORK if w.key == "intake")
    tiers = {tier: sum(a.tier == tier for a in load_matrix()) for tier in TIERS}
    value_after_running = (value - sum(run.values())) / value
    f = {
        "aud_inr": f"{v['aud_inr']:.3f}",
        "usd_aud": f"{v['usd_aud']:.4f}",
        "hours_today": one_decimal(today),
        "hours_released": one_decimal(released),
        "share_released": f"{released / today:.0%}",
        "people_released": f"{released / v['shift_hours']:.0f}",
        "offshore_hour": aud(offshore_hour_aud(v), 2),
        "cost_today_month": aud(today * v["working_days"] * offshore_hour_aud(v)),
        "cost_today_month_inr": inr(today * v["working_days"] * offshore_hour_aud(v), v),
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
        "payback_range": f"{min(one_input)} to {max(one_input)}",
        "payback_margin": aud(next(m.cumulative for m in flow if m.cumulative >= 0)),
        "benefit_floor": f"{benefit_floor(flow):.0%}",
        "benefit_floor_two_phases": f"{benefit_floor(two_flow):.0%}",
        "payback_range_two_phases": f"{min(two_one_input)} to {max(two_one_input)}",
        "deepest_two_phases": aud(-two_deepest.cumulative),
        "deepest_month_two_phases": str(two_deepest.number),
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
        "hours_today_about": f"{today:.0f}",
        "hours_released_about": f"{released:.0f}",
        "value_month_about": aud(float(about(value).replace(",", ""))),
        "build_total_about": aud(float(about(build).replace(",", ""))),
        "run_total_about": aud(float(about(sum(run.values())).replace(",", ""))),
        "net_24_about": aud(float(about(flow[-1].cumulative).replace(",", ""))),
        "deepest_about": aud(float(about(-deepest.cumulative).replace(",", ""))),
        "run_models_usd_about": f"US${sum(usd.values()):.0f}",
        "build_first_two": aud(by_phase[0] + by_phase[1] + by_phase[2]),
        "build_first_two_inr": inr(by_phase[0] + by_phase[1] + by_phase[2], v),
        "weeks_first_two": str(PHASE_WEEKS[0] + PHASE_WEEKS[1] + PHASE_WEEKS[2]),
        "weeks_all": str(sum(PHASE_WEEKS.values())),
        "hours_first_two": one_decimal(released_by_phase[1] + released_by_phase[2]),
        "share_first_two": f"{(released_by_phase[1] + released_by_phase[2]) / released:.0%}",
        "phase3_years": f"{by_phase[3] / phase_value[3] / 12:.0f}",
        "unconfirmed_today": one_decimal(sum(hours_today(w, v) for w in unconfirmed)),
        "unconfirmed_released": one_decimal(sum(hours_released(w, v) for w in unconfirmed)),
        "usd_routed": f"US${routed:.2f}",
        "message_in": f"{v['message_in']:,.0f}",
        "gps_rows": f"{v['runs'] * 10 * 120:,.0f}",
        "message_out": f"{v['message_out']:,.0f}",
        "instruction_tokens": f"{v['instruction_tokens']:,.0f}",
        "usd_batch_saving": f"US${batch_saving:.2f}",
        "usd_all_large": f"US${usd['large model, fallback'] / v['fallback_share']:.2f}",
        "usd_cache_saving": f"US${cached_tokens * (v['small_in'] - v['small_cache_read']):.2f}",
        "people_first_two": (
            f"{(released_by_phase[1] + released_by_phase[2]) / v['shift_hours']:.0f}"
        ),
        "value_first_two_about": aud(float(about(two_value).replace(",", ""))),
        "value_first_two_inr": inr(two_value, v),
        "run_two_phases_about": aud(float(about(sum(two_run.values())).replace(",", ""))),
        "run_two_phases_inr": inr(sum(two_run.values()), v),
        "run_two_phases": aud(sum(two_run.values())),
        "run_models_two_phases": aud(two_run["Model calls"]),
        "net_two_phases_about": aud(float(about(two_flow[-1].cumulative).replace(",", ""))),
        "net_two_phases_inr": inr(two_flow[-1].cumulative, v),
        "build_first_two_about": aud(
            float(about(by_phase[0] + by_phase[1] + by_phase[2]).replace(",", ""))
        ),
        "night_desk_people": f"{night_people:.1f}",
        "night_desk": aud(night_people * v["backoffice_month_inr"] / v["aud_inr"]),
        "hours_first_two_about": f"{released_by_phase[1] + released_by_phase[2]:.0f}",
        "intake_minutes": f"{intake.minutes:g}",
        "intake_share": f"{intake.share:.0%}",
        "confirm_minutes": f"{CONFIRM_MINUTES:g}",
        "intake_share_confirmed": f"{1 - CONFIRM_MINUTES / intake.minutes:.0%}",
        "intake_share_half": f"{1 - CONFIRM_MINUTES / 2 / intake.minutes:.0%}",
    }
    for scenario, month, net in results + two_results:
        if month is None:
            raise ValueError(f"{scenario.name} is not paid back; reword the text that quotes it")
        f[f"payback_{scenario.key}"] = str(month)
        f[f"net_{scenario.key}"] = aud(net)
    for p in (0, 1, 2, 3):
        f[f"build_p{p}"] = aud(by_phase[p])
    for p, amount in phase_value.items():
        f[f"value_p{p}"] = aud(amount)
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
