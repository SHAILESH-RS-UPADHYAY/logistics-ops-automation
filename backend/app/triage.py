"""Decides what an email is before anything is read out of it.

Most of a booking desk's mail is not a new booking: replies on old threads, ETA chasers, slot
requests, missing pallets. Plain rules label what the wording settles; the small model is asked
only when no rule fires or two rules disagree, and an answer it is not sure of goes to a person.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from pydantic import BaseModel, Field

from app.extraction import Usage

# Below this the model's label is kept for the person but the email is not acted on.
SURE_ENOUGH = 0.6
# A reply this short carries no new load; longer ones may.
SHORT_REPLY_WORDS = 30


class Label(StrEnum):
    NEW_BOOKING = "new_booking"
    BOOKING_CHANGE = "booking_change"
    CANCELLATION = "cancellation"
    INQUIRY = "inquiry"
    TRACKING_ETA = "tracking_eta"
    TIME_SLOT = "time_slot"
    WAREHOUSE = "warehouse"
    CONFIRMATION = "confirmation_or_old_thread"
    OTHER = "other"


class Team(StrEnum):
    BOOKING = "booking team"
    CUSTOMER_SERVICE = "customer service"
    WAREHOUSE = "warehouse team"
    LINEHAUL = "linehaul team"
    MANUAL_REVIEW = "manual review"


TEAM = {
    Label.NEW_BOOKING: Team.BOOKING,
    Label.BOOKING_CHANGE: Team.BOOKING,
    Label.CANCELLATION: Team.BOOKING,
    Label.CONFIRMATION: Team.BOOKING,
    Label.INQUIRY: Team.CUSTOMER_SERVICE,
    Label.TRACKING_ETA: Team.CUSTOMER_SERVICE,
    Label.TIME_SLOT: Team.CUSTOMER_SERVICE,
    Label.WAREHOUSE: Team.WAREHOUSE,
    Label.OTHER: Team.CUSTOMER_SERVICE,
}

# "9 plts" in a sentence, or "Pallets: 9" on an order form.
PALLETS = r"\b\d{1,3}\s*(?:x\s*)?(?:pallets?|plts?|pals?|pllts?|skids?)\b|^pallets?\s*:\s*\d+"

# The wording that settles each label. A new booking is any pallet count, so it gives way to
# every other signal: "cancel the 6 pallets" is a cancellation.
_SIGNALS = {
    Label.CANCELLATION: r"\bcancel\w*|\bno longer (?:need|required)|\bcall (?:it|that) off\b",
    Label.WAREHOUSE: (
        r"\bmissing (?:pallets?|cartons?|stock)|\bpallets? (?:missing|short)|\bshort (?:by|on|"
        r"delivered|shipped)\b|\bdamaged\b|\bstock ?take|\bstock (?:on hand|levels?|count|report)"
        r"|\bwrong (?:product|items?|pallets?)|\bwarehouse team\b"
    ),
    Label.TRACKING_ETA: (
        r"\bwhere(?:'s| is| are) (?:my|our|the)\b|\beta\b|\btracking\b|\bstatus (?:of|on)\b"
        r"|\bhas (?:it|the \w+) (?:left|arrived)|\bwhen will (?:it|the \w+|our \w+) (?:arrive|get)"
        r"|\b(?:still )?(?:not|hasn'?t) (?:arrived|turned up|been delivered)"
    ),
    Label.TIME_SLOT: (
        r"\btime ?slots?\b|\bdelivery (?:window|slot)|\bbooking (?:window|slot)|\bdock (?:slot|"
        r"booking|time)|\bbook (?:in )?a slot\b"
    ),
    Label.BOOKING_CHANGE: (
        r"\b(?:change|amend\w*|reschedul\w*|push (?:it |this )?back|bring (?:it |this )?forward"
        r"|instead|revised?|correction)\b|\bmove (?:it|this|that|the \w+) to\b"
        r"|\bmake (?:it|that) \d+|\bextra \d+ (?:pallets|plts)"
    ),
    Label.NEW_BOOKING: PALLETS,
    Label.INQUIRY: (
        r"\bquote\b|\brates?\b|\bpric(?:e|es|ing)\b|\bhow much\b|\bdo you (?:do|go|service|cover"
        r"|have|offer)\b|\bcapacity\b|\bdangerous goods\b|\bopen an account\b"
    ),
}
_CONFIRMATION = (
    r"\b(?:confirm(?:ed|ing)?|received|noted|got it|all good|sounds good|perfect|thanks?"
    r"|thank you|cheers|appreciated|no worries|acknowledged|see you then)\b"
)
_NOISE = (
    r"\bunsubscribe\b|\bnewsletter\b|\bwebinar\b|\bout of (?:the )?office\b"
    r"|\bauto(?:matic)?[- ]?reply\b|\bsurvey\b"
)

TRIAGE_INSTRUCTIONS = """\
You sort the inbox of a refrigerated transport company's booking desk. Give the one label that \
fits the email and how sure you are, from 0 to 1.
new_booking: asks for a new pickup or delivery.
booking_change: changes the date, pallets, place or details of a booking already made.
cancellation: cancels a booking already made.
inquiry: asks about prices, quotes, services or capacity.
tracking_eta: asks where a load is or when it will arrive.
time_slot: asks for or changes a delivery or dock time slot.
warehouse: missing, short or damaged pallets, stock levels, stocktakes.
confirmation_or_old_thread: a thank you, a confirmation or a reply with nothing new to do.
other: newsletters, out-of-office replies and anything else."""


class Guess(BaseModel):
    label: Label
    confidence: float = Field(ge=0, le=1)


# Takes the email as the model should see it; returns the guess (None if unusable) and usage.
Asker = Callable[[str], tuple[Guess | None, Usage]]


@dataclass(frozen=True)
class Triage:
    label: Label
    team: Team
    reason: str
    usage: Usage | None


def triage(subject: str, text: str, *, in_thread: bool, ask: Asker | None) -> Triage:
    is_reply = in_thread or subject.casefold().startswith("re:")
    # A reply's subject is the old email's subject; only its body says what the reply asks.
    words = (text if is_reply else f"{subject}\n{text}").casefold()
    found = {
        label: match[0]
        for label, pattern in _SIGNALS.items()
        if (match := re.search(pattern, words, re.MULTILINE))
    }
    if len(found) > 1:
        found.pop(Label.NEW_BOOKING, None)
    short = len(text.split()) <= SHORT_REPLY_WORDS
    # A pallet count on a booking thread may be a change or a new load; the rules cannot tell.
    trusted = not (in_thread and list(found) == [Label.NEW_BOOKING])
    if len(found) == 1 and trusted:
        label, word = next(iter(found.items()))
        return _settled(label, f'rule: "{word}"')
    if not found:
        if noise := re.search(_NOISE, words):
            return _settled(Label.OTHER, f'rule: "{noise[0]}"')
        thanks = re.search(_CONFIRMATION, words)
        if short and (thanks or is_reply):
            return _settled(Label.CONFIRMATION, f'rule: "{thanks[0] if thanks else "short reply"}"')
    return _ask(subject, text, ask)


def _settled(label: Label, reason: str) -> Triage:
    return Triage(label, TEAM[label], reason, None)


def _ask(subject: str, text: str, ask: Asker | None) -> Triage:
    if ask is None:
        return Triage(Label.OTHER, Team.MANUAL_REVIEW, "no rule fits and no model to ask", None)
    guess, usage = ask(f"Subject: {subject}\n\n{text}")
    if guess is None:
        return Triage(Label.OTHER, Team.MANUAL_REVIEW, "the model's label did not fit", usage)
    if guess.confidence < SURE_ENOUGH:
        reason = f"small model was not sure ({guess.confidence:.2f})"
        return Triage(guess.label, Team.MANUAL_REVIEW, reason, usage)
    return Triage(guess.label, TEAM[guess.label], f"small model ({guess.confidence:.2f})", usage)
