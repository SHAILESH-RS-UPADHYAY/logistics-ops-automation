"""Runs the sample booking emails through each model and records what happened to every one.

Run from backend/:  uv run python -m poc.extraction_eval qwen3:4b llama3.2 qwen3:0.6b qwen3:4b@cpu

A model name ending in "@cpu" is run with every layer on the CPU. The answer key is in
bookings.json. The emails were written for this test, so the result says how the pipeline
behaves on these 26 and nothing about a real inbox.
"""

import json
import logging
import re
import statistics
import sys
from collections import Counter
from datetime import UTC, date, datetime
from functools import partial
from pathlib import Path
from typing import Any

import httpx2 as httpx

from app.extraction import INSTRUCTIONS, Outcome, ask_ollama, read_booking
from app.intake import fingerprint
from poc.master import MASTER

HERE = Path(__file__).parent
OLLAMA = "http://127.0.0.1:11434"
# Claude Haiku 5.5 list price in US$ per million tokens, from the pricing page on 11 Dec 2026.
HAIKU_IN = 0.10
HAIKU_OUT = 0.50
MILLION = 1_000_000


def verdict(email: dict[str, Any], outcome: Outcome) -> tuple[str, list[str]]:
    """How the outcome compares with the answer key, with the failed checks or wrong fields."""
    if "expect" not in email:
        if outcome.booking is None:
            return "held, as it should be", outcome.failed_checks
        return "booked, should have been held", []
    if outcome.booking is None:
        return "held, could have been booked", outcome.failed_checks
    booked = outcome.booking.model_dump(mode="json")
    wrong = [name for name, want in email["expect"].items() if not _same(name, booked[name], want)]
    return ("booked wrong", wrong) if wrong else ("booked right", [])


def _same(name: str, booked: object, want: object) -> bool:
    if name != "reference":
        return booked == want
    # "PO 77120", "77120" and "po-77120" are the same order number.
    return _order_number(booked) == _order_number(want)


def _order_number(reference: object) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(reference).upper()).removeprefix("PO")


def run(
    client: httpx.Client,
    name: str,
    emails: list[dict[str, Any]],
    instructions: str = INSTRUCTIONS,
) -> dict[str, Any]:
    model, _, device = name.partition("@")
    on_cpu = device == "cpu"
    reader = partial(ask_ollama, client, model, on_cpu=on_cpu, instructions=instructions)
    # Ollama keeps a loaded model where it is, so a copy left on the CPU by an earlier run would
    # be reused for a GPU run. An empty chat with keep_alive 0 unloads it first.
    client.post("/api/chat", json={"model": model, "messages": [], "keep_alive": 0})
    # The first call loads the model into memory. It is made here so no email carries that time.
    reader("warm-up@carrier.example", "Please book 2 pallets ambient to Blacktown on Monday.")
    loaded = client.get("/api/ps").json()["models"][0]
    if (loaded["size_vram"] == 0) != on_cpu:
        raise RuntimeError(f"{name} is not running on the device asked for")

    first_seen: dict[str, str] = {}
    rows = []
    for email in emails:
        key = fingerprint(email["sender"], email["body"])
        if key in first_seen:
            rows.append(
                {"id": email["id"], "settled_by": "duplicate rule", "copy_of": first_seen[key]}
            )
            continue
        first_seen[key] = email["id"]
        outcome = read_booking(
            email["sender"], email["body"], date.fromisoformat(email["received"]), MASTER, reader
        )
        result, detail = verdict(email, outcome)
        rows.append(
            {
                "id": email["id"],
                "settled_by": outcome.settled_by,
                "verdict": result,
                "detail": detail,
                "tokens_in": sum(used.tokens_in for used in outcome.usage),
                "tokens_out": sum(used.tokens_out for used in outcome.usage),
                "seconds": round(sum(used.seconds for used in outcome.usage), 2),
            }
        )
        logging.info("%s %s: %s %s", name, email["id"], result, detail)
    return {
        "model": model,
        "on_cpu": on_cpu,
        "share_of_model_on_gpu": round(loaded["size_vram"] / loaded["size"], 2),
        "summary": summarise(rows),
        "emails": rows,
    }


def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    called = [row for row in rows if row.get("tokens_in")]
    tokens_in = statistics.mean(row["tokens_in"] for row in called)
    tokens_out = statistics.mean(row["tokens_out"] for row in called)
    return {
        "verdicts": dict(Counter(row["verdict"] for row in rows if "verdict" in row)),
        "settled_by": dict(Counter(str(row["settled_by"]) for row in rows)),
        "model_calls": len(called),
        "mean_tokens_in": round(tokens_in),
        "mean_tokens_out": round(tokens_out),
        "median_seconds": round(statistics.median(row["seconds"] for row in called), 2),
        "slowest_seconds": max(row["seconds"] for row in called),
        "output_tokens_a_second": round(
            sum(row["tokens_out"] for row in called) / sum(row["seconds"] for row in called), 1
        ),
        # Priced from this model's token counts. Claude counts tokens differently, so it is a guide.
        "usd_per_1000_calls_at_haiku_prices": round(
            (tokens_in * HAIKU_IN + tokens_out * HAIKU_OUT) / MILLION * 1000, 3
        ),
    }


def main(names: list[str]) -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    emails = json.loads((HERE / "bookings.json").read_text(encoding="utf-8"))
    with httpx.Client(base_url=OLLAMA, timeout=900) as client:
        results = {
            "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "ollama_version": client.get("/api/version").json()["version"],
            "emails": len(emails),
            "runs": [run(client, name, emails) for name in names],
        }
    out = HERE / "results" / "extraction.json"
    out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    for one in results["runs"]:
        logging.info("%s%s: %s", one["model"], " on CPU" if one["on_cpu"] else "", one["summary"])


if __name__ == "__main__":
    main(sys.argv[1:])
