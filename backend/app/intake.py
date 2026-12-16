"""Booking inbox intake: strip what is not the request, and recognise an email seen before."""

import hashlib
import re
from datetime import datetime

from pydantic import BaseModel, Field

# The request ends where a quoted reply, a signature or a legal footer starts.
_TAIL = re.compile(
    r"^(?:>.*|On .+ wrote:|-{2,} ?Original Message ?-{2,}|From: .*\S@\S.*|-- ?"
    r"|(?:kind |best |warm )?regards,?|cheers,?|thanks,?|thank you,?"
    r"|sent from my .+"
    r"|(?:this e-?mail|the information in this e-?mail|confidentiality notice).*)$",
    re.IGNORECASE | re.MULTILINE,
)
# The header block a mail client puts at the top of a forwarded email.
_FORWARD_HEADER = re.compile(
    r"\A\s*-+ ?Forwarded message ?-+\s*\n(?:(?:From|Sent|Date|To|Cc|Subject): .*\n)+",
    re.IGNORECASE,
)


class Email(BaseModel):
    """One email as the mailbox gives it. The thread headers let a reply find its booking."""

    sender: str = Field(min_length=1, max_length=320)
    # HTML mail runs long; clean() strips it before any model sees the text.
    body: str = Field(min_length=1, max_length=200_000)
    # A bare date such as "2026-12-11" is read as midnight, so the take-home's callers still work.
    received: datetime
    subject: str = Field(default="", max_length=998)
    message_id: str | None = Field(default=None, max_length=998)
    thread_id: str | None = Field(default=None, max_length=998)
    in_reply_to: str | None = Field(default=None, max_length=998)


_TAG = re.compile(r"<[^>]+>")
_BLANK_RUN = re.compile(r"\n{3,}")
_SPACE_RUN = re.compile(r"\s+")


def clean(body: str) -> str:
    """The part of an email a person would read to make the booking."""
    text = _FORWARD_HEADER.sub("", _TAG.sub("", body).replace("\r\n", "\n"))
    tail = _TAIL.search(text)
    # A forwarded booking starts with the header lines, so cutting there would leave nothing.
    if tail and text[: tail.start()].strip():
        text = text[: tail.start()]
    return _BLANK_RUN.sub("\n\n", text).strip()


def fingerprint(sender: str, body: str) -> str:
    """The same request from the same sender gives the same key, whatever the spacing or case.

    A forwarded copy or a resend has a new message ID, so the ID alone misses it. A forward from
    the same sender matches once its header lines are dropped; one from a colleague has another
    sender; the full build catches it against the open bookings in the TMS.
    """
    request = _SPACE_RUN.sub(" ", clean(body)).casefold()
    return hashlib.sha256(f"{sender.casefold().strip()}\n{request}".encode()).hexdigest()


def email_key(email: Email) -> str:
    """The duplicate key: the same request from the same sender on the same day.

    A standing order sent again next week is a new request, so the day is part of the key.
    """
    return f"{email.received.date().isoformat()}:{fingerprint(email.sender, email.body)}"
