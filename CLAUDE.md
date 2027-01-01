# RW_Wade-Mybox — Claude Project Notes
_Last updated: 2027-01-01_

## Project Overview
Hosts the FBC Henrietta “Romans 45” Bible reading plan: a permanent calendar (`romans45-reading-plan.ics`, 2027–2030) plus year-free PDF sheets. Calendar apps subscribe to the raw `.ics` on `main`, so a fix takes effect only after it is pushed. Year-specific ICS/PDF files are kept as an archive. No server code yet.

## Tech Stack
- Python 3 generator (`scripts/generate_reading_plan.py`) using ReportLab for PDFs.

## Commands
```bash
python3 -m pip install reportlab pypdf icalendar
python3 scripts/generate_reading_plan.py
```
Change `END_YEAR` in the generator (or pass `--end-year`) to extend the subscription calendar.

## Project Structure
- `romans45-reading-plan.ics` — permanent calendar (subscribe to this)
- `romans45-reading-plan-2026.ics`, `romans45-reading-plan-2027.ics` — year archives
- `Bible-Reading-Plan.pdf`, `Bible-Reading-Plan-2-Pages.pdf`, `Bible-Reading-Plan-12-Pages.pdf` — year-free sheets
- `2027-Bible-Reading-Plan*.pdf` — 2027-dated sheet archives
- `scripts/generate_reading_plan.py` — rebuilds the permanent ICS and year-free PDFs from the 2027 template
- `scripts/fonts/` — Inter and Merriweather (OFL) used by the PDFs

## Conventions & Notes
- Follow the global rules in `~/.claude/CLAUDE.md` and the repo naming convention in `D:\GitHub\REPO-CONVENTION.md`.
- **Railway auto-deploys from `main`** — commit & push when done, then share the live URL.
- ICS files must keep CRLF line endings (see `.gitattributes`).
- Permanent-file event `UID`s are `{YYYY-MM-DD}@romans45-reading-plan`. Do not change a date’s UID when regenerating.
- Ordinary days are copied month-for-day from `romans45-reading-plan-2027.ics` and must not shift around Feb 29.
- Leap-day reading lives in the `LEAP_DAY` dict in the generator (Psalm 90; Ecclesiastes 3:1–8).
- When editing a year-archive calendar file, keep each existing event `UID`, keep CRLF line endings, and change the label, the passage link, the "All passages" line and the `URL` line together. Check that each of the four reading tracks continues from the day before and reaches the true end of each chapter.
- Year-free PDFs must not include a year or weekday names tied to a specific year.

## Maintenance
Update this file in the same commit when the overview, stack, commands, structure, or a lasting convention changes. Keep it short: version history belongs in CHANGELOG.md, and lessons that apply across repos belong in the Second Brain vault. Commit and push every finished change.
