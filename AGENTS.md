# AGENTS.md

## Git Workflow
- Work directly on `main` only. Production is read-only for diagnosis. Get explicit approval before pushes, deployments, shared writes, workflow triggers or live notifications.
- Never open pull requests or create feature branches, and don't ask about PRs.
- `.github/workflows/scrape.yml` runs both groups daily, merges, pushes the snapshot and can trigger `fix-scrapers.yml`. The repair job uploads a seven-day `scraper-fix-<sha>` artifact instead of pushing. Inspect the patch as untrusted input, compare its base with current trunk, then `git apply --check scraper-fix.patch` in a clean checkout. Reproduce the failed scrape and verify the proposed fix before landing on `main`. Dry runs skip upload.

## Local checks
- Use `python3` (CI 3.12; no active venv assumed). In an isolated environment run `python3 -m pip install -r requirements.txt`; JS scraping also needs `python3 -m playwright install chromium`. Set `export TZ=Europe/Bucharest` for calendar boundaries. Keep secrets out of fixtures; even `tests/conftest.py` loads `.env`.
- `python3 main.py --dry-run` lists scheduled scrapers; add `--group 1` or `--group 2` to debug membership. Never combine with `--merge`: merge takes precedence and overwrites the snapshot.
- Run `python3 -m pytest -q tests/test_group_merge.py tests/test_dedup.py` plus the touched source's fixture tests; broader suite: `python3 -m pytest tests/`. Use saved HTML and mock fetches, not live ticket sites.
- `python3 main.py` and actual group runs scrape live and can use paid enrichment. `python3 scripts/test_full_flow.py` is integration, not a unit test; `--alert` and `--alert-only` send mail. Use `python3 scripts/test_auto_fix.py --list` for available cases only.

### Web (Next.js)
- **Dev server**: `cd web && TZ=Europe/Bucharest pnpm dev` or `amp orb services ensure` from root in an orb. Block outbound analytics during proof.
- **Build**: `cd web && pnpm build`
- **Install deps**: `cd web && pnpm install`

## Architecture
- **main.py**: runs scrapers, deduplicates, enriches and records errors. Merge requires both `artifacts/events_group_{1,2}.json` files and category-specific `successful_sources`. Replace only successful sources; retain failed/skipped schedules, dedup fresh and retained rows together, then remove past dates.
- **models.py**: `Event` dataclass (core fields plus `spotify_url`, `description`, `description_source`, `image_url`, `video_url`)
- **scrapers/**: Site-specific scrapers returning `list[Event]`
  - `music/`, `theatre/`, `culture/` subdirectories by category
- **services/**: Shared utilities (http, spotify, dedup, email, enrichment)
- **web/public/data/events.json**: published input to `web/src/app/page.tsx`, not a scratch file. A read/parse error silently looks like zero events. Check the three `*_events` arrays, date cutoff and snake_case mapping before debugging React.
- **tmp/**: Test data, screenshots, debug output (gitignored)
- **web/**: Next.js frontend ("Cultură la plic")
  - `src/app/`: App router pages and layout
  - `src/components/`: React components (EventCard, EventCalendar, EventList, Header)
  - `src/components/ui/`: neobrutalism.dev UI components
  - `src/types/`: TypeScript types (Event)

## Code Style
- Python 3.11+ with type hints (`str | None`, `list[Event]`)
- Dataclasses for models, absolute imports from project root
- Each scraper exposes a `scrape() -> list[Event]` function
- Use `services/http.fetch_page(url, needs_js=bool)` for HTTP requests
- Env vars: `SPOTIFY_*`, `GEMINI_API_KEY`, `RESEND_API_KEY`, `NOTIFY_EMAIL`

## Scraper Development
- **Page inspection**: Use Chrome DevTools MCP when available to inspect rendered structure.
- **Runtime scraping**: Use `services/http.fetch_page()` with Playwright for JS-rendered pages
- **Skill**: Load `generating-scrapers` when available for the full workflow.

## Proof
- Use `proving-changes` when available. Reproduce on unchanged code and repeat after with identical fixtures and date. Compare actual output keys, dates, venue/time and per-source counts, not just exit status. Exercise a blocked ticket site with a retained first-party time, an overlapping fresh row and an unrelated event. Remove one disposable group: expect refusal and unchanged snapshot bytes.
- For web changes record before/after video selecting a populated calendar day, opening a card and reloading its dated `eventId` link; verify URL and modal against JSON. Try an unknown ID (no modal) and another day. For performance report median merge time over repeated equal-size inputs or day-to-list latency, sample count and any untested live paths.
