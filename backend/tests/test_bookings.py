from datetime import date

import pytest

from app.bookings import (
    REASONS,
    Customer,
    Draft,
    MasterData,
    TemperatureClass,
    resolve_day,
    to_booking,
)

FRIDAY = date(2026, 12, 11)
COLD = frozenset({TemperatureClass.CHILLED, TemperatureClass.FROZEN})
MASTER = MasterData(
    customers={
        "Harbour Fresh Seafoods": Customer("Wetherill Park", COLD),
        "Redgum Hardware Supply": Customer("Wetherill Park", frozenset({TemperatureClass.AMBIENT})),
    },
    suburbs=frozenset({"Wetherill Park", "Eastern Creek", "Regency Park", "Hemmant"}),
    largest_vehicle_pallets=22,
    open_bookings=frozenset({("Harbour Fresh Seafoods", "PO 77001", date(2026, 12, 14))}),
)


def draft(**changes: object) -> Draft:
    fields = {
        "kind": "booking",
        "customer": "Harbour Fresh Seafoods",
        "pickup_suburb": "Wetherill Park",
        "delivery_suburb": "Eastern Creek",
        "delivery_day": "Friday",
        "pallets": 14,
        "temperature_class": "frozen",
        "reference": "PO 77120",
    }
    return Draft.model_validate(fields | changes)


@pytest.mark.parametrize(
    ("written", "meant"),
    [
        ("today", date(2026, 12, 11)),
        ("Tomorrow morning", date(2026, 12, 12)),
        ("Friday", date(2026, 12, 11)),
        ("this Tues", date(2026, 12, 15)),
        ("Monday 14th", date(2026, 12, 14)),
        ("15/12", date(2026, 12, 15)),
        ("15/12/2026", date(2026, 12, 15)),
        ("3.1", date(2027, 1, 3)),
        ("15 Dec", date(2026, 12, 15)),
        ("the 2nd of January", date(2027, 1, 2)),
    ],
)
def test_the_day_a_customer_writes_becomes_a_date(written: str, meant: date) -> None:
    assert resolve_day(written, received=FRIDAY) == meant


@pytest.mark.parametrize(
    "written",
    [
        "same as last week",
        "ASAP",
        "31/02",
        "15 Smarch",
        "",
        "Friday (not tomorrow)",
        "today or tomorrow",
        "Monday or Tuesday",
    ],
)
def test_a_day_that_cannot_be_worked_out_is_left_for_a_person(written: str) -> None:
    assert resolve_day(written, received=FRIDAY) is None


def test_a_complete_draft_becomes_a_booking() -> None:
    booking, failed = to_booking(draft(), FRIDAY, MASTER)

    assert failed == []
    assert booking is not None
    assert booking.delivery_date == FRIDAY
    assert booking.temperature_class is TemperatureClass.FROZEN


def test_a_misspelt_customer_and_suburb_take_the_master_data_spelling() -> None:
    booking, _ = to_booking(
        draft(customer="Harbor Fresh Seafood", delivery_suburb="eastern creek"), FRIDAY, MASTER
    )

    assert booking is not None
    assert (booking.customer, booking.delivery_suburb) == (
        "Harbour Fresh Seafoods",
        "Eastern Creek",
    )


def test_a_missing_pickup_is_the_customers_own_depot() -> None:
    booking, _ = to_booking(draft(pickup_suburb=None), FRIDAY, MASTER)

    assert booking is not None
    assert booking.pickup_suburb == "Wetherill Park"


