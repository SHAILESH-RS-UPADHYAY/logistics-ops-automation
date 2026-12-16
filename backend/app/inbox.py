"""The daily run: every email of the day, oldest first, labelled and then acted on.

A new booking is completed and posted to the TMS as pending. A change or cancellation finds the
booking it is about and changes that row, so a reply never makes a second booking. Everything
else is filed for its team. What cannot be settled goes to manual review with the reason, and
nothing half-done reaches the TMS.
"""

import json
import re
import sqlite3
import time
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from pathlib import Path

import httpx2 as httpx
from pydantic import BaseModel

from app import store
from app.bookings import (
    BOOKING_HORIZON,
    Draft,
    Kind,
    MasterData,
    known_suburb,
    order_number,
    resolve_day,
    service_for,
)
from app.completion import complete
from app.extraction import (
    NO_FIT,
    UNCONFIRMED,
    UNCONFIRMED_REASON,
    Reader,
    Usage,
    from_known_sender,
    parse_order_form,
    sender_customer,
)
from app.intake import Email, clean, email_key
from app.tms import FakeTms
from app.triage import Asker, Label, Team, triage

# Order and PO numbers as customers write them: "PO 77120", "ref: SDC/4471", "order KP-55031".
_REFERENCE = re.compile(r"\b(?:po|ref|order|our ref)\b[\s#:.-]*([a-z0-9][a-z0-9/-]{2,})", re.I)
# "Cancel 2 of the 10 pallets" changes a booking; it does not cancel it.
_PARTIAL_CANCEL = re.compile(r"\bcancel\w*\s+\d+\s+(?:of|pallets?|plts?)\b", re.IGNORECASE)
_UPDATABLE = ("pickup_suburb", "delivery_suburb", "delivery_date", "pallets", "temperature_class")
# How customers write each class. A change keeps a class only when one of these is in the email.
_CLASS_WORDS = {
    "frozen": ("frozen", "freezer", "-18"),
    "chilled": ("chill", "cold", "2 to 8", "2-8"),
    "ambient": ("ambient", "dry", "general"),
}


@dataclass(frozen=True)
class Readers:
    """The two model calls the desk may make. None means no model: rules and people only."""

    draft: Reader | None
    label: Asker | None


@dataclass(frozen=True)
class Outcome:
    status: str
    label: str
    team: str
    reason: str = ""
    booking_id: int | None = None
    usage: list[Usage] = field(default_factory=list)


_DUPLICATE = Outcome("duplicate", "", "", "the same email was read before")


class RunSummary(BaseModel):
    emails: int
    created: int
    updated: int
    cancelled: int
    manual_review: int
    duplicates: int
    filed: int
    by_label: dict[str, int]
    by_team: dict[str, int]
    rules_only: int
    model_calls: int
    tokens_in: int
    tokens_out: int
    seconds: float


def run_inbox(conn: sqlite3.Connection, emails: Iterable[Email], readers: Readers) -> RunSummary:
    """Processes the emails oldest first, so a change always comes after the booking it changes."""
    started = time.perf_counter()
    master = store.load_master(conn)
    outcomes = [process(conn, email, master, readers) for email in sorted(emails, key=_when)]
    statuses = Counter(outcome.status for outcome in outcomes)
    usage = [used for outcome in outcomes for used in outcome.usage]
    read = [outcome for outcome in outcomes if outcome.status != "duplicate"]
    return RunSummary(
        emails=len(outcomes),
        created=statuses["booked"],
        updated=statuses["updated"],
        cancelled=statuses["cancelled"],
        manual_review=statuses["review"],
        duplicates=statuses["duplicate"],
        filed=statuses["filed"],
        by_label=dict(Counter(outcome.label for outcome in read)),
        by_team=dict(Counter(outcome.team for outcome in read)),
        rules_only=sum(1 for outcome in read if not outcome.usage),
        model_calls=len(usage),
        tokens_in=sum(used.tokens_in for used in usage),
        tokens_out=sum(used.tokens_out for used in usage),
        seconds=round(time.perf_counter() - started, 2),
    )


def _when(email: Email) -> float:
    # A bare date is midnight with no zone; read it as local midnight rather than fail the sort.
    return email.received.timestamp()


