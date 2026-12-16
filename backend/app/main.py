"""HTTP entry point. Run with `uvicorn app.main:app`.

POST /inbox/run reads a day of the booking inbox and acts on it; the review routes give the
manager today's TMS entries and the manual review list. POST /bookings/read is the take-home's
single-email reader, kept for the old page. The model is served by Ollama at OLLAMA_URL.
"""

import logging
import os
import sqlite3
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from datetime import date
from functools import partial
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal

import httpx2 as httpx
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app import store
from app.bookings import Booking
from app.extraction import Reader, Tier, Usage, ask_model, ask_ollama, read_booking
from app.inbox import Readers, RunSummary, approve, read_day, reject, run_inbox, today_in
from app.intake import Email, email_key
from app.triage import TRIAGE_INSTRUCTIONS, Guess

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
MODEL = os.environ.get("BOOKING_MODEL", "qwen3:4b")
DEFAULT_INBOX = Path(__file__).resolve().parents[1] / "data" / "inbox"

# The operations screen calls the service from GitHub Pages or from a local copy. No other site may.
SCREEN_ORIGIN = "https://shailesh-rs-upadhyay.github.io"
LOCAL_ORIGINS = r"http://(localhost|127\.0\.0\.1)(:\d+)?"

router = APIRouter()
logger = logging.getLogger(__name__)


class Health(BaseModel):
    status: Literal["ok"]


class Reading(BaseModel):
    booking: Booking | None
    settled_by: Tier | Literal["duplicate"]
    failed_checks: list[str]
    usage: list[Usage]


class RunRequest(BaseModel):
    """Either the emails themselves, or a day to read from the mailbox folder."""

    emails: list[Email] = []
    day: date | None = Field(default=None, alias="date")


class Days(BaseModel):
    days: list[date]
    today: date | None


def inbox_dir() -> Path:
    return Path(os.environ.get("INBOX_DIR") or DEFAULT_INBOX)


def database() -> Iterator[sqlite3.Connection]:
    conn = store.connect()
    try:
        yield conn
    finally:
        conn.close()


Database = Annotated[sqlite3.Connection, Depends(database)]


def small_reader(request: Request) -> Reader:
    return partial(ask_ollama, request.app.state.ollama, MODEL)


def readers_for(client: httpx.Client) -> Readers:
    def label(text: str) -> tuple[Guess | None, Usage]:
        return ask_model(client, MODEL, TRIAGE_INSTRUCTIONS, text, Guess)

    return Readers(draft=partial(ask_ollama, client, MODEL), label=label)


def desk_readers(request: Request) -> Readers:
    return readers_for(request.app.state.ollama)


@router.get("/healthz")
async def healthz() -> Health:
    return Health(status="ok")


@router.post("/bookings/read")
def read(email: Email, db: Database, small: Annotated[Reader, Depends(small_reader)]) -> Reading:
    key = email_key(email)
    try:
        with db:
            db.execute(
                "insert into emails (message_id, fingerprint, sender, received, body, status)"
                " values (?, ?, ?, ?, ?, 'read')",
                (
                    email.message_id or key,
                    key,
                    email.sender,
                    email.received.isoformat(),
                    email.body,
                ),
            )
    except sqlite3.IntegrityError:
        return Reading(booking=None, settled_by="duplicate", failed_checks=[], usage=[])
    try:
        outcome = read_booking(
            email.sender, email.body, email.received.date(), store.load_master(db), small
        )
    except Exception as error:
        # An email that was never read must not be answered "duplicate" when it is sent again.
        if not isinstance(error, httpx.HTTPError):
            with db:
                db.execute("delete from emails where fingerprint = ?", (key,))
            raise
        # The model server is down or slow. The email waits for a person and the service answers.
        logger.exception("The model server did not answer for an email from %s", email.sender)
        if isinstance(error, httpx.HTTPStatusError):
            failed = f"the model server answered with status {error.response.status_code}"
        else:
            failed = "the model server did not answer"
        return Reading(booking=None, settled_by=Tier.PERSON, failed_checks=[failed], usage=[])
    return Reading(
        booking=outcome.booking,
        settled_by=outcome.settled_by,
        failed_checks=outcome.failed_checks,
        usage=outcome.usage,
    )


