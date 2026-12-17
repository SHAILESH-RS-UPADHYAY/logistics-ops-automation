"""The morning run from the command line: `uv run python -m app.daily --date 2026-12-17`.

In production a scheduler (cron, Windows Task Scheduler) would call this each morning; in the demo a
person runs it, or presses "Run today's emails" on the screen, which calls POST /inbox/run.
"""

import argparse
import sys
from contextlib import closing
from datetime import date

import httpx2 as httpx

from app import store
from app.inbox import Readers, read_day, run_inbox
from app.main import OLLAMA_URL, inbox_dir, readers_for


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    parser.add_argument("--no-model", action="store_true", help="rules and people only")
    args = parser.parse_args(argv)
    emails = read_day(inbox_dir(), args.date)
    with httpx.Client(base_url=OLLAMA_URL, timeout=120) as client, closing(store.connect()) as conn:
        readers = Readers(None, None) if args.no_model else readers_for(client)
        summary = run_inbox(conn, emails, readers)
    sys.stdout.write(summary.model_dump_json(indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
