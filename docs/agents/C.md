# Agent C: Rows (CHAT_HANDOFF item 8)

**Task:** PARSER_PLAN 1.2–1.5: wrapped labels, page furniture and repeated headings, rows from another
statement, period header from the balance-sheet date.
**Branch:** `claude/c-rows-153202` (worktree `c-rows-153202`), from `loop/integration` `56c597f`.
**Last checkpoint:** `34be860` (rules 1–5, tests in `dev/tests/test_rows.py`).
**Status:** WIP: N50 run of the full batch (rules 1–5) on the 19 touched companies, then REG for the same companies; then READY.

## Baseline pattern survey (N50 junk_rows 338, from the C0.4 snapshots)
| Pattern | N50 rows | Owner |
|---|---|---|
| empty heading rows stranded by the year merge (headings whose items moved) | 108 | mostly merge (D, Phase 2); part furniture/tables (C) |
| wrapped-label fragments ("…reclassified subsequently to" / "profit or loss") | 105 | C (rule 1) |
| garbled glyph text (MARUTI shifted font, EICHERMOT) | 72 | B |
| row filled only in FY2016 (the FY2017 report's comparative, outside the scored range) | 38 | wording splits, Phase 2 |
| flagged junk (repeated words, headings) | 15 | C |

Tables printed under the cash flow (Ind AS 7 financing-liabilities reconciliation, cash components) account for
about 60 N50 junk rows across the first two groups (SUNPHARMA, HINDUNILVR, HCLTECH, ASIANPAINT, NTPC, NESTLEIND, …).
Most N50 split_rows (GRASIM, HINDALCO, APOLLOHOSP, LT) are identical or case-different labels that the merge keeps
apart because the heading context differs ("Cashflow from…" vs "Cash Flow from…"): merge/tags (D), not input.

## Rules
| # | Rule (all in `engine/ar_extract.py`) | Commit |
|---|---|---|
| 1 | Wrapped labels: a heading wrapped over two lines without amounts; amounts printed midway between a label's two lines | `b34e50a` |
| 2 | Drop the financing-liabilities reconciliation table under the cash flow's closing cash line | `52424d5` |
| 3 | Period month: an opening date ("1st April 2015", Ind AS transition column) is the previous year-end (Mar) | `158b7d5` |
| 4 | Furniture: page-range and navigation strips in the page band (page numbers never values); "Carried/Brought forward"; stop at "Accompanying notes to…" and at a Statement of Changes in Equity starting mid-page; "PreviousYear" column header | `dd51d22` |
| 5 | Rows from another statement: P&L lines after the balance sheet's grand total (P&L page with an unreadable heading taken as a BS page) | `f1f0256` |
| 2b | Rule 2 when the table runs on to a page without its heading (borrowing lines after closing cash); a header date line's years are never values | `34be860` |

Unit tests: `dev/tests/test_rows.py` (19). `pytest dev/tests`: all pass.

## Counts (before = C0.4 baseline snapshots; N50, 19 companies: the worst junk/split companies plus RELIANCE)
| Score | Baseline | Rule 1 (18 cos) | Rules 1–3 | Rules 1–5 |
|---|---|---|---|---|
| junk_rows | 292 | 153 (of 288) | 144 | pending |
| split_rows | 143 | 142 | 136 | pending |
| empty_rows_pct | 34.2 | 34.1 | 33.1 | pending |
| confirmed_pct | 95.2 | 95.3 | 95.7 | pending |
| headline_fill | 94.8 | 94.7 | 94.6 | pending |
| scale_errors | 0 | 0 | 0 | pending |
| GOLD | PASS | PASS | PASS | PASS (`34be860`; 1 of 15 differ: SYMPHONY, known; junk 1, split 0, as baseline) |

Per company, rules 1–3: HINDUNILVR junk 23→0, SUNPHARMA 23→2, EICHERMOT 40→21, TCS 8→0, NTPC 14→2, ETERNAL 14→2,
HINDALCO junk 18→13 and splits 16→3, HCLTECH 15→6.

**Worse after rules 1–3 (for the LEAD to judge):**
- HINDUNILVR headline_fill 120→115 of 130 (PBT FY2018–22). The FY2026 parse is now right ("PROFIT BEFORE EXCEPTIONAL
  ITEMS AND TAX FROM CONTINUING OPERATIONS" is one row; the stray "OPERATIONS" heading is gone). Without that heading
  the year merge matches the older "Profit before tax" values to "Profit before tax from continuing operations", which
  the Summary's PBT pick doesn't take. Cause is in `merge_years`/`pick_row` (not mine to edit; Phase 2 tags).
- APOLLOHOSP junk 3→4: the FY2019 cash flow parse got better ("…designated as at FVTPL" joined), and the merge then
  leaves "Investment in Bank Deposits" empty. Same cause.
- ONGC split 29→40 (rule 1 only): its reconciliation table; addressed by rule 2b, result pending.

## Queue (from the LEAD, 2026-11-27, after the current batch)
1. `locate_statements` picks the wrong statement: BLUEDART FY2017–24 (a subsidiary's statement in ₹'000 instead of
   the group's consolidated P&L), MOTHERSON FY2020/FY2023 (standalone P&L picked as consolidated).
2. RELAXO FY2017: no statements found.
3. `parse_page` drops words with Latin-1/Extended glyphs (`LEGACY_GLYPHS`) before glyph repair ("Other ƪnancial
   assets" → "Other assets"); test the repaired text once B's `engine/glyphs.py` is merged.

Batch 2 so far (not yet measured): rule 2c (`399a648`, `9e7507f`): reconciliation tables headed "Movement in
financial liabilities", by an opening/closing column header, or starting with long/short-term or (non-)current
borrowings lines after the closing cash line (HEROMOTOCO, OBEROIRLTY, GODREJPROP in REG).

## Usage
Not readable from this session; limits lifted by Harsh.

## Notes for the LEAD
- `junk_rows` counts rows filled only in FY2016 (outside 2017–26) as empty junk: 38 on N50, 170 on REG. They are real
  lines of the FY2017 report whose wording changed later (Phase 2 tags), not parser junk.
- **HOLDOUT read by mistake:** while surveying rows after the balance-sheet grand total, a glob over the baseline
  snapshot folder included `HOLDOUT/` and printed one line each for 4 HOLDOUT companies (labels after "Total equity and
  liabilities"). Rule 5 had already been written from MARUTI/HCLTECH; I tightened it only for AUBANK (REG). No HOLDOUT
  information was used. Later surveys use N50/REG only.
- Not done here (other owners): glyph pages (MARUTI, EICHERMOT: B); heading-context splits (D).
- TCS FY2017 and NESTLEIND FY2018: consolidated balance sheet not found (seen in passing; not investigated).
