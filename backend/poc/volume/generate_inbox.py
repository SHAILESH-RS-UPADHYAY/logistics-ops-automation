"""Writes a made-up week of booking-desk mail: about 100 emails a day for five days.

Run from backend/:  uv run python -m poc.volume.generate_inbox
Mailbox files go to data/inbox/<date>/<message_id>.json, as the desk reads them. The answer key
goes to poc/volume/expected.json and never into the mailbox. The answers follow the desk's written
policy (the customer's most used lane fills what the email leaves out, states decide local or
linehaul, the profile decides storage and cross-dock); they are worked out here from master data,
not by calling the desk's own completion code. Seeded, so every run writes the same week.
"""

import json
import random
import shutil
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

from app.bookings import Lane, ServiceProfile, resolve_day
from poc.master import CUSTOMERS, LANES, MASTER, PLACES

HERE = Path(__file__).parent
MAILBOX = HERE.parents[1] / "data" / "inbox"
DAYS = (
    date(2026, 12, 11),
    date(2026, 12, 14),
    date(2026, 12, 15),
    date(2026, 12, 16),
    date(2026, 12, 17),
)
# Emails per kind in each day of 100, from the brief, plus the newsletters, auto-replies and
# same-day resends every shared inbox gets.
MIX = {
    "new": 42,
    "resend": 1,
    "change": 15,
    "cancel": 5,
    "tracking": 10,
    "slot": 5,
    "warehouse": 5,
    "inquiry": 5,
    "confirm": 10,
    "noise": 2,
}
LARGEST = MASTER.largest_vehicle_pallets
TEMP_WORDS = {
    "chilled": ("chilled", "chiller", "chill", "2-8 deg", "refrigerated"),
    "frozen": ("frozen", "freezer", "frzn", "-18"),
    "ambient": ("ambient", "dry", "amb"),
}
NAMES = (
    "Maria",
    "Leanne",
    "Sam",
    "Pete",
    "Raj",
    "Tom",
    "Mei",
    "Aaron",
    "Jess",
    "Nikhil",
    "Kate",
    "Dan",
)
HELLO = ("", "Hi team,\n", "Morning,\n", "Hi all, ", "G'day, ", "Hello,\n", "Hi SLIC,\n")
BYE = ("", "\nThanks", "\nCheers", "\nThanks heaps", "\nRegards", "\nta")
SIGNATURE = (
    "",
    "\n\n--\n{name} | Logistics Coordinator\n{customer}\n"
    "This email and any attachments are confidential.",
    "\n\nSent from my phone",
    "\n\n{name}\nDispatch, {customer}",
)


@dataclass
class Booked:
    message_id: str
    customer: str
    sender: str
    subject: str
    po: str
    fields: dict[str, Any]
    service: str
    active: bool = True


@dataclass
class Week:
    rng: random.Random
    emails: list[dict[str, Any]] = field(default_factory=list)
    booked: list[Booked] = field(default_factory=list)
    bodies: set[str] = field(default_factory=set)
    po_seq: int = 4100

    def add(self, day: date, kind: str, email: dict[str, Any], expect: dict[str, Any]) -> bool:
        if email["body"] in self.bodies:
            return False
        self.bodies.add(email["body"])
        email["message_id"] = (
            f"v{day:%m%d}-{len([e for e in self.emails if e['day'] == day]) + 1:03d}"
        )
        self.emails.append({"day": day, "kind": kind, "email": email, "expect": expect})
        return True


def best_lane(customer: str, pickup: str | None, delivery: str | None) -> Lane:
    fits = [
        lane
        for lane in LANES
        if lane.customer == customer
        and pickup in (None, lane.pickup_suburb)
        and delivery in (None, lane.delivery_suburb)
    ]
    return max(fits, key=lambda lane: lane.times_used)


def service(customer: str, pickup: str, delivery: str) -> str:
    profile = CUSTOMERS[customer].service_profile
    if profile is not ServiceProfile.STANDARD:
        return profile.value
    return "local" if PLACES[pickup].state == PLACES[delivery].state else "linehaul"


