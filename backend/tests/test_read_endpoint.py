from datetime import date
from functools import partial
from types import SimpleNamespace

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
    request = SimpleNamespace(app=create_app())

    reader = small_reader(request)  # type: ignore[arg-type]

    assert isinstance(reader, partial)
    assert reader.args[1] == "qwen3:4b"
