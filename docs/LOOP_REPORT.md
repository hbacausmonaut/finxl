# LOOP_REPORT.md: parser v1.1 (CHAT_HANDOFF item 7)

*Written by Claude Code. Newest entry first. Format: `docs/PARSER_PLAN.md`, "Reporting".*

---

### Chunk C0.3: 2026-11-25: scoreboard
Set(s): INFY only (tool test)            Commit: `be17541`
Usage: 5h 34% → 37% · 7d 47% → 48%  (estimate was 10–15%)
What changed: `dev/tests/scoreboard.py`. A **run** stage (finxl.run per company, consolidated, saves a snapshot plus NSE/Screener revenue) and a **score** stage (offline from snapshots). Scores as in PARSER_PLAN 0.3, with these definitions made concrete:
- `headline_fill`: expected years = years with a report on Screener, plus the comparative year before the first report; years whose reports have no consolidated statements are left out.
- `junk_rows`: an empty row counts as a heading only if it heads valued rows within the next 4 rows, isn't cut off mid-label (ends with a comma, hyphen, "and", "of", "or", or the next row starts lowercase), isn't a statement title and isn't a garbled label.
- `split_rows` on GOLD: a gold line item is split when its gold-year value and its prior-year value (as printed by the prior year's own report) sit on different rows.
- `gold`: `dev/gold.py` check; SYMPHONY (#96) is the known failure.

Tool check on INFY: FY2025–26 all scores clean; GOLD path (FY2024–26) finds **1 split of 125 gold items**: "Profit before exceptional item and tax", whose FY2025 value sits on the "Profit before tax" row because the FY2025 report had no exceptional item. That's the pattern Harsh saw in the INFY workbook. Gold check: PASS.

### Chunk C0.2: 2026-11-25: test sets
Set(s): none            Commit: `25fab8b`
Usage: 5h 31% → 34% · 7d 47% → 47%  (estimate was 5–8%)
What changed: `dev/scripts/build_sets.py`, `dev/tests/sets/{n50,n100,holdout}.json`, TEST_LOG section "Item 7 test sets". NSE index lists downloaded 2026-11-25. N50 = 38 non-financial companies, N100 = 77, HOLDOUT = 20 (seed 20261125, frozen). REITs/InvITs are left out (EMBASSY was in the first draw, so the holdout was drawn once more before any output existed).

**Usage reading:** solved without the status line. The desktop app's `get_usage` tool reports the 5-hour and weekly percentages. The status-line script stays for terminal sessions.

### Chunk C0.1: 2026-11-25: Phase 0 setup
Set(s): none (setup only)            Commits: `4eb74f6` (plan docs), `4360a3b` (status line), `833fe6b` (year limits)
Usage: 5h ? → ? · 7d ? → ? (not readable yet; see "Open questions")
Scores: none yet (scoreboard comes in C0.3)

What changed:
- **Python environment:** `.venv` on Python 3.12.10 (same as the Docker image), from `requirements.txt` + `dev/requirements-dev.txt`. PyMuPDF 1.28.0. `pytest dev/tests`: 2 passed. Web dependencies installed for typechecking (`web/node_modules`).
- **Usage status line:** `.claude/statusline-usage.js` (Node), registered in `.claude/settings.local.json`. Each update writes `.claude/usage.json` (`five_hour_pct`, `five_hour_resets_at`, `seven_day_pct`, `seven_day_resets_at`, `written_at`) and prints `5h 23% · 7d 41%`. Tested with sample input. The script is tracked in git; `settings.local.json` and `usage.json` stay local.
- **Product limit:** `MAX_YEARS` default 10; new `MIN_FY` (default 2017). The API refuses runs starting before FY2017, hides older reports from `/api/companies/{t}/reports`, and returns `limits.minFy` in `/api/config`. The New run page defaults to 10 years. Checked with the FastAPI test client (2016–2020 and 2014–2026 refused; 2017–2027 refused as 11 years); `tsc` passes. `.env.example` and DEPLOY.md updated. **Not pushed:** pushing `main` deploys the web app to Vercel, so it waits for Harsh.

Companies affected: none (no parser change).
Rejected attempts: none.
Synonyms for review: none.

Open questions for chat:
- ~~Usage reading in this session~~ solved in C0.2 (`get_usage` tool).