def read_day(folder: Path, day: date) -> list[Email]:
    """The mailbox stand-in: one JSON file per email under <folder>/<YYYY-MM-DD>/."""
    return [
        Email.model_validate_json(path.read_text(encoding="utf-8"))
        for path in sorted((folder / day.isoformat()).glob("*.json"))
    ]


def process(
    conn: sqlite3.Connection, email: Email, master: MasterData, readers: Readers
) -> Outcome:
    key = email_key(email)
    message_id = email.message_id or key
    seen = conn.execute(
        "select 1 from emails where fingerprint = ? or message_id = ?", (key, message_id)
    ).fetchone()
    if seen:
        return _DUPLICATE
    text = clean(email.body)
    threads = _thread_bookings(conn, email)
    # With two bookings on one thread the reply has to name which one, so match it another way.
    thread = threads[0] if len(threads) == 1 else None
    label, usage = Label.OTHER, []
    try:
        triaged = triage(email.subject, text, in_thread=bool(threads), ask=readers.label)
        label, usage = triaged.label, ([triaged.usage] if triaged.usage else [])
        # The model calls happen in _act before its first write, so the write lock is held briefly.
        with conn:
            outcome = _act(conn, email, text, thread, master, readers, triaged.label, triaged.team)
            outcome = outcome if outcome.reason else replace(outcome, reason=triaged.reason)
            _save_email(conn, email, key, message_id)
            _settle_email(conn, message_id, outcome)
    except sqlite3.IntegrityError:
        # Another run saved this email between the check above and this write.
        return _DUPLICATE
    except httpx.HTTPError:
        outcome = Outcome("review", label, Team.MANUAL_REVIEW, "the model server did not answer")
        with conn:
            _save_email(conn, email, key, message_id)
            _settle_email(conn, message_id, outcome)
    return replace(outcome, usage=usage + outcome.usage)


def _save_email(conn: sqlite3.Connection, email: Email, key: str, message_id: str) -> None:
    conn.execute(
        "insert into emails (message_id, fingerprint, thread_id, in_reply_to, subject, sender,"
        " received, body) values (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            message_id,
            key,
            email.thread_id,
            email.in_reply_to,
            email.subject,
            email.sender,
            email.received.isoformat(),
            email.body,
        ),
    )


def _settle_email(conn: sqlite3.Connection, message_id: str, outcome: Outcome) -> None:
    conn.execute(
        "update emails set label = ?, team = ?, status = ?, reason = ?, booking_id = ?,"
        " settled_by = ? where message_id = ?",
        (
            outcome.label,
            outcome.team,
            outcome.status,
            outcome.reason,
            outcome.booking_id,
            outcome.usage[-1].model if outcome.usage else "rules",
            message_id,
        ),
    )


def _act(  # noqa: PLR0913 - the email, what is known about it, and what triage decided
    conn: sqlite3.Connection,
    email: Email,
    text: str,
    thread: sqlite3.Row | None,
    master: MasterData,
    readers: Readers,
    label: Label,
    team: Team,
) -> Outcome:
    if team is Team.MANUAL_REVIEW:
        return Outcome("review", label, team)
    acts_on_booking = label in (Label.NEW_BOOKING, Label.BOOKING_CHANGE, Label.CANCELLATION)
    if acts_on_booking and UNCONFIRMED.search(text):
        return Outcome("review", label, Team.MANUAL_REVIEW, UNCONFIRMED_REASON)
    if label is Label.NEW_BOOKING:
        return _new_booking(conn, email, text, master, readers)
    if label in (Label.BOOKING_CHANGE, Label.CANCELLATION):
        return _update(conn, email, text, thread, master, readers, label)
    if label in (Label.TRACKING_ETA, Label.TIME_SLOT):
        about = thread or _one_or_none(_by_reference(conn, _references(text, None), email, master))
        if about is not None and about["service_type"] == "linehaul":
            return Outcome("filed", label, Team.LINEHAUL, booking_id=about["id"])
    return Outcome("filed", label, team)


def _read_draft(
    email: Email, text: str, master: MasterData, readers: Readers
) -> tuple[Draft | None, list[Usage]]:
    """The order-form parser first, then the small model. The sender's domain names the customer."""
    form = parse_order_form(text)
    if form:
        return from_known_sender(form, email.sender, master), []
    if readers.draft is None:
        return None, []
    draft, used = readers.draft(email.sender, text)
    return (from_known_sender(draft, email.sender, master) if draft else None), [used]


