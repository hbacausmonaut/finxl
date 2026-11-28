# Agent C: Rows (CHAT_HANDOFF item 8)

**Task:** PARSER_PLAN 1.2–1.5: wrapped labels, page furniture and repeated headings, rows from another
statement, period header from the balance-sheet date; plus the LEAD's queue (statement location, legacy glyphs).
**Branch:** `claude/c-rows-153202`, rebased 2026-11-28 onto `loop/integration` `a2ec070` (no conflicts; pre-rebase tip
kept as `backup/c-rows-pre-rebase-1`).
**Last checkpoint:** `fe58fc6` (rules 1–8 + the LEAD review fixes). `pytest dev/tests`: 84 pass (`test_rows.py` 41).
**Status:** **READY for merge at `fe58fc6`** (rules 1–8 + LEAD review fixes): GOLD passes (0 of 15 differ), N50 and the
REG sample better on every set score except N50 headline_fill 93.0→92.9 (HINDUNILVR alone, merge/Summary cause, below);
statement-location diff: 15 of 989 reports change, all corrections.

## Rules (all in `engine/ar_extract.py`; rebased commits)
| # | Rule | Commits |
|---|---|---|
| 1 | Wrapped labels: a heading wrapped over two lines without amounts (after a preposition, or after "and"/"," when the next line goes on lowercase or indented, an open bracket, a connector start); amounts printed midway between a label's two lines (centred, next line not values-only) | `ee82835`, review fix `31c5be9` |
| 1b | An enumerated line ("(b) Total outstanding dues …") is never the continuation of the line above | `aadf01c` |
| 2 | Drop the financing-liabilities reconciliation under the cash flow's closing cash line (opening/closing balance, "Reconciliation of …", non-cash changes, "Movement in financial liabilities", an opening/closing column header, borrowing lines anchored at the line start); a header date line's years are never values | `2616ff8`, `d760bf4`, `4eddf27`, `bd612a0`, review fixes `31c5be9` |
| 3 | Period month: an opening date ("1st April 2015") is the previous year-end; the start of a range ("1st January 2024 to 31st March 2025") gives no month | `a591187`, `44c65e7`, `31c5be9` |
| 4 | Furniture: page-range and navigation strips in the page band (their page numbers never become values); bare "Carried/Brought forward" page-break lines; stop at "Accompanying notes to …" and at a Statement of Changes in Equity starting mid-page; "PreviousYear" column header | `ffae168`, `31c5be9` |
| 5 | Rows from another statement: P&L lines in the first 5 rows after the balance sheet's grand total are dropped (a P&L page whose heading can't be read, taken as a BS page) | `7918e69` |
| 6 | "Statement of Profit and Loss" alone on a line mid-statement ends the label above; the page stops at "Summary of significant/material accounting policies" after the lines | `7cd4047` |
| 7 | (LEAD queue 1) A scope with a labelled statement set ignores unlabelled statements away from it (distance in physical pages, equity-statement pages not counted); dropped ones go to the other scope only if it has no labelled set | `0fcc313`, `31c5be9` (`keep_near_labelled`) |
| 8 | (LEAD queue 3) A word with an odd Latin-1/Extended glyph is kept only if glyph repair turns it into real words ("ƪnancial" → "financial", "ProǇt" → "Profit"); legacy-font Hindi ("foÙkh;") and non-words ("(EeneǇt)") are dropped | `8268a8f`, `c5df3a9`, `31c5be9`, `fe58fc6` |

Each LEAD review finding (2026-11-29, items 1–7) has its own test in `dev/tests/test_rows.py`.

## Measurement on the rebased branch
Before = `loop/integration` `a2ec070`: the LEAD's `N50_20261128_2320_merge-b.json` and `GOLD_20261128_2059_merge-b.json`
(my own `a2ec070` run of 19 N50 companies matched it exactly), and my own `a2ec070` run of the REG sample. After =
`31c5be9` for all of N50, the REG sample and GOLD, with `fe58fc6` rerun on the companies its change can touch.
`--workers 4`.

| Set | junk_rows | split_rows | empty_rows_pct | confirmed_pct | headline_fill | scale_errors |
|---|---|---|---|---|---|---|
| **N50 (all 38)** | 313 → **121** | 162 → **111** | 32.0 → **30.0** | 95.6 → **96.2** | 93.0 → 92.9 | 0 → 0 |
| **REG sample (19)** | 356 → **178** | 301 → **183** | 41.1 → **37.3** | 88.8 → **94.0** | 90.8 → **91.9** | 10 → **0** |
| **GOLD** | 1 → 1 | 0 → 0 | 6.3 → 6.3 | 96.7 → 96.7 | 90.8 → 90.8 | 0 → 0; gold PASS, 0 of 15 differ |

REG sample: SHRIRAMFIN, AUBANK, CUMMINSIND, OBEROIRLTY, MOTHERSON, HAVELLS, HEROMOTOCO, CERA, GODREJPROP, MASTEK,
TATAPOWER, SHREECEM, PIDILITIND, VINATIORGA (worst REG-only junk+split), BLUEDART, MARICO, SIEMENS, KPITTECH, CROMPTON
(LEAD queue).

