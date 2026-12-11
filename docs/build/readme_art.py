"""The README's figures, drawn as SVG from the proof of concept's results.

GitHub shows a README's images without running any script, so the motion is CSS inside each
file. Every count is printed in the figure, so nothing depends on the motion, and a reader who
asks for reduced motion gets the still figure. The fonts are IBM Plex, cut down to the glyphs a
figure prints and embedded, because an image on GitHub fetches nothing.
"""

from __future__ import annotations

import base64
import html
import io
import json
import re
from functools import cache
from pathlib import Path
from typing import Any, Final, NamedTuple

from fontTools import subset
from fontTools.ttLib import TTFont

HERE: Final = Path(__file__).resolve().parent
RESULTS: Final = HERE.parent.parent / "backend" / "poc" / "results"
FONTS: Final = HERE.parent / "fonts"
OUT: Final = HERE.parent / "readme"
WIDTH: Final = 960
STILL: Final = "@media (prefers-reduced-motion: reduce)"
MEASURED: Final = "11 December 2026"


class Theme(NamedTuple):
    ink: str
    muted: str
    line: str
    wash: str
    accent: str
    on_accent: str


# The report's blue, lightened for dark mode so it keeps 4.5:1 on GitHub's dark page.
THEMES: Final = {
    "light": Theme("#1c2430", "#566170", "#c3ccd6", "#f1f3f6", "#104880", "#fcfcfc"),
    "dark": Theme("#e6edf3", "#9aa6b2", "#3d4651", "#161b22", "#6ea8e8", "#0d1117"),
}
REGULAR: Final = "IBMPlexSans-Regular.ttf"
SEMIBOLD: Final = "IBMPlexSans-SemiBold.ttf"
MONO: Final = "IBMPlexMono-Regular.ttf"
SIZES: Final = {"h": 18.0, "t": 15.0, "n": 24.0, "s": 13.0, "m": 13.5, "big": 30.0, "c": 14.5}
BOLD: Final = {"h", "t", "n", "big"}


@cache
def advances(file: str) -> tuple[dict[int, str], dict[str, tuple[int, int]], int]:
    font = TTFont(FONTS / file)
    return font.getBestCmap(), font["hmtx"].metrics, font["head"].unitsPerEm


def width(value: str, size: float, file: str) -> float:
    cmap, metrics, em = advances(file)
    return sum(metrics[cmap[ord(char)]][0] for char in value) * size / em


def text(x: float, y: float, value: str, cls: str, room: float = WIDTH) -> str:
    """A text element, refused at build time when it would run past the room it has."""
    names = cls.split()
    size = SIZES[next(name for name in names if name in SIZES)]
    needs = width(value, size, SEMIBOLD if BOLD & set(names) else REGULAR)
    if needs > room:
        message = f"{value!r} needs {needs:.0f} px and has {room:.0f}"
        raise ValueError(message)
    return f'<text x="{x:g}" y="{y:g}" class="{cls}">{html.escape(value)}</text>'


def font_face(family: str, weight: int, file: str, chars: str) -> str:
    options = subset.Options()
    options.flavor = "woff2"
    # Keep the copyright and the licence; the names are replaced below.
    options.name_IDs = [0, 13, 14]
    font = subset.load_font(str(FONTS / file), options)
    subsetter = subset.Subsetter(options)
    subsetter.populate(text=chars)
    subsetter.subset(font)
    # The OFL reserves the name "Plex", so a cut-down copy goes by another name.
    for name_id, value in ((1, family), (2, "Regular"), (4, family), (6, family.replace(" ", ""))):
        font["name"].setName(value, name_id, 3, 1, 0x409)
    buffer = io.BytesIO()
    subset.save_font(font, buffer, options)
    data = base64.b64encode(buffer.getvalue()).decode("ascii")
    return (
        f"@font-face{{font-family:'{family}';font-weight:{weight};"
        f"src:url(data:font/woff2;base64,{data}) format('woff2')}}"
    )


def printed(body: list[str]) -> str:
    """Every character a figure prints, so each font holds only the glyphs it needs."""
    return html.unescape("".join(re.findall(r">([^<]+)<", "".join(body))))


def sans_faces(body: list[str]) -> str:
    chars = printed(body)
    return font_face("Fig Sans", 400, REGULAR, chars) + font_face("Fig Sans", 600, SEMIBOLD, chars)