def _new_booking(
    conn: sqlite3.Connection, email: Email, text: str, master: MasterData, readers: Readers
) -> Outcome:
    def review(reason: str, usage: list[Usage]) -> Outcome:
        return Outcome("review", Label.NEW_BOOKING, Team.MANUAL_REVIEW, reason, usage=usage)

    draft, usage = _read_draft(email, text, master, readers)
    if draft is None:
        return review(NO_FIT, usage)
    if draft.kind is Kind.SEVERAL:
        return review("two or more bookings in one email", usage)
    if draft.kind is not Kind.BOOKING:
        return review(f"the reader saw a {draft.kind}, not one new booking", usage)
    done = complete(draft, email.received.date(), master)
    if done.booking is None:
        return review("; ".join(done.failed), usage)
    booking = done.booking
    days = _open_days_of_order(conn, booking.customer, booking.reference)
    if booking.delivery_date.isoformat() in days:
        reason = "an open booking has the same customer, reference and date"
        return Outcome("duplicate", Label.NEW_BOOKING, Team.BOOKING, reason, usage=usage)
    if days:
        # Same order on another date: a resend of a booking since moved, or a new load.
        return review(
            f"an open booking already has order {booking.reference}, for {days[0]}", usage
        )
    message_id = email.message_id or email_key(email)
    booking_id = store.insert_booking(
        conn, booking, done.sources, message_id, email.received.date()
    )
    FakeTms(conn).post(booking_id, booking.model_dump(mode="json"))
    store.audit(conn, booking_id, "created", None, booking.model_dump(mode="json"), "inbox run")
    label = booking.service or Label.NEW_BOOKING
    return Outcome("booked", label, Team.BOOKING, booking_id=booking_id, usage=usage)


def _open_days_of_order(
    conn: sqlite3.Connection, customer: str, reference: str | None
) -> list[str]:
    """Delivery dates of the customer's open bookings with this order number."""
    if not order_number(reference):
        return []
    rows = conn.execute(
        "select reference, delivery_date from bookings where customer = ?"
        " and status not in (?, ?) order by delivery_date",
        (customer, *store.CLOSED),
    )
    return [
        r["delivery_date"] for r in rows if order_number(r["reference"]) == order_number(reference)
    ]


def _update(  # noqa: PLR0913 - the email, what is known about it, and which kind of update
    conn: sqlite3.Connection,
    email: Email,
    text: str,
    thread: sqlite3.Row | None,
    master: MasterData,
    readers: Readers,
    label: Label,
) -> Outcome:
    if label is Label.CANCELLATION and _PARTIAL_CANCEL.search(text):
        return Outcome("review", label, Team.MANUAL_REVIEW, "a partial cancellation needs a person")
    # A cancellation on the booking's own thread needs nothing read out of it.
    if label is Label.CANCELLATION and thread is not None:
        return _cancel(conn, thread, email, [])
    draft, usage = _read_draft(email, text, master, readers)
    matches = [thread] if thread is not None else _find_original(conn, draft, text, email, master)
    if len(matches) != 1:
        reason = f"could not match to one booking ({len(matches)} found)"
        return Outcome("review", label, Team.MANUAL_REVIEW, reason, usage=usage)
    if label is Label.CANCELLATION:
        return _cancel(conn, matches[0], email, usage)
    if draft is None:
        return Outcome(
            "review",
            label,
            Team.MANUAL_REVIEW,
            NO_FIT,
            usage=usage,
        )
    return _change(conn, matches[0], draft, email, master, usage)


def _thread_bookings(conn: sqlite3.Connection, email: Email) -> list[sqlite3.Row]:
    """The open bookings made by earlier emails on the same thread."""
    if not (email.in_reply_to or email.thread_id):
        return []
    ids = (email.in_reply_to, email.thread_id)
    return conn.execute(
        "select distinct b.* from emails e join bookings b on b.id = e.booking_id"
        " where (e.message_id in (?, ?) or e.thread_id in (?, ?)) and b.status not in (?, ?)"
        " order by b.id",
        (*ids, *ids, *store.CLOSED),
    ).fetchall()


def _references(text: str, draft: Draft | None) -> set[str]:
    found = {order_number(match) for match in _REFERENCE.findall(text)}
    if draft and draft.reference:
        found.add(order_number(draft.reference))
    return found - {""}


