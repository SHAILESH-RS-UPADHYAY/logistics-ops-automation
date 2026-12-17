"""Runs the generated week through the desk one day at a time and writes poc/volume/results.md.

Two steps, run from backend/ with the stack up (docker compose up -d) on an empty database:
  uv run python -m poc.volume.run_week run [--day 2026-12-14]
      POST /inbox/run for each day in data/inbox (or one), oldest first; summaries go to runs.json.
  uv run python -m poc.volume.run_week report --db <copy of ops.db>
      Scores every email against expected.json and writes results.md and results.json.
The database copy comes out of the container with `docker compose cp app:/srv/db/ops.db <path>`
after `docker compose stop app`, so the copy is whole. No code is tuned on this week.
"""

import argparse
import json
import logging
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx2 as httpx

from poc.inbox_eval import FIELDS, SERVICES, score, table

HERE = Path(__file__).parent
SERVICE = "http://127.0.0.1:8000"
# The first email of a run waits for the model to load into memory; nothing else takes this long.
TIMEOUT_SECONDS = 3600
# Median seconds per model email in the Docker service on the laptop GPU, poc/results/deployed.json.
GPU_MEDIAN_SECONDS = 3.45


def run(only: str | None) -> None:
    """Runs every day, or only one; each day's summary is kept in runs.json."""
    runs_file = HERE / "runs.json"
    runs = json.loads(runs_file.read_text(encoding="utf-8")) if only and runs_file.exists() else []
    days = httpx.get(f"{SERVICE}/inbox/days", timeout=30).json()["days"]
    with httpx.Client(base_url=SERVICE, timeout=TIMEOUT_SECONDS) as client:
        for day in sorted(days):
            if only and day != only:
                continue
            started = time.perf_counter()
            reply = client.post("/inbox/run", json={"date": day})
            reply.raise_for_status()
            wall = round(time.perf_counter() - started, 1)
            runs = [r for r in runs if r["day"] != day] + [
                {"day": day, "wall_seconds": wall} | reply.json()
            ]
            logging.info("%s: %s", day, reply.json())
    runs_file.write_text(
        json.dumps(sorted(runs, key=lambda r: r["day"]), indent=2) + "\n", encoding="utf-8"
    )


def rows_from(conn: sqlite3.Connection, key: dict[str, Any]) -> list[dict[str, Any]]:
    """Each email as the desk settled it, in the shape poc.inbox_eval scores."""
    created = {
        row["booking_id"]: json.loads(row["new"])
        for row in conn.execute("select booking_id, new from audit_log where what = 'created'")
    }
    saved = {row["message_id"]: row for row in conn.execute("select * from emails")}
    rows = []
    for message_id, expect in key.items():
        email = saved.get(message_id)
        # A duplicate is skipped before it is saved, so it has no row of its own.
        status = email["status"] if email else "duplicate"
        booking = None
        if email is not None and status == "booked":
            first = created[email["booking_id"]]
            booking = {name: first[name] for name in (*FIELDS, "service", "reference")}
        label = email["label"] if email else ""
        rows.append(
            {
                "id": message_id,
                "day": message_id[1:5],
                "expect": expect,
                "label": "new_booking" if label in SERVICES else label,
                "team": email["team"] if email else "",
                "status": status,
                "reason": email["reason"] if email else "",
                "booking_id": email["booking_id"] if email else None,
                "booking": booking,
                # Per email cost is not stored; the day summaries carry tokens and time.
                "rules_only": False,
                "tokens_in": 0,
                "tokens_out": 0,
                "seconds": 0.0,
            }
        )
    return rows


