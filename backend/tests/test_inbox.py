import json
import sqlite3
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx2 as httpx
import pytest

from app import inbox, store
from app.bookings import Draft, Kind, TemperatureClass
from app.extraction import Reader, Usage
from app.inbox import Readers, approve, process, read_day, reject, run_inbox
from app.intake import Email
from app.triage import Guess, Label

USED = Usage(model="fixed", tokens_in=100, tokens_out=20, seconds=0.5)


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    connection = store.connect(tmp_path / "ops.db")
    yield connection
    connection.close()


def draft(**fields: object) -> Draft:
    empty: dict[str, object] = {
        "kind": Kind.BOOKING,
        "customer": None,
        "pickup_suburb": None,
        "delivery_suburb": None,
        "delivery_day": None,
        "pallets": None,
        "temperature_class": None,
        "reference": None,
    }
    return Draft.model_validate(empty | fields)


def reader_for(answers: dict[str, Draft]) -> Reader:
    """A stand-in model that answers by a phrase it finds in the email."""

    def read(_sender: str, text: str) -> tuple[Draft | None, Usage]:
        for phrase, answer in answers.items():
            if phrase in text:
                return answer, USED
        return None, USED

    return read


def email(body: str, when: str = "2026-12-17T08:00:00+11:00", **headers: str) -> Email:
    fields = {"sender": "maria@southerndairy.example", "body": body, "received": when}
    return Email.model_validate(fields | headers)


SHORT = "9 plts chiller to Laverton North Friday PO SDC-1"
SHORT_DRAFT = draft(
    delivery_suburb="Laverton North",
    delivery_day="Friday",
    pallets=9,
    temperature_class=TemperatureClass.CHILLED,
    reference="SDC-1",
)
READERS = Readers(draft=reader_for({"9 plts": SHORT_DRAFT}), label=None)


def booking_row(conn: sqlite3.Connection, booking_id: int) -> sqlite3.Row:
    row: sqlite3.Row | None = conn.execute(
        "select * from bookings where id = ?", (booking_id,)
    ).fetchone()
    assert row is not None
    return row


def email_row(conn: sqlite3.Connection, message_id: str) -> sqlite3.Row:
    row: sqlite3.Row | None = conn.execute(
        "select * from emails where message_id = ?", (message_id,)
    ).fetchone()
    assert row is not None
    return row


def book(conn: sqlite3.Connection) -> int:
    outcome = process(conn, email(SHORT, message_id="m1"), store.load_master(conn), READERS)
    assert outcome.booking_id is not None
    return outcome.booking_id


def test_a_short_email_goes_into_the_tms_as_pending_with_each_fields_source(
    conn: sqlite3.Connection,
) -> None:
    booking_id = book(conn)

    row = booking_row(conn, booking_id)
    assert (row["pickup_suburb"], row["service_type"], row["status"]) == (
        "Dandenong South",
        "local",
        "pending",
    )
    assert json.loads(row["field_sources"])["pickup_suburb"] == "lane"
    tms = conn.execute("select status from tms_bookings where booking_id = ?", (booking_id,))
    assert tms.fetchone()["status"] == "pending"
    saved = email_row(conn, "m1")
    assert (saved["label"], saved["team"], saved["status"]) == ("local", "booking team", "booked")


def test_the_same_email_twice_makes_one_booking(conn: sqlite3.Connection) -> None:
    master = store.load_master(conn)
    process(conn, email(SHORT, message_id="m1"), master, READERS)

    again = process(conn, email(SHORT, message_id="m1-resent"), master, READERS)

    assert again.status == "duplicate"
    assert conn.execute("select count(*) from bookings").fetchone()[0] == 1


def test_a_resend_with_a_new_wording_but_the_same_order_is_not_booked_twice(
    conn: sqlite3.Connection,
) -> None:
    book(conn)
    resend = email("Resending: 9 plts chiller to Laverton North Friday PO SDC-1 thanks")

    outcome = process(conn, resend, store.load_master(conn), READERS)

    assert outcome.status == "duplicate"
    assert "same customer, reference and date" in outcome.reason


