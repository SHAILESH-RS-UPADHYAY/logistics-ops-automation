"""Completes a short booking email from what SLIC already knows about the customer.

"9 plts chiller Friday" names no pickup, no delivery and a loose temperature. Each missing field
is filled in this order: the email, the customer's most used lane that fits what the email does
say, the customer's profile. A value the email states is never replaced, and every field records
where it came from so the manager can see what was assumed.
"""

from dataclasses import dataclass
from datetime import date

from app.bookings import (
    Booking,
    Draft,
    Lane,
    MasterData,
    Service,
    known_name,
    known_suburb,
    service_for,
    to_booking,
)

# Booking fields a lane can supply; Lane names them the same way.
_FROM_LANE = ("pickup_suburb", "delivery_suburb", "temperature_class", "pallets")
_TEMPERATURE_REASON = "temperature class is missing or not one this customer ships"


@dataclass(frozen=True)
class Completed:
    booking: Booking | None
    sources: dict[str, str]
    failed: list[str]


def best_lane(
    customer: str | None, pickup: str | None, delivery: str | None, master: MasterData
) -> Lane | None:
    """The customer's most used lane that agrees with whatever end the email names."""
    lanes = [
        lane
        for lane in master.lanes
        if lane.customer == customer
        and pickup in (None, lane.pickup_suburb)
        and delivery in (None, lane.delivery_suburb)
    ]
    return max(lanes, key=lambda lane: lane.times_used, default=None)


def complete(draft: Draft, received: date, master: MasterData) -> Completed:
    customer = known_name(draft.customer, master.customers)
    lane = best_lane(
        customer,
        known_suburb(draft.pickup_suburb, master),
        known_suburb(draft.delivery_suburb, master),
        master,
    )
    filled = {
        name: getattr(lane, name) for name in _FROM_LANE if lane and getattr(draft, name) is None
    }
    booking, failed = to_booking(draft.model_copy(update=filled), received, master)
    sources = {
        name: "email" if getattr(draft, name) is not None else "lane" if name in filled else ""
        for name in (*_FROM_LANE, "customer", "delivery_day", "reference")
    }
    if booking is None:
        return Completed(None, sources, _name_the_conflict(draft, customer, master, failed))

    # What neither the email nor a lane gave came from the profile: the depot or the one class.
    sources = {name: source or "profile" for name, source in sources.items()}
    service = service_for(booking.customer, booking.pickup_suburb, booking.delivery_suburb, master)
    if service is None:
        reason = (
            f"service type unknown: no postcode for {booking.pickup_suburb} "
            f"or {booking.delivery_suburb}"
        )
        return Completed(None, sources, [reason])
    sources["service"] = "postcodes" if service in (Service.LOCAL, Service.LINEHAUL) else "profile"
    return Completed(booking.model_copy(update={"service": service}), sources, [])


def _name_the_conflict(
    draft: Draft, customer: str | None, master: MasterData, failed: list[str]
) -> list[str]:
    """A stated class the customer never ships is a conflict a person settles, said plainly."""
    account = master.customers.get(customer or "")
    stated = draft.temperature_class
    if account is None or stated is None or stated in account.temperature_classes:
        return failed
    shipped = " or ".join(sorted(account.temperature_classes))
    conflict = f"conflict: the email says {stated}, {customer} ships only {shipped}"
    return [conflict if reason == _TEMPERATURE_REASON else reason for reason in failed]
