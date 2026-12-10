"""Cold-chain checks on reefer readings: excursions, gaps in the log, and the record for a load."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise

# AFGC Australian Food Cold Chain Logistics Guidelines 2017, section 3: chilled food is never
# warmer than +5 °C and frozen food never warmer than -18 °C. A producer may set its own limit.
CHILLED_LIMIT = 5.0
FROZEN_LIMIT = -18.0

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
    peak_celsius: float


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
    gaps: list[Gap]

    @property
    def compliant(self) -> bool:
        # A period with no readings cannot be shown to be within the limit.
        return not self.excursions and not self.gaps


def find_excursions(
    readings: Sequence[Reading], limit: float, allowance: timedelta = DOOR_ALLOWANCE
) -> list[Excursion]:
    """Runs of readings above the limit that last at least as long as the allowance.

    An excursion ends at the first reading back within the limit. If the load never
    recovers, it ends at the last reading.
    """
    excursions = []
    warm: list[Reading] = []
    for reading in readings:
        if reading.celsius > limit:
            warm.append(reading)
            continue
        if warm and reading.at - warm[0].at >= allowance:
            excursions.append(_excursion(warm, end=reading.at))
        warm = []
    if warm and warm[-1].at - warm[0].at >= allowance:
        excursions.append(_excursion(warm, end=warm[-1].at))
    return excursions


def _excursion(warm: list[Reading], end: datetime) -> Excursion:
    return Excursion(start=warm[0].at, end=end, peak_celsius=max(r.celsius for r in warm))


def find_gaps(readings: Sequence[Reading], interval: timedelta, margin: timedelta) -> list[Gap]:
    """Stretches where the unit stayed silent for longer than its interval plus a margin."""
    return [
        Gap(start=earlier.at, end=later.at)
        for earlier, later in pairwise(readings)
        if later.at - earlier.at > interval + margin
    ]


def temperature_record(
    readings: Sequence[Reading], limit: float, interval: timedelta, margin: timedelta
) -> TemperatureRecord:
    """What the customer gets with the POD: receipt, transit and delivery temperatures."""
    if not readings:
        raise ValueError("a load with no readings has no temperature record")
    temperatures = [r.celsius for r in readings]
    return TemperatureRecord(
        at_receipt=temperatures[0],
        at_delivery=temperatures[-1],
        warmest=max(temperatures),
        coldest=min(temperatures),
        excursions=find_excursions(readings, limit),
        gaps=find_gaps(readings, interval, margin),
    )
