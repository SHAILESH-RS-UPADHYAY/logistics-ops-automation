import json
from datetime import date

import httpx2 as httpx
import pytest

from app.bookings import Customer, Draft, Kind, MasterData, TemperatureClass
from app.extraction import Reader, Tier, Usage, ask_ollama, parse_order_form, read_booking

FRIDAY = date(2026, 12, 11)
MASTER = MasterData(
    customers={
        "Big Sky Bakeries": Customer("Wetherill Park", frozenset({TemperatureClass.AMBIENT})),
    },
    suburbs=frozenset({"Wetherill Park", "Blacktown"}),
    largest_vehicle_pallets=22,
    senders={"bigsky.example": "Big Sky Bakeries"},
)
ORDER_FORM = """\
ORDER FORM
Customer: Big Sky Bakeries
Deliver to: Blacktown
Delivery date: 14/12/2026
Pallets: 6
Temp: Ambient
PO: BSB-1412
"""
FREE_TEXT = "Morning, usual Monday run to Blacktown please, 6 pallets. Ref BSB-1412. Cheers Tom"
GOOD = Draft(
    kind=Kind.BOOKING,
    customer="Big Sky Bakeries",
    pickup_suburb=None,
    delivery_suburb="Blacktown",
    delivery_day="Monday",
    pallets=6,
    temperature_class=None,
    reference="BSB-1412",
)


def reader(model: str, answer: Draft | None) -> tuple[list[str], Reader]:
    """A stand-in for a model call that records the emails it was given."""
    seen: list[str] = []

    def read(_sender: str, email: str) -> tuple[Draft | None, Usage]:
        seen.append(email)
        return answer, Usage(model, tokens_in=400, tokens_out=60, seconds=1.5)

    return seen, read


def test_the_order_form_is_read_without_a_model() -> None:
    form = parse_order_form(ORDER_FORM)

    assert form is not None
    assert (form.customer, form.delivery_suburb, form.pallets) == (
        "Big Sky Bakeries",
        "Blacktown",
        6,
    )
    assert form.temperature_class is TemperatureClass.AMBIENT
    assert form.reference == "BSB-1412"


def test_free_text_is_not_an_order_form() -> None:
    assert parse_order_form(FREE_TEXT) is None


def test_an_order_form_with_a_pallet_count_that_is_not_a_number_is_not_read() -> None:
    assert parse_order_form(ORDER_FORM.replace("Pallets: 6", "Pallets: six or so")) is None


def test_a_valid_order_form_never_reaches_a_model() -> None:
    seen, small = reader("small", GOOD)

    outcome = read_booking("orders@bigsky.example", ORDER_FORM, FRIDAY, MASTER, small)

    assert outcome.settled_by is Tier.PARSER
    assert outcome.usage == []
    assert seen == []


def test_free_text_is_settled_by_the_small_model_when_its_answer_passes_the_checks() -> None:
    _, small = reader("small", GOOD)
    seen_large, large = reader("large", GOOD)

    outcome = read_booking("tom@bigsky.example", FREE_TEXT, FRIDAY, MASTER, small, large)

    assert outcome.settled_by is Tier.SMALL
    assert outcome.booking is not None
    assert outcome.booking.delivery_date == date(2026, 12, 14)
    assert seen_large == []


def test_a_known_sender_sets_the_customer_whatever_the_model_read() -> None:
    _, small = reader("small", GOOD.model_copy(update={"customer": "bigsky"}))

    outcome = read_booking("Tom@BigSky.example", FREE_TEXT, FRIDAY, MASTER, small)

    assert outcome.booking is not None
    assert outcome.booking.customer == "Big Sky Bakeries"


def test_an_unknown_sender_keeps_the_customer_the_model_read() -> None:
    _, small = reader("small", GOOD)

    outcome = read_booking("tom.at.home@mail.example", FREE_TEXT, FRIDAY, MASTER, small)

    assert outcome.settled_by is Tier.SMALL


def test_an_answer_that_fails_a_check_goes_to_the_large_model_once() -> None:
    _, small = reader("small", GOOD.model_copy(update={"delivery_suburb": "Atlantis"}))
    seen_large, large = reader("large", GOOD)

    outcome = read_booking("tom@bigsky.example", FREE_TEXT, FRIDAY, MASTER, small, large)

    assert outcome.settled_by is Tier.LARGE
    assert [used.model for used in outcome.usage] == ["small", "large"]
    assert len(seen_large) == 1


