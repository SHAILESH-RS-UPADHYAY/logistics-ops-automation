"""Sends the 26 sample emails to the running service and records the answers and their timings.

Start the stack first from the repository root:  docker compose up -d
Then run from backend/:  uv run python -m poc.deployed_eval cpu
With the GPU override (compose.gpu.yaml) in use, pass gpu instead.

This measures the deployed path end to end: HTTP into the app container, the rules, the call to
the model in the Ollama container, and the answer back. The service keeps the emails it
has seen in SQLite on the slic_ops-db volume, so before a second run remove the app container and
that volume (`docker compose rm -sf app`, `docker volume rm slic_ops-db`) and start the stack again.
"""

import json
import logging
import statistics
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from typing import Any

import httpx2 as httpx

from app.bookings import Booking
from app.extraction import Outcome, Tier
from poc.extraction_eval import HERE, verdict

SERVICE = "http://127.0.0.1:8000"


def main(device: str) -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    emails = json.loads((HERE / "bookings.json").read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = []
    with httpx.Client(base_url=SERVICE, timeout=300) as client:
        # The first request loads the model into memory; it is timed apart and is not one of the 26.
        started = time.perf_counter()
        client.post(
            "/bookings/read",
            json={
                "sender": "warm-up@carrier.example",
                "body": "2 pallets ambient to Blacktown on Monday.",
                "received": "2026-12-11",
            },
        )
        first_request_seconds = time.perf_counter() - started
        for email in emails:
            started = time.perf_counter()
            reply = client.post(
                "/bookings/read", json={k: email[k] for k in ("sender", "body", "received")}
            )
            reply.raise_for_status()
            seconds = time.perf_counter() - started
            reading = reply.json()
            row: dict[str, Any] = {
                "id": email["id"],
                "settled_by": reading["settled_by"],
                "seconds": round(seconds, 4),
            }
            if reading["settled_by"] != "duplicate":
                outcome = Outcome(
                    Booking.model_validate(reading["booking"]) if reading["booking"] else None,
                    Tier(reading["settled_by"]),
                    reading["failed_checks"],
                    [],
                )
                row["verdict"], row["detail"] = verdict(email, outcome)
                row["tokens_in"] = sum(u["tokens_in"] for u in reading["usage"])
                row["tokens_out"] = sum(u["tokens_out"] for u in reading["usage"])
            rows.append(row)
            logging.info("%s: %s in %.2f s", email["id"], row.get("verdict", "duplicate"), seconds)
    called = [r for r in rows if r.get("tokens_in")]
    results = {
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "path": f"HTTP to the app container, which calls Ollama in its own container ({device})",
        "emails": len(emails),
        "summary": {
            "verdicts": dict(Counter(r["verdict"] for r in rows if "verdict" in r)),
            "settled_by": dict(Counter(r["settled_by"] for r in rows)),
            "model_calls": len(called),
            "median_seconds_with_a_model_call": round(
                statistics.median(r["seconds"] for r in called), 2
            ),
            "median_milliseconds_without": round(
                1000 * statistics.median(r["seconds"] for r in rows if not r.get("tokens_in")), 1
            ),
            "first_request_seconds_after_start": round(first_request_seconds, 1),
        },
        "emails_read": rows,
    }
    # The GPU run came first and kept the plain name.
    out = HERE / "results" / ("deployed.json" if device == "gpu" else f"deployed_{device}.json")
    out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    logging.info("%s", results["summary"])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "cpu")
