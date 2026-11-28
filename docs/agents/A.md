# Agent A (Units): status

**Task 1:** PARSER_PLAN 1.6 (units and scale guard; KAYNES, DIXON, TRENT correct).
**Task 2:** standalone fallback (approved by chat 2026-11-26): a report with no consolidated statements at all uses its standalone statements in a consolidated run.

**Task 3 (LEAD follow-up, 2026-11-28):** read "<unit> of <rupee glyph>" generally; scan all cached N50/REG reports for consolidated statements with no unit after `fill_missing_units`, and handle the general phrasings.

**Status:** Tasks 1–2 merged (`687c1c4`). Task 3 READY for merge (branch tip, on top of `loop/integration` `a2ec070`).
**Last code checkpoint:** `f4c2144` (on top of `loop/integration` `a2ec070`)

## Task 3: unit phrasings (`cc7e92e`, `f4c2144`; `ar_extract.UNIT_RE` only)
- **HCLTECH FY2020** "(All amounts in crores of ৷)": already read as crore on `loop/integration` (B's glyph repair restores the text and "in crores" matched before). Added the general form anyway: **"<unit> of <rupee>"** ("crores of ₹", "Lakhs of Rupees", "millions of INR", "thousands of Indian Rupees", and ₹ as a symbol-font letter before ")" or a lone odd glyph, the same character class as `glyphs._ODD_SIGN`). Not matched: "lakhs of shares", "millions of units", "crores of Hindustan".
- **Scan** of all cached N50 + REG reports (989 reports, 105 tickers, HOLDOUT excluded; 924 with consolidated statements): units found crore 1,590 · million 488 · lakh 424 · thousand 197 statements; no report mixes units; 30 reports get their unit from `fill_missing_units`. **12 reports had no unit at all:**
  | Phrasing | Reports | Now |
  |---|---|---|
  | "(H Crore)", "(I crore)", "(H crores)": ₹ as a symbol-font letter, unit in brackets, no "in" | CUMMINSIND 2025–26, INDHOTEL 2025, TATASTEEL 2023–26, TCS 2026 | read (new rule: bracket + rupee letter or odd glyph + unit; "(A Crore)", "(M Crore)" not matched) |
  | "(Amount in Bcrores, …)": ₹ letter glued to the unit word | KAJARIACER 2025 | read (a rupee letter only when touching the unit word) |
  | whole rupees, no unit printed | CERA 2017 | unchanged: the scale guard corrects it |
  | nothing unit-like on the pages | MUTHOOTFIN 2017–18 | unchanged: financial company, out of item 7's scope |
  All 10 fixed reports print crore, which was also the default, so their **values don't change**; the unit is now read, not assumed.
- `dev/tests/test_glyphs.py` passes (46).
- **Full re-scan** (all 989 reports, after the change): only the 9 intended reports changed (None → crore); **no unit that was already read changed**. Still none: CERA 2017, MUTHOOTFIN 2017–18 (as above).
- **Scores** (`f4c2144`): GOLD (`GOLD_20261129_0002_a-units2`) = baseline (fill 90.8, scale 0/15, split 0, junk 1, confirmed 96.7, gold PASS). REG for the changed companies (`REG_20261129_0011_a-units2`), vs `REG_latest`: CUMMINSIND, TCS identical; INDHOTEL, KAJARIACER, TATASTEEL, HCLTECH junk −1 each (most likely from the other merges on `loop/integration`); fill, scale (0 everywhere), split, sparse and confirmed identical. Nothing worse.

## Task 1: what changed (on top of the WIP scale guard `e40aedf`)
- `ar_extract.UNIT_RE`: abbreviations right after a rupee sign: "(All amounts are in \` Mn …)", "₹ in Cr." (`detect_unit` maps `mn` → million, `cr` → crore).
- `ar_extract.UNIT_EXTRA`: the policy note "rounded off to the nearest lakh/crore/million/thousand" (`fill_missing_units` already scans the pages after the statements).
- `scale_guard.check`: a report that is > 2× off Screener at its stated unit is no longer trusted just because a revenue-like row agrees with a neighbouring report, and a unit that is far off Screener can't "fit" via neighbours alone. Log message now says "a wrong unit, or the wrong statement picked".

## Task 1: tool checks (cached reports only, `finxl.run`, FY2017–26 unless noted)
| Company | Result |
|---|---|
| KAYNES (2022–26) | unit now read from the page (₹ Mn); guard makes **no** correction. FY2025 revenue ₹2,721.75 cr. |
| DIXON | every year within 2% of Screener; guard makes no correction (unit read). |
| TRENT | every year matches Screener; FY2022 = ₹4,498.02 cr (Screener 4,498; NSE's 44.98 is the 100× outlier, scoreboard question already with chat). |
| CERA | FY2018 unit now read from the report (lakh, policy note); FY2017 (whole rupees, no unit printed anywhere) still fixed by the guard. |
| MOTHERSON | FY2020 and FY2023 marked **unit unclear** (FY2023 was trusted before this change). Not a unit problem, see below. |
| BLUEDART | FY2017–24 marked **unit unclear**. Not a unit problem, see below. |

## For the LEAD (outside my files)
1. **BLUEDART FY2017–24: wrong statement picked** (`ar_extract.locate_statements`). The "consolidated P&L" is a subsidiary's statement in ₹'000 (FY2020: p.240, revenue ₹45,622 thousand); the group's consolidated P&L is on p.270 ("BLUE DART EXPRESS LIMITED CONSOLIDATED STATEMENT OF PROFIT AND LOSS"). Agent C's area.
2. **MOTHERSON FY2020 (p.191) and FY2023 (p.141): the standalone P&L is picked as consolidated** (₹68,738 / 72,218 million vs consolidated ≈ ₹607,000 / 787,000 million). Agent C's area.
3. **MOTHERSON FY2017–19 not cached**: only stale `.part` files from 2026-11-25 in `~/DocFetcherData/MOTHERSON/AnnualReports/`. Please download.
4. **TRENT FY2024 report is 0.2 MB**: not a real annual report (no statements found). Please re-download / check the Screener link.
5. **Merge question:** values from a "unit unclear" report still reach the workbook through restated comparatives (MOTHERSON 2022 = 5,416 comes from the FY2023 report's comparative column, although the FY2022 report itself is right). Dropping an unclear report's values when another report covers that year would be in `merge_years` (not mine).
6. **RELAXO FY2017:** `locate_statements` finds no statements in the report (possibly scanned or an unusual title). Agent C's area.
7. **Sheet title for fallback years (write_workbook, not mine):** the source check carries the label, but the sheet title still reads "Consolidated Profit & Loss" and the Sources "Scope" column "consolidated". Chat's wording was "label the sheet". Proposal: when every report of a consolidated run used the fallback (PAGEIND, RELAXO), title the sheets "… Standalone (no consolidated statements published) …"; for a mix (CERA), keep the per-year label in Sources. Owner of `write_workbook` / LEAD to decide.

## Task 2: standalone fallback (`ebdb5d9`)
**Functions touched (`engine/finxl.py` only):**
- new constant `STANDALONE_FALLBACK = "Standalone (no consolidated statements published)"`
- `extract_report`: for scope `consolidated`, when the report has no consolidated statements at all but has standalone ones, it parses the standalone pages under the consolidated key, sets `parsed["standalone_fallback"] = True`, appends the label to the source check ("OK: …; Standalone (no consolidated statements published)") and logs it.
- `run()`: one block before the scale guard: a fallback report's comparative columns are blanked for years that a report with real consolidated statements covers. Without this, CERA 2025 (consolidated, 1,926.15) was replaced by the FY2026 standalone comparative (1,915.25).

**Tool checks (cached reports):**
- PAGEIND: run no longer fails; all 10 reports via the fallback; revenue 2016–26 within 0.1% of Screener.
- RELAXO: run no longer fails; 2018–26 match Screener. **FY2017 report: no statements located at all** (`locate_statements` finds nothing; LEAD item 6).
- CERA: FY2026 filled from standalone (revenue 2,050.12); FY2025 stays the consolidated 1,926.15.

## LEAD review fixes (`152b5eb`)
1. **Second signal:** the fallback runs only when no consolidated statement heading appears anywhere in the report's text (`CONSOLIDATED_HEADING_RE`: "consolidated balance sheet / statement of profit|assets|cash|financial position|income / cash flow statement / profit and loss / income statement", which also matches contents lines). Otherwise the old N/A stays, with the log line "consolidated statements not located, but the report names them". The bare word "consolidated" is not used ("consolidated share certificate", "consolidated basis" appear in standalone-only reports).
   - Survey of every REG/N50 report the baseline marks N/A (30 reports): all 21 that the locator finds standalone-only (PAGEIND, RELAXO, CERA 2026, NESTLEIND, CROMPTON 2018, VINATIORGA, HDFCAMC, IRCTC) have **0** heading hits; IRCTC FY2020 even says the company "has not prepared the consolidated financial Statement". Reports with consolidated statements that the locator misses (TCS 2017, INDHOTEL 2018) have heading hits; they, POWERGRID 2025, GODREJPROP / SHREECEM 2018 and KPRMILL have no standalone pages located either, so no fallback can happen there.
   - Image-only pages after the statements are **not** a usable signal (0–6 in genuine standalone-only reports).
   - Direct test: CERA FY2025 with its consolidated pages removed from the locator result stays N/A (no fallback); CERA FY2026 falls back.
2. **No fallback when `"standalone" in scopes`** (scope "both"): CERA FY2026 "both" gives consolidated N/A plus standalone parsed once.
3. **Blanking** now runs after the scale guard and counts a year as covered only by a report that is real consolidated, `ok` and not `unit_unclear`.
4. **Sheet label:** in `write_workbook` only (title strings): when every consolidated source that has pages used the fallback, the statement sheet titles read "<company> — Standalone (no consolidated statements published) <statement>" and the Sources scope cell says the same (PAGEIND checked). A mix (CERA) keeps "Consolidated" titles and the per-year label in the Sources check. A unit-unclear check text keeps the fallback label. `write_statement_sheet` untouched.
5. Company names removed from the new comments.

**Functions touched in Task 2, overall (`engine/finxl.py`):** constants `STANDALONE_FALLBACK`, `CONSOLIDATED_HEADING_RE`; `extract_report`; `run()` (blanking block, unit-unclear check text); `write_workbook` (sheet title and Sources scope cell strings).

**Scores after the fixes** (`152b5eb`, `--rerun`): GOLD (`GOLD_20261127_2000_a-review`) identical to baseline, gold PASS. REG (`REG_20261127_2009_a-review`):
| Company | baseline → now |
|---|---|
| PAGEIND | ERROR → fill 100, scale 0/10, junk 6, confirmed 1891/1943; fallback all 10 years |
| RELAXO | ERROR → fill 92.3, scale 0/8, junk 4; fallback 2019–26; FY2017–18 N/A (locator finds nothing at all) |
| CERA | fill 94.9 → 95.4, scale 1/9 → 0/9, junk 29 → 23; fallback FY2026 only |
| DIXON | scale 3/10 → 0/10, split 4 → 0, junk 8 → 6 |
| TCS (consolidated; FY2017 not located) | identical to baseline; no fallback (FY2017 stays N/A) |
| MOTHERSON | not like for like: FY2017–19 are newly downloaded. Fill 76.2 → 95.4; scale 2/8 → 4/10 (the two new ones are FY2017–18, the same wrong statement); FY2017–20 and FY2023 marked unit unclear; confirmed 1978/2041 → 1504/2773 because the unclear reports don't count |

No company with consolidated statements falls back in any run (GOLD's 5, TCS, DIXON, MOTHERSON, BLUEDART, TRENT).

## Scores measured (on `32d63af`, `--workers 1`, cached reports)
**GOLD** (`GOLD_20261127_0852_a-units`): identical to baseline: fill 90.8, scale 0/15, split 0, junk 1, empty 6.3, confirmed 96.7, gold PASS (only SYMPHONY #96).

**REG, touched companies** (`REG_20261127_0959_a-units`), baseline → now:
| Company | scale_errors | split | junk | sparse rows | confirmed | fill |
|---|---|---|---|---|---|---|
| DIXON | 3/10 → **0/10** | 4 → 0 | 8 → 6 | 64/186 → 49/171 | 2012/2116 = | 100 = |
| CERA | 1/9 → **0/9** | 17 = | 29 → 19 | 135/252 → 131/248 | 1734/1998 = | 94.9 = |
| TRENT | 1/9 = (NSE's 100× figure, chat question) | = | = | = | = | 84.6 = |
| BLUEDART | 7/10 = (wrong statement, LEAD item 1) | = | = | = | **1378 → 410** | 81.5 = |

**BLUEDART confirmed drop is intended** (PARSER_PLAN 1.6: "mark the statement red and don't claim it's confirmed"): its FY2017–24 reports are the wrong statement, now "unit unclear", so their figures no longer count as confirmed. It already comes from the WIP guard (`e40aedf`, on `loop/integration`), not from this branch's change. MOTHERSON not scored (would download FY2017–19); its tool check is above. KAYNES isn't in a set (tool check above).

**After Task 2** (`ebdb5d9`, `--rerun`): GOLD (`GOLD_20261127_1014_a-fallback`) again identical to baseline, gold PASS.
REG (`REG_20261127_1023_a-fallback`), baseline → now:
| Company | result |
|---|---|
| PAGEIND | ERROR "No financial statements could be extracted" → fill 100, scale 0/10, split 0, junk 6, confirmed 1891/1943 |
| RELAXO | ERROR → fill 92.3, scale 0/8, split 2, junk 4, confirmed 1633/1725 (FY2017 report: nothing located, LEAD item 6) |
| CERA | fill 94.9 → 95.4, scale 1/9 → 0/9, junk 29 → 23 (FY2026's rows add 4 over Task 1 alone), confirmed 1734/1998 → 1968/2237 |
| DIXON, TRENT, BLUEDART | same as after Task 1 |

Note for scoring: standalone-only years now count as expected years in `headline_fill` (they used to be left out as N/A), and they are filled.

## Usage
Not measured per chunk (caps lifted).
