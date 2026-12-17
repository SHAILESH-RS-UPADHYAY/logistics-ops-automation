"""Runs a scored inbox through the desk on an empty database and compares every email with its key.

Run from backend/ with Ollama up:  uv run python -m poc.inbox_eval
The default input is the held-out set (poc/holdout/inbox_holdout.json), which was written by a
separate agent that never saw the rules, the completion code or the tuning emails. The code is
not changed after a score; what this run gets wrong is listed in the README as found by it.
"""

import argparse
import json
import logging
import sqlite3
import sys
import tempfile
import time
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx2 as httpx

from app import store
from app.bookings import Service
from app.inbox import Outcome, process
from app.intake import Email
from app.main import MODEL, OLLAMA_URL, readers_for
from app.triage import Label

HERE = Path(__file__).parent
FIELDS = (
    "customer",
    "pickup_suburb",
    "delivery_suburb",
    "delivery_date",
    "pallets",
    "temperature_class",
)
SERVICES = {service.value for service in Service}


def run(keyed: list[dict[str, Any]], conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Each email through the desk, oldest first, with what it did and how long it took."""
    master = store.load_master(conn)
    rows = []
    with httpx.Client(base_url=OLLAMA_URL, timeout=300) as client:
        readers = readers_for(client)
        for item in sorted(keyed, key=lambda one: datetime.fromisoformat(one["received"])):
            email = Email.model_validate({k: v for k, v in item.items() if k != "expect"})
            started = time.perf_counter()
            outcome = process(conn, email, master, readers)
            rows.append(_row(item, outcome, time.perf_counter() - started, conn))
            logging.info("%s %s %s", item["message_id"], outcome.status, outcome.reason)
    return rows


def _row(
    item: dict[str, Any], outcome: Outcome, seconds: float, conn: sqlite3.Connection
) -> dict[str, Any]:
    booking = None
    if outcome.status == "booked" and outcome.booking_id is not None:
        found = conn.execute(
            "select * from bookings where id = ?", (outcome.booking_id,)
        ).fetchone()
        booking = {name: found[name] for name in FIELDS} | {"service": found["service_type"]}
    return {
        "id": item["message_id"],
        "expect": item["expect"],
        # A booked email carries its service as its label; as a kind of email it is a new booking.
        "label": Label.NEW_BOOKING.value if outcome.label in SERVICES else str(outcome.label),
        "team": str(outcome.team),
        "status": outcome.status,
        "reason": outcome.reason,
        "booking_id": outcome.booking_id,
        "booking": booking,
        "rules_only": not outcome.usage,
        "tokens_in": sum(used.tokens_in for used in outcome.usage),
        "tokens_out": sum(used.tokens_out for used in outcome.usage),
        "seconds": round(seconds, 3),
    }


def score(rows: list[dict[str, Any]]) -> dict[str, Any]:
    created_by = {row["id"]: row["booking_id"] for row in rows if row["status"] == "booked"}
    expected_booked = [row for row in rows if row["expect"]["status"] == "booked"]
    booked_both = [row for row in expected_booked if row["status"] == "booked"]
    field_hits = [
        str(row["booking"][name]) == str(row["expect"]["booking"][name])
        for row in booked_both
        for name in FIELDS
    ]
    updates = [row for row in rows if row["expect"]["status"] in ("updated", "cancelled")]
    wrong = [row for row in rows if row["status"] == "booked" and _wrong_booking(row)]
    return {
        "emails": len(rows),
        "label_right": sum(row["label"] == row["expect"]["label"] for row in rows),
        "team_right": sum(row["team"] == row["expect"]["team"] for row in rows),
        "action_right": sum(row["status"] == row["expect"]["status"] for row in rows),
        "bookings_expected": len(expected_booked),
        "bookings_created_correctly": sum(not _wrong_booking(row) for row in booked_both),
        "bookings_checked": len(booked_both),
        "fields_right": sum(field_hits),
        "fields_checked": len(field_hits),
        "service_right": sum(
            row["booking"]["service"] == row["expect"]["service"] for row in booked_both
        ),
        "updates_expected": len(updates),
        "updates_matched": sum(
            row["status"] == row["expect"]["status"]
            and row["booking_id"] == created_by.get(row["expect"].get("matches", ""))
            for row in updates
        ),
        "wrong_bookings_created": len(wrong),
        "wrong_booking_ids": [row["id"] for row in wrong],
        "manual_review": sum(row["status"] == "review" for row in rows),
        "manual_review_expected": sum(row["expect"]["status"] == "review" for row in rows),
        "rules_only": sum(row["rules_only"] for row in rows),
        "tokens_in": sum(row["tokens_in"] for row in rows),
        "tokens_out": sum(row["tokens_out"] for row in rows),
        "seconds": round(sum(row["seconds"] for row in rows), 1),
        "misses": [
            {key: row[key] for key in ("id", "label", "team", "status", "reason")}
            | {"expected": {k: row["expect"].get(k) for k in ("label", "team", "status", "why")}}
            for row in rows
            if (row["label"], row["team"], row["status"])
            != (row["expect"]["label"], row["expect"]["team"], row["expect"]["status"])
            or _wrong_booking(row)
        ],
    }


def _wrong_booking(row: dict[str, Any]) -> bool:
    """A booking in the TMS that should not be there, or that has a field or service wrong."""
    if row["status"] != "booked":
        return False
    expect = row["expect"]
    if expect["status"] != "booked":
        return True
    return row["booking"]["service"] != expect["service"] or any(
        str(row["booking"][name]) != str(expect["booking"][name]) for name in FIELDS
    )


def table(summary: dict[str, Any]) -> str:
    def share(hit: str, total: str) -> str:
        right, of = summary[hit], summary[total]
        return f"{right} of {of} ({right / of:.0%})" if of else "none"

    measures = [
        ("Label right", share("label_right", "emails")),
        ("Team right", share("team_right", "emails")),
        (
            "Action right (booked, updated, cancelled, filed, review)",
            share("action_right", "emails"),
        ),
        ("Bookings created correctly", share("bookings_created_correctly", "bookings_expected")),
        (
            "Fields right, on bookings both expected and created",
            share("fields_right", "fields_checked"),
        ),
        ("Service type right, same bookings", share("service_right", "bookings_checked")),
        ("Changes and cancellations matched", share("updates_matched", "updates_expected")),
        ("Wrong bookings put in the TMS", str(summary["wrong_bookings_created"])),
        (
            "Sent to manual review",
            f"{summary['manual_review']} (the key expects {summary['manual_review_expected']})",
        ),
        ("Settled by rules alone, no model call", share("rules_only", "emails")),
        ("Model tokens in / out", f"{summary['tokens_in']:,} / {summary['tokens_out']:,}"),
        (f"Time for all {summary['emails']} emails", f"{summary['seconds']} s"),
    ]
    return "| Measure | Result |\n| --- | --- |\n" + "".join(
        f"| {m} | {r} |\n" for m, r in measures
    )


def main(path: Path, name: str) -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    keyed = json.loads(path.read_text(encoding="utf-8"))
    with (
        tempfile.TemporaryDirectory() as folder,
        closing(store.connect(Path(folder) / "eval.db")) as conn,
    ):
        rows = run(keyed, conn)
    summary = score(rows)
    results = {
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "input": path.relative_to(HERE.parent).as_posix(),
        "model": MODEL,
        "path": "in process on an empty SQLite database, Ollama on this laptop",
        "summary": summary,
        "emails": rows,
    }
    out = HERE / "results" / f"{name}.json"
    out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    (HERE / "results" / f"{name}.md").write_text(table(summary), encoding="utf-8")
    sys.stdout.write(table(summary))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "keyed", type=Path, nargs="?", default=HERE / "holdout" / "inbox_holdout.json"
    )
    parser.add_argument("--name", default="inbox_holdout", help="file name under poc/results")
    args = parser.parse_args()
    main(args.keyed, args.name)
