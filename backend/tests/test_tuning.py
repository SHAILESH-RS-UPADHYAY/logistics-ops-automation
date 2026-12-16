"""The tuning emails the rules were built on: every one the rules settle gets its expected label."""

import json
from pathlib import Path

import pytest

from app.intake import clean
from app.triage import triage

TUNING = json.loads((Path(__file__).parents[1] / "poc" / "inbox_tuning.json").read_text("utf-8"))


@pytest.mark.parametrize("email", TUNING, ids=[email["message_id"] for email in TUNING])
def test_the_rules_label_each_tuning_email_as_expected(email: dict[str, object]) -> None:
    result = triage(
        str(email["subject"]),
        clean(str(email["body"])),
        in_thread="in_reply_to" in email,
        ask=None,
    )

    expect = email["expect"]
    assert isinstance(expect, dict)
    assert result.label == expect["label"]