def type_css(t: Theme) -> str:
    return (
        f"text{{font-family:'Fig Sans','Segoe UI',sans-serif;fill:{t.ink}}}"
        + "".join(f".{name}{{font-size:{size:g}px}}" for name, size in SIZES.items())
        + ".h,.t,.n,.big{font-weight:600}"
        f".s,.m{{fill:{t.muted}}}.a{{fill:{t.accent};font-weight:600}}"
        f".on{{fill:{t.on_accent}}}.mid{{text-anchor:middle}}.end{{text-anchor:end}}"
    )


def document(height: float, title: str, desc: str, css: str, body: list[str]) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-24 -24 {WIDTH + 48} {height + 48:g}" '
        f'width="{WIDTH + 48}" height="{height + 48:g}" role="img" aria-labelledby="title desc">'
        f'<title id="title">{html.escape(title)}</title>'
        f'<desc id="desc">{html.escape(desc)}</desc>'
        # A light card of its own, so the figure reads the same on GitHub's dark page.
        f'<rect x="-24" y="-24" width="{WIDTH + 48}" height="{height + 48:g}" rx="14" '
        'fill="#fcfcfd" stroke="#d8dee6"/>'
        f"<style>{css}</style>{''.join(body)}</svg>\n"
    )


def results(name: str) -> Any:
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def mean(values: list[int]) -> int:
    return round(sum(values) / len(values))


# One email after another through the service in Docker

MAIN_Y: Final = 122
NODE_W: Final = 144
NODE_H: Final = 64
NODES: Final = (168, 340, 512, 684, 856)
ENTRY_X: Final = 76
SPLIT_Y: Final = 190
BIN_TOP: Final = 226
BIN_W: Final = 136
BIN_H: Final = 70
BINS: Final = {"repeat": 168, "confirm": 340, "form": 512, "held": 684, "booked": 856}
INSIDE: Final = BIN_TOP + 24
ROUTES: Final = {
    "repeat": ((168, MAIN_Y), (168, INSIDE)),
    "confirm": ((340, MAIN_Y), (340, INSIDE)),
    "form": ((512, MAIN_Y), (512, INSIDE)),
    "held": ((856, MAIN_Y), (856, SPLIT_Y), (684, SPLIT_Y), (684, INSIDE)),
    "booked": ((856, MAIN_Y), (856, INSIDE)),
}
CYCLE: Final = 13.0
SPEED: Final = 250.0
RELEASE: Final = 0.32


def route_of(email: dict[str, Any]) -> str:
    if email["settled_by"] == "person":
        return "held" if email.get("tokens_in") else "confirm"
    return {"duplicate": "repeat", "parser": "form", "small model": "booked"}[email["settled_by"]]


def keyframes(route: str) -> str:
    """Constant speed along the route, out of sight once inside its box until the next cycle."""
    x, y, elapsed = ENTRY_X, MAIN_Y, 0.0
    frames = ["0%{transform:translate(0px,0px);opacity:0}", "1%{opacity:1}"]
    at = ""
    for nx, ny in ROUTES[route]:
        elapsed += (abs(nx - x) + abs(ny - y)) / SPEED
        x, y = nx, ny
        at = f"translate({x - ENTRY_X}px,{y - MAIN_Y}px)"
        frames.append(f"{elapsed / CYCLE:.2%}{{transform:{at};opacity:1}}")
    frames.append(f"{elapsed / CYCLE + 0.006:.2%},100%{{transform:{at};opacity:0}}")
    return f"@keyframes go-{route}{{{''.join(frames)}}}"