def _by_reference(
    conn: sqlite3.Connection, references: set[str], email: Email, master: MasterData
) -> list[sqlite3.Row]:
    if not references:
        return []
    # Only the customer's own address may act on a booking by quoting its order number.
    customer = sender_customer(email.sender, master)
    if customer is None:
        return []
    rows = conn.execute(
        "select * from bookings where status not in (?, ?) and customer = ?",
        (*store.CLOSED, customer),
    )
    return [row for row in rows if order_number(row["reference"]) in references]


def _one_or_none(rows: list[sqlite3.Row]) -> sqlite3.Row | None:
    return rows[0] if len(rows) == 1 else None


def _find_original(
    conn: sqlite3.Connection, draft: Draft | None, text: str, email: Email, master: MasterData
) -> list[sqlite3.Row]:
    """By order number first, then by the same customer, lane and delivery date."""
    by_reference = _by_reference(conn, _references(text, draft), email, master)
    customer = sender_customer(email.sender, master)
    if by_reference or draft is None or customer is None:
        return by_reference
    day = resolve_day(draft.delivery_day or "", email.received.date())
    if day is None:
        return []
    pickup = known_suburb(draft.pickup_suburb, master)
    delivery = known_suburb(draft.delivery_suburb, master)
    rows = conn.execute(
        "select * from bookings where status not in (?, ?) and customer = ? and delivery_date = ?",
        (*store.CLOSED, customer, day.isoformat()),
    )
    return [
        row
        for row in rows
        if pickup in (None, row["pickup_suburb"]) and delivery in (None, row["delivery_suburb"])
    ]


def _cancel(
    conn: sqlite3.Connection, row: sqlite3.Row, email: Email, usage: list[Usage]
) -> Outcome:
    conn.execute(
        "update bookings set status = 'cancelled', touched_on = ? where id = ?",
        (email.received.date().isoformat(), row["id"]),
    )
    FakeTms(conn).set_status(row["id"], "cancelled")
    store.audit(
        conn,
        row["id"],
        "cancelled",
        {"status": row["status"]},
        {"status": "cancelled"},
        "inbox run",
    )
    return Outcome("cancelled", Label.CANCELLATION, Team.BOOKING, booking_id=row["id"], usage=usage)


def _change(  # noqa: PLR0913 - the booking, what the email asks, and the context to check it
    conn: sqlite3.Connection,
    row: sqlite3.Row,
    draft: Draft,
    email: Email,
    master: MasterData,
    usage: list[Usage],
) -> Outcome:
    stated, bad = _stated_values(
        draft, row["customer"], clean(email.body), email.received.date(), master
    )
    if bad:
        reason = f"the new {bad[0]} value does not pass the checks: {bad[1]}"
        return Outcome("review", Label.BOOKING_CHANGE, Team.MANUAL_REVIEW, reason, row["id"], usage)
    old = {name: row[name] for name in stated if row[name] != stated[name]}
    new = {name: stated[name] for name in old}
    if not new:
        return Outcome(
            "filed", Label.BOOKING_CHANGE, Team.BOOKING, "no field changed", row["id"], usage
        )
    current = {**store.booking_fields(row), **new}
    if current["pickup_suburb"] == current["delivery_suburb"]:
        reason = "pickup and delivery would be the same suburb"
        return Outcome("review", Label.BOOKING_CHANGE, Team.MANUAL_REVIEW, reason, row["id"], usage)
    service = (
        service_for(
            row["customer"], str(current["pickup_suburb"]), str(current["delivery_suburb"]), master
        )
        or row["service_type"]
    )
    # Completion names the date field after the email's wording, delivery_day.
    sources = json.loads(row["field_sources"]) | {
        ("delivery_day" if name == "delivery_date" else name): "email" for name in new
    }
    assignments = ", ".join(f"{name} = ?" for name in new)
    conn.execute(
        f"update bookings set {assignments}, service_type = ?, field_sources = ?,"  # noqa: S608 - names from _UPDATABLE
        " version = version + 1, status = 'pending', touched_on = ?,"
        " source_emails = json_insert(source_emails, '$[#]', ?) where id = ?",
        (
            *new.values(),
            service,
            json.dumps(sources),
            email.received.date().isoformat(),
            email.message_id or email_key(email),
            row["id"],
        ),
    )
    FakeTms(conn).update(row["id"], {**current, "service": service}, "pending")
    store.audit(conn, row["id"], "updated", old, new, "inbox run")
    return Outcome("updated", Label.BOOKING_CHANGE, Team.BOOKING, booking_id=row["id"], usage=usage)


