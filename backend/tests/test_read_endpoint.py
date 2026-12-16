from datetime import date
from functools import partial
from types import SimpleNamespace

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient

from app.bookings import Draft, Kind, TemperatureClass
from app.extraction import Usage
from app.main import create_app, small_reader

EMAIL = {
    "sender": "orders@bigskybakeries.example",
    "body": "Please send 6 pallets ambient from Wetherill Park to Blacktown on Monday. PO 4410",
    "received": "2026-12-11",
}


def fixed_reader(_sender: str, _text: str) -> tuple[Draft | None, Usage]:
    draft = Draft(
        kind=Kind.BOOKING,
        customer=None,
        pickup_suburb="Wetherill Park",
        delivery_suburb="Blacktown",
        delivery_day="Monday",
        pallets=6,
        temperature_class=TemperatureClass.AMBIENT,
        reference="PO 4410",
    )
    return draft, Usage(model="fixed", tokens_in=10, tokens_out=5, seconds=0.1)


def client() -> TestClient:
    app = create_app()
    app.dependency_overrides[small_reader] = lambda: fixed_reader
    return TestClient(app)


def test_a_good_email_becomes_a_booking() -> None:
    response = client().post("/bookings/read", json=EMAIL)

    assert response.status_code == 200
    reading = response.json()
    assert reading["settled_by"] == "small model"
    assert reading["booking"]["customer"] == "Big Sky Bakeries"
    assert reading["booking"]["delivery_date"] == date(2026, 12, 14).isoformat()
    assert reading["usage"][0]["tokens_in"] == 10


def test_the_same_email_twice_is_read_once() -> None:
    api = client()

    api.post("/bookings/read", json=EMAIL)
    second = api.post("/bookings/read", json=EMAIL).json()

    assert second == {"booking": None, "settled_by": "duplicate", "failed_checks": [], "usage": []}


def test_an_unconfirmed_detail_goes_to_a_person() -> None:
    email = EMAIL | {"body": "6 pallets ambient to Blacktown, date TBC."}

    reading = client().post("/bookings/read", json=email).json()

    assert reading["booking"] is None
    assert reading["settled_by"] == "person"
    assert reading["failed_checks"]


def test_the_real_reader_calls_ollama_with_the_configured_model() -> None:
    app = create_app()

    with TestClient(app):
        reader = small_reader(SimpleNamespace(app=app))  # type: ignore[arg-type]
        assert not app.state.ollama.is_closed

    assert isinstance(reader, partial)
    assert reader.args[1] == "qwen3:4b"
    assert app.state.ollama.is_closed


def silent_reader(_sender: str, _text: str) -> tuple[Draft | None, Usage]:
    raise httpx.ConnectError("connection refused")


def test_an_email_waits_for_a_person_when_the_model_server_is_down(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = create_app()
    app.dependency_overrides[small_reader] = lambda: silent_reader

    response = TestClient(app).post("/bookings/read", json=EMAIL)

    assert response.json() == {
        "booking": None,
        "settled_by": "person",
        "failed_checks": ["the model server did not answer"],
        "usage": [],
    }
    assert "did not answer" in caplog.text


def broken_reader(_sender: str, _text: str) -> tuple[Draft | None, Usage]:
    raise ValueError("the reader failed")


def test_an_email_that_failed_to_be_read_is_read_again_when_resent() -> None:
    app = create_app()
    app.dependency_overrides[small_reader] = lambda: broken_reader
    api = TestClient(app, raise_server_exceptions=False)

    assert api.post("/bookings/read", json=EMAIL).status_code == 500
    app.dependency_overrides[small_reader] = lambda: fixed_reader
    assert api.post("/bookings/read", json=EMAIL).json()["settled_by"] == "small model"


def refusing_reader(_sender: str, _text: str) -> tuple[Draft | None, Usage]:
    request = httpx.Request("POST", "http://ollama/api/chat")
    response = httpx.Response(503, request=request)
    raise httpx.HTTPStatusError("busy", request=request, response=response)


def test_a_model_server_error_status_is_named_for_the_person() -> None:
    app = create_app()
    app.dependency_overrides[small_reader] = lambda: refusing_reader

    reading = TestClient(app).post("/bookings/read", json=EMAIL).json()

    assert reading["failed_checks"] == ["the model server answered with status 503"]


@pytest.mark.parametrize("body", ["", "x" * 200_001])
def test_an_empty_or_oversized_body_is_refused(body: str) -> None:
    assert client().post("/bookings/read", json=EMAIL | {"body": body}).status_code == 422
