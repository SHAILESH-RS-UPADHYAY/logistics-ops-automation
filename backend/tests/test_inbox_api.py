import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import daily
from app.bookings import Draft, Kind, TemperatureClass
from app.extraction import Usage
from app.inbox import Readers
from app.main import create_app, desk_readers

USED = Usage(model="fixed", tokens_in=100, tokens_out=20, seconds=0.5)
DRAFT = Draft(
    kind=Kind.BOOKING,
    customer=None,
    pickup_suburb=None,
    delivery_suburb="Laverton North",
    delivery_day="Friday",
    pallets=9,
    temperature_class=TemperatureClass.CHILLED,
    reference="SDC-1",
)
BOOKING = {
    "sender": "maria@southerndairy.example",
    "body": "9 plts chiller to Laverton North Friday PO SDC-1",
    "received": "2026-12-17T08:00:00+11:00",
    "subject": "Friday",
    "message_id": "m1",
}
CHASER = {
    "sender": "maria@southerndairy.example",
    "body": "Any ETA on yesterday's load?",
    "received": "2026-12-17T09:00:00+11:00",
}


def api() -> TestClient:
    app = create_app()
    app.dependency_overrides[desk_readers] = lambda: Readers(
        draft=lambda _sender, _text: (DRAFT, USED), label=None
    )
    return TestClient(app)


def test_a_run_books_files_and_the_screen_routes_show_it() -> None:
    client = api()

    summary = client.post("/inbox/run", json={"emails": [BOOKING, CHASER]}).json()

    assert (summary["created"], summary["filed"], summary["rules_only"]) == (1, 1, 1)
    labels = client.get("/inbox/labels", params={"day": "2026-12-17"}).json()
    assert [row["label"] for row in labels] == ["local", "tracking_eta"]
    [entry] = client.get("/review/today", params={"day": "2026-12-17"}).json()
    assert (entry["pickup_state"], entry["delivery_state"], entry["service_type"]) == (
        "VIC",
        "VIC",
        "local",
    )
    assert json.loads(entry["field_sources"])["pickup_suburb"] == "lane"


def test_approve_and_reject_answer_409_when_the_state_is_wrong() -> None:
    client = api()
    client.post("/inbox/run", json={"emails": [BOOKING]})

    assert client.post("/bookings/1/approve").json() == {"id": 1, "status": "approved"}
    assert client.post("/bookings/1/approve").status_code == 409
    assert client.post("/bookings/1/reject").json() == {"id": 1, "status": "rejected"}
    assert client.post("/bookings/1/reject").status_code == 409
    [item] = client.get("/review/manual").json()
    assert item["reason"] == "rejected by manager"


def test_a_day_is_read_from_the_mailbox_folder(tmp_path: Path) -> None:
    folder = tmp_path / "inbox" / "2026-12-17"
    folder.mkdir(parents=True)
    (folder / "m1.json").write_text(json.dumps(BOOKING))
    client = api()

    assert client.get("/inbox/days").json()["days"] == ["2026-12-17"]
    assert client.post("/inbox/run", json={"date": "2026-12-17"}).json()["created"] == 1
    assert client.post("/inbox/run", json={"date": "2026-12-17"}).json()["duplicates"] == 1


def test_a_second_run_while_one_is_going_is_refused() -> None:
    app = create_app()
    app.dependency_overrides[desk_readers] = lambda: Readers(draft=None, label=None)
    app.state.run_lock.acquire()

    assert TestClient(app).post("/inbox/run", json={"emails": []}).status_code == 409


def test_the_real_readers_use_the_configured_model() -> None:
    app = create_app()

    with TestClient(app):
        readers = desk_readers(type("R", (), {"app": app})())

    assert readers.draft is not None
    assert readers.label is not None


def test_the_command_line_runs_a_day_without_a_model(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "inbox" / "2026-12-17"
    folder.mkdir(parents=True)
    (folder / "m2.json").write_text(json.dumps(CHASER))

    assert daily.main(["--date", "2026-12-17", "--no-model"]) == 0
    assert json.loads(capsys.readouterr().out)["by_label"] == {"tracking_eta": 1}
