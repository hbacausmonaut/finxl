# LOOP_REPORT.md: parser v1.1 (CHAT_HANDOFF item 7)

*Written by Claude Code. Newest entry first. Format: `docs/PARSER_PLAN.md`, "Reporting".*

---

### (S) prep during the Phase 1 review wait: 2026-11-29 04:05–07:25 (LEAD)
**N100 first scores** (77 companies, on `loop/integration` `c414330`; no earlier N100 baseline existed, so this is N100's reference): headline_fill 91.1, scale_errors 1 of 640 (+1 NSE outlier), split_rows 429, junk_rows 379, empty_rows_pct 32.3 (split suspect 5.8), confirmed_pct 95.0, green_pct 97.3. Weakest metrics: PBT 76.4, Total equity 77.5, EPS 84.9. One error: VAML (listed after FY2026's reports; Screener has no annual report yet). Committed as `N100_latest.json`.
**Synonym mining rerun** on the cleaned parser, N50 + REG + N100 (133 companies, never HOLDOUT): **6,395 pairs, 289 seed candidates** (evidence ≥ 3 across ≥ 2 companies; CF 202, P&L 65, BS 22), 136 of them with a proposed tag; dropped 908 conflicting and 45 opposite pairs. Written to `engine/synonyms_pending.json` (not used by the engine). D's `seed_review.py` is measuring what each seed pair would change (gain, changed tags, pairs that disagree with arithmetic tags) for the **synonym review**; results in **`docs/SYNONYM_REVIEW_1.md`** (approving the seeds tags 545 more rows: CF 47.9 → 48.7 %; 10 pairs conflict with existing tags; LEAD recommendations included). ⏸ synonym review.
**Wave 2 prep on agents' own branches (unmerged):** D's tag-first merge for P&L + BS is READY as a prototype (`899b397`): no score worse on GOLD + N50 against `c414330`, and it fixes C's HINDUNILVR (PBT FY2018–22) and CERA regressions; the cash flow is in progress. E's tag-aware lookup is READY (`claude/e-tags-prep` `9ccef11`).

### Phase 1 verification: 2026-11-29 02:40 (LEAD) ⏸ Phase 1 review
All of Phase 1 is merged into `loop/integration` (`c414330`): A (units, scale guard, standalone fallback, unit phrasings), B (glyph repair), C (rows: wrapped labels, furniture, CF reconciliation tables, period header, statement location, legacy glyphs), LEAD fixes; plus D (tagging engine, not wired) and E (cell status). Every merge was reviewed by an independent subagent (each agent sent back once) and kept only if no score got worse. 140 tests pass. C re-review: all 7 findings fixed; location diff over 989 N50+REG reports: 15 picks changed, all corrections (BLUEDART 8, MOTHERSON 5, TRENT 2).

**Baseline (C0.4, recomputed under the chat-approved rules) → now** (`--workers 4`, all companies rerun):

| Set | headline_fill | scale_errors | split_rows | junk_rows | empty_rows_pct (split suspect) | confirmed_pct | green_pct | errors |
|---|---|---|---|---|---|---|---|---|
| GOLD | 90.8 → 90.8 | 0 → 0 | 0 → 0 | 1 → 1 | 6.3 → 6.3 (0.2) | 96.7 → 96.7 | 98.3 | gold PASS |
| N50 | 92.9 → 92.9 | 0 → 0 (1 NSE outlier) | 161 → **111** | 300 → **120** | 31.6 → **30.0** (6.3 → **5.2**) | 95.7 → **96.2** | **98.1** | 0 → 0 |
| HOLDOUT (scores only) | 92.9 → 93.0 | 13 → **5** | 78 → **57** | 136 → **110** | 34.5 → **30.5** (5.4 → **4.6**) | 94.5 → 88.8 | 90.7 | 1 → **0** |
| REG | 86.7 → **88.5** | 17 → **2** (2 NSE outliers) | 504 → **375** | 823 → **480** | 31.5 → **30.6** (5.8 → **5.1**) | 95.0 → 95.1 | **97.3** | 4 → **0** |

