"""The desk's database: master data, every email read, the bookings and what people did to them.

SQLite from the standard library. In production the same tables sit in PostgreSQL. Master data
is seeded from `poc.master` the first time a database is opened, and read back into the
`MasterData` the checks in `app.bookings` already use.
"""

import json
import os
import sqlite3
from datetime import UTC, date, datetime
from pathlib import Path

from app.bookings import (
    Booking,
    Customer,
    Lane,
    MasterData,
    Place,
    ServiceProfile,
    TemperatureClass,
)
from poc.master import MASTER

DEFAULT_PATH = Path(__file__).resolve().parents[1] / "data" / "ops.db"
# A booking that no longer holds a truck; a new email can never be matched to one.
CLOSED = ("rejected", "cancelled")

SCHEMA = """
create table if not exists customers (
    name text primary key,
    sender_domains text not null,
    depot_suburb text not null,
    temperature_classes text not null,
    service_profile text not null check (service_profile in ('standard', 'storage', 'cross_dock'))
);
create table if not exists places (
    suburb text primary key,
    postcode text not null,
    state text not null
);
create table if not exists lanes (
    customer text not null references customers (name),
    pickup_suburb text not null references places (suburb),
    delivery_suburb text not null references places (suburb),
    temperature_class text not null,
    pallets integer not null,
    times_used integer not null default 0,
    primary key (customer, pickup_suburb, delivery_suburb)
);
create table if not exists emails (
    message_id text primary key,
    fingerprint text not null unique,
    thread_id text,
    in_reply_to text,
    subject text not null default '',
    sender text not null,
    received text not null,
    body text not null,
    label text,
    team text,
    status text not null default 'new',
    reason text not null default '',
    booking_id integer references bookings (id),
    settled_by text not null default ''
);
create index if not exists emails_received on emails (received);
create table if not exists bookings (
    id integer primary key,
    customer text not null,
    pickup_suburb text not null,
    delivery_suburb text not null,
    delivery_date text not null,
    pallets integer not null,
    temperature_class text not null,
    reference text,
    service_type text not null,
    field_sources text not null,
    status text not null check (status in ('pending', 'approved', 'rejected', 'cancelled')),
    version integer not null default 1,
    source_emails text not null,
    touched_on text not null
);
create table if not exists tms_bookings (
    booking_id integer primary key,
    payload text not null,
    status text not null
);
create table if not exists audit_log (
    id integer primary key,
    at text not null,
    booking_id integer,
    what text not null,
    old text,
    new text,
    by text not null
);
"""


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    """Opens the database at DB_PATH, creating and seeding it the first time."""
    target = Path(path or os.environ.get("DB_PATH") or DEFAULT_PATH)
    target.parent.mkdir(parents=True, exist_ok=True)
    # The batch runs in a worker thread while the screen reads; each opens its own connection.
    conn = sqlite3.connect(target, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("pragma journal_mode = wal")
    conn.execute("pragma foreign_keys = on")
    conn.executescript(SCHEMA)
    if conn.execute("select count(*) from customers").fetchone()[0] == 0:
        seed(conn, MASTER)
    return conn


def seed(conn: sqlite3.Connection, master: MasterData) -> None:
    # Two requests on a new database can both find it empty; the second one's rows are ignored.
    domains: dict[str, list[str]] = {}
    for domain, customer in master.senders.items():
        domains.setdefault(customer, []).append(domain)
    with conn:
        conn.executemany(
            "insert or ignore into places values (?, ?, ?)",
            [(suburb, p.postcode, p.state) for suburb, p in master.places.items()],
        )
        conn.executemany(
            "insert or ignore into customers values (?, ?, ?, ?, ?)",
            [
                (
                    name,
                    json.dumps(domains.get(name, [])),
                    c.depot_suburb,
                    json.dumps(sorted(c.temperature_classes)),
                    c.service_profile,
                )
                for name, c in master.customers.items()
            ],
        )
        conn.executemany(
            "insert or ignore into lanes values (?, ?, ?, ?, ?, ?)",
            [
                (
                    lane.customer,
                    lane.pickup_suburb,
                    lane.delivery_suburb,
                    lane.temperature_class,
                    lane.pallets,
                    lane.times_used,
                )
                for lane in master.lanes
            ],
        )


def load_master(conn: sqlite3.Connection) -> MasterData:
    customers = conn.execute("select * from customers").fetchall()
    places = {
        row["suburb"]: Place(row["postcode"], row["state"])
        for row in conn.execute("select * from places")
    }
    return MasterData(
        customers={
            row["name"]: Customer(
                row["depot_suburb"],
                frozenset(TemperatureClass(c) for c in json.loads(row["temperature_classes"])),
                ServiceProfile(row["service_profile"]),
            )
            for row in customers
        },
        suburbs=frozenset(places),
        largest_vehicle_pallets=MASTER.largest_vehicle_pallets,
        senders={
            domain: row["name"] for row in customers for domain in json.loads(row["sender_domains"])
        },
        places=places,
        lanes=tuple(
            Lane(
                row["customer"],
                row["pickup_suburb"],
                row["delivery_suburb"],
                TemperatureClass(row["temperature_class"]),
                row["pallets"],
                row["times_used"],
            )
            for row in conn.execute("select * from lanes")
        ),
    )


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def audit(  # noqa: PLR0913 - one row of the log, each value named at the call
    conn: sqlite3.Connection,
    booking_id: int | None,
    what: str,
    old: object,
    new: object,
    by: str,
) -> None:
    conn.execute(
        "insert into audit_log (at, booking_id, what, old, new, by) values (?, ?, ?, ?, ?, ?)",
        (now(), booking_id, what, _json(old), _json(new), by),
    )


def _json(value: object) -> str | None:
    return None if value is None else json.dumps(value, default=str)


def booking_fields(row: sqlite3.Row) -> dict[str, object]:
    """The booking as the TMS sees it, from its row."""
    return {name: row[name] for name in Booking.model_fields if name != "service"} | {
        "service": row["service_type"]
    }


def insert_booking(
    conn: sqlite3.Connection, booking: Booking, sources: dict[str, str], email_id: str, day: date
) -> int:
    cursor = conn.execute(
        "insert into bookings (customer, pickup_suburb, delivery_suburb, delivery_date, pallets,"
        " temperature_class, reference, service_type, field_sources, status, source_emails,"
        " touched_on) values (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)",
        (
            booking.customer,
            booking.pickup_suburb,
            booking.delivery_suburb,
            booking.delivery_date.isoformat(),
            booking.pallets,
            booking.temperature_class,
            booking.reference,
            booking.service,
            json.dumps(sources),
            json.dumps([email_id]),
            day.isoformat(),
        ),
    )
    assert cursor.lastrowid is not None  # noqa: S101 - sqlite always gives an insert its row id
    return cursor.lastrowid