def test_a_stale_resend_of_a_moved_order_goes_to_a_person(conn: sqlite3.Connection) -> None:
    booking_id = book(conn)
    conn.execute("update bookings set delivery_date = '2026-12-14' where id = ?", (booking_id,))

    outcome = process(conn, email(f"Resending: {SHORT}"), store.load_master(conn), READERS)

    assert (outcome.status, outcome.reason) == (
        "review",
        "an open booking already has order SDC-1, for 2026-12-14",
    )
    assert conn.execute("select count(*) from bookings").fetchone()[0] == 1


def test_an_incomplete_booking_never_touches_the_tms(conn: sqlite3.Connection) -> None:
    readers = Readers(draft=reader_for({"9 plts": draft(pallets=9)}), label=None)

    outcome = process(
        conn, email("9 plts chiller sometime", message_id="m2"), store.load_master(conn), readers
    )

    assert outcome.status == "review"
    assert "delivery date is missing" in outcome.reason
    assert conn.execute("select count(*) from tms_bookings").fetchone()[0] == 0
    assert email_row(conn, "m2")["team"] == "manual review"


def test_a_date_still_to_be_confirmed_goes_to_review_without_a_model(
    conn: sqlite3.Connection,
) -> None:
    readers = Readers(draft=None, label=None)

    outcome = process(
        conn, email("9 plts to Laverton North, date TBC"), store.load_master(conn), readers
    )

    assert (outcome.status, outcome.usage) == ("review", [])


def test_several_bookings_in_one_email_go_to_review(conn: sqlite3.Connection) -> None:
    readers = Readers(draft=reader_for({"plts": draft(kind=Kind.SEVERAL)}), label=None)

    outcome = process(
        conn, email("6 plts Friday and 4 plts Monday"), store.load_master(conn), readers
    )

    assert outcome.reason == "two or more bookings in one email"


def test_a_reply_on_the_thread_changes_that_booking_and_keeps_old_and_new(
    conn: sqlite3.Connection,
) -> None:
    booking_id = book(conn)
    readers = Readers(draft=reader_for({"12": draft(kind=Kind.CHANGE, pallets=12)}), label=None)
    change = email(
        "Make that 12 pallets please",
        "2026-12-17T10:00:00+11:00",
        subject="Re: Friday",
        message_id="m3",
        in_reply_to="m1",
    )

    outcome = process(conn, change, store.load_master(conn), readers)

    assert (outcome.status, outcome.booking_id) == ("updated", booking_id)
    row = booking_row(conn, booking_id)
    assert (row["pallets"], row["version"], row["status"]) == (12, 2, "pending")
    assert conn.execute("select count(*) from bookings").fetchone()[0] == 1
    log = conn.execute("select old, new from audit_log where what = 'updated'").fetchone()
    assert (json.loads(log["old"]), json.loads(log["new"])) == ({"pallets": 9}, {"pallets": 12})


def test_a_change_with_only_the_order_number_finds_the_booking(conn: sqlite3.Connection) -> None:
    booking_id = book(conn)
    readers = Readers(
        draft=reader_for(
            {"SDC-1": draft(kind=Kind.CHANGE, delivery_day="Saturday", reference="SDC-1")}
        ),
        label=None,
    )

    outcome = process(
        conn, email("PO SDC-1 can we move it to Saturday instead"), store.load_master(conn), readers
    )

    assert (outcome.status, outcome.booking_id) == ("updated", booking_id)
    assert booking_row(conn, booking_id)["delivery_date"] == "2026-12-19"


def test_a_change_that_matches_nothing_goes_to_review(conn: sqlite3.Connection) -> None:
    readers = Readers(
        draft=reader_for({"PO": draft(kind=Kind.CHANGE, reference="ZZ-9")}), label=None
    )

    outcome = process(
        conn, email("PO ZZ-9 move it to Monday instead"), store.load_master(conn), readers
    )

    assert (outcome.status, outcome.reason) == (
        "review",
        "could not match to one booking (0 found)",
    )


def test_a_change_that_changes_nothing_is_filed(conn: sqlite3.Connection) -> None:
    book(conn)
    readers = Readers(draft=reader_for({"Re": draft(kind=Kind.CHANGE, pallets=9)}), label=None)

    outcome = process(
        conn,
        email("Re confirm the change, 9 pallets", in_reply_to="m1"),
        store.load_master(conn),
        readers,
    )

    assert (outcome.status, outcome.reason) == ("filed", "no field changed")


