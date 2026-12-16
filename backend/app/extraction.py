"""Reads a booking email: a parser for the known order form, then a small model, then a larger one.

Each step is tried only when the one before could not produce a booking that passes the
master-data checks. What no step settles goes to a person with the failed checks listed.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

import httpx2 as httpx
from pydantic import BaseModel, ValidationError

from app.bookings import Booking, Draft, Kind, MasterData, to_booking
from app.intake import clean

NANOSECONDS = 1_000_000_000
# A filled draft is under 100 tokens. Without a cap the smallest model ran on for minutes inside
# one string; a cut-off answer fails the schema and the email moves to the next tier.
OUTPUT_CAP = 400

INSTRUCTIONS = """\
You read booking emails for the dispatch desk of a transport company.
Copy each field from the email into the JSON. Copy what is written and work nothing out.
kind: "booking" when the email asks for one new delivery. "several bookings" when it asks for \
more than one. "change" when it alters a job already booked. "cancellation" or "query" otherwise.
customer: the company that is asking for the transport.
pickup_suburb and delivery_suburb: the suburb only, with no street, state or site name.
delivery_day: the delivery day exactly as the email writes it, such as "Friday", "15/12" \
or "tomorrow".
pallets: the number of pallets.
temperature_class: "frozen", "chilled" or "ambient". Dry and general freight are ambient.
reference: the customer's order or PO number.
Use null for anything the email does not state."""

# A model asked for the delivery day in "Date TBC, will confirm Monday" answers "Monday".
NO_FIT = "the model's answer did not fit the schema"
UNCONFIRMED_REASON = "the email says a detail is still to be confirmed"
UNCONFIRMED = re.compile(r"\b(tbc|tba|to be confirmed|to be advised|will confirm)\b", re.IGNORECASE)

_ORDER_FORM = {
    "customer": r"customer",
    "pickup_suburb": r"pick ?up(?: from)?",
    "delivery_suburb": r"deliver(?:y)?(?: to)?",
    "delivery_day": r"delivery date",
    "pallets": r"pallets",
    "temperature_class": r"temp(?:erature)?",
    "reference": r"(?:po|order|ref(?:erence)?)(?: (?:no|number))?\.?",
}


class Tier(StrEnum):
    PARSER = "parser"
    SMALL = "small model"
    LARGE = "large model"
    PERSON = "person"


@dataclass(frozen=True)
class Usage:
    model: str
    tokens_in: int
    tokens_out: int
    seconds: float


@dataclass(frozen=True)
class Outcome:
    booking: Booking | None
    settled_by: Tier
    failed_checks: list[str]
    usage: list[Usage]


# Takes the sender and the cleaned email, returns the draft (None if the answer was unusable).
Reader = Callable[[str, str], tuple[Draft | None, Usage]]


_NOT_NEW = re.compile(
    r"\b(cancel\w*|amend\w*|change\w*|instead|update\w*|revis\w*|no longer)\b", re.IGNORECASE
)


def parse_order_form(text: str) -> Draft | None:
    """Reads the "Field: value" order form some customers send. None for any other email."""
    found = {}
    for name, label in _ORDER_FORM.items():
        line = re.search(rf"^{label} *: *(.+)$", text, re.IGNORECASE | re.MULTILINE)
        found[name] = line[1].strip() if line else None
    if not (found["customer"] and found["delivery_suburb"] and found["pallets"]):
        return None
    # The form has no field for the kind, so a cancellation or change in it goes to the model.
    if _NOT_NEW.search(text):
        return None
    if found["temperature_class"]:
        found["temperature_class"] = found["temperature_class"].casefold()
    try:
        return Draft.model_validate(found | {"kind": Kind.BOOKING})
    except ValidationError:
        return None


def ask_model[Answer: BaseModel](  # noqa: PLR0913 - the schema and the CPU switch vary per caller
    client: httpx.Client,
    model: str,
    instructions: str,
    message: str,
    schema: type[Answer],
    *,
    on_cpu: bool = False,
) -> tuple[Answer | None, Usage]:
    """One call to a model served by Ollama, with the answer held to the given schema."""
    # num_gpu is the number of layers Ollama puts on the GPU, so 0 keeps the model on the CPU.
    options = {"temperature": 0, "num_predict": OUTPUT_CAP} | ({"num_gpu": 0} if on_cpu else {})
    response = client.post(
        "/api/chat",
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": instructions},
                {"role": "user", "content": message},
            ],
            "format": schema.model_json_schema(),
            "think": False,
            "stream": False,
            "options": options,
        },
    )
    response.raise_for_status()
    reply = response.json()
    usage = Usage(
        model=model,
        tokens_in=reply["prompt_eval_count"],
        tokens_out=reply["eval_count"],
        seconds=reply["total_duration"] / NANOSECONDS,
    )
    try:
        return schema.model_validate_json(reply["message"]["content"]), usage
    except ValidationError:
        return None, usage


def ask_ollama(  # noqa: PLR0913 - the PoC compares two wordings of the instructions
    client: httpx.Client,
    model: str,
    sender: str,
    email: str,
    *,
    on_cpu: bool = False,
    instructions: str = INSTRUCTIONS,
) -> tuple[Draft | None, Usage]:
    """The booking fields of one email, as the model copies them."""
    return ask_model(
        client, model, instructions, f"From: {sender}\n\n{email}", Draft, on_cpu=on_cpu
    )


def read_booking(  # noqa: PLR0913 - the two readers are passed in so tests and the PoC choose them
    sender: str,
    body: str,
    received: date,
    master: MasterData,
    small: Reader,
    large: Reader | None = None,
) -> Outcome:
    text = clean(body)
    if UNCONFIRMED.search(text):
        return Outcome(None, Tier.PERSON, [UNCONFIRMED_REASON], [])
    form = parse_order_form(text)
    if form:
        booking, _ = to_booking(form, received, master)
        if booking:
            return Outcome(booking, Tier.PARSER, [], [])

    usage: list[Usage] = []
    failed: list[str] = []
    for tier, reader in ((Tier.SMALL, small), (Tier.LARGE, large)):
        if reader is None:
            continue
        draft, used = reader(sender, text)
        usage.append(used)
        if draft is None:
            failed = [NO_FIT]
            continue
        draft = from_known_sender(draft, sender, master)
        booking, failed = to_booking(draft, received, master)
        if booking:
            return Outcome(booking, tier, [], usage)
    return Outcome(None, Tier.PERSON, failed, usage)


def sender_customer(sender: str, master: MasterData) -> str | None:
    return master.senders.get(sender.rpartition("@")[2].casefold())


def from_known_sender(draft: Draft, sender: str, master: MasterData) -> Draft:
    """The customer comes from the sender's address when master data knows the domain."""
    customer = sender_customer(sender, master)
    return draft.model_copy(update={"customer": customer}) if customer else draft
