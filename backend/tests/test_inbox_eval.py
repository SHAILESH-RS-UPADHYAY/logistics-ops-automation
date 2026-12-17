from typing import Any

from poc.inbox_eval import score, table

BOOKING = {
    "customer": "Southern Dairy Co-op",
    "pickup_suburb": "Dandenong South",
    "delivery_suburb": "Laverton North",
    "delivery_date": "2026-12-18",
    "pallets": 9,
    "temperature_class": "chilled",
}


def row(message_id: str, status: str, expect: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {
        "id": message_id,
        "label": "new_booking",
        "team": "booking team",
        "status": status,
        "reason": "",
        "booking_id": extra.get("booking_id"),
        "booking": extra.get("booking"),
        "rules_only": False,
        "tokens_in": 100,
        "tokens_out": 20,
        "seconds": 1.0,
        "expect": {"label": "new_booking", "team": "booking team"} | expect,
    }


def test_a_booking_that_should_have_gone_to_review_counts_as_wrong() -> None:
    right = row(
        "h1",
        "booked",
        {"status": "booked", "service": "local", "booking": BOOKING},
        booking_id=1,
        booking=BOOKING | {"service": "local"},
    )
    too_big = row(
        "h2",
        "booked",
        {"status": "review", "team": "manual review"},
        booking_id=2,
        booking=BOOKING | {"pallets": 30, "service": "local"},
    )
    moved = row("h3", "updated", {"status": "updated", "matches": "h1"}, booking_id=1) | {
        "label": "booking_change"
    }
    moved["expect"]["label"] = "booking_change"

    summary = score([right, too_big, moved])

    assert summary["wrong_booking_ids"] == ["h2"]
    assert (summary["bookings_created_correctly"], summary["updates_matched"]) == (1, 1)
    assert (summary["fields_right"], summary["fields_checked"]) == (6, 6)
    assert "| Wrong bookings put in the TMS | 1 |" in table(summary)


def test_fields_and_service_are_scored_on_bookings_both_expected_and_created() -> None:
    expected = {"status": "booked", "booking": BOOKING, "service": "local"}
    rows = [
        row("a", "booked", expected, booking=BOOKING | {"service": "local"}, booking_id=1),
        row("b", "review", expected),
        row("c", "booked", {"status": "review"}, booking=BOOKING | {"service": "local"}),
    ]

    summary = score(rows)

    assert summary["bookings_checked"] == 1
    assert (summary["fields_right"], summary["fields_checked"]) == (6, 6)
    assert "| Service type right, same bookings | 1 of 1 (100%) |" in table(summary)
