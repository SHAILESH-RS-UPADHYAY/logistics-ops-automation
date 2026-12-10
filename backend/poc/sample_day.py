"""One made-up working day with faults planted in it, for rules_eval to find.

Every name, address and amount comes from a fixed seed. The day is the size the report assumes
(60 refrigerated loads, 150 runs, about 1,200 deliveries), so the timings say something. The
planted faults are the answer key: the result shows that the rules do what they are written to
do on this day, and nothing about how often such faults happen in a real operation.
"""

import random
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.cold_chain import CHILLED_LIMIT, FROZEN_LIMIT, Reading
from app.invoices import InvoiceLine, Job, RateCard, price
from app.pods import Delivery, Pod
from poc.master import MASTER

SEED = 20261211
START = datetime(2026, 12, 11, 4, 0, tzinfo=UTC)
NOW = START + timedelta(hours=16)
INTERVAL = timedelta(minutes=5)
MARGIN = timedelta(minutes=2)
LOADS = 60
RUNS = 150

FIRST_WORDS = ("Coastal", "Ridgeway", "Northgate", "Lakeside", "Summit", "Harvest", "Bluegum")
SECOND_WORDS = ("Grocers", "Foodmart", "Cold Stores", "Hospitality Supply", "Pharmacy Depot")
STREETS = ("Hume", "Ferrier", "Quarry", "Wattle", "Station", "Mill", "Foundry", "Canal")
ROADS = ("Rd", "St", "Ave", "Dr")


@dataclass(frozen=True)
class Load:
    id: str
    chilled: bool
    readings: list[Reading]
    # "too warm", "too cold" or "gap"; empty for a load with door openings only.
    planted: str = ""


@dataclass
class Day:
    loads: list[Load] = field(default_factory=list)
    door_openings: int = 0
    deliveries: list[Delivery] = field(default_factory=list)
    run_of: dict[str, str] = field(default_factory=dict)
    skipped_dockets: set[int] = field(default_factory=set)
    # Each POD with the run it came from and the job it belongs to.
    pods: list[tuple[str, Pod, str]] = field(default_factory=list)
    pods_overdue: set[str] = field(default_factory=set)
    pods_unreadable: set[str] = field(default_factory=set)
    pods_smudged: set[str] = field(default_factory=set)
    jobs: list[Job] = field(default_factory=list)
    cards: dict[str, RateCard] = field(default_factory=dict)
    lines: list[InvoiceLine] = field(default_factory=list)
    not_invoiced: set[str] = field(default_factory=set)
    wrong_charge: set[str] = field(default_factory=set)
    no_such_job: set[str] = field(default_factory=set)


def build() -> Day:
    rng = random.Random(SEED)  # noqa: S311 - sample data, nothing secret
    day = Day()
    _reefer_loads(rng, day)
    _deliveries(rng, day)
    _pods(rng, day)
    _invoices(rng, day)
    return day


def _reefer_loads(rng: random.Random, day: Day) -> None:
    chilled = [number % 3 != 0 for number in range(LOADS)]
    faulty = rng.sample(range(LOADS), 14)
    plan = dict(zip(faulty, ["too warm"] * 7 + ["gap"] * 4 + ["too cold"] * 3, strict=True))
    for number in range(LOADS):
        fault = plan.get(number, "")
        if fault == "too cold" and not chilled[number]:
            fault = "too warm"
        load, openings = _load(rng, number, chilled[number], fault)
        day.loads.append(load)
        day.door_openings += openings