def sender_of(customer: str, rng: random.Random) -> str:
    domain = next(d for d, c in MASTER.senders.items() if c == customer)
    return f"{rng.choice(NAMES).lower()}@{domain}"


def a_day_after(received: date, rng: random.Random) -> tuple[date, str]:
    """A weekday 1 to 6 days out and a way of writing it that resolves to that day."""
    while True:
        target = received + timedelta(days=rng.randint(1, 6))
        if target.weekday() < 5:  # noqa: PLR2004 - Saturday is weekday 5
            break
    styles = [
        target.strftime("%A"),
        target.strftime("%a"),
        f"{target.day}/{target.month}",
        f"{target.day} Dec",
    ]
    if target - received == timedelta(days=1):
        styles.append("tomorrow")
    words = rng.choice(styles)
    if resolve_day(words, received) != target:
        raise ValueError(f"{words!r} on {received} does not resolve to {target}")
    return target, words


def stamp(day: date, minute: int) -> str:
    when = datetime.combine(day, time(6, 30)) + timedelta(minutes=minute)
    return when.isoformat() + "+11:00"


def dress(rng: random.Random, core: str, name: str, customer: str) -> str:
    signature = rng.choice(SIGNATURE).format(name=name, customer=customer)
    return f"{rng.choice(HELLO)}{core}{rng.choice(BYE)}{signature}".strip()


@dataclass(frozen=True)
class Order:
    customer: str
    lane: Lane
    target: date
    when: str
    po: str
    pallets: int
    temp_word: str


FORWARDED = 0.08
# How often a short booking names each detail; the rest comes from the customer's usual lane.
STATES_DELIVERY, STATES_PICKUP, STATES_TEMPERATURE = 0.8, 0.15, 0.6
# Cumulative shares of bookings a person must look at: TBC, too big, wrong temperature, two in one.
TROUBLE = (0.03, 0.05, 0.07, 0.09)


def troubled(rng: random.Random, order: Order) -> tuple[str, dict[str, Any]] | None:
    """A booking the desk must not act on alone, or None for an ordinary one."""
    draw, lane, account = rng.random(), order.lane, CUSTOMERS[order.customer].temperature_classes
    to = f"to {lane.delivery_suburb}"
    if draw < TROUBLE[0]:
        core = f"{order.pallets} plts {order.temp_word} {to}, date TBC, PO {order.po}"
        return core, review("new_booking", "a date still to be confirmed")
    if draw < TROUBLE[1]:
        big = rng.randint(LARGEST + 2, 40)
        core = f"{big} pallets {order.temp_word} {to} {order.when} PO {order.po}"
        return core, review("new_booking", "more than one vehicle carries")
    missing = [t for t in TEMP_WORDS if t not in account]
    if draw < TROUBLE[2] and missing:
        core = f"{order.pallets} plts {missing[0]} {to} {order.when}, PO {order.po}"
        return core, review("new_booking", "the account does not ship that temperature")
    others = [o for o in LANES if o.customer == order.customer and o != lane]
    if draw < TROUBLE[3] and others:
        core = (
            f"Two loads please. {order.pallets} plts {to} {order.when} (PO {order.po}) and "
            f"{rng.randint(2, 10)} plts to {others[0].delivery_suburb} the day after"
        )
        return core, review("new_booking", "two bookings in one email")
    return None


def ordinary(rng: random.Random, order: Order) -> tuple[str, dict[str, Any]]:
    lane = order.lane
    says_delivery = rng.random() < STATES_DELIVERY
    says_pickup = rng.random() < STATES_PICKUP
    says_temperature = rng.random() < STATES_TEMPERATURE
    parts = [f"{order.pallets} {rng.choice(('plts', 'pallets', 'pals', 'x pallets'))}"]
    parts += [order.temp_word] if says_temperature else []
    parts += [f"from {lane.pickup_suburb}"] if says_pickup else []
    parts += [f"to {lane.delivery_suburb}"] if says_delivery else []
    ref = rng.choice((f", PO {order.po}", f" PO {order.po}", f". Ref {order.po}", f" po{order.po}"))
    opener = rng.choice(("", "", "", "Can you book ", "Need a truck: ", "Pls book ", "Booking - "))
    core = opener + " ".join([*parts, order.when]) + ref
    chosen = best_lane(
        order.customer,
        lane.pickup_suburb if says_pickup else None,
        lane.delivery_suburb if says_delivery else None,
    )
    fields = {
        "customer": order.customer,
        "pickup_suburb": chosen.pickup_suburb,
        "delivery_suburb": chosen.delivery_suburb,
        "delivery_date": order.target.isoformat(),
        "pallets": order.pallets,
        "temperature_class": lane.temperature_class.value
        if says_temperature
        else chosen.temperature_class.value,
    }
    expect = {
        "label": "new_booking",
        "team": "booking team",
        "status": "booked",
        "service": service(order.customer, chosen.pickup_suburb, chosen.delivery_suburb),
        "booking": fields,
    }
    return core, expect


