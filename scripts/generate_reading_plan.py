#!/usr/bin/env python3
"""Generate the permanent Romans 45 reading-plan calendar and year-free PDFs.

The 365 ordinary days are copied month-for-day from romans45-reading-plan-2027.ics
(the repaired plan). February 29 is a special leap-day reading and does not shift
any other day.

Usage:
    python3 scripts/generate_reading_plan.py

To cover more years later, change END_YEAR below (or pass --end-year) and re-run.
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from icalendar import Calendar
from pypdf import PdfReader
from reportlab.lib.colors import Color
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent
SOURCE_ICS = ROOT / "romans45-reading-plan-2027.ics"
OUT_ICS = ROOT / "romans45-reading-plan.ics"
FONT_DIR = Path(__file__).resolve().parent / "fonts"

# ---------------------------------------------------------------------------
# Range — change END_YEAR to extend the subscription calendar, then re-run.
# ---------------------------------------------------------------------------
START_YEAR = 2027
END_YEAR = 2030

# Stable DTSTAMP so regenerating the same events does not churn the file.
# Bump this if event text changes and calendar clients should refresh.
DTSTAMP = "20270101T000000Z"

# ---------------------------------------------------------------------------
# Leap day (February 29) — edit this block to change the special reading.
# Non-leap years have no Feb 29; other days never shift.
# ---------------------------------------------------------------------------
LEAP_DAY = {
    "summary": "Bible Reading — Feb 29 (Leap Day)",
    # Compact sheets (1-page / 2-page) put this in the Proverbs column.
    "sheet_note_short": "Leap day",
    # Monthly sheet Proverbs column and footer copy.
    "sheet_note": "Leap years only",
    "psalm": "90",
    "ot_short": "Ec 3:1-8",
    "ot_long": "Ecclesiastes 3:1-8",
    "psalm_esv": "Psalm+90",
    "ot_esv": "Ecclesiastes+3:1-8",
}

MONTH_ABBR = (
    "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
)
MONTH_FULL = (
    "January February March April May June "
    "July August September October November December"
).split()

NAVY = Color(0.07451, 0.176471, 0.223529)
RUST = Color(0.588235, 0.25098, 0.141176)
TEAL = Color(0.070588, 0.376471, 0.372549)
WHITE = Color(1, 1, 1)
HEAD_GRAY = Color(0.894118, 0.917647, 0.913725)
ROW_GREEN = Color(0.941176, 0.956863, 0.952941)
ROW_GREEN_2 = Color(0.937255, 0.956863, 0.952941)
CHECK = Color(0.435294, 0.509804, 0.517647)
CHECK_2 = Color(0.388235, 0.482353, 0.501961)

OVERFLOW: list[str] = []


@dataclass
class DayReading:
    month: int
    day: int
    summary: str
    description: str
    url: str
    ot_short: str
    psalm: str
    proverbs: str
    nt_short: str
    ot_long: str
    nt_long: str
    proverbs_long: str = ""
    is_leap: bool = False


def unfold_ics(data: bytes) -> str:
    text = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n").decode("utf-8")
    return text.replace("\n ", "").replace("\n\t", "")


def _utf8_prefix(data: bytes, take: int) -> bytes:
    """Longest valid UTF-8 prefix of data[:take]."""
    piece = data[:take]
    if not piece:
        return piece
    i = len(piece)
    while i > 0:
        b = piece[i - 1]
        if (b & 0xC0) == 0x80:
            i -= 1
            continue
        if b < 0x80:
            need = 1
        elif b < 0xE0:
            need = 2
        elif b < 0xF0:
            need = 3
        else:
            need = 4
        if len(piece) - (i - 1) < need:
            piece = piece[: i - 1]
        break
    return piece


def fold_line(line: str, limit: int = 75) -> str:
    """RFC 5545 folding at `limit` octets, CRLF + leading space on continuations."""
    data = line.encode("utf-8")
    if len(data) <= limit:
        return line
    chunks: list[str] = []
    first = True
    while data:
        take = limit if first else limit - 1
        piece = _utf8_prefix(data, take) or data[:1]
        text = piece.decode("utf-8")
        chunks.append(text if first else " " + text)
        data = data[len(piece) :]
        first = False
    return "\r\n".join(chunks)


def parse_source_plan(path: Path) -> dict[tuple[int, int], DayReading]:
    text = unfold_ics(path.read_bytes())
    blocks = text.split("BEGIN:VEVENT")[1:]
    by_day: dict[tuple[int, int], DayReading] = {}
    for block in blocks:
        fields: dict[str, str] = {}
        for line in block.split("\n"):
            if line == "END:VEVENT" or not line:
                continue
            if ":" not in line:
                continue
            key, val = line.split(":", 1)
            fields[key.split(";")[0]] = val
        start = fields["DTSTART"]
        month, day = int(start[4:6]), int(start[6:8])
        desc = fields["DESCRIPTION"]
        url = fields["URL"]
        tracks = _tracks_from_description(desc)
        ot_long, nt_long = _long_names_from_url(url)
        by_day[(month, day)] = DayReading(
            month=month,
            day=day,
            summary=fields["SUMMARY"],
            description=desc,
            url=url,
            ot_short=tracks["ot"],
            psalm=tracks["psalm"],
            proverbs=tracks["proverbs"],
            nt_short=tracks["nt"],
            ot_long=ot_long,
            nt_long=nt_long,
        )
    if len(by_day) != 365:
        raise SystemExit(f"Expected 365 template days in {path.name}, found {len(by_day)}")
    if (2, 29) in by_day:
        raise SystemExit("Template ICS unexpectedly contains Feb 29")
    return by_day


def _tracks_from_description(desc: str) -> dict[str, str]:
    text = desc.replace("\\n", "\n").replace("\\;", ";")
    tracks = {}
    for line in text.split("\n"):
        if line.startswith("OT:"):
            tracks["ot"] = line[3:].strip()
        elif line.startswith("Psalm:"):
            tracks["psalm"] = line.split(":", 1)[1].strip()
        elif line.startswith("Proverbs:"):
            tracks["proverbs"] = line.split(":", 1)[1].strip()
        elif line.startswith("NT:"):
            tracks["nt"] = line[3:].strip()
    missing = {"ot", "psalm", "proverbs", "nt"} - tracks.keys()
    if missing:
        raise SystemExit(f"Description missing tracks {missing}: {desc[:80]!r}")
    return tracks


def _long_names_from_url(url: str) -> tuple[str, str]:
    body = url.split("esv.org/", 1)[1]
    parts = body.split(";")
    if len(parts) != 4:
        raise SystemExit(f"URL did not have 4 passages: {url}")
    return parts[0].replace("+", " "), parts[3].replace("+", " ")


def leap_day_reading() -> DayReading:
    psalm = LEAP_DAY["psalm"]
    ot_short = LEAP_DAY["ot_short"]
    ot_long = LEAP_DAY["ot_long"]
    psalm_esv = LEAP_DAY["psalm_esv"]
    ot_esv = LEAP_DAY["ot_esv"]
    all_url = f"https://www.esv.org/{psalm_esv};{ot_esv}"
    description = (
        f"Leap Day: Psalm {psalm}\\; {ot_long}\\n"
        f"\\n"
        f"Read on ESV.org:\\n"
        f"Psalm — https://www.esv.org/{psalm_esv}\\n"
        f"Ecclesiastes — https://www.esv.org/{ot_esv}\\n"
        f"\\n"
        f"All passages: https://www.esv.org/{psalm_esv}\\;{ot_esv}"
    )
    return DayReading(
        month=2,
        day=29,
        summary=LEAP_DAY["summary"],
        description=description,
        url=all_url,
        ot_short=ot_short,
        psalm=psalm,
        proverbs=LEAP_DAY["sheet_note_short"],
        nt_short="—",
        ot_long=ot_long,
        nt_long="—",
        proverbs_long=LEAP_DAY["sheet_note"],
        is_leap=True,
    )


def iter_plan_dates(start_year: int, end_year: int):
    day = date(start_year, 1, 1)
    last = date(end_year, 12, 31)
    while day <= last:
        yield day
        day += timedelta(days=1)


def uid_for(day: date) -> str:
    """Stable per calendar date so a refresh does not duplicate events."""
    return f"{day.isoformat()}@romans45-reading-plan"


def write_ics(template: dict[tuple[int, int], DayReading], start_year: int, end_year: int) -> None:
    leap = leap_day_reading()
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Romans45 Daily Reading Plan (ESV links)//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Romans 45 Bible Reading Plan",
        f"X-WR-CALDESC:FBC Henrietta daily Bible reading, {start_year}–{end_year}. "
        "Feb 29 is a leap-day reading and does not shift other days.",
    ]
    for day in iter_plan_dates(start_year, end_year):
        if day.month == 2 and day.day == 29:
            reading = leap
        else:
            reading = template[(day.month, day.day)]
        nxt = day + timedelta(days=1)
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{uid_for(day)}",
                f"DTSTAMP:{DTSTAMP}",
                f"DTSTART;VALUE=DATE:{day.strftime('%Y%m%d')}",
                f"DTEND;VALUE=DATE:{nxt.strftime('%Y%m%d')}",
                f"SUMMARY:{reading.summary}",
                f"DESCRIPTION:{reading.description}",
                f"URL:{reading.url}",
                "END:VEVENT",
            ]
        )
    lines.append("END:VCALENDAR")
    folded = [fold_line(line) for line in lines]
    OUT_ICS.write_bytes(("\r\n".join(folded) + "\r\n").encode("utf-8"))


def en_dash_ranges(text: str) -> str:
    return text.replace("-", "–")


def register_fonts() -> None:
    needed = {
        "Merriweather-Bold": FONT_DIR / "Merriweather-Bold.ttf",
        "Inter": FONT_DIR / "Inter-Regular.ttf",
        "Inter-Bold": FONT_DIR / "Inter-Bold.ttf",
    }
    for name, path in needed.items():
        if not path.exists():
            raise SystemExit(
                f"Missing font {path}. Copy Inter Regular/Bold and Merriweather Bold into scripts/fonts/."
            )
        pdfmetrics.registerFont(TTFont(name, str(path)))


def draw_fitted(
    c: canvas.Canvas,
    text: str,
    x: float,
    y: float,
    font: str,
    size: float,
    max_width: float,
    color: Color,
) -> None:
    c.setFillColor(color)
    width = pdfmetrics.stringWidth(text, font, size)
    if width <= max_width:
        c.setFont(font, size)
        c.drawString(x, y, text)
        return
    scale = max_width / width if width else 1
    OVERFLOW.append(f"{text!r} {font} {size}pt needs {width:.1f}pt in {max_width:.1f}pt (scale {scale:.2f})")
    c.saveState()
    c.translate(x, y)
    c.scale(scale, 1)
    c.setFont(font, size)
    c.setFillColor(color)
    c.drawString(0, 0, text)
    c.restoreState()


def checkbox(c: canvas.Canvas, x: float, y: float, size: float, stroke: Color, weight: float) -> None:
    c.setStrokeColor(stroke)
    c.setLineWidth(weight)
    c.rect(x, y, size, size, stroke=1, fill=0)


def days_for_month(month: int, template: dict[tuple[int, int], DayReading], include_leap: bool) -> list[DayReading]:
    days = [template[(month, d)] for d in range(1, 32) if (month, d) in template]
    if month == 2 and include_leap:
        days.append(leap_day_reading())
    return days


def _link_row(c: canvas.Canvas, url: str, x0: float, y0: float, x1: float, y1: float) -> None:
    c.linkURL(url, (x0, y0, x1, y1), relative=0, thickness=0)


# --- one-page 11×17 -------------------------------------------------------

def write_full_sheet(template: dict[tuple[int, int], DayReading], path: Path) -> None:
    width, height = 792, 1224
    c = canvas.Canvas(str(path), pagesize=(width, height))
    c.setTitle("Daily Bible Reading Plan")
    c.setAuthor("FBC Henrietta")
    c.setSubject("Romans 45 / FBC Henrietta — year-free daily Bible reading plan")

    c.setFillColor(NAVY)
    c.rect(23, 1202, 746, 2, stroke=0, fill=1)
    c.setFillColor(NAVY)
    c.setFont("Merriweather-Bold", 29)
    c.drawString(23, 1170, "Daily Bible Reading Plan")
    c.setFillColor(TEAL)
    c.setFont("Inter-Bold", 9)
    c.drawRightString(769, 1184, "365 DAYS   /   4 READINGS A DAY")
    c.setFillColor(NAVY)
    c.setFont("Inter", 9)
    c.drawRightString(769, 1169, "Select a row to read on ESV.org.")

    col_w = 244
    col_x = (23, 274, 525)
    header_y = (1138, 858, 578, 298)
    row_h = 7.92
    for month in range(1, 13):
        idx = month - 1
        x = col_x[idx % 3]
        hy = header_y[idx // 3]
        days = days_for_month(month, template, include_leap=True)
        c.setFillColor(TEAL)
        c.rect(x, hy, col_w, 17, stroke=0, fill=1)
        c.setFillColor(WHITE)
        c.setFont("Merriweather-Bold", 10.8)
        c.drawString(x + 5, hy + 4.7, MONTH_FULL[idx])
        c.setFont("Inter-Bold", 8)
        c.drawRightString(x + col_w - 6, hy + 5, f"{month:02d}")

        colhead_y = hy - 11
        c.setFillColor(HEAD_GRAY)
        c.rect(x, colhead_y, col_w, 11, stroke=0, fill=1)
        c.setFont("Inter-Bold", 5.95)
        c.setFillColor(NAVY)
        headers = [
            ("DAY", 4, 24),
            ("OLD TESTAMENT", 29, 52),
            ("PSALM", 83, 50),
            ("PROVERBS", 135, 46),
            ("NEW TESTAMENT", 183, 58),
        ]
        for label, dx, max_w in headers:
            draw_fitted(c, label, x + dx, colhead_y + 3, "Inter-Bold", 5.95, max_w, NAVY)

        ot_x, ps_x, pr_x, nt_x = x + 29, x + 83, x + 135, x + 183
        for i, reading in enumerate(days):
            y = colhead_y - row_h - i * row_h
            if reading.day % 2 == 1:
                c.setFillColor(ROW_GREEN)
                c.rect(x, y, col_w, row_h, stroke=0, fill=1)
            checkbox(c, x + 4, y + 1.44, 5, CHECK, 0.48)
            day_color = RUST if reading.is_leap else TEAL
            c.setFillColor(day_color)
            c.setFont("Inter-Bold", 6.85)
            c.drawString(x + 13, y + 1.57, f"{reading.day:02d}")
            ot = en_dash_ranges(reading.ot_short)
            psalm = en_dash_ranges(reading.psalm)
            prov = en_dash_ranges(reading.proverbs)
            nt = en_dash_ranges(reading.nt_short)
            note_color = RUST if reading.is_leap else NAVY
            draw_fitted(c, ot, ot_x, y + 1.57, "Inter", 6.95, ps_x - ot_x - 2, NAVY)
            draw_fitted(c, psalm, ps_x, y + 1.57, "Inter", 6.95, pr_x - ps_x - 2, NAVY)
            draw_fitted(c, prov, pr_x, y + 1.57, "Inter", 6.95, nt_x - pr_x - 2, note_color)
            draw_fitted(c, nt, nt_x, y + 1.57, "Inter", 6.95, x + col_w - nt_x - 3, NAVY)
            _link_row(c, reading.url, x + 11, y, x + col_w, y + row_h)

    c.setFillColor(NAVY)
    c.rect(23, 34, 746, 1, stroke=0, fill=1)
    c.setFillColor(TEAL)
    c.setFont("Inter-Bold", 8)
    c.drawString(23, 20, "Reading plan credits")
    c.setFillColor(NAVY)
    c.setFont("Inter", 8.5)
    c.drawString(111, 20, "The John MacArthur Study Bible and Phil Johnson")
    c.setFillColor(TEAL)
    c.setFont("Inter-Bold", 8)
    c.drawRightString(769, 20, "ROMANS 4:5")
    c.setFillColor(NAVY)
    c.setFont("Inter", 7)
    c.drawString(23, 9, "Feb 29 (leap years only): Psalm 90; Ecclesiastes 3:1–8")
    c.save()


# --- two-page 11×17 -------------------------------------------------------

def write_two_page_sheet(template: dict[tuple[int, int], DayReading], path: Path) -> None:
    width, height = 792, 1224
    c = canvas.Canvas(str(path), pagesize=(width, height))
    c.setTitle("Daily Bible Reading Plan • Six months per page")
    c.setAuthor("FBC Henrietta")
    c.setSubject("Romans 45 / FBC Henrietta — year-free daily Bible reading plan")

    ranges = [
        (range(1, 7), "JANUARY – JUNE", "01  /  02"),
        (range(7, 13), "JULY – DECEMBER", "02  /  02"),
    ]
    col_w = 366
    col_x = (24, 402)
    header_y = (1127, 761, 395)
    row_h = 10.3
    for months, banner, pager in ranges:
        c.setFillColor(TEAL)
        c.rect(24, 1199, 744, 2, stroke=0, fill=1)
        c.setFillColor(NAVY)
        c.setFont("Merriweather-Bold", 28)
        c.drawString(24, 1165, "Daily Bible Reading Plan")
        c.setFillColor(TEAL)
        c.setFont("Inter-Bold", 11)
        c.drawRightString(768, 1181, banner)
        c.setFillColor(NAVY)
        c.setFont("Inter", 9.5)
        c.drawRightString(768, 1165, "Select a row to read on ESV.org.")

        for i, month in enumerate(months):
            x = col_x[i % 2]
            hy = header_y[i // 2]
            days = days_for_month(month, template, include_leap=True)
            c.setFillColor(TEAL)
            c.rect(x, hy, col_w, 21, stroke=0, fill=1)
            c.setFillColor(WHITE)
            c.setFont("Merriweather-Bold", 13)
            c.drawString(x + 6, hy + 6, MONTH_FULL[month - 1])
            c.setFont("Inter-Bold", 9)
            c.drawRightString(x + col_w - 8, hy + 6, f"{month:02d}")

            colhead_y = hy - 15
            c.setFillColor(HEAD_GRAY)
            c.rect(x, colhead_y, col_w, 15, stroke=0, fill=1)
            c.setFillColor(NAVY)
            labels = [("DAY", 5), ("OLD TESTAMENT", 35), ("PSALM", 145), ("PROVERBS", 197), ("NEW TESTAMENT", 248)]
            for label, dx in labels:
                draw_fitted(c, label, x + dx, colhead_y + 4.35, "Inter-Bold", 7.1, 90, NAVY)

            ot_x, ps_x, pr_x, nt_x = x + 35, x + 145, x + 197, x + 248
            for j, reading in enumerate(days):
                y = colhead_y - row_h - j * row_h
                if reading.day % 2 == 1:
                    c.setFillColor(ROW_GREEN_2)
                    c.rect(x, y, col_w, row_h, stroke=0, fill=1)
                checkbox(c, x + 5, y + 1.85, 6.6, CHECK_2, 0.6)
                day_color = RUST if reading.is_leap else TEAL
                c.setFillColor(day_color)
                c.setFont("Inter-Bold", 8.35)
                c.drawString(x + 16, y + 2.23, f"{reading.day:02d}")
                note_color = RUST if reading.is_leap else NAVY
                draw_fitted(c, en_dash_ranges(reading.ot_long), ot_x, y + 2.23, "Inter", 8.35, ps_x - ot_x - 3, NAVY)
                draw_fitted(c, en_dash_ranges(reading.psalm), ps_x, y + 2.23, "Inter", 8.35, pr_x - ps_x - 3, NAVY)
                draw_fitted(c, en_dash_ranges(reading.proverbs), pr_x, y + 2.23, "Inter", 8.35, nt_x - pr_x - 3, note_color)
                draw_fitted(c, en_dash_ranges(reading.nt_long), nt_x, y + 2.23, "Inter", 8.35, x + col_w - nt_x - 4, NAVY)
                _link_row(c, reading.url, x + 14, y, x + col_w, y + row_h)

        c.setFillColor(TEAL)
        c.rect(24, 52, 744, 1, stroke=0, fill=1)
        c.setFont("Inter-Bold", 8.5)
        c.drawString(24, 35, "Reading plan credits")
        c.setFillColor(NAVY)
        c.setFont("Inter", 8.5)
        c.drawString(117, 35, "The John MacArthur Study Bible and Phil Johnson")
        c.setFillColor(TEAL)
        c.setFont("Inter-Bold", 9)
        c.drawRightString(768, 35, pager)
        c.setFillColor(NAVY)
        c.setFont("Inter", 7.5)
        c.drawString(24, 20, "Feb 29 (leap years only): Psalm 90; Ecclesiastes 3:1–8")
        c.showPage()
    c.save()


# --- twelve letter pages --------------------------------------------------

def write_monthly_sheet(template: dict[tuple[int, int], DayReading], path: Path) -> None:
    width, height = 612, 792
    c = canvas.Canvas(str(path), pagesize=(width, height))
    c.setTitle("Daily Bible Reading Plan • Monthly")
    c.setAuthor("FBC Henrietta")
    c.setSubject("Romans 45 / FBC Henrietta — year-free daily Bible reading plan")

    row_h = 19
    table_x, table_w = 30, 552
    header_y = 662
    for month in range(1, 13):
        days = days_for_month(month, template, include_leap=True)
        c.setFillColor(TEAL)
        c.rect(30, 764, 552, 2, stroke=0, fill=1)
        c.setFont("Inter-Bold", 10)
        c.drawString(30, 743, "ROMANS 4:5    /    DAILY BIBLE READING PLAN")
        c.setFillColor(NAVY)
        c.setFont("Merriweather-Bold", 34)
        c.drawString(30, 704, MONTH_FULL[month - 1])
        c.setFont("Inter", 10)
        c.drawRightString(582, 705, "Select a row to read on ESV.org.")

        c.setFillColor(TEAL)
        c.rect(table_x, header_y, table_w, 25, stroke=0, fill=1)
        c.setFillColor(WHITE)
        c.setFont("Merriweather-Bold", 9)
        for label, x in (
            ("DAY", 39),
            ("OLD TESTAMENT", 84),
            ("PSALM", 253),
            ("PROVERBS", 337),
            ("NEW TESTAMENT", 429),
        ):
            c.drawString(x, header_y + 7.25, label)

        for i, reading in enumerate(days):
            y = header_y - row_h - i * row_h
            if reading.day % 2 == 1:
                c.setFillColor(ROW_GREEN_2)
                c.rect(table_x, y, table_w, row_h, stroke=0, fill=1)
            checkbox(c, 39, y + 5, 9, CHECK_2, 0.6)
            day_color = RUST if reading.is_leap else TEAL
            c.setFillColor(day_color)
            c.setFont("Merriweather-Bold", 10.3)
            c.drawString(55, y + 5.9, f"{reading.day:02d}")
            draw_fitted(c, en_dash_ranges(reading.ot_long), 84, y + 5.9, "Inter", 10.3, 253 - 84 - 4, NAVY)
            draw_fitted(c, en_dash_ranges(reading.psalm), 253, y + 5.9, "Inter", 10.3, 337 - 253 - 4, NAVY)
            draw_fitted(
                c,
                en_dash_ranges(reading.proverbs_long or reading.proverbs),
                337,
                y + 5.9,
                "Inter",
                10.3,
                429 - 337 - 4,
                RUST if reading.is_leap else NAVY,
            )
            draw_fitted(c, en_dash_ranges(reading.nt_long), 429, y + 5.9, "Inter", 10.3, table_x + table_w - 429 - 6, NAVY)
            _link_row(c, reading.url, table_x, y, table_x + table_w, y + row_h)

        if month == 2:
            c.setFillColor(RUST)
            c.setFont("Inter", 9)
            c.drawString(30, 90, "Day 29 is for leap years only  ·  Psalm 90; Ecclesiastes 3:1–8")

        c.setFillColor(TEAL)
        c.rect(30, 52, 552, 1, stroke=0, fill=1)
        c.setFont("Merriweather-Bold", 8.5)
        c.drawString(30, 35, "Reading plan credits")
        c.setFillColor(NAVY)
        c.setFont("Inter", 8.5)
        c.drawString(123, 35, "The John MacArthur Study Bible and Phil Johnson")
        c.setFillColor(TEAL)
        c.setFont("Merriweather-Bold", 9)
        c.drawRightString(582, 35, f"{month:02d}  /  12")
        c.showPage()
    c.save()


def write_pdfs(template: dict[tuple[int, int], DayReading]) -> None:
    register_fonts()
    OVERFLOW.clear()
    write_full_sheet(template, ROOT / "Bible-Reading-Plan.pdf")
    write_two_page_sheet(template, ROOT / "Bible-Reading-Plan-2-Pages.pdf")
    write_monthly_sheet(template, ROOT / "Bible-Reading-Plan-12-Pages.pdf")


def parse_generated_ics(path: Path) -> list[dict[str, str]]:
    text = unfold_ics(path.read_bytes())
    events = []
    for block in text.split("BEGIN:VEVENT")[1:]:
        fields: dict[str, str] = {}
        for line in block.split("\n"):
            if line == "END:VEVENT" or not line:
                continue
            if ":" not in line:
                continue
            key, val = line.split(":", 1)
            fields[key.split(";")[0]] = val
        events.append(fields)
    return events


def verify(template: dict[tuple[int, int], DayReading], start_year: int, end_year: int) -> None:
    errors: list[str] = []
    raw = OUT_ICS.read_bytes()
    if b"\r\n" not in raw:
        errors.append("ICS is missing CRLF line endings")
    try:
        parsed = Calendar.from_ical(raw)
        n_parsed = sum(1 for c in parsed.walk() if c.name == "VEVENT")
        if n_parsed != len(list(iter_plan_dates(start_year, end_year))):
            errors.append(f"icalendar walked {n_parsed} VEVENTs")
    except Exception as exc:
        errors.append(f"ICS did not parse: {exc}")
    if raw.splitlines(True)[-1] not in (b"\r\n", b"END:VCALENDAR\r\n"):
        pass
    events = parse_generated_ics(OUT_ICS)
    expected_dates = list(iter_plan_dates(start_year, end_year))
    if len(events) != len(expected_dates):
        errors.append(f"ICS has {len(events)} events, expected {len(expected_dates)}")

    by_start = {}
    for ev in events:
        by_start[ev["DTSTART"]] = ev

    leap = leap_day_reading()
    for day in expected_dates:
        key = day.strftime("%Y%m%d")
        ev = by_start.get(key)
        if ev is None:
            errors.append(f"Missing event for {day.isoformat()}")
            continue
        if ev.get("UID") != uid_for(day):
            errors.append(f"UID mismatch on {day.isoformat()}: {ev.get('UID')}")
        nxt = (day + timedelta(days=1)).strftime("%Y%m%d")
        if ev.get("DTEND") != nxt:
            errors.append(f"DTEND mismatch on {day.isoformat()}: {ev.get('DTEND')}")
        if day.month == 2 and day.day == 29:
            if ev.get("SUMMARY") != leap.summary:
                errors.append(f"Leap SUMMARY wrong: {ev.get('SUMMARY')}")
            if "Psalm 90" not in ev.get("DESCRIPTION", "") or "Ecclesiastes 3:1-8" not in ev.get("DESCRIPTION", ""):
                errors.append("Leap DESCRIPTION missing Psalm 90 / Ecclesiastes 3:1-8")
            if leap.url not in ev.get("URL", ""):
                errors.append(f"Leap URL wrong: {ev.get('URL')}")
        else:
            src = template[(day.month, day.day)]
            if ev.get("DESCRIPTION") != src.description:
                errors.append(f"DESCRIPTION mismatch on {day.isoformat()}")
            if ev.get("URL") != src.url:
                errors.append(f"URL mismatch on {day.isoformat()}")
            if ev.get("SUMMARY") != src.summary:
                errors.append(f"SUMMARY mismatch on {day.isoformat()}")

    # Non-leap years must not invent Feb 29 or shift March 1.
    for year in range(start_year, end_year + 1):
        try:
            date(year, 2, 29)
            is_leap = True
        except ValueError:
            is_leap = False
        has = f"{year}0229" in by_start
        if is_leap and not has:
            errors.append(f"Missing leap day {year}-02-29")
        if not is_leap and has:
            errors.append(f"Unexpected Feb 29 in non-leap {year}")
        mar1 = template[(3, 1)]
        ev = by_start.get(f"{year}0301")
        if ev and ev.get("DESCRIPTION") != mar1.description:
            errors.append(f"March 1 {year} shifted away from the template")

    if f"{start_year}0101" not in by_start or f"{end_year}1231" not in by_start:
        errors.append("ICS does not span the full requested range")

    uids = [ev["UID"] for ev in events]
    if len(uids) != len(set(uids)):
        errors.append("Duplicate UIDs")

    # PDFs: year-free titles, leap-day row present, no weekday names.
    for name, pages in (
        ("Bible-Reading-Plan.pdf", 1),
        ("Bible-Reading-Plan-2-Pages.pdf", 2),
        ("Bible-Reading-Plan-12-Pages.pdf", 12),
    ):
        pdf = ROOT / name
        if not pdf.exists():
            errors.append(f"Missing {name}")
            continue
        reader = PdfReader(str(pdf))
        if len(reader.pages) != pages:
            errors.append(f"{name} has {len(reader.pages)} pages, expected {pages}")
        title = (reader.metadata.title or "") if reader.metadata else ""
        if re.search(r"20\d{2}", title):
            errors.append(f"{name} title still has a year: {title!r}")
        text = "\n".join((p.extract_text() or "") for p in reader.pages)
        if "2027 Daily" in text or "2027    /" in text:
            errors.append(f"{name} still shows a year-specific header")
        if "Ecclesiastes 3:1" not in text and "Ec 3:1" not in text:
            errors.append(f"{name} is missing the leap-day Ecclesiastes reading")
        if "Leap" not in text and "leap" not in text:
            errors.append(f"{name} is missing a leap-year note")
        # 12-page original had weekday names; year-free sheets must not.
        if name.endswith("12-Pages.pdf"):
            if re.search(r"\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun)\b", text):
                errors.append("12-page PDF still contains weekday names")

    hard_overflow = []
    for item in OVERFLOW:
        scale = float(item.rsplit("scale", 1)[1].strip(" )"))
        if scale < 0.85:
            hard_overflow.append(item)
    if hard_overflow:
        errors.append("PDF text does not fit:\n  " + "\n  ".join(hard_overflow))

    if errors:
        print("VERIFY FAILED")
        for e in errors:
            print(" -", e)
        raise SystemExit(1)
    print(f"VERIFY OK  events={len(events)}  years={start_year}-{end_year}  leap days={[d.isoformat() for d in expected_dates if d.month==2 and d.day==29]}")
    if OVERFLOW:
        print(f"Note: {len(OVERFLOW)} PDF strings were horizontally scaled to fit (all ≥ 0.72).")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--end-year", type=int, default=END_YEAR, help="Last year to include (default from END_YEAR)")
    parser.add_argument("--start-year", type=int, default=START_YEAR)
    args = parser.parse_args(argv)
    if not SOURCE_ICS.exists():
        raise SystemExit(f"Missing template {SOURCE_ICS}")
    template = parse_source_plan(SOURCE_ICS)
    write_ics(template, args.start_year, args.end_year)
    write_pdfs(template)
    verify(template, args.start_year, args.end_year)
    print(f"Wrote {OUT_ICS.name}")
    print("Wrote Bible-Reading-Plan.pdf, Bible-Reading-Plan-2-Pages.pdf, Bible-Reading-Plan-12-Pages.pdf")


if __name__ == "__main__":
    main()