def _load(rng: random.Random, number: int, chilled: bool, fault: str) -> tuple[Load, int]:
    setpoint, spread, limit = (3.0, 0.5, CHILLED_LIMIT) if chilled else (-21.0, 0.7, FROZEN_LIMIT)
    count = rng.randrange(72, 121)
    celsius: list[float | None] = [round(rng.gauss(setpoint, spread), 1) for _ in range(count)]
    # One reading above the limit is a door opening or a defrost cycle. Faults go in the last
    # part of the trip, so the two never touch.
    openings = rng.sample(range(3, count // 2, 3), rng.randrange(2, 7))
    for i in openings:
        celsius[i] = round(limit + rng.uniform(0.5, 4.0), 1)
    start = rng.randrange(count * 6 // 10, count - 20)
    length = rng.randrange(4, 13)
    for i in range(start, start + length):
        if fault == "too warm":
            celsius[i] = round(limit + rng.uniform(1.0, 6.0), 1)
        elif fault == "too cold":
            celsius[i] = round(rng.uniform(-3.0, -0.5), 1)
        elif fault == "gap":
            celsius[i] = None
    readings = [Reading(START + i * INTERVAL, c) for i, c in enumerate(celsius) if c is not None]
    return Load(f"L{number + 1:03}", chilled, readings, fault), len(openings)


def _deliveries(rng: random.Random, day: Day) -> None:
    suburbs = sorted(MASTER.suburbs)
    skipping = set(rng.sample(range(RUNS), 6))
    for run in range(RUNS):
        docket = 100_000 + run * 100
        at = START + timedelta(minutes=rng.randrange(0, 240))
        for stop in range(rng.randrange(5, 12)):
            if run in skipping and stop == 3:  # noqa: PLR2004 - a docket lost mid-book
                day.skipped_dockets.add(docket)
                docket += 1
            at += timedelta(minutes=rng.randrange(35, 80))
            suburb = rng.choice(suburbs)
            job = f"J{len(day.deliveries) + 1:04}"
            day.deliveries.append(
                Delivery(
                    job=job,
                    docket=docket,
                    customer=f"{rng.choice(FIRST_WORDS)} {rng.choice(SECOND_WORDS)} {suburb}",
                    address=f"{rng.randrange(1, 180)} {rng.choice(STREETS)} {rng.choice(ROADS)}, "
                    f"{suburb}",
                    delivered_at=at,
                )
            )
            day.run_of[job] = f"R{run + 1:03}"
            docket += 1


def _pods(rng: random.Random, day: Day) -> None:
    due = [d for d in day.deliveries if NOW - d.delivered_at > timedelta(hours=4)]
    day.pods_overdue = {d.job for d in rng.sample(due, 18)}
    day.pods_unreadable = {d.job for d in rng.sample(due, 30)} - day.pods_overdue
    day.pods_smudged = {d.job for d in rng.sample(due, 60)} - day.pods_overdue - day.pods_unreadable
    for delivery in day.deliveries:
        if delivery.job in day.pods_overdue or (delivery not in due and rng.random() < 0.4):  # noqa: PLR2004
            continue
        pod = Pod(delivery.docket, delivery.customer, delivery.address)
        if delivery.job in day.pods_unreadable:
            pod = Pod(None, "", "signed, name not legible")
        elif delivery.job in day.pods_smudged:
            pod = Pod(None, _smudge(rng, delivery.customer), _smudge(rng, delivery.address))
        day.pods.append((day.run_of[delivery.job], pod, delivery.job))


def _smudge(rng: random.Random, text: str) -> str:
    """What a rushed hand or a poor photo does to a line: a letter lost and two swapped."""
    letters = list(text)
    del letters[rng.randrange(len(letters))]
    i = rng.randrange(len(letters) - 1)
    letters[i], letters[i + 1] = letters[i + 1], letters[i]
    return "".join(letters)


def _invoices(rng: random.Random, day: Day) -> None:
    for name in sorted(MASTER.customers):
        day.cards[name] = RateCard(
            per_pallet=Decimal(rng.randrange(3800, 6200)) / 100,
            fuel_levy_percent=Decimal(rng.choice(("12.5", "15", "17.5"))),
            free_minutes_on_site=rng.choice((30, 45)),
            waiting_per_block=Decimal(rng.choice(("22.50", "25.00", "27.50"))),
        )
    accounts = sorted(day.cards)
    for delivery in day.deliveries:
        on_site = max(5, round(rng.gauss(30, 18)))
        day.jobs.append(Job(delivery.job, rng.choice(accounts), rng.randrange(1, 23), on_site))
    # The invoice faults sit on jobs whose POD came back with its docket number, so this part
    # of the answer key does not depend on how well the matching rule reads a smudged POD.
    with_pod = {job for _, pod, job in day.pods if pod.docket is not None}
    waited = [j for j in day.jobs if j.minutes_on_site > day.cards[j.customer].free_minutes_on_site]
    day.not_invoiced = {j.id for j in rng.sample([j for j in day.jobs if j.id in with_pod], 9)}
    day.wrong_charge = {
        j.id for j in rng.sample([j for j in waited if j.id in with_pod], 19)
    } - day.not_invoiced
    for job in day.jobs:
        if job.id in day.not_invoiced:
            continue
        card = day.cards[job.customer]
        amount = price(job, card)
        if job.id in day.wrong_charge:
            # The commonest slip: the waiting time on the driver's sheet never reaches the line.
            amount = price(Job(job.id, job.customer, job.pallets, 0), card)
        day.lines.append(InvoiceLine(job.id, amount))
    day.no_such_job = {"J9001", "J9002", "J9003"}
    day.lines.extend(InvoiceLine(job, Decimal("412.50")) for job in sorted(day.no_such_job))