@router.post("/inbox/run")
def run(
    order: RunRequest,
    db: Database,
    readers: Annotated[Readers, Depends(desk_readers)],
    request: Request,
) -> RunSummary:
    emails = order.emails + (read_day(inbox_dir(), order.day) if order.day else [])
    lock: Lock = request.app.state.run_lock
    # Two runs at once could both book the same email; the second caller is told to wait.
    if not lock.acquire(blocking=False):
        raise HTTPException(409, "an inbox run is already going")
    try:
        return run_inbox(db, emails, readers)
    finally:
        lock.release()


@router.get("/inbox/days")
def days() -> Days:
    folder = inbox_dir()
    found = sorted(date.fromisoformat(p.name) for p in folder.glob("????-??-??") if p.is_dir())
    return Days(days=found, today=today_in(folder, date.today()))  # noqa: DTZ011 - the desk's day


@router.get("/inbox/labels")
def labels(db: Database, day: date | None = None) -> list[dict[str, object]]:
    rows = db.execute(
        "select message_id, received, sender, subject, label, team, status, reason, booking_id,"
        " settled_by from emails where label is not null"
        " and (? is null or substr(received, 1, 10) = ?) order by received",
        (_iso(day), _iso(day)),
    )
    return [dict(row) for row in rows]


@router.get("/review/today")
def review_today(db: Database, day: date | None = None) -> list[dict[str, object]]:
    rows = db.execute(
        "select b.*, pick.state as pickup_state, pick.postcode as pickup_postcode,"
        " drop_.state as delivery_state, drop_.postcode as delivery_postcode,"
        " (select json_object('old', json(a.old), 'new', json(a.new)) from audit_log a"
        "  where a.booking_id = b.id and a.what = 'updated' order by a.id desc limit 1) as change"
        " from bookings b left join places pick on pick.suburb = b.pickup_suburb"
        " left join places drop_ on drop_.suburb = b.delivery_suburb"
        " where ? is null or b.touched_on = ? order by b.id",
        (_iso(day), _iso(day)),
    )
    return [dict(row) for row in rows]


@router.get("/review/manual")
def review_manual(db: Database, day: date | None = None) -> list[dict[str, object]]:
    rows = db.execute(
        "select message_id, received, sender, subject, body, label, reason, booking_id from emails"
        " where status = 'review' and (? is null or substr(received, 1, 10) = ?) order by received",
        (_iso(day), _iso(day)),
    )
    return [dict(row) for row in rows]


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day else None


@router.post("/bookings/{booking_id}/approve")
def approve_booking(booking_id: int, db: Database) -> dict[str, object]:
    if not approve(db, booking_id):
        raise HTTPException(409, "only a pending booking can be approved")
    return {"id": booking_id, "status": "approved"}


@router.post("/bookings/{booking_id}/reject")
def reject_booking(booking_id: int, db: Database) -> dict[str, object]:
    if not reject(db, booking_id):
        raise HTTPException(409, "only a pending or approved booking can be rejected")
    return {"id": booking_id, "status": "rejected"}


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    with httpx.Client(base_url=OLLAMA_URL, timeout=120) as ollama:
        app.state.ollama = ollama
        yield


def create_app() -> FastAPI:
    app = FastAPI(title="Logistics Ops Automation", lifespan=lifespan)
    app.state.run_lock = Lock()
    app.include_router(router)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[SCREEN_ORIGIN],
        allow_origin_regex=LOCAL_ORIGINS,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        # Chrome asks before a public page calls a service on this machine.
        allow_private_network=True,
    )
    return app


app = create_app()