Largest gains: ONGC split 29→0 and empty 36.4→21.2 %; HCLTECH empty 36.5→20.5 %; HINDALCO split 16→3; MARUTI junk 59→25;
HINDUNILVR junk 23→0; SUNPHARMA 15→0; NTPC 14→1; GRASIM 12→1; BLUEDART scale errors 7→0 and confirmed 28.1→97.1 %
(rule 7); MOTHERSON scale 3→0, split 59→4, confirmed 54.2→97.2 %, fill 121→129 (rule 7); OBEROIRLTY split 32→0;
HEROMOTOCO split 16→0, junk 30→1; HAVELLS junk 39→5.

Per-rule counts from before the rebase (N50, 19 companies, against the C0.4 snapshots): rule 1 junk 288→153; rules
1–3 junk 292→144, split 143→136; rules 1–6 junk 102, split 94. Rules 2c, 7, 8 and the review fixes are measured only
together (table above).

**Worse on some company (for the LEAD to judge):**
- HINDUNILVR headline_fill 120→115 of 130 (PBT FY2018–22). The FY2026 parse is now right ("PROFIT BEFORE EXCEPTIONAL
  ITEMS AND TAX FROM CONTINUING OPERATIONS" is one row; the stray "OPERATIONS" heading is gone). Without that heading the
  year merge matches the older "Profit before tax" values to "Profit before tax from continuing operations", which the
  Summary's PBT pick doesn't take. Cause in `merge_years`/`pick_row` (not mine; Phase 2 tags). N50 headline_fill
  93.0→92.9 is this company alone.
- APOLLOHOSP junk 3→4: its FY2019 cash flow parse got better ("…designated as at FVTPL" joined); the merge then leaves
  "Investment in Bank Deposits" empty. Same cause.
- CERA junk 23→24: its FY2017 balance sheet parse got better (rule 1b: "Short-term Borrowings (b) Trade Payables" is
  two lines again); the merge leaves the restored "Trade Payables" heading over rows whose FY2017 values it put on the
  Ind AS rows. Same cause.
- MARICO confirmed 94.5→94.4 %: rule 2 removes its lease/borrowings reconciliation tables (e.g. FY2025 "Balance at April
  … Balance at March"), whose cells were confirmed among themselves. Correct removal; MARICO junk 10→7, split 8→7, empty
  38.6→33.7 %, fill 126→128.

## Statement-location diff (rule 7, LEAD review item 1)
`locate_statements` on all 989 cached N50+REG reports FY2017–26, `a2ec070` vs `31c5be9`: **15 reports change, all
corrections** (checked against each page's heading):
| Reports | Before | After | Why |
|---|---|---|---|
| BLUEDART FY2017–24 (8) | consolidated BS/P&L/CF = a subsidiary's plain "BALANCE SHEET / STATEMENT OF PROFIT AND LOSS / STATEMENT OF CASH FLOW" reproduced in the report (e.g. FY2020 p.239–241) | the group's "CONSOLIDATED …" set (FY2020 p.269–272) | unlabelled set far from the labelled consolidated set |
| MOTHERSON FY2017, 2018, 2019, 2020, 2023 (5) | consolidated = the plain (standalone) set (e.g. FY2020 p.189–194); standalone CF = an MD&A paragraph (p.49, 73, 80, 85, 72R) or BS from a notes page (FY2017 p.195) | consolidated = "CONSOLIDATED BALANCE SHEET / STATEMENT OF PROFIT AND LOSS / CASH FLOW STATEMENT"; standalone = the plain set | the plain set moved to standalone (which has no labelled set: its only labelled page is an MD&A summary) |
| TRENT FY2022, FY2023 (2) | consolidated CF = plain "CASH FLOW STATEMENT" (FY2022 p.158R, FY2023 p.241); standalone CF = "CONSOLIDATED CASH FLOW STATEMENT" (p.197L, p.316) | swapped back | same rule; TRENT N50 junk 3→3, empty 29.2→27.3 % |
No other report's pick changed.

## LEAD queue
1. Wrong statement picked (BLUEDART, MOTHERSON): rule 7, done.
2. RELAXO FY2017: the PDF has no text layer (104 pages, Corel PDF Engine, every page empty to the text extractor). No
   parsing rule can read it; it would need OCR. Nothing changed.
3. Legacy glyphs dropped before repair: rule 8, done.

## Usage
Not readable from this session; limits lifted by Harsh.

## Notes for the LEAD
- **HOLDOUT read by mistake (2026-11-27):** a glob over the baseline snapshot folder included `HOLDOUT/` and printed
  one line each for 4 HOLDOUT companies (labels after "Total equity and liabilities"). Rule 5 had already been written
  from MARUTI/HCLTECH; I tightened it only for AUBANK (REG). No HOLDOUT information was used. Later surveys use N50/REG only.
- Not done here (other owners): glyph pages (MARUTI, EICHERMOT: B); heading-context splits (GRASIM "Cashflow from …" vs
  "Cash Flow from …", HINDALCO case differences: D).
- The scoreboard's fragment test flags real list headings that end in a connector ("Current tax relating to" /
  "current year" / "earlier years"; "Share of profit/(loss) of" / "Associate" / "Joint venture"). Joining them would be
  wrong, so they stay.
- TCS FY2017 and NESTLEIND FY2018: consolidated balance sheet not found (seen in passing; not investigated).
