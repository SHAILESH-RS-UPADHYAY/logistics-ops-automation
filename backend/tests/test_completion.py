from datetime import date

import pytest

from app.bookings import Draft, Kind, Service, TemperatureClass
from app.completion import complete
from poc.master import MASTER

THURSDAY = date(2026, 12, 17)


def draft(**changes: object) -> Draft:
    fields: dict[str, object] = {
        "kind": Kind.BOOKING,
        "customer": "Southern Dairy Co-op",
        "pickup_suburb": None,
        "delivery_suburb": None,
        "delivery_day": "Friday",
        "pallets": 9,
        "temperature_class": None,
        "reference": None,
    }
    return Draft.model_validate(fields | changes)


def test_a_short_email_is_completed_from_the_most_used_lane() -> None:
    done = complete(draft(), THURSDAY, MASTER)

    assert done.failed == []
    assert done.booking is not None
    assert (done.booking.pickup_suburb, done.booking.delivery_suburb) == (
        "Dandenong South",
        "Laverton North",
    )
    assert done.booking.temperature_class is TemperatureClass.CHILLED
    assert done.booking.service is Service.LOCAL
    assert done.sources["delivery_suburb"] == "lane"
    assert done.sources["pallets"] == "email"
    assert done.sources["temperature_class"] == "lane"


def test_the_stated_delivery_picks_the_lane_and_the_states_make_it_linehaul() -> None:
    done = complete(draft(delivery_suburb="Botany"), THURSDAY, MASTER)

    assert done.booking is not None
    assert done.booking.pickup_suburb == "Dandenong South"
    assert done.booking.service is Service.LINEHAUL
    assert done.sources["pickup_suburb"] == "lane"
    assert done.sources["delivery_suburb"] == "email"


def test_a_stated_pickup_takes_the_default_delivery_for_that_pickup() -> None:
    done = complete(
        draft(customer="Harbour Fresh Seafoods", pickup_suburb="Wetherill Park"), THURSDAY, MASTER
    )

    assert done.booking is not None
    assert done.booking.delivery_suburb == "Eastern Creek"
    assert done.booking.temperature_class is TemperatureClass.FROZEN


def test_pallets_left_out_come_from_the_lane_and_are_tagged() -> None:
    done = complete(draft(pallets=None), THURSDAY, MASTER)

    assert done.booking is not None
    assert done.booking.pallets == 18
    assert done.sources["pallets"] == "lane"


def test_a_storage_customer_gets_storage_without_saying_it() -> None:
    done = complete(draft(customer="Polar Pantry Foods"), THURSDAY, MASTER)

    assert done.booking is not None
    assert done.booking.service is Service.STORAGE
    assert done.booking.delivery_suburb == "Truganina"
    assert done.sources["service"] == "profile"


def test_a_cross_dock_customer_gets_cross_dock() -> None:
    done = complete(draft(customer="Tasman Fresh Imports"), THURSDAY, MASTER)

    assert done.booking is not None
    assert done.booking.service is Service.CROSS_DOCK


def test_a_class_the_customer_never_ships_is_a_named_conflict_and_not_overwritten() -> None:
    done = complete(
        draft(customer="Big Sky Bakeries", temperature_class=TemperatureClass.FROZEN),
        THURSDAY,
        MASTER,
    )

    assert done.booking is None
    assert done.failed == ["conflict: the email says frozen, Big Sky Bakeries ships only ambient"]


def test_a_delivery_with_no_lane_and_none_stated_is_listed_as_missing() -> None:
    done = complete(draft(customer="Kestrel Pharma", pickup_suburb="Penrith"), THURSDAY, MASTER)

    assert done.booking is None
    assert "delivery suburb is missing or not in master data" in done.failed


def test_a_suburb_with_no_postcode_cannot_get_a_service_type() -> None:
    master = MASTER.__class__(**{**MASTER.__dict__, "places": {}})

    done = complete(draft(), THURSDAY, master)

    assert done.booking is None
    assert done.failed == [
        "service type unknown: no postcode for Dandenong South or Laverton North"
    ]


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"pallets": 30}, "pallet count is missing or more than one vehicle carries"),
        ({"delivery_day": None}, "delivery date is missing, unclear or in the past"),
        ({"customer": "Nobody Pty Ltd"}, "customer is not in master data"),
    ],
)
def test_the_existing_checks_still_send_it_to_a_person(
    changes: dict[str, object], reason: str
) -> None:
    done = complete(draft(**changes), THURSDAY, MASTER)

    assert done.booking is None
    assert reason in done.failed
