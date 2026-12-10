"""Runs the sample emails with the instructions written two ways, and compares tokens and verdicts.

Run from backend/:  uv run python -m poc.prompt_eval qwen3:4b

The clipped wording says the same thing as the instructions in app.extraction with the small
words left out. The answer is a fixed JSON schema either way, so only the input can get shorter.
"""

import json
import logging
import sys
from datetime import UTC, datetime

import httpx2 as httpx

from app.extraction import INSTRUCTIONS
from poc.extraction_eval import HERE, OLLAMA, run

NOT_AS_KEY = ("booked wrong", "booked, should have been held", "held, could have been booked")
CLIPPED = """\
Booking email to JSON. Copy what is written, work nothing out.
kind: "booking" = one new delivery. "several bookings" = more than one. "change" = alters a \
booked job. Else "cancellation" or "query".
customer: company asking.
pickup_suburb, delivery_suburb: suburb only.
delivery_day: as written.
pallets: number.
temperature_class: "frozen", "chilled" or "ambient". Dry, general = ambient.
reference: order or PO number.
null if not stated."""


def main(model: str) -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    emails = json.loads((HERE / "bookings.json").read_text(encoding="utf-8"))
    with httpx.Client(base_url=OLLAMA, timeout=900) as client:
        styles = {}
        for wording, instructions in (("full sentences", INSTRUCTIONS), ("clipped", CLIPPED)):
            result = run(client, model, emails, instructions)
            styles[wording] = result["summary"] | {
                "not_as_the_answer_key": [
                    row for row in result["emails"] if row.get("verdict") in NOT_AS_KEY
                ]
            }
    results = {
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "model": model,
        "emails": len(emails),
        "styles": styles,
    }
    out = HERE / "results" / "prompt_styles.json"
    out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    for wording, summary in styles.items():
        logging.info("%s: %s", wording, summary)


if __name__ == "__main__":
    main(sys.argv[1])
