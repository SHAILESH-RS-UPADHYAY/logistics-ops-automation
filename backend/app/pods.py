"""Proof-of-delivery checks: docket gaps, deliveries with no POD, and POD-to-job matching."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from rapidfuzz import fuzz, process, utils

# A POD is chased once a delivery is this old. Assumption, set by the operations manager.
POD_GRACE = timedelta(hours=4)

# Below this similarity a person picks the job. Assumption, to be tuned on real PODs.
MATCH_THRESHOLD = 85.0

# The docket number as the sample form prints it ("No. 104233"). Assumption, set from real
# dockets in Phase 0.
DOCKET = re.compile(r"\bN[oO0]\.?\s*([0-9OoIlSB]{6})\b")
# Inside a number, OCR reads O for 0, I or l for 1, S for 5 and B for 8.
DIGITS = str.maketrans("OoIlSB", "001158")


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


MIN_ADDRESS_WORDS = 2


def match_pod(
    pod: Pod, deliveries: Sequence[Delivery], threshold: float = MATCH_THRESHOLD
) -> Delivery | None:
    """The delivery a POD belongs to: by docket number first, then by customer and address.

    Returns None when nothing is close enough, so a person decides.
    """
    for delivery in deliveries:
        if pod.docket is not None and delivery.docket == pod.docket:
            return delivery
    # token_set_ratio scores a subset as a full match, so "St" alone would fit any street.
    # A POD needs a consignee and at least two words of address before it is matched.
    if not pod.customer.strip() or len(pod.address.split()) < MIN_ADDRESS_WORDS:
        return None
    best = process.extract(
        f"{pod.customer} {pod.address}",
        [f"{delivery.customer} {delivery.address}" for delivery in deliveries],
        scorer=fuzz.token_set_ratio,
        processor=utils.default_process,
        score_cutoff=threshold,
        limit=2,
    )
    # Two drops that fit equally well, such as two to one address, are for a person to pick.
    if not best or (len(best) > 1 and best[1][1] == best[0][1]):
        return None
    return deliveries[best[0][2]]


def pod_from_ocr(lines: Sequence[str]) -> Pod:
    """The fields that matching needs, from the lines of text OCR found on a POD photo."""
    docket = DOCKET.search("\n".join(lines))
    return Pod(
        int(docket[1].translate(DIGITS)) if docket else None,
        _field("Consignee", lines),
        _field("Deliver to", lines),
    )


def _field(label: str, lines: Sequence[str]) -> str:
    for i, line in enumerate(lines):
        if line.casefold().startswith(label.casefold()):
            value = line[len(label) :].lstrip(" :;.")
            # OCR sometimes returns a label and its value as two lines.
            return value or (lines[i + 1] if i + 1 < len(lines) else "")
    return ""
