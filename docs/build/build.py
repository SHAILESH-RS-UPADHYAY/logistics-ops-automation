"""Builds the deliverables into ../../deliverables.

Run: `uv run python build.py [workbook|report|deck|readme|all]`.
"""

from __future__ import annotations

import logging
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Final

import deck
import readme_art
import report
import workbook

HERE: Final = Path(__file__).resolve().parent
OUT: Final = HERE.parent.parent / "deliverables"
STEM: Final = "Logistics-Automation"
WORKBOOK: Final = OUT / f"{STEM}_Cost-Model.xlsx"
REPORT: Final = OUT / f"{STEM}_Report.pdf"
DECK: Final = OUT / f"{STEM}_Deck.pptx"
SLIDES: Final = Path(tempfile.gettempdir()) / "slic-look" / "deck"


def office(task: str, path: Path, *extra: str) -> None:
    script = HERE / "office.ps1"
    command = [
        "pwsh",
        "-NoProfile",
        "-File",
        str(script),
        "-Task",
        task,
        "-Path",
        str(path),
        *extra,
    ]
    # Fixed command built from our own paths; no user input reaches it.
    subprocess.run(command, check=True)  # noqa: S603


def build_workbook() -> None:
    workbook.write(WORKBOOK)
    office("recalc", WORKBOOK)
    problems = workbook.check_against_model(WORKBOOK)
    if problems:
        raise SystemExit("Workbook and model disagree:\n" + "\n".join(problems))
    logging.info("Workbook written and checked against the model: %s", WORKBOOK.name)


def build_report() -> None:
    report.build(REPORT)
    logging.info("Report written: %s", REPORT.name)


def build_deck() -> None:
    deck.build(DECK)
    # PowerPoint embeds the fonts, saves the PDF and exports one PNG a slide for checking.
    office("deck", DECK, "-Pdf", str(DECK.with_suffix(".pdf")), "-PngDir", str(SLIDES))
    logging.info("Deck written: %s, slide images in %s", DECK.name, SLIDES)


def build_readme() -> None:
    for figure in readme_art.write_all():
        logging.info("README figure written: %s", figure.name)


STEPS: Final = {
    "workbook": build_workbook,
    "report": build_report,
    "deck": build_deck,
    "readme": build_readme,
}


def main(targets: list[str]) -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    OUT.mkdir(exist_ok=True)
    for name in targets or ["all"]:
        for step in STEPS.values() if name == "all" else [STEPS[name]]:
            step()


if __name__ == "__main__":
    main(sys.argv[1:])
