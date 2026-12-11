"""Reads a photo of every POD on the sample day with an open OCR model, then matches it to its job.

Run from backend/:  uv run python -m poc.pod_ocr_eval

Each photo is drawn from the sample day with a fixed seed: a printed docket form with the docket
number, consignee and address, the receiver's name in blue (a typeface, so handwriting is not
tested) and a scribbled signature, then what a phone adds: tilt, uneven light, blur and JPEG
compression. The PODs that rules_eval treats as having no docket number have it covered by a
thumb, and the unreadable ones are out of focus, so the answer key is the same as there. The OCR
is RapidOCR with the PP-OCRv6 tiny models on ONNX Runtime, on the CPU.
"""

import io
import json
import logging
import random
import statistics
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
from rapidocr import ModelType, OCRVersion, RapidOCR
from rapidocr.utils.output import RapidOCROutput

from app.pods import Delivery, match_pod, pod_from_ocr
from poc import sample_day
from poc.extraction_eval import HERE

FONTS = Path(__file__).parents[2] / "docs" / "fonts"
SEED = 20261212
SAMPLES = HERE / "results" / "pod_samples"
SIGNERS = ("J. Okafor", "M. Tran", "S. Patel", "R. Nguyen", "L. Fraser", "A. Haddad", "K. Walsh")


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def docket_form(delivery: Delivery, rng: random.Random) -> Image.Image:
    """The paper itself: what the TMS printed, and what the receiver wrote on it."""
    paper = Image.new("RGB", (860, 1180), (246, 244, 238))
    draw = ImageDraw.Draw(paper)
    ink, red, pen = (35, 35, 35), (165, 30, 30), (25, 40, 120)
    draw.text((40, 40), "PROOF OF DELIVERY", font=font("IBMPlexSans-SemiBold.ttf", 40), fill=ink)
    draw.text(
        (560, 44), f"No. {delivery.docket}", font=font("IBMPlexMono-Regular.ttf", 38), fill=red
    )
    draw.line((40, 112, 820, 112), fill=ink, width=3)
    printed = font("IBMPlexSans-Regular.ttf", 30)
    draw.text((40, 150), f"Consignee: {delivery.customer}", font=printed, fill=ink)
    draw.text((40, 210), f"Deliver to: {delivery.address}", font=printed, fill=ink)
    draw.text((40, 270), f"Pallets: {rng.randrange(1, 12)}", font=printed, fill=ink)
    draw.text((40, 330), f"Date: {delivery.delivered_at:%d/%m/%Y}", font=printed, fill=ink)
    draw.text((40, 440), "Received in good order and condition", font=printed, fill=ink)
    draw.text((40, 520), "Name:", font=printed, fill=ink)
    draw.text((150, 510), rng.choice(SIGNERS), font=font("IBMPlexSerif-Regular.ttf", 38), fill=pen)
    draw.text((40, 610), "Signature:", font=printed, fill=ink)
    x, y = 200, 630
    for _ in range(6):
        nx, ny = x + rng.randrange(20, 60), 630 + rng.randrange(-25, 25)
        draw.line((x, y, nx, ny), fill=pen, width=4)
        x, y = nx, ny
    draw.text((40, 1110), "Driver copy", font=font("IBMPlexSans-Regular.ttf", 22), fill=ink)
    return paper