def new_booking(week: Week, day: date, at: str) -> bool:
    rng = week.rng
    customer = rng.choice(list(CUSTOMERS))
    lane = rng.choice([lane for lane in LANES if lane.customer == customer])
    sender = sender_of(customer, rng)
    name = sender.split("@")[0].title()
    target, when = a_day_after(day, rng)
    week.po_seq += rng.randint(1, 9)
    po = f"{customer.split()[0][:3].upper()}-{week.po_seq}"
    pallets = rng.randint(1, min(lane.pallets + 4, LARGEST))
    temp_word = rng.choice(TEMP_WORDS[lane.temperature_class.value])
    order = Order(customer, lane, target, when, po, pallets, temp_word)
    core, expect = troubled(rng, order) or ordinary(rng, order)
    subject = rng.choice(
        (
            "Booking",
            f"PO {po}",
            "Load",
            f"{when} load",
            "Pickup request",
            "New booking",
            "Truck pls",
        )
    )
    email = {
        "sender": sender,
        "received": at,
        "subject": subject,
        "body": dress(rng, core, name, customer),
    }
    if rng.random() < FORWARDED:
        # A colleague passes on what the customer's own customer sent them.
        original = f"From: orders@{rng.choice(('retailer', 'store', 'client'))}.example"
        note = rng.choice(("FYI, please book", "See below, can you action", "Pls arrange"))
        email["body"] = f"{note}\n\n---------- Forwarded message ---------\n{original}\n\n{core}"
    if not week.add(day, "new", email, expect):
        return False
    if expect["status"] == "booked":
        record = Booked(
            email["message_id"],
            customer,
            sender,
            subject,
            po,
            dict(expect["booking"]),
            expect["service"],
        )
        week.booked.append(record)
    return True


def review(label: str, why: str) -> dict[str, Any]:
    return {
        "label": label,
        "team": "manual review",
        "status": "review",
        "service": None,
        "why": why,
    }


def about_a_booking(week: Week, day: date) -> Booked | None:
    live = [b for b in week.booked if b.active and b.fields["delivery_date"] >= day.isoformat()]
    return week.rng.choice(live) if live else None


def on_thread(email: dict[str, Any], booking: Booked) -> dict[str, Any]:
    return email | {"in_reply_to": booking.message_id, "subject": f"Re: {booking.subject}"}


def change(week: Week, day: date, at: str) -> bool:
    rng = week.rng
    booking = about_a_booking(week, day)
    if booking is None:
        return False
    name = booking.sender.split("@")[0].title()
    by_thread = rng.random() < 0.6  # noqa: PLR2004
    point = "" if by_thread else f"PO {booking.po}: "
    if rng.random() < 0.5:  # noqa: PLR2004
        target, when = a_day_after(day, rng)
        if target.isoformat() == booking.fields["delivery_date"]:
            return False
        core = point + rng.choice(
            (
                f"can we move this to {when} instead?",
                f"please push it back to {when}",
                f"change of plan, deliver {when}",
            )
        )
        changes: dict[str, Any] = {"delivery_date": target.isoformat()}
    else:
        pallets = rng.randint(1, LARGEST)
        if pallets == booking.fields["pallets"]:
            return False
        core = point + rng.choice(
            (
                f"make it {pallets} pallets",
                f"now {pallets} plts not {booking.fields['pallets']}",
                f"update to {pallets} pallets please",
            )
        )
        changes = {"pallets": pallets}
    email = {
        "sender": booking.sender,
        "received": at,
        "subject": f"Change PO {booking.po}",
        "body": dress(rng, core, name, booking.customer),
    }
    if by_thread:
        email = on_thread(email, booking)
    expect = {
        "label": "booking_change",
        "team": "booking team",
        "status": "updated",
        "service": booking.service,
        "matches": booking.message_id,
        "changes": changes,
    }
    if not week.add(day, "change", email, expect):
        return False
    booking.fields |= changes
    return True


