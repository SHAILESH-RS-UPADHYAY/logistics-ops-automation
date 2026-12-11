"""Runs the rules over the sample day and compares what they find with what was planted.

Run from backend/:  uv run python -m poc.rules_eval
"""

import json
import logging
import time
from collections import defaultdict
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

from app.cold_chain import CHILLED_FLOOR, CHILLED_LIMIT, FROZEN_LIMIT, temperature_record
from app.invoices import Problem, reconcile
from app.pods import Delivery, docket_gaps, match_pod, missing_pods
from poc import sample_day
from poc.sample_day import Day

HERE = Path(__file__).parent


def compare(name: str, planted: set[Any], found: set[Any]) -> dict[str, Any]:
    return {
        "check": name,
        "planted": len(planted),
        "found": len(planted & found),
        "missed": sorted(planted - found),
        "not_planted": sorted(found - planted),
    }


def cold_chain(day: Day) -> list[dict[str, Any]]:
    warm, cold, silent = set(), set(), set()
    for load in day.loads:
        record = temperature_record(
            load.readings,
            CHILLED_LIMIT if load.chilled else FROZEN_LIMIT,
            sample_day.INTERVAL,
            sample_day.MARGIN,
            CHILLED_FLOOR if load.chilled else None,
            # Every sample load is picked up at START. The sample day has no delivery times.
            picked_up_at=sample_day.START,
        )
        if record.excursions:
            warm.add(load.id)
        if record.too_cold:
            cold.add(load.id)
        if record.gaps:
            silent.add(load.id)

    def planted(fault: str) -> set[str]:
        return {load.id for load in day.loads if load.planted == fault}

    return [
        compare("Loads above their limit for 10 minutes or more", planted("too warm"), warm),
        compare("Chilled loads below 0 °C for 10 minutes or more", planted("too cold"), cold),
        compare("Loads with a gap in their readings", planted("gap"), silent),
    ]


def pods(day: Day) -> tuple[list[dict[str, Any]], set[str]]:
    """The POD checks, and the jobs whose POD was matched, which the invoice check needs."""
    by_run: dict[str, list[Delivery]] = defaultdict(list)
    for delivery in day.deliveries:
        by_run[day.run_of[delivery.job]].append(delivery)

    matched, wrong, to_a_person = set(), set(), set()
    for run, pod, job in day.pods:
        # A POD comes from one driver's phone, so only that run's deliveries are candidates.
        match = match_pod(pod, by_run[run])
        if match is None:
            to_a_person.add(job)
        elif match.job == job:
            matched.add(job)
        else:
            wrong.add(job)

    dockets_back = {d.docket for d in day.deliveries if d.job in matched}
    overdue = {d.job for d in missing_pods(day.deliveries, dockets_back, sample_day.NOW)}
    gaps = {number for run in by_run.values() for number in docket_gaps(d.docket for d in run)}
    results = [
        {
            "check": "PODs matched to their job",
            "pods": len(day.pods),
            "matched_by_docket_number": len(matched - day.pods_smudged),
            "no_docket_number_read": len(day.pods_smudged),
            "of_those_matched_by_name_and_address": len(matched & day.pods_smudged),
            "of_those_sent_to_a_person": len(to_a_person & day.pods_smudged),
            "matched_to_the_wrong_job": sorted(wrong),
            "unreadable_and_sent_to_a_person": len(to_a_person & day.pods_unreadable),
        },
        # Only the PODs held back on purpose are planted faults. A POD the matcher sent to a
        # person is chased as overdue too, and is counted on its own so the total stays honest.
        compare("PODs held back, chased after 4 hours", day.pods_overdue, overdue - to_a_person)
        | {"also_chased_because_sent_to_a_person": len(overdue & to_a_person - day.pods_overdue)},
        compare("Docket numbers skipped in a driver's book", day.skipped_dockets, gaps),
    ]
    return results, matched


def invoices(day: Day, with_pod: set[str]) -> list[dict[str, Any]]:
    mismatches = reconcile(day.jobs, with_pod, day.lines, day.cards)
    found: dict[Problem, set[str]] = defaultdict(set)
    for mismatch in mismatches:
        found[mismatch.problem].add(mismatch.job)
    short = sum(
        ((m.expected or Decimal(0)) - (m.invoiced or Decimal(0)) for m in mismatches if m.expected),
        Decimal(0),
    )
    no_pod = {job.id for job in day.jobs} - with_pod
    return [
        # Not a planted fault: every job without a matched POD is held back, by construction.
        {
            "check": "Delivered jobs held back from invoicing with no POD matched",
            "held_back": len(found[Problem.NO_POD]),
            "same_as_jobs_with_no_pod_matched": found[Problem.NO_POD] == no_pod,
        },
        compare(
            "Jobs with a POD and no invoice line", day.not_invoiced, found[Problem.NOT_INVOICED]
        ),
        compare(
            "Lines that differ from the rate card", day.wrong_charge, found[Problem.WRONG_CHARGE]
        ),
        compare("Lines for a job not on any run", day.no_such_job, found[Problem.NO_SUCH_JOB]),
        {"check": "Under-billed on this made-up day, A$", "amount": str(short)},
    ]


def timed[T](check: Callable[[], T]) -> tuple[T, float]:
    started = time.perf_counter()
    results = check()
    return results, round((time.perf_counter() - started) * 1000, 1)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    day = sample_day.build()
    cold, cold_ms = timed(lambda: cold_chain(day))
    (pod_results, matched), pod_ms = timed(lambda: pods(day))
    invoice_results, invoice_ms = timed(lambda: invoices(day, matched))
    report = {
        "seed": sample_day.SEED,
        "the_day": {
            "refrigerated_loads": len(day.loads),
            "reefer_readings": sum(len(load.readings) for load in day.loads),
            "door_openings_and_defrosts_that_must_stay_quiet": day.door_openings,
            "runs": sample_day.RUNS,
            "deliveries": len(day.deliveries),
            "pods_received": len(day.pods),
            "invoice_lines": len(day.lines),
        },
        "rule_sets": [
            {"rules": "cold chain", "milliseconds": cold_ms, "results": cold},
            {"rules": "PODs", "milliseconds": pod_ms, "results": pod_results},
            {"rules": "invoices", "milliseconds": invoice_ms, "results": invoice_results},
        ],
    }
    out = HERE / "results" / "rules.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    logging.info("%s", json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
