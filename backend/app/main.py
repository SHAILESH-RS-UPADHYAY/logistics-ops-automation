"""HTTP entry point. Run with `uvicorn app.main:app`.

POST /bookings/read takes one booking email and returns the booking, or the checks it failed
so a person can pick it up. The model is served by Ollama at OLLAMA_URL.
"""

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from functools import partial
from threading import Lock
from typing import Annotated, Literal

import httpx2 as httpx
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.bookings import Booking
from app.extraction import Reader, Tier, Usage, ask_ollama, read_booking
from app.intake import fingerprint

# Sample master data until the TMS adapter exists; the adapter replaces this import.
from poc.master import MASTER

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
MODEL = os.environ.get("BOOKING_MODEL", "qwen3:4b")

# The operations screen calls the service from GitHub Pages or from a local copy. No other site may.
SCREEN_ORIGIN = "https://shailesh-rs-upadhyay.github.io"
LOCAL_ORIGINS = r"http://(localhost|127\.0\.0\.1)(:\d+)?"

router = APIRouter()
logger = logging.getLogger(__name__)


class Health(BaseModel):
    status: Literal["ok"]


class Email(BaseModel):
    sender: str = Field(min_length=1, max_length=320)
    body: str = Field(min_length=1, max_length=20_000)
    received: date


class Reading(BaseModel):
    booking: Booking | None
    settled_by: Tier | Literal["duplicate"]
    failed_checks: list[str]
    usage: list[Usage]


def small_reader(request: Request) -> Reader:
    return partial(ask_ollama, request.app.state.ollama, MODEL)


@router.get("/healthz")
async def healthz() -> Health:
    return Health(status="ok")


@router.post("/bookings/read")
def read(
    email: Email, request: Request, small: Annotated[Reader, Depends(small_reader)]
) -> Reading:
    # Repeats are kept in memory and lost on restart. The full build keeps them in the database.
    seen: set[str] = request.app.state.seen
    key = fingerprint(email.sender, email.body)
    # Requests run on a thread pool, so the check and the add must happen together.
    with request.app.state.seen_lock:
        if key in seen:
            return Reading(booking=None, settled_by="duplicate", failed_checks=[], usage=[])
        seen.add(key)
    try:
        outcome = read_booking(email.sender, email.body, email.received, MASTER, small)
    except Exception as error:
        # An email that was never read must not be answered "duplicate" when it is sent again.
        if not isinstance(error, httpx.HTTPError):
            seen.discard(key)
            raise
        # The model server is down or slow. The email waits for a person and the service answers.
        logger.exception("The model server did not answer for an email from %s", email.sender)
        if isinstance(error, httpx.HTTPStatusError):
            failed = f"the model server answered with status {error.response.status_code}"
        else:
            failed = "the model server did not answer"
        return Reading(
            booking=None,
            settled_by=Tier.PERSON,
            failed_checks=[failed],
            usage=[],
        )
    return Reading(
        booking=outcome.booking,
        settled_by=outcome.settled_by,
        failed_checks=outcome.failed_checks,
        usage=outcome.usage,
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    with httpx.Client(base_url=OLLAMA_URL, timeout=120) as ollama:
        app.state.ollama = ollama
        yield


def create_app() -> FastAPI:
    app = FastAPI(title="Logistics Ops Automation", lifespan=lifespan)
    app.state.seen = set()
    app.state.seen_lock = Lock()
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
