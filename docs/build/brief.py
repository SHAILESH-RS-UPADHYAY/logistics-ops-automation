"""Builds docs/demo-v2-report.md into a PDF in deliverables/, on the full report's type.

Run: `uv run python brief.py`. Same fonts, stylesheet and Edge print as the full report, with a
title block in place of the cover page, since this report is two to three pages long.
"""

from __future__ import annotations

from typing import Final

import markdown
from pypdf import PdfWriter

from report import DOCS, STYLE, WORK_DIR, esc, font_faces, print_pdf, split_front_matter

SOURCE: Final = DOCS / "demo-v2-report.md"
PDF: Final = DOCS.parent / "deliverables" / "Booking-Desk-Demo-v2_Report.pdf"
EXTRA: Final = """
@page { margin: 15mm 16mm 17mm 16mm;
  @bottom-left { content: "Booking desk, demo v2, 17 December 2026"; } }
@page :first { @bottom-left { content: "Booking desk, demo v2, 17 December 2026"; }
  @bottom-right { content: counter(page); } }
.title h1 { font: 600 20pt 'IBM Plex Sans', sans-serif; margin: 0 0 4pt; }
.title p { font: 11pt 'IBM Plex Sans', sans-serif; color: #566170; margin: 0 0 14pt; }
body { font-size: 9.2pt; }
h2 { font-size: 13.5pt; margin: 11pt 0 5pt; }
h2:first-of-type { margin-top: 8pt; }
h3 { font-size: 10.5pt; margin: 7pt 0 3pt; }
p { margin: 0 0 5pt; widows: 2; orphans: 2; }
ol { padding-left: 1.9em; }
li { margin-bottom: 1.5pt; }
td { padding-top: 3pt; padding-bottom: 3pt; }
td code, li code, p code { font-size: 8pt; }
table { break-inside: auto; }
td:first-child, th:first-child { white-space: nowrap; }
/* The first table holds long file and test names, so its columns get fixed widths. */
table:first-of-type { table-layout: fixed; }
table:first-of-type th:nth-child(1) { width: 6%; }
table:first-of-type th:nth-child(2) { width: 44%; }
table:first-of-type th:nth-child(3) { width: 24%; }
table:first-of-type th:nth-child(4) { width: 26%; }
"""


def build() -> None:
    meta, text = split_front_matter(SOURCE.read_text(encoding="utf-8"))
    body = markdown.markdown(text, extensions=["tables", "sane_lists"])
    title = (
        f'<div class="title"><h1>{esc(meta["title"])}</h1>'
        f"<p>{esc(meta['subtitle'])}. {esc(meta['date'])}.</p></div>"
    )
    page = WORK_DIR / "brief.html"
    WORK_DIR.mkdir(exist_ok=True)
    page.write_text(
        '<!doctype html><html lang="en-AU"><head><meta charset="utf-8">'
        f"<title>{esc(meta['title'])}</title><style>{font_faces()}{STYLE}{EXTRA}</style></head>"
        f"<body>{title}{body}</body></html>",
        encoding="utf-8",
    )
    print_pdf(page, PDF)
    # Edge leaves the author empty and names itself as the creator.
    writer = PdfWriter(clone_from=PDF)
    writer.add_metadata(
        {"/Title": meta["title"], "/Author": "Shailesh Upadhyay", "/Creator": "", "/Producer": ""}
    )
    writer.write(PDF)


if __name__ == "__main__":
    build()