**PARSER_PLAN Phase 1 "done when", status:**
- `scale_errors` = 0 on N50 ✓; REG 2 left (to list), HOLDOUT 5 (flagged red, unit unclear).
- `junk_rows` = 0: **not met** (N50 120, REG 480). Most of what remains is empty headings stranded by the year merge (C's survey: ~108 of N50's original 338) and rows that only Phase 2 tags can place. Asking chat whether Phase 1 closes here with the rest moved to Phase 2/4.
- KAYNES and DIXON correct ✓; GOLD passes ✓; no score worse than baseline ✓, except: N50 headline_fill flat (HINDUNILVR PBT FY2018–22, caused by `merge_years`/`pick_row`, which D's tag-first prototype targets) and HOLDOUT confirmed_pct (by design: unit-unclear statements claim nothing; question for chat).
- Known follow-ups: midway-amounts join can still merge a bottom-aligned item with a following amount-less heading (old behaviour); `ar_extract.legacy_word` calls B's private `glyphs._known`; RELAXO FY2017 is scanned (no text layer); TRENT FY2024 Screener link is a cover letter.

**Questions for chat (Phase 1 review):** (1) approve Phase 1 with junk_rows not yet 0 (remaining junk moved to Phase 2/4)? (2) accept HOLDOUT confirmed_pct 94.5 → 88.8 (unit-unclear statements) or add an `unclear_pct` score? (3) start wave 2 (D's tag-first merge prototype is built for the P&L, unmerged, on `claude/d-tagging-624eb3` `4b4b921`; E's tag-aware lookup on `claude/e-tags-prep` `7b45540`)?
Not yet done (usage limit reached at 02:40): synonym mining rerun (N50+REG+N100), N100 scores, D's/E's prototype measurements.

### Merges 2–5: LEAD fixes, B (glyphs), D (tagging engine), E (tie-outs and cell status): 2026-11-28/29 (LEAD)
Each branch was reviewed by an independent subagent (no ticker code, no test edits, no HOLDOUT reads, ownership kept), sent back once for fixes, then merged into `loop/integration` alone and checked on GOLD + N50 + HOLDOUT (`--workers 2`).

| Merge | Commit | What | GOLD | N50 | HOLDOUT | Kept |
|---|---|---|---|---|---|---|
| 2 LEAD fixes (chat 2026-11-27) | `60a6294` | unit-unclear figures dropped where another report covers the year; scoreboard: NSE reference outliers, junk ignores rows valued only outside FY2017–26 | identical, PASS | no change apart from the new rules | no change apart from the new rules | yes |
| 3 B, glyph repair | `a2ec070` | one general repair (`engine/glyphs.py`): ligatures, rupee glyphs by context, NFKC with fraction/accent guards | identical, PASS | fill 92.8 → **93.0**, junk 315 → 313, split_suspect 6.3 → 6.2; confirmed_pct 95.7 → 95.6 (see below) | identical | yes |
| 4 D, tagging engine (wave 1) | `ca19a4f` | `engine/tagging.py` + 35 tests, **not wired in** (no score effect); N50 P&L tag coverage 75.2 %, REG 73.5 %, 0 conflicts | n/a | n/a | n/a | yes |
| 5 E, tie-outs + cell status | `66d8189` | `engine/tieouts.py`: P&L↔CF profit, CF↔BS cash, BS balance, two-report agreement; green/amber/red in `run.json`, Excel, web | identical, PASS | identical | identical | yes |

**B's confirmed_pct dip is not a loss:** N50 reads 164 more figures (ASIANPAINT, CIPLA), 132 of them confirmed; no previously confirmed figure was lost. The new figures are confirmed at a lower rate than the average, so the percentage moves by 0.1.

**Scores now on `loop/integration`, under the new rules** (baseline recomputed the same way):

| Set | headline_fill | scale_errors (reference outliers) | split_rows | junk_rows | empty_rows_pct (split suspect) | confirmed_pct | green_pct (red cells) |
|---|---|---|---|---|---|---|---|
| GOLD | 90.8 (= baseline) | 0 | 0 | 1 | 6.3 (0.2) | 96.7 | **98.3** (2) |
| N50 | 93.0 (baseline 92.9) | **0** (1; baseline 0 under the new rule, 1 under the old) | 162 (161) | 313 (300) | 32.0 (6.2) | 95.6 (95.7) | **97.6** (326) |
| HOLDOUT | 93.0 (92.9) | **5** (baseline 13) | 75 (78) | 141 (136) | 33.2 (5.4) | 88.2 (94.5) | **90.2** (1,595) |

`green_pct` (new in the scoreboard, from `tieouts.counts_from_sources`): share of merged-workbook figures proved by a report total, a tie-out between statements, or two reports agreeing. HOLDOUT's red cells come mainly from statements whose unit is unclear (still 5 scale errors); they are flagged, not presented as fact.
**Still to merge in Phase 1:** C (rows; sent back after review: rule 7 statement location and the midway-amounts join can lose data), then A's follow-up (unit phrasings "<unit> of ₹").

### Merge 1: agent A (units, scale guard, standalone fallback): 2026-11-27 (LEAD)
Branch `claude/a-units-2b7ebc` → `loop/integration` `687c1c4`. Review subagent: MERGE (no ticker code, no test edits, no HOLDOUT, ownership kept). It found one high-risk point, fixed by A before the merge: the fallback fired whenever consolidated pages weren't *located*, not only when none were *published*. It now needs no consolidated heading anywhere in the report, it is skipped in scope "both", and sheet titles say "Standalone (no consolidated statements published)" when every report used it.
What it does: units read from "₹ Mn"/"₹ Cr" and "rounded off to the nearest …"; the scale guard (Screener + neighbouring report) corrects a unit only on unique evidence, or marks the report "unit unclear" (red, no confirmed figures); a report with no consolidated statements uses its standalone ones in a consolidated run.

| Set | headline_fill | scale_errors | split_rows | junk_rows | empty_rows_pct | confirmed_pct | errors |
|---|---|---|---|---|---|---|---|
| GOLD (baseline → now) | 90.8 → 90.8 | 0 → 0 | 0 → 0 | 1 → 1 | 6.3 → 6.3 | 96.7 → 96.7 | gold PASS |
| N50 | 92.9 → 92.8 | 1 → 1 | 161 → 162 | 338 → 353 | 31.6 → 32.0 | 95.7 → 95.7 | 0 → 0 |
| HOLDOUT (scores only) | 92.9 → 93.0 | **13 → 5** | 78 → 75 | 150 → 155 | 34.5 → **33.2** | 94.5 → **88.2** | LGEINDIA now runs |

**Kept, with two worse-looking numbers explained:**
- N50: the only company that changed is **NESTLEIND** (standalone statements only). Before the merge most of its statements weren't read: headline cells filled 27 → **97 of 117**, confirmed figures 498 → 1,636, revenue within 0.1% of Screener in every year it covers. Its new junk rows are shifted-font text and the cash-flow reconciliation tables that agents B and C fix; they show up now because the statements are read at all. N50's fill falls by 0.1 only because NESTLEIND's standalone years now count as expected years.
- HOLDOUT `confirmed_pct` 94.5 → 88.2: by design, statements marked "unit unclear" no longer claim confirmed figures (PARSER_PLAN 1.6), and LGEINDIA (previously an error) is now scored. HOLDOUT outputs are not looked at, so the split between the two can't be shown. **For chat:** accept, or ask for a separate `unclear_pct` score so this is visible.
- Also from A: TRENT FY2024's Screener link is a one-page BSE cover letter (source-data gap; FY2024 comes from the FY2025 comparative). BLUEDART FY2017–24 (a subsidiary's statement picked) and MOTHERSON FY2020/FY2023 (standalone picked as consolidated) went to agent C. RELAXO FY2017 has no text layer (scanned).