def test_a_customer_with_one_temperature_class_need_not_state_it() -> None:
    booking, _ = to_booking(
        draft(
            customer="Redgum Hardware Supply",
            temperature_class=None,
            delivery_suburb="Regency Park",
        ),
        FRIDAY,
        MASTER,
    )

    assert booking is not None
    assert booking.temperature_class is TemperatureClass.AMBIENT


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"customer": "Coastal Citrus"}, "customer is not in master data"),
        ({"delivery_suburb": "Atlantis"}, "delivery suburb is missing or not in master data"),
        ({"delivery_day": "same as last week"}, "delivery date is missing, unclear or in the past"),
        ({"delivery_day": "10/12/2026"}, "delivery date is missing, unclear or in the past"),
        ({"delivery_day": "09/12"}, "delivery date is missing, unclear or in the past"),
        ({"pallets": None}, "pallet count is missing or more than one vehicle carries"),
        ({"pallets": 40}, "pallet count is missing or more than one vehicle carries"),
        (
            {"temperature_class": None},
            "temperature class is missing or not one this customer ships",
        ),
        (
            {"temperature_class": "ambient"},
            "temperature class is missing or not one this customer ships",
        ),
    ],
)
def test_a_draft_that_fails_a_check_goes_to_a_person(
    changes: dict[str, object], reason: str
) -> None:
    booking, failed = to_booking(draft(**changes), FRIDAY, MASTER)

    assert booking is None
    assert failed == [reason]


def test_an_unknown_customer_with_no_pickup_fails_both_checks() -> None:
    _, failed = to_booking(draft(customer=None, pickup_suburb=None), FRIDAY, MASTER)

    assert failed == [
        "customer is not in master data",
        "pickup suburb is missing or not in master data",
    ]


@pytest.mark.parametrize("kind", ["several bookings", "change", "cancellation", "query"])
def test_an_email_that_is_not_one_new_booking_goes_to_a_person(kind: str) -> None:
    booking, failed = to_booking(draft(kind=kind), FRIDAY, MASTER)

    assert booking is None
    assert failed == [f"not one new booking: {kind}"]


def test_a_repeat_of_an_open_booking_is_not_created_twice() -> None:
    booking, failed = to_booking(draft(reference="PO 77001", delivery_day="14/12"), FRIDAY, MASTER)

    assert booking is None
    assert failed == ["an open booking has the same customer, reference and date"]


def test_a_suburb_written_with_its_state_takes_the_master_data_spelling() -> None:
    booking, _ = to_booking(draft(delivery_suburb="eastern creeek NSW"), FRIDAY, MASTER)

    assert booking is not None
    assert booking.delivery_suburb == "Eastern Creek"


def test_part_of_a_suburb_name_is_not_taken_for_the_suburb() -> None:
    booking, failed = to_booking(draft(delivery_suburb="Creek"), FRIDAY, MASTER)

    assert booking is None
    assert failed == ["delivery suburb is missing or not in master data"]


def test_a_delivery_to_the_pickup_suburb_goes_to_a_person() -> None:
    booking, failed = to_booking(draft(delivery_suburb="Wetherill Park"), FRIDAY, MASTER)

    assert booking is None
    assert failed == ["pickup and delivery are the same suburb"]


@pytest.mark.parametrize(
    ("written", "meant"),
    [
        ("day after tomorrow", date(2026, 12, 13)),
        ("next Friday", date(2026, 12, 18)),
        ("Thurs", date(2026, 12, 17)),
    ],
)
def test_more_ways_of_naming_a_day(written: str, meant: date) -> None:
    assert resolve_day(written, received=FRIDAY) == meant


@pytest.mark.parametrize("written", ["next month", "end of the month", "Monday fortnight"])
def test_a_phrase_no_rule_resolves_goes_to_a_person(written: str) -> None:
    assert resolve_day(written, received=FRIDAY) is None


def test_a_stated_pickup_that_is_not_in_master_data_is_not_replaced_by_the_depot() -> None:
    booking, failed = to_booking(draft(pickup_suburb="Nowhere Flats"), FRIDAY, MASTER)

    assert booking is None
    assert failed == [REASONS["pickup_suburb"]]


@pytest.mark.parametrize("written", ["77001", "PO-77001", "po77001"])
def test_an_open_booking_is_found_however_the_reference_is_written(written: str) -> None:
    booking, _ = to_booking(draft(reference=written, delivery_day="14/12"), FRIDAY, MASTER)

    assert booking is None


def test_29_february_in_the_year_after_a_leap_year_goes_to_a_person() -> None:
    assert resolve_day("29/2", received=date(2028, 3, 1)) is None