def test_a_change_to_more_than_a_trailer_holds_goes_to_review(conn: sqlite3.Connection) -> None:
    book(conn)
    readers = Readers(draft=reader_for({"30": draft(kind=Kind.CHANGE, pallets=30)}), label=None)

    outcome = process(
        conn, email("Make that 30 pallets", in_reply_to="m1"), store.load_master(conn), readers
    )

    assert outcome.status == "review"
    assert outcome.reason == "the new pallets value does not pass the checks: 30"


def test_a_cancellation_on_the_thread_cancels_without_a_model(conn: sqlite3.Connection) -> None:
    booking_id = book(conn)

    outcome = process(
        conn,
        email("Please cancel this one, sorry", subject="Re: Friday", in_reply_to="m1"),
        store.load_master(conn),
        Readers(draft=None, label=None),
    )

    assert (outcome.status, outcome.usage) == ("cancelled", [])
    assert booking_row(conn, booking_id)["status"] == "cancelled"
    tms = conn.execute("select status from tms_bookings where booking_id = ?", (booking_id,))
    assert tms.fetchone()["status"] == "cancelled"


def test_an_eta_chaser_about_a_linehaul_booking_goes_to_the_linehaul_team(
    conn: sqlite3.Connection,
) -> None:
    interstate = draft(
        delivery_suburb="Botany", delivery_day="Friday", pallets=20, reference="SDC-7"
    )
    readers = Readers(draft=reader_for({"Botany": interstate}), label=None)
    process(
        conn, email("20 plts to Botany Friday", message_id="m7"), store.load_master(conn), readers
    )

    outcome = process(
        conn,
        email("What's the ETA on this one?", in_reply_to="m7"),
        store.load_master(conn),
        readers,
    )

    assert (outcome.label, outcome.team) == ("tracking_eta", "linehaul team")


def test_a_model_server_that_is_down_sends_the_email_to_review(conn: sqlite3.Connection) -> None:
    def down(_sender: str, _text: str) -> tuple[Draft | None, Usage]:
        raise httpx.ConnectError("refused")

    outcome = process(conn, email(SHORT), store.load_master(conn), Readers(draft=down, label=None))

    assert (outcome.status, outcome.reason) == ("review", "the model server did not answer")


def test_the_model_labels_what_the_rules_cannot(conn: sqlite3.Connection) -> None:
    def label(_text: str) -> tuple[Guess | None, Usage]:
        return Guess(label=Label.INQUIRY, confidence=0.9), USED

    outcome = process(
        conn,
        email("Are your trucks fitted with tail lifts?"),
        store.load_master(conn),
        Readers(None, label),
    )

    assert (outcome.status, outcome.label, outcome.usage) == ("filed", "inquiry", [USED])


def test_the_manager_approves_one_and_rejects_another(conn: sqlite3.Connection) -> None:
    kept = book(conn)
    rejected = process(
        conn,
        email("9 plts chiller to Laverton North Friday PO SDC-2", message_id="m9"),
        store.load_master(conn),
        Readers(
            draft=reader_for({"9 plts": SHORT_DRAFT.model_copy(update={"reference": "SDC-2"})}),
            label=None,
        ),
    ).booking_id
    assert rejected is not None

    assert approve(conn, kept)
    assert reject(conn, rejected)
    assert not approve(conn, rejected)

    assert booking_row(conn, kept)["status"] == "approved"
    assert conn.execute("select count(*) from tms_bookings").fetchone()[0] == 1
    saved = email_row(conn, "m9")
    assert (saved["status"], saved["reason"]) == ("review", "rejected by manager")
    whats = [row["what"] for row in conn.execute("select what from audit_log order by id")]
    assert whats == ["created", "created", "approved", "rejected"]


def test_a_run_reads_oldest_first_and_a_rerun_changes_nothing(conn: sqlite3.Connection) -> None:
    readers = Readers(
        draft=reader_for({"9 plts": SHORT_DRAFT, "12": draft(kind=Kind.CHANGE, pallets=12)}),
        label=None,
    )
    later = email(
        "Make that 12 pallets", "2026-12-17T11:00:00+11:00", in_reply_to="m1", message_id="m2"
    )
    first = email(SHORT, "2026-12-17T08:00:00+11:00", message_id="m1")

    summary = run_inbox(conn, [later, first], readers)
    again = run_inbox(conn, [later, first], readers)

    assert (summary.created, summary.updated, summary.duplicates) == (1, 1, 0)
    assert summary.by_label == {"local": 1, "booking_change": 1}
    assert summary.model_calls == 2
    assert (again.created, again.updated, again.duplicates) == (0, 0, 2)
    assert booking_row(conn, 1)["version"] == 2