### Item 8 setup and C1.4 score split: 2026-11-27 (LEAD)
**Multi-agent run started** (CHAT_HANDOFF item 8). `loop/integration` cut from the C1.3 WIP commit `e40aedf`. Agents in their own worktrees, from `loop/integration`: A units (`a-units`, medium), B symbols (`b-glyphs`, medium), C rows (`c-rows`, high), D tagging (`d-tagging`, high), E cross-checks (`e-tieouts`, medium); all Opus.
Scoreboard plumbing (`56c597f`): Screener pages and NSE/Screener reference revenue are cached once in `~/DocFetcherData/_scoreboard/` for all worktrees (seeded with the 125 baseline reference files); `--download-only`; `<SET>_latest.json` is written only with `--save-latest` (LEAD). GOLD on `loop/integration` (with the WIP scale guard) = baseline exactly, gold PASS.
Usage at start: 5h 18% · 7d 67% (caps lifted; weekly reset 2026-11-28 ~14:30 IST).

**`empty_rows_pct` split** (chat review 2026-11-26), recomputed on the saved baseline snapshots. A short-lived row (values in under half the covered years) is a **split suspect** when another row of the statement with a similar label (difflib ≥ 0.8) or a mined synonym pair fills at least one of its missing years and shares none of its years; otherwise it is **partial** (a genuinely short-lived line). The mined pairs used are frozen in `dev/tests/sets/score_pairs.json` (the 2,562 N50 pairs of 2026-11-26), so the score stays comparable.

