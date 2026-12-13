# RW_Wade-Mybox — Claude Project Notes
_Last updated: 2026-12-12_

## Project Overview
Currently just hosts Bible reading-plan calendar files, one per year (`romans45-reading-plan-2026.ics`, `romans45-reading-plan-2027.ics`). Calendar apps subscribe to the raw file on `main`, so a fix takes effect only after it is pushed. No server code yet — expand this overview when the app is built out.

## Tech Stack
- _Not yet determined — fill in as the project takes shape._

## Commands
_No build scripts detected — see Project Structure._

## Project Structure
- `romans45-reading-plan-2026.ics`
- `romans45-reading-plan-2027.ics` — same readings on 2027 dates, with its own event UIDs

## Conventions & Notes
- Follow the global rules in `~/.claude/CLAUDE.md` and the repo naming convention in `D:\GitHub\REPO-CONVENTION.md`.
- **Railway auto-deploys from `main`** — commit & push when done, then share the live URL.
- DB migrations run on deploy; create migration files rather than relying on a local DB where applicable.
- When editing a calendar file, keep each existing event `UID`, keep CRLF line endings, and change the label, the passage link, the "All passages" line and the `URL` line together. Check that each of the four reading tracks continues from the day before and reaches the true end of each chapter.
- _Scaffolded 2026-06-17 from repo manifests/README — verify the Overview and enrich with real gotchas as you work._

## Maintenance
Update this file in the same commit when the overview, stack, commands, structure, or a lasting convention changes. Keep it short: version history belongs in CHANGELOG.md, and lessons that apply across repos belong in the Second Brain vault. Commit and push every finished change.