def test_a_day_is_read_from_its_folder(tmp_path: Path) -> None:
    folder = tmp_path / "2026-12-17"
    folder.mkdir()
    (folder / "a.json").write_text(json.dumps(email(SHORT).model_dump(mode="json")))

    emails = read_day(tmp_path, datetime(2026, 12, 17).date())  # noqa: DTZ001 - a calendar day

    assert [e.body for e in emails] == [SHORT]
    assert read_day(tmp_path, datetime(2026, 12, 18).date()) == []  # noqa: DTZ001


def test_a_change_ignores_values_the_model_filled_in_but_the_email_never_says(
    conn: sqlite3.Connection,
) -> None:
    booking_id = book(conn)
    invented = draft(
        kind=Kind.CHANGE,
        pallets=12,
        temperature_class=TemperatureClass.AMBIENT,
        delivery_suburb="Botany",
        delivery_day="Monday",
    )
    readers = Readers(draft=reader_for({"12": invented}), label=None)

    outcome = process(
        conn,
        email("Make that 12 pallets please", in_reply_to="m1"),
        store.load_master(conn),
        readers,
    )

    assert outcome.status == "updated"
    row = booking_row(conn, booking_id)
    assert (row["pallets"], row["temperature_class"], row["delivery_suburb"]) == (
        12,
        "chilled",
        "Laverton North",
    )


def test_a_model_outage_while_labelling_sends_the_email_to_review(conn: sqlite3.Connection) -> None:
    def down(_text: str) -> tuple[Guess | None, Usage]:
        raise httpx.ConnectError("refused")

    outcome = process(
        conn,
        email("Are your trucks fitted with tail lifts?"),
        store.load_master(conn),
        Readers(None, down),
    )

    assert (outcome.status, outcome.reason) == ("review", "the model server did not answer")


def test_an_unknown_sender_cannot_cancel_a_booking_by_quoting_its_po(
    conn: sqlite3.Connection,
) -> None:
    booking_id = book(conn)
    stranger = email("Please cancel PO SDC-1").model_copy(update={"sender": "someone@mail.example"})

    outcome = process(
        conn,
        stranger,
        store.load_master(conn),
        Readers(
            draft=reader_for({"PO": draft(kind=Kind.CANCELLATION, reference="SDC-1")}), label=None
        ),
    )

    assert outcome.status == "review"
    assert booking_row(conn, booking_id)["status"] == "pending"


def test_the_same_standing_order_on_another_day_is_read_again(conn: sqlite3.Connection) -> None:
    readers = Readers(
        draft=reader_for({"9 plts": SHORT_DRAFT.model_copy(update={"reference": None})}), label=None
    )
    master = store.load_master(conn)
    process(conn, email("9 plts chiller to Laverton North Friday"), master, readers)

    next_week = process(
        conn,
        email("9 plts chiller to Laverton North Friday", "2026-12-24T08:00:00+11:00"),
        master,
        readers,
    )

    assert next_week.status == "booked"


def test_a_change_that_makes_pickup_and_delivery_the_same_goes_to_review(
    conn: sqlite3.Connection,
) -> None:
    book(conn)
    readers = Readers(
        draft=reader_for({"Dandenong": draft(kind=Kind.CHANGE, delivery_suburb="Dandenong South")}),
        label=None,
    )

    outcome = process(
        conn,
        email("Change delivery to Dandenong South", in_reply_to="m1"),
        store.load_master(conn),
        readers,
    )

    assert (outcome.status, outcome.reason) == (
        "review",
        "pickup and delivery would be the same suburb",
    )


def test_a_change_still_to_be_confirmed_is_not_applied(conn: sqlite3.Connection) -> None:
    book(conn)
    readers = Readers(
        draft=reader_for({"Monday": draft(kind=Kind.CHANGE, delivery_day="Monday")}), label=None
    )

    outcome = process(
        conn,
        email("Move it to Monday instead, TBC", in_reply_to="m1"),
        store.load_master(conn),
        readers,
    )

    assert (outcome.status, outcome.reason) == (
        "review",
        "the email says a detail is still to be confirmed",
    )