def photo(delivery: Delivery, kind: str, rng: random.Random) -> bytes:
    """A phone photo of the form. kind is clear, covered (thumb on the number) or unreadable."""
    paper = docket_form(delivery, rng)
    if kind == "covered":
        ImageDraw.Draw(paper).ellipse((530, 10, 840, 120), fill=(196, 150, 125))
    table = (rng.randrange(90, 140), rng.randrange(80, 120), rng.randrange(60, 100))
    tilted = paper.rotate(rng.uniform(-4, 4), expand=True, fillcolor=table)
    shot = Image.new("RGB", (tilted.width + 140, tilted.height + 140), table)
    shot.paste(tilted, (rng.randrange(40, 100), rng.randrange(40, 100)))
    shade = Image.linear_gradient("L").rotate(rng.choice((0, 90, 180, 270))).resize(shot.size)
    shot = Image.composite(shot, ImageEnhance.Brightness(shot).enhance(0.7), shade)
    blur = rng.uniform(7, 10) if kind == "unreadable" else rng.uniform(0, 1.4)
    shot = shot.filter(ImageFilter.GaussianBlur(blur))
    out = io.BytesIO()
    shot.save(out, "JPEG", quality=rng.randrange(55, 85))
    return out.getvalue()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("RapidOCR").setLevel(logging.WARNING)
    day = sample_day.build()
    rng = random.Random(SEED)  # noqa: S311 - sample data, nothing secret
    engine = RapidOCR(
        params={
            "Det.ocr_version": OCRVersion.PPOCRV6,
            "Det.model_type": ModelType.TINY,
            "Rec.ocr_version": OCRVersion.PPOCRV6,
            "Rec.model_type": ModelType.TINY,
        }
    )
    deliveries = {d.job: d for d in day.deliveries}
    by_run: dict[str, list[Delivery]] = defaultdict(list)
    for delivery in day.deliveries:
        by_run[day.run_of[delivery.job]].append(delivery)
    SAMPLES.mkdir(parents=True, exist_ok=True)
    saved: set[str] = set()
    rows = []
    for n, (run, _, job) in enumerate(day.pods, start=1):
        truth = deliveries[job]
        kind = (
            "unreadable"
            if job in day.pods_unreadable
            else "covered"
            if job in day.pods_smudged
            else "clear"
        )
        image = photo(truth, kind, rng)
        if kind not in saved:
            (SAMPLES / f"{kind}.jpg").write_bytes(image)
            saved.add(kind)
        started = time.perf_counter()
        found = engine(image)
        seconds = time.perf_counter() - started
        # With detection, direction and recognition all on, the engine returns a RapidOCROutput.
        lines = (found.txts if isinstance(found, RapidOCROutput) else None) or ()
        pod = pod_from_ocr(lines)
        match = match_pod(pod, by_run[run])
        rows.append(
            {
                "job": job,
                "kind": kind,
                "docket_read": "not read"
                if pod.docket is None
                else "right"
                if pod.docket == truth.docket
                else "wrong",
                "matched": "to a person"
                if match is None
                else "right job"
                if match.job == job
                else "wrong job",
                "seconds": round(seconds, 3),
                "lines": list(lines),
            }
        )
        if n % 100 == 0:
            logging.info("%d of %d photos read", n, len(day.pods))
    write(rows)


def write(rows: list[dict[str, Any]]) -> None:
    summary = {
        kind: {
            "photos": sum(r["kind"] == kind for r in rows),
            "docket_read": dict(Counter(r["docket_read"] for r in rows if r["kind"] == kind)),
            "matched": dict(Counter(r["matched"] for r in rows if r["kind"] == kind)),
        }
        for kind in ("clear", "covered", "unreadable")
    }
    seconds = [r["seconds"] for r in rows]
    results = {
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "ocr": "RapidOCR 3.10.1, PP-OCRv6 tiny detection and recognition, ONNX Runtime on the CPU",
        "photos": len(rows),
        "by_kind": summary,
        "matched": dict(Counter(r["matched"] for r in rows)),
        "median_seconds_a_photo": round(statistics.median(seconds), 2),
        "total_minutes": round(sum(seconds) / 60, 1),
        "wrong": [r for r in rows if r["matched"] == "wrong job" or r["docket_read"] == "wrong"],
    }
    out = HERE / "results" / "pod_ocr.json"
    out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    logging.info("%s", {k: v for k, v in results.items() if k != "wrong"})


if __name__ == "__main__":
    main()
