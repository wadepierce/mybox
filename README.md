# Romans 45 Bible reading plan

FBC Henrietta’s daily Bible reading (four tracks a day: Old Testament, Psalm, Proverbs, New Testament). Readings follow the MacArthur Daily Bible / Phil Johnson plan. Calendar apps subscribe to the raw `.ics` file on `main`; a change takes effect only after it is pushed.

## Subscribe (permanent calendar)

One file covers 2027 through 2030. Subscribe once:

https://github.com/wadepierce/mybox/raw/refs/heads/main/romans45-reading-plan.ics

Year-specific files (`romans45-reading-plan-2026.ics`, `romans45-reading-plan-2027.ics`) are kept as an archive. New subscriptions should use the permanent file above.

## Printed sheets

Year-free PDFs (month and day only; no weekday names):

- `Bible-Reading-Plan.pdf` — one 11×17 page, abbreviated book names
- `Bible-Reading-Plan-2-Pages.pdf` — six months per 11×17 page, full book names
- `Bible-Reading-Plan-12-Pages.pdf` — one letter-size page per month

Each row links to that day’s passages on ESV.org. The 2027-dated PDFs are archived beside them.

**Leap day:** February 29 is a special reading (Psalm 90; Ecclesiastes 3:1–8), not a shifted regular day. Non-leap years skip Feb 29. The printed sheets include the Feb 29 row with a leap-year note.

## Refresh / extend the calendar

1. In `scripts/generate_reading_plan.py`, set `END_YEAR` (and `START_YEAR` if needed).
2. To change the leap-day passages, edit the `LEAP_DAY` block at the top of that file.
3. Install deps and regenerate:

```bash
python3 -m pip install reportlab pypdf icalendar
python3 scripts/generate_reading_plan.py
```

PDF fonts in `scripts/fonts/` are Inter and Merriweather (SIL Open Font License).

The generator copies the 365 ordinary days from `romans45-reading-plan-2027.ics` (month and day, never shifting) and writes:

- `romans45-reading-plan.ics`
- `Bible-Reading-Plan.pdf`
- `Bible-Reading-Plan-2-Pages.pdf`
- `Bible-Reading-Plan-12-Pages.pdf`

Event `UID`s are stable per date (`YYYY-MM-DD@romans45-reading-plan`), so extending the range later does not duplicate days calendar clients already imported. Commit and push to `main` so subscribers pick up the new years.
