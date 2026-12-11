from app.intake import clean, fingerprint

REQUEST = "Please book 14 pallets frozen to Eastern Creek on Friday.\nPO 77120."


def test_a_quoted_reply_is_cut_off() -> None:
    body = f"{REQUEST}\n\nOn Thu, 10 Dec 2026 at 4:02 pm, Dispatch wrote:\n> Which day suits?\n"

    assert clean(body) == REQUEST


def test_a_signature_block_is_cut_off() -> None:
    body = f"{REQUEST}\n\nKind regards,\nLeanne Ortiz\nHarbour Fresh Seafoods\n02 5550 0142"

    assert clean(body) == REQUEST


def test_a_legal_footer_is_cut_off() -> None:
    body = f"{REQUEST}\n\nThis email and any attachments are confidential and may be privileged."

    assert clean(body) == REQUEST


def test_html_tags_are_removed() -> None:
    assert clean("<p>Please book <b>14 pallets</b> frozen.</p>") == "Please book 14 pallets frozen."


def test_a_line_that_only_starts_like_a_sign_off_is_kept() -> None:
    body = "Thanks for Tuesday. Same again please, 6 pallets chilled to Dandenong."

    assert clean(body) == body


def test_a_from_line_that_names_a_place_is_part_of_the_request() -> None:
    body = "Qty: 12 pallets\nFrom: Wetherill Park\nTo: Wingfield SA"

    assert clean(body) == body


def test_a_forwarded_booking_keeps_the_message_under_its_header() -> None:
    body = "From: orders@bigskybakeries.example\nSubject: Monday run\n\nUsual 9 stops please."

    assert "Usual 9 stops please." in clean(body)


def test_a_resend_with_different_spacing_and_case_has_the_same_fingerprint() -> None:
    first = fingerprint("leanne@harbourfresh.example", REQUEST)
    resend = fingerprint(
        "Leanne@HarbourFresh.example ", f"  {REQUEST.upper()}\r\n\r\nRegards,\nLeanne"
    )

    assert resend == first


def test_a_different_request_has_a_different_fingerprint() -> None:
    first = fingerprint("leanne@harbourfresh.example", REQUEST)

    assert fingerprint("leanne@harbourfresh.example", REQUEST.replace("14", "16")) != first


def test_the_same_words_from_another_sender_are_not_a_duplicate() -> None:
    first = fingerprint("leanne@harbourfresh.example", REQUEST)

    assert fingerprint("tom@bigskybakeries.example", REQUEST) != first


def test_a_copy_forwarded_by_the_same_sender_has_the_same_fingerprint() -> None:
    request = "Please book 4 pallets chilled to Eastern Creek on Friday.\nPO 77001"
    forwarded = (
        "---------- Forwarded message ---------\nFrom: orders@harbourfresh.com.au\n"
        "Sent: Thursday\nTo: bookings@example.com\nSubject: Booking\n\n" + request
    )

    assert fingerprint("orders@harbourfresh.com.au", forwarded) == fingerprint(
        "orders@harbourfresh.com.au", request
    )


def test_date_to_and_from_lines_with_no_forward_marker_are_kept() -> None:
    body = "Date: Mon 14 Dec\nTo: Eastern Creek\nFrom: Wetherill Park\nPallets: 4\n"

    assert clean(body) == body.strip()
