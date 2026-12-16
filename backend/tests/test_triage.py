import pytest

from app.extraction import Usage
from app.triage import Guess, Label, Team, triage

USED = Usage(model="fixed", tokens_in=50, tokens_out=8, seconds=0.2)


def no_model(_text: str) -> tuple[Guess | None, Usage]:
    raise AssertionError("the rules should have settled this email")


@pytest.mark.parametrize(
    ("subject", "text", "label"),
    [
        ("Friday", "9 plts chiller to Dandenong Friday", Label.NEW_BOOKING),
        (
            "",
            "Please book 14 pallets frozen from Wetherill Park on Monday. PO 77120",
            Label.NEW_BOOKING,
        ),
        (
            "Re: PO 4410",
            "Please cancel the 6 pallets for Monday, the order fell through.",
            Label.CANCELLATION,
        ),
        ("Re: Friday", "Can we move this to Thursday instead?", Label.BOOKING_CHANGE),
        ("Re: Friday", "Make that 12 pallets please", Label.BOOKING_CHANGE),
        ("Where is it", "Where is our delivery for Penrith? It was due at 10.", Label.TRACKING_ETA),
        ("", "Can you give me an ETA on the Hemmant load", Label.TRACKING_ETA),
        ("Dock", "We need a delivery window between 6 and 8 at our DC tomorrow", Label.TIME_SLOT),
        (
            "Short delivery",
            "We are 2 pallets short on yesterday's delivery, missing pallets",
            Label.WAREHOUSE,
        ),
        ("Stock", "Please send the stock on hand report for our frozen lines", Label.WAREHOUSE),
        ("Rates", "Could you send a quote for weekly runs to Perth?", Label.INQUIRY),
        ("Re: PO 4410", "Thanks, confirmed.", Label.CONFIRMATION),
        ("Re: Monday run", "All good, see you then", Label.CONFIRMATION),
        ("December newsletter", "Our latest news. Click here to unsubscribe.", Label.OTHER),
    ],
)
def test_the_rules_label_clear_emails_without_a_model(
    subject: str, text: str, label: Label
) -> None:
    result = triage(subject, text, in_thread=subject.startswith("Re:"), ask=no_model)

    assert result.label is label
    assert result.usage is None
    assert result.reason.startswith("rule")


def test_each_label_goes_to_its_team() -> None:
    assert triage("", "missing pallets", in_thread=False, ask=no_model).team is Team.WAREHOUSE
    assert (
        triage("", "what is the ETA", in_thread=False, ask=no_model).team is Team.CUSTOMER_SERVICE
    )
    assert triage("", "6 plts Friday", in_thread=False, ask=no_model).team is Team.BOOKING


def guessing(label: Label, confidence: float) -> object:
    def ask(_text: str) -> tuple[Guess | None, Usage]:
        return Guess(label=label, confidence=confidence), USED

    return ask


def test_an_email_the_rules_cannot_place_goes_to_the_model() -> None:
    result = triage(
        "Question",
        "Hi Sam, are your trucks fitted with tail lifts?",
        in_thread=False,
        ask=guessing(Label.INQUIRY, 0.9),  # type: ignore[arg-type]
    )

    assert (result.label, result.team) == (Label.INQUIRY, Team.CUSTOMER_SERVICE)
    assert result.usage == USED


def test_two_different_signals_are_settled_by_the_model() -> None:
    result = triage(
        "",
        "Cancel Friday's run and give me the ETA for today's",
        in_thread=False,
        ask=guessing(Label.CANCELLATION, 0.8),  # type: ignore[arg-type]
    )

    assert result.label is Label.CANCELLATION
    assert result.reason.startswith("small model")


def test_a_new_load_on_an_old_booking_thread_is_not_trusted_to_the_rules() -> None:
    result = triage(
        "Re: Monday run",
        "Same again next Tuesday, 6 plts",
        in_thread=True,
        ask=guessing(Label.NEW_BOOKING, 0.9),  # type: ignore[arg-type]
    )

    assert result.label is Label.NEW_BOOKING
    assert result.usage == USED


def test_a_model_that_is_not_sure_sends_the_email_to_manual_review() -> None:
    result = triage(
        "",
        "hello",
        in_thread=False,
        ask=guessing(Label.INQUIRY, 0.4),  # type: ignore[arg-type]
    )

    assert result.label is Label.INQUIRY
    assert result.team is Team.MANUAL_REVIEW
    assert "not sure" in result.reason


def test_an_answer_that_breaks_the_schema_sends_the_email_to_manual_review() -> None:
    def broken(_text: str) -> tuple[Guess | None, Usage]:
        return None, USED

    result = triage("", "hello", in_thread=False, ask=broken)

    assert (result.label, result.team) == (Label.OTHER, Team.MANUAL_REVIEW)
    assert result.usage == USED


def test_with_no_model_an_unclear_email_goes_to_manual_review() -> None:
    result = triage("", "hello", in_thread=False, ask=None)

    assert result.team is Team.MANUAL_REVIEW
    assert result.usage is None
