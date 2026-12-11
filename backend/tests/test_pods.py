from datetime import UTC, datetime, timedelta

from app.pods import Delivery, Pod, docket_gaps, match_pod, missing_pods, pod_from_ocr

NOW = datetime(2026, 12, 11, 16, 0, tzinfo=UTC)


def delivery(job: str, docket: int, customer: str, address: str, hours_ago: float) -> Delivery:
    return Delivery(job, docket, customer, address, NOW - timedelta(hours=hours_ago))


DELIVERIES = [
    delivery("J-5101", 104771, "Harbour Fresh Seafoods", "12 Wallgrove Rd, Eastern Creek NSW", 6),
    delivery("J-5102", 104772, "Big Sky Bakeries", "3 Station St, Blacktown NSW", 5),
    delivery("J-5103", 104773, "Kestrel Pharma", "88 Lytton Rd, Hemmant QLD", 5),
    delivery(
        "J-5104", 104774, "Redgum Hardware Supply", "40 Grand Junction Rd, Regency Park SA", 1
    ),
]


def test_a_skipped_docket_number_is_listed() -> None:
    assert docket_gaps([104771, 104772, 104774, 104777]) == [104773, 104775, 104776]


def test_a_complete_docket_book_has_no_gaps() -> None:
    assert docket_gaps([104772, 104771, 104773]) == []


def test_no_dockets_means_no_gaps() -> None:
    assert docket_gaps([]) == []


def test_a_delivery_with_no_pod_after_the_grace_period_is_missing() -> None:
    missing = missing_pods(DELIVERIES, [104771, 104772], NOW)

    assert [d.job for d in missing] == ["J-5103"]


def test_a_fresh_delivery_is_not_chased_yet() -> None:
    missing = missing_pods(DELIVERIES, [104771, 104772, 104773], NOW)

    assert missing == []


def test_a_pod_is_matched_by_its_docket_number_first() -> None:
    pod = Pod(104773, "someone else entirely", "an address that matches nothing")

    assert match_pod(pod, DELIVERIES) == DELIVERIES[2]


def test_a_pod_with_no_readable_docket_is_matched_on_customer_and_address() -> None:
    pod = Pod(None, "Harbor Fresh Seafood", "12 Walgrove Road Eastern Creek")

    assert match_pod(pod, DELIVERIES) == DELIVERIES[0]


def test_a_pod_that_matches_nothing_well_enough_goes_to_a_person() -> None:
    pod = Pod(None, "Coastal Citrus", "Unit 4, 9 Boundary Rd, Laverton VIC")

    assert match_pod(pod, DELIVERIES) is None


def test_a_docket_number_that_is_on_no_delivery_falls_back_to_the_address() -> None:
    pod = Pod(999999, "Big Sky Bakeries", "3 Station Street Blacktown NSW")

    assert match_pod(pod, DELIVERIES) == DELIVERIES[1]


def test_ocr_lines_give_the_docket_number_with_misread_digits_fixed() -> None:
    lines = [
        "PROOF OF DELIVERY",
        "No.1O4S72",
        "Consignee: Big Sky Bakeries",
        "Deliver to:",
        "3 Station St",
    ]

    assert pod_from_ocr(lines) == Pod(104572, "Big Sky Bakeries", "3 Station St")


def test_ocr_lines_with_no_docket_number_still_give_the_name_and_address() -> None:
    lines = [
        "PROOF OF DELIVERY",
        "Consignee Kestrel Pharma",
        "Deliver to: 88 Lytton Rd, Hemmant QLD",
    ]

    assert pod_from_ocr(lines) == Pod(None, "Kestrel Pharma", "88 Lytton Rd, Hemmant QLD")


def test_ocr_lines_with_nothing_readable_give_an_empty_pod() -> None:
    assert pod_from_ocr(["Deliver to:"]) == Pod(None, "", "")


def test_a_pod_with_no_address_read_goes_to_a_person() -> None:
    assert match_pod(Pod(None, "Big Sky Bakeries", ""), DELIVERIES) is None


def test_two_drops_that_fit_a_pod_equally_go_to_a_person() -> None:
    twin = delivery("J-5105", 104775, "Big Sky Bakeries", "3 Station St, Blacktown NSW", 4)
    pod = Pod(None, "Big Sky Bakeries", "3 Station St Blacktown NSW")

    assert match_pod(pod, [*DELIVERIES, twin]) is None