def flow(t: Theme) -> str:
    run = results("deployed.json")
    emails = run["emails_read"]
    routes = [route_of(e) for e in emails]
    count = {name: routes.count(name) for name in BINS}
    calls = [e for e in emails if e.get("tokens_in")]
    wrong = run["summary"]["verdicts"].get("booked wrong", 0)
    if count["booked"] + count["held"] != len(calls):
        message = "every email the model read should end booked or held"
        raise ValueError(message)
    left, right = NODES[0] - NODE_W / 2, NODES[2] + NODE_W / 2
    body = [
        text(0, 24, f"What happened to each of the {len(emails)} test emails", "h"),
        text(WIDTH, 24, f"the service in Docker, {MEASURED}", "m end"),
        f'<path d="M{left + 4:g} 70 V64 H{right - 4:g} V70" class="brace"/>',
        text((left + right) / 2, 56, "code, no tokens", "s mid", right - left),
        f'<path d="M{NODES[3] - 68} 70 V64 H{NODES[3] + 68} V70" class="brace model"/>',
        text(NODES[3], 56, f"the model, {len(calls)} calls", "s mid a", NODE_W),
        f'<path d="M{NODES[4] - 68} 70 V64 H{NODES[4] + 68} V70" class="brace"/>',
        text(NODES[4], 56, "code, no tokens", "s mid", NODE_W),
        text(0, MAIN_Y - 2, str(len(emails)), "big"),
        text(0, MAIN_Y + 18, "emails", "s", ENTRY_X - 8),
        f'<path d="M{ENTRY_X} {MAIN_Y} H{NODES[-1]} M168 {MAIN_Y} V{BIN_TOP} '
        f"M340 {MAIN_Y} V{BIN_TOP} M512 {MAIN_Y} V{BIN_TOP} M856 {MAIN_Y} V{BIN_TOP} "
        f'M856 {SPLIT_Y} H684 V{BIN_TOP}" class="wire"/>',
    ]
    body += [text(x + 8, 200, "yes", "s") for x in NODES[:3]]
    body += [text(864, 212, "pass", "s"), text(770, SPLIT_Y - 7, "fail", "s mid")]
    body += [
        f'<circle class="dot go-{route}" style="animation-delay:{i * RELEASE:.2f}s" '
        f'cx="{ENTRY_X}" cy="{MAIN_Y}" r="5"/>'
        for i, route in enumerate(routes)
    ]
    steps = (
        ("Seen before?", "hash of the email"),
        ("To be confirmed?", "the email says so"),
        ("Order form?", "fixed field labels"),
        ("Small model", "Qwen3-4B in Ollama"),
        ("Checks", "date and master data"),
    )
    for cx, (title, sub) in zip(NODES, steps, strict=True):
        cls = "node model" if title == "Small model" else "node"
        body += [
            f'<rect x="{cx - NODE_W / 2:g}" y="{MAIN_Y - NODE_H / 2}" width="{NODE_W}" '
            f'height="{NODE_H}" rx="10" class="{cls}"/>',
            text(cx, MAIN_Y - 4, title, "t mid", NODE_W - 16),
            text(cx, MAIN_Y + 16, sub, "s mid", NODE_W - 16),
        ]
    ends = {
        "repeat": ("skipped", "end quiet", ""),
        "confirm": ("to a person", "end person", ""),
        "form": ("booked", "end booked", " on"),
        "held": ("to a person", "end person", ""),
        "booked": ("booked", "end booked", " on"),
    }
    for name, (label, cls, on) in ends.items():
        cx = BINS[name]
        body += [
            f'<rect x="{cx - BIN_W / 2:g}" y="{BIN_TOP}" width="{BIN_W}" height="{BIN_H}" '
            f'rx="10" class="{cls}"/>',
            text(cx, BIN_TOP + 34, str(count[name]), f"n mid{on}"),
            text(cx, BIN_TOP + 55, label, f"s mid{on}", BIN_W - 12),
        ]
    booked, held = count["form"] + count["booked"], count["confirm"] + count["held"]
    body.append(
        text(
            0,
            BIN_TOP + BIN_H + 34,
            f"{booked} booked with all seven checked fields right, {held} held for a person, "
            f"{'none' if wrong == 0 else wrong} booked wrongly. A model call took "
            f"{mean([e['tokens_in'] for e in calls])} tokens in and "
            f"{mean([e['tokens_out'] for e in calls])} out on average.",
            "m",
        )
    )
    css = (
        sans_faces(body) + type_css(t) + f".wire{{stroke:{t.line};stroke-width:1.5;fill:none}}"
        f".brace{{stroke:{t.line};stroke-width:1.2;fill:none}}.brace.model{{stroke:{t.accent}}}"
        f".node{{fill:{t.wash};stroke:{t.line};stroke-width:1.2}}"
        f".node.model{{stroke:{t.accent};stroke-width:2}}"
        f".end{{stroke-width:1.2}}.booked{{fill:{t.accent};stroke:{t.accent}}}"
        f".person{{fill:{t.wash};stroke:{t.ink}}}"
        f".quiet{{fill:none;stroke:{t.muted};stroke-dasharray:4 3}}"
        f".dot{{fill:{t.accent};opacity:0;animation:{CYCLE:g}s linear infinite both}}"
        + "".join(f".go-{r}{{animation-name:go-{r}}}" for r in BINS)
        + "".join(keyframes(r) for r in BINS)
        + f"{STILL}{{.dot{{animation:none;display:none}}}}"
    )
    desc = (
        f"Of {len(emails)} test emails sent to the booking service, {count['repeat']} was "
        f"skipped as a repeat, {count['confirm']} said a detail was still to be confirmed and "
        f"went to a person, and {count['form']} were order forms read in code and booked. "
        f"The other {len(calls)} went to the small model, Qwen3-4B. Code then checked each "
        f"draft: {count['booked']} passed and were booked, and {count['held']} went to a "
        "person with the failed check named."
    )
    return document(BIN_TOP + BIN_H + 46, "One email after another", desc, css, body)