def cancel(week: Week, day: date, at: str) -> bool:
    rng = week.rng
    booking = about_a_booking(week, day)
    if booking is None:
        return False
    name = booking.sender.split("@")[0].title()
    by_thread = rng.random() < 0.5  # noqa: PLR2004
    core = rng.choice(
        (
            "please cancel this one",
            "cancel this booking, customer pulled the order",
            "can you cancel, not needed anymore",
        )
    )
    if not by_thread:
        core = f"PO {booking.po} - {core}"
    email = {
        "sender": booking.sender,
        "received": at,
        "subject": f"Cancel PO {booking.po}",
        "body": dress(rng, core, name, booking.customer),
    }
    if by_thread:
        email = on_thread(email, booking)
    expect = {
        "label": "cancellation",
        "team": "booking team",
        "status": "cancelled",
        "service": booking.service,
        "matches": booking.message_id,
    }
    if not week.add(day, "cancel", email, expect):
        return False
    booking.active = False
    return True


def chaser(week: Week, day: date, at: str, kind: str) -> bool:
    rng = week.rng
    booking = about_a_booking(week, day)
    if booking is None:
        return False
    name = booking.sender.split("@")[0].title()
    if kind == "tracking":
        label, core = (
            "tracking_eta",
            rng.choice(
                (
                    "any ETA on this?",
                    "where is the truck at?",
                    "what time will it arrive?",
                    "can you confirm ETA pls",
                )
            ),
        )
    else:
        window = rng.choice(("6-8am", "before 10am", "after 1pm", "between 9 and 11"))
        label, core = (
            "time_slot",
            rng.choice(
                (
                    f"receiver wants a {window} delivery window",
                    f"can we get a {window} slot at the dock?",
                    f"booking a {window} time slot for this one",
                )
            ),
        )
    by_thread = rng.random() < 0.5  # noqa: PLR2004
    if not by_thread:
        core = f"PO {booking.po}: {core}"
    subjects = (
        ("ETA?", "Delivery", "Quick one") if kind == "tracking" else ("Slot", "Delivery window")
    )
    email = {
        "sender": booking.sender,
        "received": at,
        "subject": rng.choice(subjects),
        "body": dress(rng, core, name, booking.customer),
    }
    if by_thread:
        email = on_thread(email, booking)
    team = "linehaul team" if booking.service == "linehaul" else "customer service"
    expect = {
        "label": label,
        "team": team,
        "status": "filed",
        "service": None,
        "matches": booking.message_id,
    }
    return week.add(day, kind, email, expect)


def confirmation(week: Week, day: date, at: str) -> bool:
    rng = week.rng
    booking = rng.choice(week.booked) if week.booked else None
    if booking is None:
        return False
    name = booking.sender.split("@")[0].title()
    core = rng.choice(
        (
            "Thanks, got it.",
            "Received, thank you",
            "Great, thanks for confirming",
            "All good, cheers",
            "Perfect, thank you!",
            "Noted, thanks",
        )
    )
    email = on_thread(
        {
            "sender": booking.sender,
            "received": at,
            "subject": "",
            "body": dress(rng, core, name, booking.customer),
        },
        booking,
    )
    expect = {
        "label": "confirmation_or_old_thread",
        "team": "booking team",
        "status": "filed",
        "service": None,
    }
    return week.add(day, "confirm", email, expect)


