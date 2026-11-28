# Agent C: Rows (CHAT_HANDOFF item 8)

**Task:** PARSER_PLAN 1.2–1.5: wrapped labels, page furniture and repeated headings, rows from another
statement, period header from the balance-sheet date.
**Branch:** `claude/c-rows-153202` (worktree `c-rows-153202`), **rebased 2026-11-28 onto `loop/integration` `a2ec070`**
(A, LEAD fixes, B merged; no conflicts; pre-rebase tip kept as `backup/c-rows-pre-rebase-1`). Rebased hashes: rules 1–6
end at `7cd4047`; rules 2c, 7, 8 at `c5df3a9`.
**Last checkpoint:** `c5df3a9` (rules 1–8; rule 8 now judges the word after `glyphs.repair`; `pytest dev/tests` 71 pass).
**Status:** WIP: measuring rules 1–8 on the rebased branch against `loop/integration` (`a2ec070`) on the same companies
(N50 19, REG 19, GOLD), and the statement-location diff over all cached N50+REG reports. The counts below are from
before the rebase (against the C0.4 snapshots, old scoreboard rules); they will be replaced.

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
| 6 | "Statement of Profit and Loss" alone on a line mid-statement ends the label above; the page stops at "Summary of significant accounting policies" after the lines | `bf4ce6e` |
| 2c | (batch 2) reconciliation headed "Movement in financial liabilities", an opening/closing column header, long/short-term or (non-)current borrowings lines | `399a648`, `9e7507f` |
| 7 | (batch 2, LEAD queue 1) a scope with a labelled statement set ignores unlabelled statements away from it (subsidiaries' accounts); dropped ones go to the other scope if it has no labelled set | `98541ef` |
| 8 | (batch 2, LEAD queue 3) only words mostly made of Latin-1/Extended glyphs are dropped ("Other ƪnancial assets" kept for B's repair) | `5e6cd2b` |

Unit tests: `dev/tests/test_rows.py` (23). `pytest dev/tests`: all pass.

## Counts (before = C0.4 baseline snapshots; N50, 19 companies: the worst junk/split companies plus RELIANCE)
| Score | Baseline | Rule 1 (18 cos) | Rules 1–3 | Rules 1–6 (`bf4ce6e`) |
|---|---|---|---|---|
| junk_rows | 292 | 153 (of 288) | 144 | **102** |
| split_rows | 143 | 142 | 136 | **94** |
| empty_rows_pct | 34.2 | 34.1 | 33.1 | **31.6** |
| confirmed_pct | 95.2 | 95.3 | 95.7 | **96.1** |
| headline_fill | 94.8 | 94.7 | 94.6 | 94.6 (HINDUNILVR −5 cells) |
| scale_errors | 0 | 0 | 0 | 0 |
| GOLD | PASS | PASS | PASS | PASS (1 of 15 differ: SYMPHONY, known; junk 1, split 0, as baseline) |

Rules 1–6 per company (N50): MARUTI junk 59→23 (rule 5), HINDUNILVR 23→0, SUNPHARMA 23→2, HCLTECH 15→3 (and empty rows
76→33 of 208), ONGC split 29→0, HINDALCO split 16→3, NTPC 14→1, TCS 8→0, RELIANCE 4→0, TATASTEEL 12→2, ETERNAL 14→2.

**REG sample (14 REG-only companies with the most junk+split, plus edge cases), rules 1–6:**
junk 354→191, split 252→201, headline_fill 88.3→89.7, confirmed 93.0→90.4, scale 3→4, empty 37.5→38.3 against the C0.4
snapshots. The worse aggregates are all MOTHERSON, whose FY2017–19 reports were cached after the baseline: rerun on
the old engine (`56c597f`) today it scores exactly the same as rules 1–6 (confirmed 63.2, scale 4, split 61). Others:
OBEROIRLTY split 32→0 and junk 31→5, HEROMOTOCO split 16→0 and junk 30→3, HAVELLS junk 39→5, GODREJPROP 33→12,
MASTEK 26→15, AUBANK (bank, liabilities-first BS) 69→54. CERA confirmed 86.8→86.7 (old engine rerun today): rule 2c
removes its FY2025 financing-liabilities table, whose 8 cells were all confirmed among themselves; correct removal.

**Worse (for the LEAD to judge):**
- HINDUNILVR headline_fill 120→115 of 130 (PBT FY2018–22). The FY2026 parse is now right ("PROFIT BEFORE EXCEPTIONAL
  ITEMS AND TAX FROM CONTINUING OPERATIONS" is one row; the stray "OPERATIONS" heading is gone). Without that heading
  the year merge matches the older "Profit before tax" values to "Profit before tax from continuing operations", which
  the Summary's PBT pick doesn't take. Cause is in `merge_years`/`pick_row` (not mine to edit; Phase 2 tags).
- APOLLOHOSP junk 3→4: the FY2019 cash flow parse got better ("…designated as at FVTPL" joined), and the merge then
  leaves "Investment in Bank Deposits" empty. Same cause.
- ONGC split 29→40 after rule 1 alone (its reconciliation table): fixed by rule 2b, now 0.

## Queue (from the LEAD, 2026-11-27, after the current batch)
1. `locate_statements` picks the wrong statement: BLUEDART FY2017–24 (a subsidiary's statement in ₹'000 instead of
   the group's consolidated P&L), MOTHERSON FY2020/FY2023 (standalone P&L picked as consolidated).
2. RELAXO FY2017: no statements found. **Finding:** the PDF has no text layer (104 pages, Corel PDF Engine, every page
   empty to the text extractor). No parsing rule can read it; it would need OCR. Nothing changed.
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