# The headline numbers, each read from the file that measured it


class Card(NamedTuple):
    number: str
    lines: tuple[str, str]


def cards() -> list[Card]:
    run = results("deployed.json")
    gpu, emails = run["summary"], run["emails_read"]
    cpu = results("deployed_cpu.json")["summary"]
    rule_sets = results("rules.json")["rule_sets"]
    planted = [r for rule_set in rule_sets for r in rule_set["results"] if "planted" in r]
    ocr = results("pod_ocr.json")
    clear = ocr["by_kind"]["clear"]
    calls = [e for e in emails if e.get("tokens_in")]
    verdicts = gpu["verdicts"]
    bookable = verdicts["booked right"] + verdicts.get("held, could have been booked", 0)
    held = verdicts["held, as it should be"]
    wrong_pods = len(ocr["wrong"]) or "none"
    return [
        Card(
            f"{verdicts['booked right']} of {bookable}",
            ("bookable emails booked, all seven", "checked fields right in each"),
        ),
        Card(f"{held} of {held}", ("emails that needed a person held,", "none booked wrongly")),
        Card(
            f"{mean([e['tokens_in'] for e in calls])} / {mean([e['tokens_out'] for e in calls])}",
            (
                "tokens in and out of a model call;",
                f"{len(emails) - len(calls)} of {len(emails)} emails needed no call",
            ),
        ),
        Card(
            f"{gpu['median_seconds_with_a_model_call']:.2f} s",
            (
                "median in the Docker service for an email",
                "the model reads, laptop GPU "
                f"({cpu['median_seconds_with_a_model_call']:.2f} s CPU)",
            ),
        ),
        Card(
            f"{sum(r['found'] for r in planted)} of {sum(r['planted'] for r in planted)}",
            (
                "faults planted in a sample day found",
                f"by the rules, {round(sum(s['milliseconds'] for s in rule_sets))} ms in all",
            ),
        ),
        Card(
            f"{clear['matched'].get('right job', 0):,} of {clear['photos']:,}",
            (
                "clear POD photos read by OCR;",
                f"{wrong_pods} of {ocr['photos']:,} matched to a wrong job",
            ),
        ),
    ]