def test_an_answer_that_does_not_fit_the_schema_goes_to_the_large_model() -> None:
    _, small = reader("small", None)
    _, large = reader("large", GOOD)

    outcome = read_booking("tom@bigsky.example", FREE_TEXT, FRIDAY, MASTER, small, large)

    assert outcome.settled_by is Tier.LARGE


def test_what_neither_model_settles_goes_to_a_person_with_the_failed_checks() -> None:
    wrong = GOOD.model_copy(update={"pallets": None})
    _, small = reader("small", wrong)
    _, large = reader("large", wrong)

    outcome = read_booking("tom@bigsky.example", FREE_TEXT, FRIDAY, MASTER, small, large)

    assert outcome.booking is None
    assert outcome.settled_by is Tier.PERSON
    assert outcome.failed_checks == ["pallet count is missing or more than one vehicle carries"]


def test_with_no_large_model_a_failed_answer_goes_straight_to_a_person() -> None:
    _, small = reader("small", None)

    outcome = read_booking("tom@bigsky.example", FREE_TEXT, FRIDAY, MASTER, small)

    assert outcome.settled_by is Tier.PERSON
    assert outcome.failed_checks == ["the model's answer did not fit the schema"]


def test_a_form_that_fails_a_check_is_given_to_the_model() -> None:
    seen, small = reader("small", GOOD)

    outcome = read_booking(
        "orders@bigsky.example",
        ORDER_FORM.replace("Blacktown", "Atlantis"),
        FRIDAY,
        MASTER,
        small,
    )

    assert outcome.settled_by is Tier.SMALL
    assert len(seen) == 1


def ollama(content: str) -> httpx.Client:
    """A client whose server answers every chat call with the given message content."""

    def answer(request: httpx.Request) -> httpx.Response:
        sent = json.loads(request.content)
        assert sent["format"]["properties"].keys() == Draft.model_fields.keys()
        assert sent["think"] is False
        return httpx.Response(
            200,
            json={
                "message": {"role": "assistant", "content": content},
                "prompt_eval_count": 412,
                "eval_count": 58,
                "total_duration": 2_500_000_000,
            },
        )

    return httpx.Client(transport=httpx.MockTransport(answer), base_url="http://ollama.test")


def test_an_ollama_answer_comes_back_as_a_draft_with_its_token_counts() -> None:
    answer, usage = ask_ollama(
        ollama(GOOD.model_dump_json()), "qwen3:4b", "tom@x.example", FREE_TEXT
    )

    assert answer == GOOD
    assert usage == Usage("qwen3:4b", tokens_in=412, tokens_out=58, seconds=2.5)


def test_a_cpu_run_asks_ollama_to_keep_every_layer_off_the_gpu() -> None:
    sent: list[dict[str, object]] = []

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content)["options"])
        return httpx.Response(500)

    client = httpx.Client(transport=httpx.MockTransport(answer), base_url="http://ollama.test")
    with pytest.raises(httpx.HTTPStatusError):
        ask_ollama(client, "qwen3:4b", "tom@x.example", FREE_TEXT, on_cpu=True)

    assert sent == [{"temperature": 0, "num_predict": 400, "num_gpu": 0}]


def test_an_ollama_answer_that_breaks_the_schema_is_counted_and_dropped() -> None:
    answer, usage = ask_ollama(
        ollama('{"pallets": "lots"}'), "qwen3:4b", "tom@x.example", FREE_TEXT
    )

    assert answer is None
    assert usage.tokens_out == 58


def test_a_server_error_is_raised_to_the_caller() -> None:
    failing = httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(500)), base_url="http://ollama.test"
    )

    with pytest.raises(httpx.HTTPStatusError):
        ask_ollama(failing, "qwen3:4b", "tom@x.example", FREE_TEXT)


def test_an_email_that_says_a_detail_is_to_be_confirmed_never_reaches_a_model() -> None:
    seen, small = reader("small", GOOD)

    outcome = read_booking(
        "tom@bigsky.example", f"{FREE_TEXT}\nDate TBC, will confirm Monday.", FRIDAY, MASTER, small
    )

    assert seen == []
    assert outcome.settled_by is Tier.PERSON
    assert outcome.failed_checks == ["the email says a detail is still to be confirmed"]


def test_a_cancellation_in_the_order_form_layout_goes_to_the_model() -> None:
    assert parse_order_form("Please cancel this order.\n" + ORDER_FORM) is None


@pytest.mark.parametrize(
    "opening", ["REVISED ORDER", "We no longer need the Monday run.", "Send this instead."]
)
def test_a_revision_in_the_order_form_layout_goes_to_the_model(opening: str) -> None:
    assert parse_order_form(opening + "\n" + ORDER_FORM) is None
