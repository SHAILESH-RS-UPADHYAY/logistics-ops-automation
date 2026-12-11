"""Invoice checks for a run: each delivered job has a POD and a line at the rate-card price."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

WAITING_BLOCK_MINUTES = 15
CENT = Decimal("0.01")


@dataclass(frozen=True)
class RateCard:
    per_pallet: Decimal
    fuel_levy_percent: Decimal
    free_minutes_on_site: int
    waiting_per_block: Decimal


@dataclass(frozen=True)
class Job:
    id: str
    customer: str
    pallets: int
    minutes_on_site: int


@dataclass(frozen=True)
class InvoiceLine:
    job: str
    amount: Decimal


class Problem(StrEnum):
    NO_POD = "delivered, no POD"
    NOT_INVOICED = "POD received, no invoice line"
    WRONG_CHARGE = "invoice line differs from the rate card"
    NO_SUCH_JOB = "invoice line for a job that is not on the run"
    INVOICED_TWICE = "more than one invoice line for the job"
    NO_RATE_CARD = "customer has no rate card"


@dataclass(frozen=True)
class Mismatch:
    job: str
    problem: Problem
    expected: Decimal | None = None
    invoiced: Decimal | None = None


def price(job: Job, card: RateCard) -> Decimal:
    """Freight plus fuel levy, plus waiting time for each started block over the free time."""
    freight = job.pallets * card.per_pallet
    levy = freight * card.fuel_levy_percent / 100
    over = max(0, job.minutes_on_site - card.free_minutes_on_site)
    blocks = -(-over // WAITING_BLOCK_MINUTES)
    return (freight + levy + blocks * card.waiting_per_block).quantize(CENT, ROUND_HALF_UP)


def reconcile(
    delivered: Iterable[Job],
    jobs_with_pod: Iterable[str],
    lines: Iterable[InvoiceLine],
    cards: Mapping[str, RateCard],
) -> list[Mismatch]:
    """Everything a person has to look at before the run is invoiced."""
    with_pod = set(jobs_with_pod)
    invoiced: dict[str, Decimal] = {}
    mismatches = []
    for line in lines:
        if line.job in invoiced:
            mismatches.append(Mismatch(line.job, Problem.INVOICED_TWICE, invoiced=line.amount))
        else:
            invoiced[line.job] = line.amount
    for job in delivered:
        amount = invoiced.pop(job.id, None)
        card = cards.get(job.customer)
        if card is None:
            mismatches.append(Mismatch(job.id, Problem.NO_RATE_CARD, invoiced=amount))
            continue
        expected = price(job, card)
        if job.id not in with_pod:
            mismatches.append(Mismatch(job.id, Problem.NO_POD))
        elif amount is None:
            mismatches.append(Mismatch(job.id, Problem.NOT_INVOICED, expected=expected))
        elif amount != expected:
            mismatches.append(Mismatch(job.id, Problem.WRONG_CHARGE, expected, amount))
    mismatches.extend(
        Mismatch(job, Problem.NO_SUCH_JOB, invoiced=amount) for job, amount in invoiced.items()
    )
    return mismatches
