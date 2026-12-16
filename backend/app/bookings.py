"""A booking as the TMS needs it, and the checks a draft must pass before it becomes one.

The model only copies what the email says into a Draft. Dates are worked out here, and
anything the email leaves unsaid is filled from master data or sent to a person.
"""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import StrEnum

from pydantic import BaseModel
from rapidfuzz import fuzz, process, utils

NAME_THRESHOLD = 85.0
# A delivery date further ahead than this is more likely a misread than a real request.
BOOKING_HORIZON = timedelta(days=90)
DAYS_IN_WEEK = 7
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
# Longest first, so "day after tomorrow" is not read as "tomorrow".
RELATIVE_DAYS = {"day after tomorrow": 2, "tomorrow": 1, "today": 0}
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")

_NUMERIC_DAY = re.compile(r"\b(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{4}))?\b")
_NAMED_MONTH = re.compile(r"\b(\d{1,2})(?:st|[nr]d|th)?(?: of)? ([a-z]{3})[a-z]*\b")
# The day name in full or cut short, so "month" or "sunny" is never read as a day.
_WEEKDAY = re.compile(
    r"\b(next )?(mon|tue|wed|thu|fri|sat|sun)(?:day|s|sday|e|es|nesday|ur|urs|rs|rsday|urday)?\b"
)
# Phrasings no rule here resolves safely, so they go to a person.
_UNCLEAR = re.compile(r"fortnight|month|week|after next|end of|\bnot\b")
_DAY_PHRASE = re.compile(r"\b(?:day after tomorrow|tomorrow|today)\b")
_STATE = re.compile(r"[\s,]+(nsw|vic|qld|sa|wa|tas|nt|act)$", re.IGNORECASE)


class TemperatureClass(StrEnum):
    AMBIENT = "ambient"
    CHILLED = "chilled"
    FROZEN = "frozen"


class ServiceProfile(StrEnum):
    """What a customer buys from SLIC. A storage or cross-dock client never says so in the email."""

    STANDARD = "standard"
    STORAGE = "storage"
    CROSS_DOCK = "cross_dock"


class Service(StrEnum):
    LOCAL = "local"
    LINEHAUL = "linehaul"
    STORAGE = "storage"
    CROSS_DOCK = "cross_dock"


class Kind(StrEnum):
    BOOKING = "booking"
    SEVERAL = "several bookings"
    CHANGE = "change"
    CANCELLATION = "cancellation"
    QUERY = "query"


class Draft(BaseModel):
    """The fields as the email states them. None means the email does not say."""

    kind: Kind
    customer: str | None
    pickup_suburb: str | None
    delivery_suburb: str | None
    delivery_day: str | None
    pallets: int | None
    temperature_class: TemperatureClass | None
    reference: str | None


class Booking(BaseModel):
    customer: str
    pickup_suburb: str
    delivery_suburb: str
    delivery_date: date
    pallets: int
    temperature_class: TemperatureClass
    reference: str | None
    # Set once the booking is complete; the single-email reader of the take-home leaves it out.
    service: Service | None = None


@dataclass(frozen=True)
class Customer:
    depot_suburb: str
    temperature_classes: frozenset[TemperatureClass]
    service_profile: ServiceProfile = ServiceProfile.STANDARD


@dataclass(frozen=True)
class Place:
    postcode: str
    state: str


@dataclass(frozen=True)
class Lane:
    """A run a customer books again and again: "from X it goes to Y by default"."""

    customer: str
    pickup_suburb: str
    delivery_suburb: str
    temperature_class: TemperatureClass
    pallets: int
    times_used: int


@dataclass(frozen=True)
class MasterData:
    customers: Mapping[str, Customer]
    suburbs: frozenset[str]
    largest_vehicle_pallets: int
    # Email domain to customer, so a known sender never depends on what the model read.
    senders: Mapping[str, str] = field(default_factory=dict)
    open_bookings: frozenset[tuple[str, str, date]] = field(default_factory=frozenset)
    places: Mapping[str, Place] = field(default_factory=dict)
    lanes: tuple[Lane, ...] = ()


def resolve_day(text: str, received: date) -> date | None:
    """The date a customer means by "Friday", "tomorrow", "15/12" or "15 Dec". Day comes first.

    A date with no year is the next one on or after the day the email arrived.
    Returns None for anything else, such as "same as last week".
    """
    words = text.casefold()
    # "Today or tomorrow" names two days, and choosing one is a guess.
    named_days = len(_DAY_PHRASE.findall(words)) + len(_WEEKDAY.findall(words))
    if _UNCLEAR.search(words) or named_days > 1:
        return None
    for phrase, days in RELATIVE_DAYS.items():
        if phrase in words:
            return received + timedelta(days=days)
    numeric = _NUMERIC_DAY.search(words)
    if numeric:
        year = int(numeric[3]) if numeric[3] else None
        return _on_or_after(received, int(numeric[1]), int(numeric[2]), year)
    named = _NAMED_MONTH.search(words)
    if named and named[2] in MONTHS:
        return _on_or_after(received, int(named[1]), MONTHS.index(named[2]) + 1, None)
    weekday = _WEEKDAY.search(words)
    if weekday:
        ahead = (WEEKDAYS.index(weekday[2]) - received.weekday()) % DAYS_IN_WEEK
        # "Next Friday" written on a Friday means the Friday a week on.
        if weekday[1] and ahead == 0:
            ahead = DAYS_IN_WEEK
        return received + timedelta(days=ahead)
    return None


