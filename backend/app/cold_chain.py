"""Cold-chain checks on reefer readings: excursions, gaps in the log, and the record for a load."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise

# AFGC Australian Food Cold Chain Logistics Guidelines 2017, section 3: chilled food is never
# warmer than +5 °C and frozen food never warmer than -18 °C. A producer may set its own limit.
CHILLED_LIMIT = 5.0
FROZEN_LIMIT = -18.0
# The same guidelines recommend that chilled food is kept above 0 °C, so that it does not freeze.
CHILLED_FLOOR = 0.0

# Air temperature rises while the doors are open at a drop. Readings above the limit for less
# than this are not reported. Assumption, to be agreed with each customer.
DOOR_ALLOWANCE = timedelta(minutes=10)


@dataclass(frozen=True)
class Reading:
    at: datetime
    celsius: float


@dataclass(frozen=True)
class Excursion:
    start: datetime
    end: datetime
    # The reading furthest past the limit: the warmest, or the coldest for a load that froze.
    worst_celsius: float


@dataclass(frozen=True)
class Gap:
    start: datetime
    end: datetime


@dataclass(frozen=True)
class TemperatureRecord:
    at_receipt: float
    at_delivery: float
    warmest: float
    coldest: float
    excursions: list[Excursion]
    too_cold: list[Excursion]
    gaps: list[Gap]

    @property
    def compliant(self) -> bool:
        # A period with no readings cannot be shown to be within the limit.
        return not self.excursions and not self.too_cold and not self.gaps


def find_excursions(
    readings: Sequence[Reading],
    limit: float,
    allowance: timedelta = DOOR_ALLOWANCE,
    *,
    colder: bool = False,
) -> list[Excursion]:
    """Runs of readings past the limit that last at least as long as the allowance.

    Past the limit means warmer than it, or colder than it when `colder` is set. An excursion
    ends at the first reading back within the limit. If the load never recovers, it ends at
    the last reading.
    """
    excursions = []
    past: list[Reading] = []
    for reading in readings:
        if (reading.celsius < limit) if colder else (reading.celsius > limit):
            past.append(reading)
            continue
        if past and reading.at - past[0].at >= allowance:
            excursions.append(_excursion(past, reading.at, colder))
        past = []
    if past and past[-1].at - past[0].at >= allowance:
        excursions.append(_excursion(past, past[-1].at, colder))
    return excursions


def _excursion(past: list[Reading], end: datetime, colder: bool) -> Excursion:
    worst = (min if colder else max)(r.celsius for r in past)
    return Excursion(start=past[0].at, end=end, worst_celsius=worst)


def find_gaps(
    readings: Sequence[Reading],
    interval: timedelta,
    margin: timedelta,
    until: datetime | None = None,
    since: datetime | None = None,
) -> list[Gap]:
    """Stretches where the unit stayed silent for longer than its interval plus a margin.

    `since` is the pickup time and `until` the delivery time: a unit that starts reporting
    late, or stops before the delivery, has a gap too.
    """
    gaps = []
    if since is not None and readings and readings[0].at - since > interval + margin:
        gaps.append(Gap(start=since, end=readings[0].at))
    gaps += [
        Gap(start=earlier.at, end=later.at)
        for earlier, later in pairwise(readings)
        if later.at - earlier.at > interval + margin
    ]
    if until is not None and readings and until - readings[-1].at > interval + margin:
        gaps.append(Gap(start=readings[-1].at, end=until))
    return gaps


def temperature_record(  # noqa: PLR0913 - each is a fact about the load, from the TMS
    readings: Sequence[Reading],
    limit: float,
    interval: timedelta,
    margin: timedelta,
    floor: float | None = None,
    delivered_at: datetime | None = None,
    picked_up_at: datetime | None = None,
) -> TemperatureRecord:
    """What the customer gets with the POD: receipt, transit and delivery temperatures.

    A chilled load is given a floor as well, and time below it is reported separately.
    """
    if not readings:
        raise ValueError("a load with no readings has no temperature record")
    readings = sorted(readings, key=lambda r: r.at)
    temperatures = [r.celsius for r in readings]
    return TemperatureRecord(
        at_receipt=temperatures[0],
        at_delivery=temperatures[-1],
        warmest=max(temperatures),
        coldest=min(temperatures),
        excursions=find_excursions(readings, limit),
        too_cold=[] if floor is None else find_excursions(readings, floor, colder=True),
        gaps=find_gaps(readings, interval, margin, until=delivered_at, since=picked_up_at),
    )
