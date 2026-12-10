"""Proof-of-delivery checks: docket gaps, deliveries with no POD, and POD-to-job matching."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from rapidfuzz import fuzz, process, utils

# A POD is chased once a delivery is this old. Assumption, set by the operations manager.
POD_GRACE = timedelta(hours=4)

# Below this similarity a person picks the job. Assumption, to be tuned on real PODs.
MATCH_THRESHOLD = 85.0


@dataclass(frozen=True)
class Delivery:
    job: str
    docket: int
    customer: str
    address: str
    delivered_at: datetime


@dataclass(frozen=True)
class Pod:
    docket: int | None
    customer: str
    address: str


def docket_gaps(dockets: Iterable[int]) -> list[int]:
    """Numbers missing from a driver's docket book between the lowest and highest one used."""
    used = set(dockets)
    if not used:
        return []
    return sorted(set(range(min(used), max(used) + 1)) - used)


def missing_pods(
    deliveries: Iterable[Delivery],
    dockets_received: Iterable[int],
    now: datetime,
    grace: timedelta = POD_GRACE,
) -> list[Delivery]:
    """Deliveries older than the grace period whose docket has not come back."""
    received = set(dockets_received)
    return [
        delivery
        for delivery in deliveries
        if delivery.docket not in received and now - delivery.delivered_at > grace
    ]


def match_pod(
    pod: Pod, deliveries: Sequence[Delivery], threshold: float = MATCH_THRESHOLD
) -> Delivery | None:
    """The delivery a POD belongs to: by docket number first, then by customer and address.

    Returns None when nothing is close enough, so a person decides.
    """
    for delivery in deliveries:
        if pod.docket is not None and delivery.docket == pod.docket:
            return delivery
    best = process.extractOne(
        f"{pod.customer} {pod.address}",
        [f"{delivery.customer} {delivery.address}" for delivery in deliveries],
        scorer=fuzz.token_set_ratio,
        processor=utils.default_process,
        score_cutoff=threshold,
    )
    return deliveries[best[2]] if best else None