def _stated_values(
    draft: Draft, customer: str, text: str, received: date, master: MasterData
) -> tuple[dict[str, object], tuple[str, object] | None]:
    """The fields the change email states, in booking form, or the first one that fails a check.

    On a reply like "make that 12 pallets" the model also fills fields the email never mentions;
    a value counts only when its wording is in the email, so the rest of the booking stays.
    """
    stated = {
        "pickup_suburb": draft.pickup_suburb,
        "delivery_suburb": draft.delivery_suburb,
        "delivery_date": draft.delivery_day,
        "pallets": draft.pallets,
        "temperature_class": draft.temperature_class,
    }
    account = master.customers[customer]
    checked: dict[str, object] = {}
    for name in _UPDATABLE:
        value = stated[name]
        if value is None or not _written(name, value, text.casefold()):
            continue
        resolved = _resolve(name, value, account.temperature_classes, received, master)
        if resolved is None:
            return {}, (name.replace("_", " "), value)
        checked[name] = resolved
    return checked, None


def _written(name: str, value: object, text: str) -> bool:
    if name == "temperature_class":
        return any(word in text for word in _CLASS_WORDS[str(value)])
    if name == "pallets":
        # The number has to stand next to pallet wording; "move it to 12/12" is not 12 pallets.
        counted = rf"\b{value}\s*(?:x\s*)?(?:pallets?|plts?|pals?|pllts?|skids?)\b"
        return (
            re.search(rf"{counted}|\bpallets?\s*:?\s*{value}\b|\bmake (?:it|that) {value}\b", text)
            is not None
        )
    # A suburb or a day phrase: the model copies it, so its first word is in the email.
    words = str(value).casefold().split()
    return bool(words) and words[0] in text


def _resolve(
    name: str, value: object, classes: frozenset[str], received: date, master: MasterData
) -> object:
    if name in ("pickup_suburb", "delivery_suburb"):
        return known_suburb(str(value), master)
    if name == "delivery_date":
        day = resolve_day(str(value), received)
        return day.isoformat() if day and received <= day <= received + BOOKING_HORIZON else None
    if name == "pallets":
        pallets = int(str(value))
        return pallets if 0 < pallets <= master.largest_vehicle_pallets else None
    return str(value) if value in classes else None


def approve(conn: sqlite3.Connection, booking_id: int, by: str = "manager") -> bool:
    with conn:
        changed = conn.execute(
            "update bookings set status = 'approved' where id = ? and status = 'pending'",
            (booking_id,),
        ).rowcount
        if changed:
            FakeTms(conn).set_status(booking_id, "approved")
            store.audit(
                conn, booking_id, "approved", {"status": "pending"}, {"status": "approved"}, by
            )
    return bool(changed)


def reject(conn: sqlite3.Connection, booking_id: int, by: str = "manager") -> bool:
    """Takes the booking out of the TMS and puts its email back in front of a person."""
    with conn:
        row = conn.execute(
            "select * from bookings where id = ? and status in ('pending', 'approved')",
            (booking_id,),
        ).fetchone()
        if row is None:
            return False
        conn.execute("update bookings set status = 'rejected' where id = ?", (booking_id,))
        FakeTms(conn).delete(booking_id)
        conn.execute(
            "update emails set status = 'review', team = ?, reason = 'rejected by manager'"
            " where booking_id = ? and status in ('booked', 'updated')",
            (Team.MANUAL_REVIEW, booking_id),
        )
        store.audit(conn, booking_id, "rejected", store.booking_fields(row), None, by)
    return True


def today_in(folder: Path, today: date) -> date | None:
    """The latest day in the mailbox folder on or before today."""
    days = sorted(
        day
        for path in folder.glob("*")
        if path.is_dir() and (day := _as_date(path.name)) is not None and day <= today
    )
    return days[-1] if days else None


def _as_date(name: str) -> date | None:
    try:
        return datetime.strptime(name, "%Y-%m-%d").date()  # noqa: DTZ007 - a folder name, not a time
    except ValueError:
        return None
