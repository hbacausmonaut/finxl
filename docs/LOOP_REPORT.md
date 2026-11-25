# LOOP_REPORT.md: parser v1.1 (CHAT_HANDOFF item 7)

*Written by Claude Code. Newest entry first. Format: `docs/PARSER_PLAN.md`, "Reporting".*

---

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
- **Usage reading doesn't work in this session yet.** No `usage.json` was written. This session was opened on the parent folder (`Code Projects`), so the project's `.claude/settings.local.json` isn't loaded; the desktop app may also not run status lines. Fix to try: open the item 7 sessions on `FinXL\code`. Until then, Claude Code asks Harsh for the `/usage` numbers before each chunk (PARSER_PLAN fallback).
