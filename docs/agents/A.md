# Agent A (Units): status

**Task 1:** PARSER_PLAN 1.6 (units and scale guard; KAYNES, DIXON, TRENT correct).
**Task 2:** standalone fallback (approved by chat 2026-11-26): a report with no consolidated statements at all uses its standalone statements in a consolidated run.

**Status:** Task 1 READY for merge (`32d63af`). Task 2: WIP, standalone fallback.
**Last checkpoint:** `32d63af`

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

## Usage
Not measured per chunk (caps lifted).