| Set | empty_rows_pct | split_suspect_pct (target) | partial_rows_pct |
|---|---|---|---|
| GOLD | 6.3 | 0.2 | 6.2 |
| N50 | 31.6 | 6.3 | 25.4 |
| REG | 31.5 | 5.8 | 25.7 |

A sample of 25 N50 "partial" rows: mostly real one-off lines (divestment proceeds, hedge reserves, one-off tax adjustments, demerger lines), most of them in the cash flow (CF 1,239, P&L 465, BS 241). A few are wording splits whose pairs weren't mined yet ("Total tax expense", "(2) Diluted", "Trade payables" seen in one year only); tags (Phase 2) should move those, so `partial_rows_pct` may also fall.

### Chunk C1.3 (WIP): 2026-11-27: units and scale guard (started single-agent; continues as agent A, item 8)
Commit: WIP on `main` (see git log), base of `loop/integration`.
What changed so far:
- `ar_extract.UNIT_RE` reads "₹ / Lakh" with ₹ drawn in a symbol font ("H / Lakh", "` / Lakhs"): DIXON FY2024 and FY2026 had no unit read.
- New `engine/scale_guard.py`, called in `finxl.run` before merging: checks each report's revenue against Screener (the company page the run already fetches) and against the same year in the neighbouring report. It changes the unit only when the stated unit fits nothing and exactly one other unit fits ≥ 2 pieces of evidence; if revenue is > 2× off at the stated unit and no unit fits, the report is "unit unclear" (red, no confirmed figures).
- New unit `rupees` (CERA FY2017 prints whole rupees).
- Tool check: DIXON (FY2023/25/26 were 100×), CERA (FY2017 100×) and KAYNES (10×; FY2025 revenue now ₹2,722 crore) correct.
- TRENT FY2022 and SRF FY2023 still count as scale errors, but there NSE's own figure is 100× off and ours matches Screener (question for chat).
Not yet: GOLD/N50 verification, KAYNES unit read from the page, MOTHERSON and BLUEDART (uneven ratios, not a unit problem).

### Chunk C2.2 (S): 2026-11-26: first mining run (N50)
Output: `engine/synonyms_pending.json` (not used by the engine). 38 companies: **2,562 pairs**, 103 seed candidates (evidence ≥ 3 across ≥ 2 companies; CF 64, P&L 26, BS 13), 560 with a proposed tag; dropped 166 conflicts and 8 opposites.
Top pairs: "Net increase in cash…" = "Net increase/(decrease) in cash…" (18, 11 companies, `cf.net_change`); "Profit/(loss) for the year" = "Profit for the year" (9, 7, `pl.pat`); "Depreciation and amortisation expense(s)" (9, 5, `pl.dna`); "Employee benefits expense(s)" (8, 6, `pl.employee`).
Issues seen, for the review: (1) some pairs are Phase 1 garbage ("Inventories" = "Inventories (b) Financial assets", a wrapped/merged label), so mining should be rerun after Phase 1; (2) CF working-capital lines pair "(Increase)/decrease" with "Increase/(decrease)" wordings, which are the same item but must keep their printed sign; (3) the list is too long to review by hand: I propose chat reviews only the 103 seed candidates first. Nothing goes to `engine/synonyms.json` until chat approves (2.4). REG and N100 mining waits until after Phase 1.

### Chunk C0.4: 2026-11-25/26: baseline (all sets done) ⏸
Run in the background: GOLD → N50 → HOLDOUT → REG, `scoreboard.py <SET> --workers 2 --tag baseline`. Log: `dev/test_output/scoreboard/c04.log`. REG finished 2026-11-26 12:23 (slowed by the laptop sleeping overnight).
First attempt: Screener throttled the burst of lookups (22 of 38 N50 companies failed instantly with "Could not find"), and printing ₹ crashed scoring on Windows. Fixed in `7cbf739` (scoreboard only: wait-and-retry on throttling, resume, UTF-8 output); N50 then completed with 0 errors.
Usage: 5h 2% at the start of the new window · 7d 49%.

