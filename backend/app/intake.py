"""Booking inbox intake: strip what is not the request, and recognise an email seen before."""

import hashlib
import re

# The request ends where a quoted reply, a signature or a legal footer starts.
_TAIL = re.compile(
    r"^(?:>.*|On .+ wrote:|-{2,} ?Original Message ?-{2,}|From: .*\S@\S.*|-- ?"
    r"|(?:kind |best |warm )?regards,?|cheers,?|thanks,?|thank you,?"
    r"|sent from my .+"
    r"|(?:this e-?mail|the information in this e-?mail|confidentiality notice).*)$",
    re.IGNORECASE | re.MULTILINE,
)
_TAG = re.compile(r"<[^>]+>")
_BLANK_RUN = re.compile(r"\n{3,}")
_SPACE_RUN = re.compile(r"\s+")


def clean(body: str) -> str:
    """The part of an email a person would read to make the booking."""
    text = _TAG.sub("", body).replace("\r\n", "\n")
    tail = _TAIL.search(text)
    # A forwarded booking starts with the header lines, so cutting there would leave nothing.
    if tail and text[: tail.start()].strip():
        text = text[: tail.start()]
    return _BLANK_RUN.sub("\n\n", text).strip()


def fingerprint(sender: str, body: str) -> str:
    """The same request from the same sender gives the same key, whatever the spacing or case.

    A forwarded copy or a resend has a new message ID, so the ID alone misses it.
    """
    request = _SPACE_RUN.sub(" ", clean(body)).casefold()
    return hashlib.sha256(f"{sender.casefold().strip()}\n{request}".encode()).hexdigest()
