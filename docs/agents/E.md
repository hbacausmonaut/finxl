# Agent E: Cross-checks (CHAT_HANDOFF item 8, PARSER_PLAN Phase 3)

**State: READY** (rebased on `loop/integration` 687c1c4; no tags needed, so it can merge before D's wave 2)

## Task
PARSER_PLAN Phase 3, working with or without D's row tags: tie-outs between statements, two-report
agreement, green / amber / red status on every figure in `run.json`, the Excel and the web app, and `green_pct`.

## Checkpoints
- `d79c44a` E C3.1: `engine/tieouts.py`, the run() hook, Excel colours + Quality legend, serialize fields, web, tests
- `182efa3` E C3.2: tie-out fixes from hand-checked reds (discontinued ops; a second "Total assets" line)

## What it does
- **Tie-outs** per scope and year: P&L profit = CF starting profit (PBT or PAT; also continuing + discontinued);
  CF closing cash = BS cash (also + other bank balances, − overdraft, or the CF's own reconciliation lines);
  total assets = total equity and liabilities. A failing tie-out is a **conflict only when both figures come
  from the same report**, and not when it can be explained (closing cash below BS cash: an overdraft netted in;
  P&L showing discontinued operations only net of tax).
- **Two reports**: `own` vs `newest` (from `merge_years`, unchanged). Agreeing = green; different = stays amber,
  with "restated: …" as the reason (the existing restated marker is untouched).
- **Status** per figure: red (footing `fail`, tie-out conflict, EPS flag, `parsed["unit_unclear"]` on the source
  report) > green (footing `ok`, tie-out ok, two reports agree) > amber (one source). Stored as
  `row["proof"][year]` and `row["proof_why"][year]`; counts per source in `quality.proof_green/amber/red`,
  `quality.tieouts_ok/tieouts_conflict`.
- **Rows** are found by `tieouts.find_row(rows, concept_id, year)`: it prefers `row["tag"] == concept_id`
  (concept ids from `concepts.json`: `pl.pbt`, `pl.pat`, `bs.cash`, `bs.other_bank_balances`, `bs.assets_total`,
  `bs.equity_liabilities_total`, `cf.cash_closing`, `cf.start_pbt/pat`), else label patterns and `finxl.pick_row`.
  **D: please confirm the tag field is `row["tag"]`**; if it is named otherwise, it's a one-line change in `find_row`/`cf_start`.

## Files changed (all within ownership)
- new `engine/tieouts.py`, new `dev/tests/test_tieouts.py` (19 tests)
- `engine/finxl.py`: `PROOF_FILL` colours and the cell fills/comments in `write_statement_sheet`; legend line +
  "red/yellow" wording in `write_quality_sheet`; **in `run()` only 2 lines** (`import tieouts` + `tieouts.apply(...)`)
  right after the EPS-check loop, well after A's scale-guard / standalone-fallback block. Old runs with no
  status (engine.json from before) keep the old yellow cells and no legend.
- `api/serialize.py`: `proof`/`proof_why` in `YEAR_MAPS`, `proof`/`proofWhy` on each row, `quality.proof` totals
- `web/`: `lib/types.ts` (`Proof`, `ScopeBook.proof/proofWhy`), `lib/adapter.ts` (carry the fields),
  `components/workbook/statement-table.tsx` (3 px colour bar at the left of each figure, tooltip, aria text),
  `components/workbook/inspector.tsx` (one chip with the reason). `npx tsc --noEmit` and eslint clean.

## green_pct for the scoreboard (LEAD)
No snapshot change needed: snapshots already keep `sources[].quality`. In `score_company`:
```python
import tieouts
p = tieouts.counts_from_sources([s for s in snap.get("sources", []) if s["scope"] == SCOPE], years=rng)
res["proof_green"], res["proof_cells"] = p["green"], p["cells"]   # also p["amber"], p["red"]
```
and in `aggregate`: `green_pct = round(100 * Σ proof_green / Σ proof_cells, 1)`. The cells are merged-workbook
figures (one per row × year), counted under the report each figure came from, reports in the set's year range.
(`tieouts.counts(merged, scope, years)` gives the same from `merged` directly.)

## Numbers (consolidated, cached reports, --workers 1, run 2026-11-27 after rebase)
| Set | cells | green | amber | red |
|---|---|---|---|---|
| GOLD (5) | 1,778 | 1,752 (98.5%) | 24 | 2 |
| N50 sample (RELIANCE, TCS, HINDUNILVR, ASIANPAINT, LT, SUNPHARMA, ONGC, TITAN) | 11,536 | 11,182 (96.9%) | 285 | 69 |

Tie-outs on the N50 sample: 382 cells proved by a tie-out, 1 conflict. **No existing score changed**: every
company's headline fill, scale errors, split/junk/sparse rows and confirmed cells equal `GOLD_latest` /
`N50_latest`; GOLD gold check PASS (1 of 15 differ: Symphony, known). `pytest dev/tests`: 19 passed.

## Reds checked by hand
N50 reds: 67 footing fails (quality.py's existing "totals that don't add up", yellow before), 1 EPS, 1 tie-out.
- **Tie-out, real:** SUNPHARMA FY2017 BS has two "TOTAL ASSETS" rows; 32,953.65 is a misread line (the other,
  61,410.24, ties). The Summary picks the wrong one, so red is right.
- **Tie-out, false, fixed in C3.2:** RELIANCE FY2022–23 P&L PBT (continuing) ≠ CF PBT (total incl. discontinued,
  which the P&L shows only net of tax). Now no verdict.
- **EPS, real:** HINDUNILVR FY2017 Basic EPS −0.06.
- **EPS, false (not mine: `finxl.eps_check`):** BAJFINANCE FY2025 Basic EPS 26.89, restated in the FY2026 report
  after the 2025 split/bonus.
- **Footing, false (not mine: `quality.py`)** in 3 of 5 sampled: LT FY2023 total comprehensive income
  (12,530.62 − 958.54 = 11,572.08 adds up), LT FY2018 total expenses (subtotal − "Less: overheads capitalised"
  adds up), ONGC FY2022 closing cash (1,128.608 + 1,468.232 + 132.478 = 2,729.318 adds up). TCS FY2019 total
  assets adds up too (22,812 + 92,131) but fails because a line below it fails. **Suggest a Phase 4 pattern:
  quality.py footing false fails** ("Less:" lines, carried/brought-forward OCI, cash-closing with FX effect).

## Requests to the LEAD
1. `quality_line()` (Summary sheet "Quality" line, in `write_workbook`, not my code) still says "(yellow)" for
   failing totals and EPS; with status they are red. One-word change, if you agree.
2. Web: the status is computed on the restated figures; in "as-reported" mode a restated cell shows the old
   figure with the restated cell's status (amber, "restated …"), which is right in most cases. Fine for now?

## Usage
Not measured per chunk (usage file not read in this worktree). Runs: GOLD ~2.5 min + gold check, 8 N50 ~10 min.