def test_a_number_in_a_date_is_not_taken_for_a_pallet_count(conn: sqlite3.Connection) -> None:
    booking_id = book(conn)
    readers = Readers(
        draft=reader_for({"21/12": draft(kind=Kind.CHANGE, delivery_day="21/12", pallets=12)}),
        label=None,
    )

    process(
        conn,
        email("Please move it to 21/12 instead", in_reply_to="m1"),
        store.load_master(conn),
        readers,
    )

    assert (
        booking_row(conn, booking_id)["pallets"],
        booking_row(conn, booking_id)["delivery_date"],
    ) == (9, "2026-12-21")


def test_rejecting_a_booking_leaves_its_eta_chasers_where_they_were(
    conn: sqlite3.Connection,
) -> None:
    interstate = draft(
        delivery_suburb="Botany", delivery_day="Friday", pallets=20, reference="SDC-7"
    )
    readers = Readers(draft=reader_for({"Botany": interstate}), label=None)
    master = store.load_master(conn)
    booking_id = process(
        conn, email("20 plts to Botany Friday", message_id="m7"), master, readers
    ).booking_id
    process(conn, email("What's the ETA?", in_reply_to="m7", message_id="m8"), master, readers)
    assert booking_id is not None

    reject(conn, booking_id)

    assert email_row(conn, "m8")["team"] == "linehaul team"
    assert email_row(conn, "m7")["status"] == "review"


def test_cancelled_in_a_reply_subject_does_not_cancel_the_booking(conn: sqlite3.Connection) -> None:
    booking_id = book(conn)

    process(
        conn,
        email(
            "Thanks, see you Friday",
            subject="Re: Friday load (replaces cancelled Tuesday run)",
            in_reply_to="m1",
        ),
        store.load_master(conn),
        Readers(None, None),
    )

    assert booking_row(conn, booking_id)["status"] == "pending"


def test_a_partial_cancellation_goes_to_a_person(conn: sqlite3.Connection) -> None:
    booking_id = book(conn)

    outcome = process(
        conn,
        email("Cancel 2 of the 9 pallets please", in_reply_to="m1"),
        store.load_master(conn),
        Readers(None, None),
    )

    assert (outcome.status, outcome.reason) == ("review", "a partial cancellation needs a person")
    assert booking_row(conn, booking_id)["status"] == "pending"


def test_a_thread_with_two_bookings_is_matched_by_the_order_number(
    conn: sqlite3.Connection,
) -> None:
    master = store.load_master(conn)
    second_draft = SHORT_DRAFT.model_copy(update={"reference": "SDC-2"})

    def new_load(_text: str) -> tuple[Guess | None, Usage]:
        return Guess(label=Label.NEW_BOOKING, confidence=0.9), USED

    readers = Readers(
        draft=reader_for({"SDC-2": second_draft, "9 plts": SHORT_DRAFT}), label=new_load
    )
    first = process(conn, email(SHORT, message_id="m1", thread_id="T"), master, readers).booking_id
    second = process(
        conn,
        email(
            "Also 9 plts chiller to Laverton North Friday PO SDC-2", message_id="m2", thread_id="T"
        ),
        master,
        readers,
    ).booking_id
    assert first is not None
    assert second is not None
    cancel = Readers(
        draft=reader_for({"SDC-1": draft(kind=Kind.CANCELLATION, reference="SDC-1")}), label=None
    )

    process(conn, email("Please cancel PO SDC-1", in_reply_to="m2", thread_id="T"), master, cancel)

    assert booking_row(conn, first)["status"] == "cancelled"
    assert booking_row(conn, second)["status"] == "pending"


def test_an_email_another_run_saved_first_counts_as_a_duplicate(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    save = inbox._save_email

    def saved_twice(*args: Any) -> None:
        # Another run commits the same email between this run's check and its write.
        save(*args)
        save(*args)

    monkeypatch.setattr(inbox, "_save_email", saved_twice)

    outcome = process(conn, email(SHORT, message_id="m1"), store.load_master(conn), READERS)

    assert outcome.status == "duplicate"
    assert conn.execute("select count(*) from bookings").fetchone()[0] == 0