def _on_or_after(received: date, day: int, month: int, year: int | None) -> date | None:
    try:
        wanted = date(year or received.year, month, day)
        if year is None and wanted < received:
            # Inside the try: 29 Feb has no date in the year after a leap year.
            wanted = wanted.replace(year=received.year + 1)
    except ValueError:
        return None
    return wanted


# What a person is told when a field is missing or fails its check.
REASONS = {
    "customer": "customer is not in master data",
    "pickup_suburb": "pickup suburb is missing or not in master data",
    "delivery_suburb": "delivery suburb is missing or not in master data",
    "delivery_date": "delivery date is missing, unclear or in the past",
    "pallets": "pallet count is missing or more than one vehicle carries",
    "temperature_class": "temperature class is missing or not one this customer ships",
}


def to_booking(
    draft: Draft, received: date, master: MasterData
) -> tuple[Booking | None, list[str]]:
    """The booking, or the list of checks that failed and need a person."""
    if draft.kind is not Kind.BOOKING:
        return None, [f"not one new booking: {draft.kind}"]
    fields = resolve_fields(draft, received, master)
    failed = [reason for name, reason in REASONS.items() if fields[name] is None]
    if failed:
        return None, failed

    booking = Booking.model_validate(fields)
    # A model that finds no pickup in the email sometimes repeats the delivery suburb.
    if booking.pickup_suburb == booking.delivery_suburb:
        return None, ["pickup and delivery are the same suburb"]
    open_bookings = {(c, order_number(r), d) for c, r, d in master.open_bookings}
    if (booking.customer, order_number(booking.reference), booking.delivery_date) in open_bookings:
        return None, ["an open booking has the same customer, reference and date"]
    return booking, []


def order_number(reference: str | None) -> str:
    """ "PO 77001", "77001" and "po-77001" are the same order number."""
    return re.sub(r"[^A-Z0-9]", "", (reference or "").upper()).removeprefix("PO")


def resolve_fields(draft: Draft, received: date, master: MasterData) -> dict[str, object]:
    """Each booking field in its master-data form, or None where it is missing or fails a check."""
    customer = known_name(draft.customer, master.customers)
    account = master.customers.get(customer or "")
    day = resolve_day(draft.delivery_day or "", received)
    return {
        "customer": customer,
        # The depot fills in only a pickup the email leaves out; a stated one must be known.
        "pickup_suburb": known_suburb(draft.pickup_suburb, master)
        if draft.pickup_suburb
        else (account.depot_suburb if account else None),
        "delivery_suburb": known_suburb(draft.delivery_suburb, master),
        "delivery_date": day if day and received <= day <= received + BOOKING_HORIZON else None,
        "pallets": draft.pallets
        if draft.pallets and 0 < draft.pallets <= master.largest_vehicle_pallets
        else None,
        "temperature_class": class_shipped(draft.temperature_class, account),
        "reference": draft.reference,
    }


def known_name(
    name: str | None,
    names: Mapping[str, object] | frozenset[str],
    scorer: Callable[..., float] = fuzz.token_set_ratio,
) -> str | None:
    """The master-data spelling of a name, or None when nothing is close enough."""
    if not name:
        return None
    best = process.extractOne(
        name,
        list(names),
        scorer=scorer,
        processor=utils.default_process,
        score_cutoff=NAME_THRESHOLD,
    )
    return str(best[0]) if best else None


def known_suburb(name: str | None, master: MasterData) -> str | None:
    """A suburb is matched on the whole name, after a trailing state is dropped.

    Matching on shared words, as for customers, would read "Dandenong" as "Dandenong South".
    """
    return known_name(_STATE.sub("", name.strip()) if name else None, master.suburbs, fuzz.ratio)


def class_shipped(
    stated: TemperatureClass | None, account: Customer | None
) -> TemperatureClass | None:
    """The class to book. A customer that ships one class does not have to say it every time."""
    if account is None:
        return stated
    if stated is None and len(account.temperature_classes) == 1:
        return next(iter(account.temperature_classes))
    return stated if stated in account.temperature_classes else None


def service_for(
    customer: str, pickup_suburb: str, delivery_suburb: str, master: MasterData
) -> Service | None:
    """Storage and cross-dock come from the customer's profile; otherwise the states decide.

    None when a suburb has no postcode in master data, because guessing the state could book
    a linehaul run as a local one.
    """
    profile = master.customers[customer].service_profile
    if profile is ServiceProfile.STORAGE:
        return Service.STORAGE
    if profile is ServiceProfile.CROSS_DOCK:
        return Service.CROSS_DOCK
    pickup, delivery = master.places.get(pickup_suburb), master.places.get(delivery_suburb)
    if pickup is None or delivery is None:
        return None
    return Service.LOCAL if pickup.state == delivery.state else Service.LINEHAUL