def report(db: Path) -> None:
    key = json.loads((HERE / "expected.json").read_text(encoding="utf-8"))
    runs = json.loads((HERE / "runs.json").read_text(encoding="utf-8"))
    with sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True) as conn:
        conn.row_factory = sqlite3.Row
        rows = rows_from(conn, key)
        sources = {
            row["id"]: json.loads(row["field_sources"])
            for row in conn.execute("select id, field_sources from bookings")
        }
    summary = score(rows) | {
        "rules_only": sum(day["rules_only"] for day in runs),
        "tokens_in": sum(day["tokens_in"] for day in runs),
        "tokens_out": sum(day["tokens_out"] for day in runs),
        "seconds": round(sum(day["seconds"] for day in runs), 1),
    }
    per_day: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        per_day[row["day"]][row["status"]] += 1
    results = {
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "days": runs,
        "summary": summary,
        "statuses_per_day": per_day,
        # Each booking as it went into the TMS; the sources are as they stood at the end of the run.
        "booked": [
            {
                "id": row["id"],
                "booking": row["booking"],
                "sources": sources[row["booking_id"]],
                "expected": row["expect"].get("booking"),
            }
            for row in rows
            if row["status"] == "booked"
        ],
    }
    (HERE / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    (HERE / "results.md").write_text(write_up(runs, summary), encoding="utf-8")
    sys.stdout.write(write_up(runs, summary))


def write_up(runs: list[dict[str, Any]], summary: dict[str, Any]) -> str:
    emails = sum(day["emails"] for day in runs)
    seconds = sum(day["seconds"] for day in runs)
    calls = sum(day["model_calls"] for day in runs)
    labels = sorted({label for day in runs for label in day["by_label"]})
    teams = sorted({team for day in runs for team in day["by_team"]})
    out = [
        "# A week of booking-desk mail through the desk",
        "",
        f"{emails} made-up emails over {len(runs)} days, written by `generate_inbox.py` "
        "(seed 17), run day by day through POST /inbox/run on the Docker stack (CPU, qwen3:4b) "
        "on an empty database. Nothing was tuned on this week.",
        "",
        "## Per day",
        "",
        "| Day | Emails | Created | Updated | Cancelled | Filed | Manual review | Duplicates "
        "| Rules alone | Model calls | Seconds |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    out += [
        f"| {d['day']} | {d['emails']} | {d['created']} | {d['updated']} | {d['cancelled']} "
        f"| {d['filed']} | {d['manual_review']} | {d['duplicates']} | {d['rules_only']} "
        f"| {d['model_calls']} | {d['seconds']} |"
        for d in runs
    ]
    out += ["", "## Labels per day", "", "| Label | " + " | ".join(d["day"] for d in runs) + " |"]
    out += ["| --- |" + " --- |" * len(runs)]
    out += [
        f"| {lb} | " + " | ".join(str(d["by_label"].get(lb, 0)) for d in runs) + " |"
        for lb in labels
    ]
    out += ["", "## Teams per day", "", "| Team | " + " | ".join(d["day"] for d in runs) + " |"]
    out += ["| --- |" + " --- |" * len(runs)]
    out += [
        f"| {tm} | " + " | ".join(str(d["by_team"].get(tm, 0)) for d in runs) + " |" for tm in teams
    ]
    out += ["", "## Against the answer key", "", table(summary)]
    per_minute = emails / (seconds / 60) if seconds else 0
    rules = summary["rules_only"]
    per_call = f"about {seconds / calls:.1f} s a call on average" if calls else "no model calls"
    out += [
        "## Speed",
        "",
        f"- {emails} emails in {seconds / 60:.1f} minutes of run time: {per_minute:.1f} emails "
        "a minute on this laptop's CPU (i7-12700H) in Docker.",
        f"- {rules} of {emails} emails ({rules / emails:.0%}) were settled by the rules with no "
        f"model call; {calls} model calls took the rest of the time, {per_call}.",
        "- The slowest step is the model call. On 11 Dec the single-email route "
        "settled a rules-only email in about 3.6 ms (poc/results/deployed.json).",
        f"- Ten times this volume, about {10 * emails // len(runs)} emails a day, is about "
        f"{10 * calls // len(runs)} model calls a day: {10 * seconds / len(runs) / 3600:.1f} hours "
        "at this CPU rate, or about "
        f"{10 * calls / len(runs) * GPU_MEDIAN_SECONDS / 3600:.1f} hours at the "
        f"{GPU_MEDIAN_SECONDS} s median measured on the laptop GPU (poc/results/deployed.json).",
        "",
        "[misses.md](misses.md) lists where the misses come from, counted from the run's "
        "database and the bookings in `results.json`.",
        "",
    ]
    return "\n".join(out)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("run", "report"))
    parser.add_argument("--db", type=Path, help="copy of ops.db, for report")
    parser.add_argument(
        "--day", help="run only this day (YYYY-MM-DD), keeping the others in runs.json"
    )
    args = parser.parse_args()
    if args.step == "run":
        run(args.day)
    else:
        report(args.db)