def resend(week: Week, day: date, at: str) -> bool:
    """The same booking email sent twice the same day: the desk must not book it twice."""
    sent = [e for e in week.emails if e["day"] == day and e["kind"] == "new"]
    if not sent:
        return False
    first = week.rng.choice(sent)["email"]
    email = {k: first[k] for k in ("sender", "subject", "body")} | {"received": at}
    email["message_id"] = f"v{day:%m%d}-{len([e for e in week.emails if e['day'] == day]) + 1:03d}"
    expect = {
        "label": "",
        "team": "",
        "status": "duplicate",
        "service": None,
        "matches": first["message_id"],
    }
    week.emails.append({"day": day, "kind": "resend", "email": email, "expect": expect})
    return True


def plain(week: Week, day: date, at: str, kind: str) -> bool:
    rng = week.rng
    customer = rng.choice(list(CUSTOMERS))
    sender = sender_of(customer, rng)
    name = sender.split("@")[0].title()
    suburb = rng.choice(list(PLACES))
    number = rng.randint(2, 30)
    lines = {
        "warehouse": (
            "warehouse",
            "warehouse team",
            (
                f"stock on hand report for our {suburb} lines please",
                f"inbound was {number} pallets short against the ASN",
                "how many pallets of ours are in the store at the moment? need a count by SKU",
                f"{number} cartons damaged in the store, can the warehouse check",
            ),
        ),
        "inquiry": (
            "inquiry",
            "customer service",
            (
                f"what is your rate for {number} pallets {suburb} to Brisbane?",
                f"do you have capacity for a new weekly lane out of {suburb}?",
                f"can you quote a tail-lift truck to {suburb}, {number} pallets",
                f"do you take dangerous goods? we have {number} drums",
            ),
        ),
        "noise": (
            "other",
            "customer service",
            (
                f"I am out of the office until {number} Jan with limited access to email.",
                f"Freight Weekly, issue {number}: diesel prices, port delays and new"
                " chain of responsibility rules.",
            ),
        ),
    }
    label, team, choices = lines[kind]
    core = rng.choice(choices)
    if kind == "noise":
        sender = rng.choice(("news@freightweekly.example", "noreply@industrynews.example", sender))
    subjects = {
        "warehouse": ("Store", "Stock", "Inbound"),
        "inquiry": ("Question", "Quote", "Hi"),
        "noise": ("Newsletter", "Auto reply"),
    }
    email = {
        "sender": sender,
        "received": at,
        "subject": rng.choice(subjects[kind]),
        "body": dress(rng, core, name, customer),
    }
    expect = {"label": label, "team": team, "status": "filed", "service": None}
    return week.add(day, kind, email, expect)


def make(week: Week, day: date, kind: str, at: str) -> bool:
    if kind == "new":
        return new_booking(week, day, at)
    if kind == "change":
        return change(week, day, at)
    if kind == "cancel":
        return cancel(week, day, at)
    if kind in ("tracking", "slot"):
        return chaser(week, day, at, kind)
    if kind == "confirm":
        return confirmation(week, day, at)
    if kind == "resend":
        return resend(week, day, at)
    return plain(week, day, at, kind)


def main() -> None:
    week = Week(random.Random(17))  # noqa: S311 - made-up mail, seeded so the week can be rebuilt
    for day in DAYS:
        kinds = [kind for kind, share in MIX.items() for _ in range(share)]
        week.rng.shuffle(kinds)
        for minute, kind in enumerate(kinds):
            at = stamp(day, minute * 6 + week.rng.randint(0, 5))
            # With nothing yet to change or chase (the first morning), the slot gets a new booking.
            while not make(week, day, kind, at):
                kind = "new"
    shutil.rmtree(MAILBOX, ignore_errors=True)
    for item in week.emails:
        folder = MAILBOX / item["day"].isoformat()
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{item['email']['message_id']}.json"
        path.write_text(json.dumps(item["email"], indent=2) + "\n", encoding="utf-8")
    (MAILBOX / ".gitkeep").touch()
    key = {
        item["email"]["message_id"]: item["expect"] | {"kind": item["kind"]} for item in week.emails
    }
    (HERE / "expected.json").write_text(json.dumps(key, indent=2) + "\n", encoding="utf-8")
    print(f"{len(week.emails)} emails over {len(DAYS)} days")  # noqa: T201 - a script's one line of output


if __name__ == "__main__":
    main()
