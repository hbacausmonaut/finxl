# PARSER_PLAN.md: parser v1.1 (approved by Harsh, 2026-11-25)

*Written by the planning chat. This is CHAT_HANDOFF item 7. Read `CLAUDE.md` and `docs/CHAT_HANDOFF.md` first.*

## Goal
Make the extracted statements **clean and aligned across years**: one row per line item, no junk rows, no wrong units, and every Summary metric filled. Once this is done, the next stages are a pre-extracted database (Nifty 50, then Nifty 100), then the features (ratios, charts, MCP).

## Scope (Harsh's decisions, 2026-11-25)
- **Years: FY2017–FY2026 only (10 years).** The product is limited to 10 years until Harsh says otherwise.
- **Companies: non-financial only.** Banks, NBFCs and insurers are out of this round and get a separate update. Keep their current behaviour; don't break them, but don't fix them either.
- **Summary sheet = the standardised sheet.** It exists but isn't filled reliably. Fill it from the new tags (Phase 2). Don't add new sheets or redesign the Excel; the Excel redesign is still V2.
- **No local AI model.** No embedding or small model is added. Leftover labels are resolved by Claude Code inside its session (Harsh's subscription), and the answers are stored. The server never calls AI at runtime for this work.
- **Free only.** Nothing that costs money.

## The root cause (read before coding)
Rows break because `finxl.merge_years` keys rows by **heading context + normalised label text** (`f"{context}|{nl}#n"`), with fallbacks:
- `match_by_value`
- `match_by_position`
- `difflib` at 0.92, but only within the same heading context

Any change in wording, heading, glyph or case, and any wrapped label, creates a new half-empty row. Glyph problems are fixed one company at a time (`SHIFT_LIGATURES`; HCLTECH's `ႇ` in `ar_extract`).

**Don't fix this with "merge rows with similar names".** In RELIANCE FY2022, two rows are both called "Profit for the year" but show 66,184 (continuing operations) and 67,845 (including discontinued). They are different items. Rows must be matched by **meaning**: a tag plus its role in the arithmetic.

Evidence files from Harsh: `KAYNES_Financials_FY2022-FY2026.xlsx` and `RELIANCE_Financials_FY2014-FY2026.xlsx` (live beta runs; the RELIANCE patterns are listed in CHAT_HANDOFF "Parser cleanup after the first live runs"). KAYNES shows a **10× unit error**: the values are ₹ million labelled ₹ crore (FY2025 revenue shows 27,217.52; the real figure is about ₹2,722 crore). The Quality sheet still says 95.7% confirmed.

---

## Phase 0: Scoreboard and test sets (no parser changes)
Build the measuring tools first, so every later change is judged on what a user actually sees.

**0.1 Product limit.** Set `MAX_YEARS=10`, and make FY2017 the earliest year the API and UI accept. That's a small API/UI change; nothing else in the UI.

**0.2 Test sets** (in `dev/tests/`; record each list and why in TEST_LOG):
- **N50:** the Nifty 50 non-financial companies, FY2017–26, consolidated. Pull the current index list; record the date of the list.
- **N100:** the Nifty 100 non-financial companies, used in Phase 4.
- **REG:** the existing 100-company regression set, restricted to FY2017–26 for the new scores.
- **GOLD:** the existing gold set.
- **HOLDOUT:** 20 non-financial companies that are in none of the sets above (e.g. from Nifty Midcap 150), picked once with a fixed seed, then **frozen**. **Never** look at holdout outputs while fixing. Only report their scores.

**0.3 `dev/tests/scoreboard.py`:** one command that runs a set and prints and saves these scores per set:

| Score | Definition | Target at the end |
|---|---|---|
| `headline_fill` | % of (company, year) cells filled for every Summary metric: Revenue, Total income, Total expenses, Finance costs, D&A, PBT, Net profit, Basic EPS, Total equity, Total assets, CFO, CFI, CFF. A year the company didn't exist is excluded. | 100% on N50 (any exception listed with a reason) |
| `scale_errors` | (company, year) where revenue differs from NSE XBRL, or else Screener, by a factor outside 0.5–2 | 0 |
| `split_rows` | Within one statement, two rows that cover complementary years with the same tag (from Phase 2); before tags exist, two rows with near-identical normalised labels and no year in common. On GOLD: gold items that land on more than one row. | 0 on GOLD; report the count for the other sets |
| `junk_rows` | Rows with no value in any year that aren't a recognised section heading, plus rows flagged junk | 0 |
| `empty_rows_pct` | % of non-heading rows filled in under half the years they could be | Report and trend down |
| `confirmed_pct` | The existing "matches the report's own totals" | ≥ 95%, never lower than baseline |
| `gold` | The existing gold check | Pass (Symphony #96 is the known exception) |

**0.4 Baseline.** Run every set and write the numbers to `docs/LOOP_REPORT.md` (format below). Commit.

**Regression scope on the new laptop** (answers the 2026-11-25 question): there's no PDF cache yet.
- Each round: run GOLD plus the companies the round touches.
- At the end of each phase: run REG in full, in the background.
- If disk is tight, ask Harsh before deleting anything.

---

## Phase 1: Clean the input (general rules only)
Each item is a general rule. No `if ticker == ...`.

1. **Glyph repair, one general mechanism.**
   - NFKC-normalise every label.
   - For any token containing characters outside Latin letters, digits and normal punctuation (e.g. `reclassi昀椀ed`, `Eႇect`), find the dictionary word (`label_words.txt` plus the words seen across all test outputs) that matches when the odd run is replaced by one of `fi, fl, ff, ffi, ffl`.
   - Rupee-glyph tokens (`J`, `H`, `` ` ``, `I`, `R` where ₹ belongs: before numbers, in "(in ₹)", in column headers) map to ₹.
   - Fold `SHIFT_LIGATURES` and the HCLTECH special case into this mechanism, and keep their tests passing.
2. **Join wrapped labels.** A label line with no numbers, followed by a line that continues it (starts lowercase, starts with a connector such as "and/of/or/to", or the first line ends with a comma/hyphen/"and"/"of"), and where the second line carries the numbers, becomes one row. Applies inside the parser (`ar_extract`), before `merge_years`.
3. **Drop page furniture and repeated headings.**
   - Navigation strips ("Corporate 02 Management 55 148 Financial 256…").
   - Running headers.
   - The statement's own title repeated ("STATEMENT OF PROFIT AND LOSS").
   - A heading repeated with a different case or an asterisk.

   A page number must never become a value.
4. **Rows from another statement.** A line item that belongs to a different statement (e.g. "Intangible assets under development" inside a P&L) is dropped from that statement. Decide by section vocabulary, not by company.
5. **Period header.** Year-end labels come from the balance-sheet date, never from a "1st April" date (the RELIANCE "Apr 2015" bug).
6. **Units and the scale guard.**
   - Improve `detect_unit` and `fill_missing_units` so KAYNES's unit is read.
   - Then add a guard: per (company, year), compare revenue with NSE XBRL, or else Screener.
     - If **exactly one** factor in {10, 100, 1,000, 100,000} brings it within 2%, **and** the same factor fits at least 2 years of that report, correct the unit and log it.
     - Otherwise mark the statement **red** ("unit unclear") and don't claim it's confirmed.
   - Per-share rows keep their existing exemption.

**Done when:** `junk_rows` = 0 and `scale_errors` = 0 on N50 and REG; KAYNES and DIXON are correct; no other score worse than baseline; GOLD passes. Commit, update LOOP_REPORT, and wait for chat review.

---

## Phase 2: Match rows by meaning (tags), and fill the Summary
**2.1 Tag list.** Create `engine/concepts.json`: the standard line items for **non-financial Ind AS (Schedule III Div II)**, per statement (P&L about 40–60, BS about 50–70, CF about 30–40). Each item has:
- `id` (e.g. `pl.revenue_ops`, `pl.other_income`, `pl.total_income`, `pl.cost_materials`, `pl.purchases_stock`, `pl.change_inventories`, `pl.employee`, `pl.finance_costs`, `pl.dna`, `pl.other_expenses`, `pl.total_expenses`, `pl.pbt_before_exceptional`, `pl.exceptional`, `pl.share_assoc_jv`, `pl.pbt`, `pl.tax_current`, `pl.tax_deferred`, `pl.tax_total`, `pl.pat_continuing`, `pl.pat_discontinued`, `pl.pat`, `pl.oci_not_reclass`, `pl.oci_not_reclass_tax`, `pl.oci_reclass`, `pl.oci_reclass_tax`, `pl.oci_total`, `pl.tci`, `pl.pat_owners`, `pl.pat_nci`, `pl.oci_owners`, `pl.oci_nci`, `pl.tci_owners`, `pl.tci_nci`, `pl.eps_basic`, `pl.eps_diluted`, and the continuing/discontinued EPS variants)
- `statement`, `parent` (for sub-items), `sign`
- `sum_of` (which ids add up to it, for the arithmetic role)
- a few seed labels

Use the MCA Ind AS taxonomy labels as the vocabulary where helpful. Continuing, discontinued and total profit are **separate** ids.

**2.2 Synonym mining (the parser teaches itself).** Write `dev/scripts/mine_synonyms.py`:
- Across N50, REG and N100, every year appears in two reports (its own report, and the next report's comparative column).
- For each (company, statement, year), pair rows from the two reports that carry the **same value** (within rounding) at **compatible positions**, ignoring values under 1.
- Every pair with different normalised labels is evidence that those labels mean the same thing.
- Combine the evidence across companies, and drop pairs that conflict, e.g. one label pairing with two different tags.
- Output: `engine/synonyms_pending.json`, each entry being `{label_a, label_b, proposed_id, evidence_count, example_companies}`.

**2.3 Tagging order** (`engine/tagging.py`). For each parsed row, in this order:
1. Exact normalised match in `engine/synonyms.json` (approved list only).
2. **Arithmetic role:** use the footing groups `quality._foot` already builds. E.g. the row equal to total income − total expenses (± exceptional) is a PBT id; rows that sum to "Total expenses" are expense ids; the line after tax that equals PBT − tax is `pl.pat` or `pl.pat_continuing`.
3. Section and position (which section heading it's under, and its order).
4. **Leftovers:** write them to `engine/tag_queue.json`. Claude Code resolves them inside its session (it reads the label, neighbours, values and the PDF page if needed) and appends its answers to `synonyms_pending.json` with `source: "claude-code"`. **No runtime AI.**
5. Rows still untagged stay as company-specific rows under their parent tag. They're not lost.

**2.4 Approval gate for synonyms.** Only `engine/synonyms.json` is used by the engine. Moving entries from pending to approved happens **only after chat review**:
- Claude Code lists the batch in LOOP_REPORT ("Synonyms for review").
- Chat replies with approved, rejected and edited entries in CHAT_HANDOFF.
- Claude Code applies exactly that.

Seed the approved list with entries that have `evidence_count ≥ 3` across at least 2 companies and no conflicts, but still list them for review.

**2.5 Merge by tag.** In `merge_years`, the **tag is the primary key** when a row has one. Same tag means same row, whatever the wording or heading. Untagged rows use the current logic.
- The displayed label is the newest year's wording.
- Keep the restated markers, footing groups and second-reading data working (`attach_groups`, `_ridx`, `own/newest`).
- `merge_split_rows` stays as a fallback for untagged rows only.

**2.6 Fill the Summary from tags.** Replace the regex `pick_row` logic with tag lookups. Keep the current Summary metrics and formulas, and point each metric at its tagged row. One row per metric is the aim, so the Summary formulas stop pointing at a different row each year. Keep `pick_row` only as a fallback when a tag is missing, and count those fallbacks in the scoreboard.

**2.7 Order.** P&L first (the worst), then BS, then CF. Commit after each statement, with scores.

**Done when:**
- `split_rows` = 0 on GOLD
- `headline_fill` = 100% on N50 (exceptions listed)
- `empty_rows_pct` down substantially vs baseline
- every other score at or better than baseline
- HOLDOUT not worse

---

## Phase 3: Make each number prove itself
1. **Tie-outs between statements:**
   - P&L profit = the cash-flow starting profit (when the CF starts from PBT/PAT)
   - CF closing cash = BS cash and cash equivalents (allowing for the usual bank-overdraft and "other bank balances" differences)
   - BS total assets = total equity and liabilities
2. **Two reports agree:** the same year read from its own report and from the next report must match, or the cell is marked restated (the existing marker).
3. **Cell status** in `run.json` and the Excel:
   - green: proved by a total, a tie-out or two reports
   - amber: only one source
   - red: a conflict, or "unit unclear"

   Add the score `green_pct`. Keep the Excel change minimal (cell colour plus a legend line on the Quality sheet).

**Done when:** statuses appear in the app and the Excel; `green_pct` is reported per set; nothing else is worse.

---

## Phase 4: The improvement loop
Run in rounds, on the laptop, never on Railway. Order: N50 → N100 → REG (FY2017–26).

**One round:**
1. Run the set, then `scoreboard.py`.
2. Group failures by **pattern** (not by company), and pick the most frequent pattern.
3. Fix it with a **general** rule on a branch `loop/<round>-<pattern>`.
4. Rerun: the round's set + GOLD + HOLDOUT (scores only) + the companies the pattern touched.
5. **Keep the fix only if no score got worse on any set**, HOLDOUT included. Otherwise revert and record it as "tried, rejected".
6. Write the round into LOOP_REPORT and commit. Chat reviews every 5 rounds (see the schedule). **Don't merge to `main`** until chat (via Harsh) says approved.

**Rules:**
- No ticker-specific code.
- Never edit tests, gold or baselines to make a score pass. Baseline updates happen only when chat approves them.
- Never tune on HOLDOUT.
- Usage limits: see "Running schedule and usage budget".
- Ask before deleting anything on disk.

**Stop the loop when** no remaining pattern affects 2 or more companies in the current set; move to the next set.

---

## Running schedule and usage budget (added 2026-11-25, Harsh)
Harsh's Claude usage comes in **5-hour windows**. The work is split into **chunks**. Before each chunk, check the usage and start it **only if it will finish before the window reaches 95%**. When a window runs out, wait for the reset and continue on your own.

### Reading usage (set up in chunk C0.1)
Claude Code can't call `/usage` on itself, but the **status line** receives the limits as JSON: `rate_limits.five_hour.used_percentage`, `rate_limits.five_hour.resets_at`, `rate_limits.seven_day.used_percentage` and `rate_limits.seven_day.resets_at` (epoch seconds; present for Pro/Max after the first response).
- Add a project status-line script, `.claude/statusline-usage.js` (Node is installed; Python may not be, so don't depend on it), registered in `.claude/settings.local.json`.
- On every update it writes `{five_hour_pct, five_hour_resets_at, seven_day_pct, seven_day_resets_at, written_at}` to `.claude/usage.json`, and prints a short line (e.g. `5h 23% · 7d 41%`).
- Before every chunk, read `.claude/usage.json`. If it's missing or older than 10 minutes, send one short message to refresh it, then read it again. If it still can't be read, ask Harsh once for the numbers from `/usage`.

### Rules
1. **Starting a chunk:** start only if `five_hour_pct + estimate × 1.3 ≤ 95`.
   - Otherwise, pick a smaller pending chunk that fits (same phase, dependencies met).
   - Otherwise, wait until `five_hour_resets_at` plus 5 minutes.
2. **During a chunk:** commit at every checkpoint listed for that chunk. If usage reaches **92%** mid-chunk, finish the current checkpoint, commit, write "WIP: <next step>" in LOOP_REPORT, and stop until the reset.
3. **Weekly cap:** don't start a chunk while `seven_day_pct ≥ 80`. Harsh uses the same limits for his own chats; he can change this number. Write one line under Questions for chat and wait.
4. **Calibrate:** log the usage before and after each chunk in LOOP_REPORT (`usage: 5h 31% → 52%`). After 3 chunks, replace the estimates below with the measured average for similar chunks.
5. **Waiting across resets:** keep one Claude Code session open and use `/loop` (self-paced). Wake at least hourly while waiting (an idle check costs almost nothing). Resume at `resets_at` plus 5 minutes. The laptop must stay on and awake (Windows power settings: never sleep while plugged in). If `/loop` isn't available or stops working, tell Harsh and suggest a Windows Task Scheduler job that runs `claude -c -p "Continue CHAT_HANDOFF item 7 per PARSER_PLAN schedule"` at the reset times.
6. **Review stops** (marked ⏸ below): write the LOOP_REPORT entry and wait for chat's verdict under "Chat review". While waiting, you may run chunks marked **(S)**: safe preparation that doesn't change outputs or merge anything.
7. **Disk:** before chunks that download reports, check free space on the PDF-cache drive. Each report is about 15 MB; N50 over FY2017–26 is about 400 reports (6–8 GB) and REG about 10 GB. If there's less than 15 GB free, ask Harsh before downloading.

### Chunks and estimates
The estimates are **% of one 5-hour window**. They're rough, calibrated on the 4 Nov cloud run (session A used about 21% of a window in about 2 hours of fixing and testing). Downloads and long test runs take hours of clock time but little usage.

| Chunk | Work | Est. % | Checkpoints / notes |
|---|---|---|---|
| C0.1 | Python venv and dependencies; usage status line; `MAX_YEARS=10`, FY2017 floor in API and UI | 6–8 | commit after each |
| C0.2 | N50, N100 and HOLDOUT lists (fixed seed), TEST_LOG | 5–8 | |
| C0.3 | `dev/tests/scoreboard.py` with all scores | 10–15 | |
| C0.4 | Baseline: download and run N50, GOLD, HOLDOUT; REG in the background; LOOP_REPORT baseline | 5–10 | long clock time; resumable ⏸ |
| C1.1 | General glyph repair (replaces the per-company maps) | 10–15 | |
| C1.2 | Wrapped labels, page furniture and repeated headings, rows from other statements, period header | 15–20 | commit per rule |
| C1.3 | Unit detection and scale guard | 10–15 | |
| C1.4 | Phase 1 verification runs, LOOP_REPORT | 5–10 | ⏸ |
| C2.1 (S) | `engine/concepts.json` for P&L, BS and CF | 10–15 | |
| C2.2 (S) | `mine_synonyms.py` and the first `synonyms_pending.json` | 10–15 | |
| C2.3 | `engine/tagging.py`: approved synonyms → arithmetic role → position; `tag_queue.json` | 15–25 | |
| C2.4 (S) | Claude Code resolves `tag_queue.json` in batches of about 100 labels | 10–20 per batch (2–3 batches) | ⏸ synonym review |
| C2.5 | Merge by tag: P&L | 15–25 | |
| C2.6 | Merge by tag: BS and CF | 15–25 | commit per statement |
| C2.7 | Summary from tags, Phase 2 verification, LOOP_REPORT | 10–15 | ⏸ |
| C3.1 | Tie-outs and two-report agreement | 10–15 | |
| C3.2 | Green/amber/red in `run.json`, Excel and UI; `green_pct` | 10–20 | ⏸ |
| C4.n | One improvement round (Phase 4) | 10–20 each | ⏸ every 5 rounds (batch review); otherwise continue |

**Expected total:** about 350–600% of a 5-hour window, i.e. **roughly 4–7 full windows at 95%**. On 4 Nov, one 5-hour window was about 3% of the weekly limit, which puts this at **roughly 15–25% of a week's limit** if that ratio still holds. Measure it in the first chunks and correct this line in LOOP_REPORT.

**Phase 4 change:** rounds no longer stop for chat review one by one. Each round stays on its own `loop/` branch (kept only if no score got worse), and chat reviews every 5 rounds. Nothing merges to `main` before approval. This replaces "at most 3 rounds per session" and the per-round stop in Phase 4.

---

## Reporting: `docs/LOOP_REPORT.md`
Newest entry first. Each entry:
```
### Round <n>: <date>: <phase/pattern>
Set(s): ...            Commit/branch: ...
Usage: 5h <a>% → <b>% · 7d <c>% → <d>%
Scores (before → after) per set: headline_fill, scale_errors, split_rows, junk_rows, empty_rows_pct, confirmed_pct, gold, green_pct
HOLDOUT (before → after): same scores
What changed (general rule, files):
Companies affected:
Rejected attempts:
Synonyms for review: (table: label_a | label_b | proposed_id | evidence | examples)
Open questions for chat:
```

## Overall done (parser v1.1)
On N50 non-financials, FY2017–26:
- `scale_errors` = 0, `junk_rows` = 0
- `headline_fill` = 100% (exceptions listed)
- `split_rows` = 0 on GOLD
- `confirmed_pct` ≥ 95%, GOLD passes
- HOLDOUT not worse than baseline on any score

Then chat writes the next item: the pre-extracted database.

## Not in this item
- the database
- ratios and dashboards
- Excel redesign
- MCP server
- banks, NBFCs and insurers
- years before FY2017
- any local or paid AI model
- changes to hosting