def numbers(t: Theme) -> str:
    w, h, gap = 304, 112, 24
    body = []
    for i, card in enumerate(cards()):
        x, y = (i % 3) * (w + gap), (i // 3) * (h + gap)
        body += [
            f'<g class="card" style="animation-delay:{0.08 * i:.2f}s">',
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" class="face"/>',
            f'<rect x="{x}" y="{y + 18}" width="3" height="{h - 36}" rx="1.5" class="mark"/>',
            text(x + 22, y + 44, card.number, "big", w - 40),
            text(x + 22, y + 70, card.lines[0], "m", w - 40),
            text(x + 22, y + 90, card.lines[1], "m", w - 40),
            "</g>",
        ]
    foot = 2 * h + gap + 30
    body.append(
        text(
            0,
            foot,
            f"Measured {MEASURED} on a laptop (i7-12700H, RTX 3050 Ti), on test data written "
            "for this task. The files are in backend/poc/results.",
            "s",
        )
    )
    css = (
        sans_faces(body) + type_css(t) + f".face{{fill:{t.wash}}}.mark{{fill:{t.accent}}}"
        ".card{animation:rise .7s cubic-bezier(.2,.7,.2,1) both}"
        "@keyframes rise{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}"
        f"{STILL}{{.card{{animation:none}}}}"
    )
    desc = " ".join(f"{c.number}: {c.lines[0]} {c.lines[1]}." for c in cards())
    return document(foot + 12, "Measured numbers", desc, css, body)


# A recorded session against the service, typed out line by line

TERM: Final = Theme("#1c2430", "#566170", "#c3ccd6", "#f1f3f6", "#104880", "#f1f3f6")
PAD: Final = 24
LINE_H: Final = 22
TOP: Final = 56
# IBM Plex Mono advances 600 units on its 1000-unit em.
CHAR_W: Final = SIZES["c"] * 0.6
COLUMNS: Final = int((WIDTH - 2 * PAD) / CHAR_W)
TYPE_RATE: Final = 0.022
MARKED: Final = re.compile(r'"(?:delivery_date|settled_by)":"[^"]*"|"tokens_(?:in|out)":\d+')


class Event(NamedTuple):
    name: str
    start: float
    end: float
    chars: int
    shift: float


def wrap(line: str) -> list[str]:
    """Break a long answer after a comma, as near the right edge as it goes."""
    rows = []
    while len(line) > COLUMNS:
        cut = line.rfind(",", 0, COLUMNS) + 1 or COLUMNS
        rows.append(line[:cut])
        line = line[cut:]
    return [*rows, line]


def marked(row: str) -> str:
    parts, last = [], 0
    for match in MARKED.finditer(row):
        parts.append(html.escape(row[last : match.start()]))
        parts.append(f'<tspan class="k">{html.escape(match.group())}</tspan>')
        last = match.end()
    return "".join(parts) + html.escape(row[last:])


def keyframe(event: Event, cycle: float) -> str:
    start, end = event.start / cycle, event.end / cycle
    if event.chars:
        return (
            f"@keyframes {event.name}{{0%,{start:.2%}{{transform:translateX(0);"
            f"animation-timing-function:steps({event.chars},end)}}"
            f"{end:.2%},100%{{transform:translateX({event.shift:.1f}px)}}}}"
        )
    return (
        f"@keyframes {event.name}{{0%,{start:.2%}{{opacity:0}}"
        f"{start + 0.002:.2%},100%{{opacity:1}}}}"
    )


def terminal() -> str:
    session = (RESULTS / "demo_session.txt").read_text(encoding="utf-8").splitlines()
    caption = f"Recorded {MEASURED}: the service on the CPU, sent the same email twice"
    lines: list[str] = []
    events: list[Event] = []
    clock, row = 0.8, 0
    for line in session:
        typed = line.startswith("$ ")
        for part in [line] if typed else wrap(line):
            y = TOP + row * LINE_H
            if typed:
                chars = len(part) - 2
                shift = chars * CHAR_W + 4
                lines.append(
                    f'<text x="{PAD}" y="{y}" class="c"><tspan class="p">$ </tspan>'
                    f"{marked(part[2:])}</text>"
                )
                lines.append(
                    f'<rect x="{PAD + 2 * CHAR_W - 1:.1f}" y="{y - 16}" width="{shift:.1f}" '
                    f'height="22" class="cover" style="animation-name:type-{row}"/>'
                )
                events.append(Event(f"type-{row}", clock, clock + chars * TYPE_RATE, chars, shift))
                clock += chars * TYPE_RATE + 0.7
            else:
                lines.append(
                    f'<text x="{PAD}" y="{y}" class="c out" style="animation-name:show-{row}">'
                    f"{marked(part)}</text>"
                )
                events.append(Event(f"show-{row}", clock, clock, 0, 0))
            row += 1
        if not typed:
            clock += 1.4
    cycle = clock + 3.0
    height = TOP + row * LINE_H - 4
    body = [
        f'<rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{height - 1}" rx="12" class="frame"/>',
        f'<clipPath id="inside"><rect x="1" y="1" width="{WIDTH - 2}" height="{height - 2}" '
        'rx="11"/></clipPath>',
        f'<text x="{PAD}" y="32" class="cap">{html.escape(caption)}</text>',
        '<g clip-path="url(#inside)">',
        *lines,
        "</g>",
    ]
    css = (
        font_face("Fig Mono", 400, MONO, printed(lines) + "$ ")
        + font_face("Fig Sans", 400, REGULAR, caption)
        + f".frame{{fill:{TERM.wash};stroke:{TERM.line}}}"
        f".cap{{font-family:'Fig Sans','Segoe UI',sans-serif;font-size:13px;fill:{TERM.muted}}}"
        f".c{{font-family:'Fig Mono',Consolas,monospace;font-size:{SIZES['c']:g}px;"
        f"fill:{TERM.ink};white-space:pre}}"
        f".p{{fill:{TERM.muted}}}.k{{fill:{TERM.accent}}}"
        f".cover{{fill:{TERM.wash};animation:{cycle:.2f}s linear infinite both}}"
        f".out{{animation:{cycle:.2f}s linear infinite both}}"
        + "".join(keyframe(event, cycle) for event in events)
        + f"{STILL}{{.cover{{display:none}}.out{{animation:none}}}}"
    )
    desc = "A recorded terminal session. " + " ".join(session)
    return document(height, "The booking service answering the same email twice", desc, css, body)


def write_all() -> list[Path]:
    OUT.mkdir(exist_ok=True)
    figures = {"terminal.svg": terminal()}
    for name, theme in THEMES.items():
        figures[f"flow-{name}.svg"] = flow(theme)
        figures[f"numbers-{name}.svg"] = numbers(theme)
    for file, content in figures.items():
        (OUT / file).write_text(content, encoding="utf-8", newline="\n")
    return [OUT / file for file in figures]
