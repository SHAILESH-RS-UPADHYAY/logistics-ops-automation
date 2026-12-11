from datetime import UTC, datetime, timedelta

import pytest

from app.cold_chain import (
    CHILLED_FLOOR,
    CHILLED_LIMIT,
    FROZEN_LIMIT,
    Excursion,
    Gap,
    Reading,
    find_excursions,
    find_gaps,
    temperature_record,
)

START = datetime(2026, 12, 11, 6, 0, tzinfo=UTC)
FIVE_MINUTES = timedelta(minutes=5)
MARGIN = timedelta(minutes=2)


def log(*celsius: float) -> list[Reading]:
    """One reading every five minutes from 06:00."""
    return [Reading(START + i * FIVE_MINUTES, value) for i, value in enumerate(celsius)]


def at(minutes: int) -> datetime:
    return START + timedelta(minutes=minutes)


def test_a_warm_spell_is_reported_with_its_start_end_and_peak() -> None:
    readings = log(3.1, 3.4, 5.6, 7.2, 6.8, 4.9, 3.3)

    assert find_excursions(readings, CHILLED_LIMIT) == [Excursion(at(10), at(25), 7.2)]


def test_a_door_opening_shorter_than_the_allowance_is_not_reported() -> None:
    readings = log(3.1, 6.0, 3.2, 3.0)

    assert find_excursions(readings, CHILLED_LIMIT) == []


def test_a_reading_exactly_on_the_limit_is_within_it() -> None:
    readings = log(5.0, 5.0, 5.0, 5.0)

    assert find_excursions(readings, CHILLED_LIMIT) == []


def test_a_load_that_never_recovers_ends_at_the_last_reading() -> None:
    readings = log(-21.0, -17.5, -16.0, -15.2)

    assert find_excursions(readings, FROZEN_LIMIT) == [Excursion(at(5), at(15), -15.2)]


def test_two_separate_warm_spells_are_two_excursions() -> None:
    readings = log(6.0, 6.1, 6.2, 4.0, 4.0, 7.0, 7.5, 7.1, 4.2)

    assert find_excursions(readings, CHILLED_LIMIT) == [
        Excursion(at(0), at(15), 6.2),
        Excursion(at(25), at(40), 7.5),
    ]


def test_a_silent_unit_is_reported_as_a_gap() -> None:
    readings = [Reading(at(0), 3.0), Reading(at(5), 3.1), Reading(at(40), 3.2)]

    assert find_gaps(readings, FIVE_MINUTES, MARGIN) == [Gap(at(5), at(40))]


def test_a_reading_that_is_a_little_late_is_not_a_gap() -> None:
    readings = [Reading(at(0), 3.0), Reading(at(6), 3.1), Reading(at(13), 3.2)]

    assert find_gaps(readings, FIVE_MINUTES, MARGIN) == []


def test_the_record_gives_receipt_transit_and_delivery_temperatures() -> None:
    record = temperature_record(log(2.9, 3.4, 4.1, 3.0), CHILLED_LIMIT, FIVE_MINUTES, MARGIN)

    assert (record.at_receipt, record.at_delivery) == (2.9, 3.0)
    assert (record.coldest, record.warmest) == (2.9, 4.1)
    assert record.compliant


def test_a_load_with_a_gap_in_its_log_is_not_marked_compliant() -> None:
    readings = [Reading(at(0), 3.0), Reading(at(45), 3.1)]

    record = temperature_record(readings, CHILLED_LIMIT, FIVE_MINUTES, MARGIN)

    assert record.excursions == []
    assert not record.compliant


def test_a_load_with_no_readings_has_no_record() -> None:
    with pytest.raises(ValueError, match="no readings"):
        temperature_record([], CHILLED_LIMIT, FIVE_MINUTES, MARGIN)


def test_a_chilled_load_that_freezes_is_reported_with_its_coldest_reading() -> None:
    readings = log(2.8, 0.4, -0.6, -1.9, -1.2, 0.8, 2.5)

    cold = find_excursions(readings, CHILLED_FLOOR, colder=True)

    assert cold == [Excursion(at(10), at(25), -1.9)]


def test_time_below_the_floor_makes_the_record_non_compliant() -> None:
    readings = log(2.8, -0.6, -1.9, -1.2, 2.5)

    record = temperature_record(readings, CHILLED_LIMIT, FIVE_MINUTES, MARGIN, CHILLED_FLOOR)

    assert record.excursions == []
    assert record.too_cold == [Excursion(at(5), at(20), -1.9)]
    assert not record.compliant


def test_a_unit_that_stops_reporting_before_delivery_is_not_compliant() -> None:
    record = temperature_record(
        log(3.0, 3.1, 3.2), CHILLED_LIMIT, FIVE_MINUTES, MARGIN, delivered_at=at(60)
    )

    assert record.gaps == [Gap(start=at(10), end=at(60))]
    assert not record.compliant


def test_a_unit_that_starts_reporting_late_after_pickup_has_a_gap() -> None:
    record = temperature_record(
        log(3.0, 3.1, 3.2), CHILLED_LIMIT, FIVE_MINUTES, MARGIN, picked_up_at=at(-30)
    )

    assert record.gaps == [Gap(start=at(-30), end=at(0))]
    assert not record.compliant