| Set | Cos | Errors | headline_fill | scale_errors | split_rows | junk_rows | empty_rows_pct | confirmed_pct |
|---|---|---|---|---|---|---|---|---|
| GOLD | 5 | 0 | 90.8 | 0 / 15 | 0 | 1 | 6.3 | 96.7 |
| N50 | 38 | 0 | 92.9 | 1 / 325 | 161 | 338 | 31.6 | 95.7 |
| HOLDOUT | 20 | 1 (LGEINDIA: listed 2025, no statements extracted) | 92.9 | 13 / 155 | 78 | 150 | 34.5 | 94.5 |
| REG | 100 | 4 (see below) | 86.7 | 19 / 836 | 504 | 993 | 31.5 | 95.0 |

REG errors: BANKBARODA (Screener lookup failed) and SBILIFE (insurer, nothing extracted) are financials, out of scope. PAGEIND and RELAXO: "no financial statements could be extracted" in a consolidated run, most likely because they publish standalone statements only; to confirm in Phase 1. REG weakest metrics: Total equity 70.3, PBT 71.8, Total expenses 79.4, Finance costs 80.7, D&A 85.9 (REG includes financials, which lower the fill).

GOLD: gold split items 4 of 561; gold check PASS (SYMPHONY #96 the known failure). GOLD includes 2 financials (BAJFINANCE, SBIN), which lower its fill.

**N50 headline fill by metric** (weakest first): Total equity 77.2, Profit before tax 77.5, Basic EPS 86.8, Finance costs 87.4, Total expenses 91.2; the rest 95–99.7.
**N50 worst companies** (where Phase 1 should look first):
- split_rows: GRASIM 39, ONGC 29, APOLLOHOSP 17, HINDALCO 16, LT 16, BHARTIARTL 7
- junk_rows: MARUTI 59, EICHERMOT 40, HINDUNILVR 23, SUNPHARMA 23, HINDALCO 18, HCLTECH 15
- empty_rows_pct: HINDUNILVR 48.9, GRASIM 47.6, APOLLOHOSP 42.9, TMPV 42.7, COALINDIA 40.7, ADANIENT 40.3
- headline_fill: NESTLEIND 69.2, BEL 70.0, BHARTIARTL 76.2, POWERGRID 79.5
- scale_errors: TRENT 1 (the only one)

HOLDOUT has scores only; its outputs are not looked at (frozen). Its scale_errors (13 of 155) are much higher than N50's, which is worth noting: N50 may flatter the parser.
Note on empty_rows_pct (~32%): it counts rows with values in fewer than half of the covered years, which includes lines that only exist in a few years. Some of it is real (rows split by wording changes), some is not a defect; Phase 1 should split this score before targeting it.

### Chunk C2.2 (S): 2026-11-25: synonym mining script
Commit: `af96f39`            Usage: 5h 40% → 41% (estimate 10–15%)
What changed: `dev/scripts/mine_synonyms.py`. It pairs rows of report FY (its FY-1 comparative column) with rows of report FY-1 (its own column) that carry the same value at about the same relative position (±20%), with a unique partner both ways, values ≥ 1. Each pair with different normalised labels is evidence. Evidence is combined across companies; conflicting pairs (a label whose partners propose different tags) and opposites ("purchase"/"sale") are dropped. Per-report parses are cached under `dev/test_output/parsed/`, keyed by a hash of the engine code. HOLDOUT is refused.
Tool check on INFY (FY2024–26): 13 pairs, e.g. "Commercial paper" = "Commercial papers", "…at the end of the period" = "…at the end of the year" (proposed `cf.cash_closing`). Weak one-off pairs ("Equity and preference securities" = "Others") stay below the seed threshold and go to review. The full mining run (N50, REG, N100) waits until the reports are downloaded. Nothing is used by the engine.

### Chunk C2.1 (S): 2026-11-25: tag list
Commit: `16b1c3b`            Usage: 5h 37% → 40% (estimate 10–15%)
What changed: `engine/concepts.json` (generated by `dev/scripts/build_concepts.py`): 161 tags for non-financial Ind AS (Schedule III Div II). P&L 59, BS 55, CF 47. Each tag has a parent, a sign, `sum_of` and seed labels. Continuing, discontinued and total profit are separate tags, as are their EPS variants. CF is a little over the planned 30–40 because it includes the common adjustment and working-capital lines. Nothing uses it yet.

**Calibration (after 3 chunks):** C0.2, C0.3, C2.1 and C2.2 each used about 1–3% of the 5-hour window, against estimates of 5–15%. So the plan's estimates are roughly **4× too high** for setup work. Parser-fixing chunks are likely to cost more; I'll re-measure on C1.1.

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
