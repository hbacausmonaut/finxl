# Agent D: Tagging (branch `d-tagging`)

**Task (wave 1):** PARSER_PLAN 2.3: the tagging engine `engine/tagging.py` with unit tests. It is **not wired into the parser**: no edits to `merge_years`, `finxl.py` or `ar_extract.py`. It was measured on N50 and REG from parsed reports (cached PDFs only, never HOLDOUT).

**Status: READY** (wave 1, LEAD review fixes done). `pytest dev/tests` passes: 35 tests, 33 of them in `dev/tests/test_tagging.py` plus the 2 existing ones. Wave 2 stays blocked until the Phase 1 review. Before wave 2 I rebase onto `loop/integration`, which has the "unit unclear" change in `merge_years`.

**Page backfill: done** (2026-11-28). All 2,733 cached statements have their PDF pages, and `engine/tag_queue.json` was regenerated with pages filled in: 0.96 MB, no `null` pages (`57635cd`).

**Last checkpoint:** the commit that adds this file (see `git log d-tagging`). Earlier: `57635cd` (queue with pages), `d963e19` (READY after review), `0513621` (review fixes), `b2a51cd`, `76c211c`, `57df40f`, `bd63f9b`.

## (S) Seed candidates for the synonym review (2026-11-28)
`dev/scripts/seed_review.py N50 REG` tags every statement twice, once with today's approved list (empty) and once with the 103 seed candidates (evidence ≥ 3 across ≥ 2 companies) approved. Measurement only: the engine still never reads the pending file.

| Statement | Rows | Tagged now | Seeds approved | Gain |
|---|---|---|---|---|
| P&L | 31,970 | 73.3% | 73.4% | +19 rows |
| BS | 38,220 | 86.7% | 87.6% | +337 rows |
| CF | 47,450 | 46.4% | 46.9% | +248 rows |
| all | 117,640 | 66.8% | 67.3% | **+604 rows (+0.5 points)** |

- **32 pairs add tags.** The biggest are:
  - `bs` "Inventories" = "Inventories (b) Financial assets" (+292).
  - `cf` "Proceeds from borrowings" = "… long-term borrowings" (+76).
  - `cf` "Dividend paid" = "… including dividend distribution tax" (+37).
  - The `cf` net-change wordings (+25, +14, +14, +11).
  - `cf` "Finance income" = "Interest income" (+18).
  - `bs` "Other intangible assets" = "… (f) Financial assets" (+17).
  - `pl` "Revenue" = "Revenue from operations" (+14).
- **Caution:** "Inventories (b) Financial assets" and "Other intangible assets (f) Financial assets" (309 rows between them) are two parser lines joined into one label, which is agent C's area. Approving them tags today's artefact; once C fixes the join, the clean label already matches the seed. Better to fix the parser than approve these two.
- **23 pairs can't be used by tagging:** they have no proposed id, and neither label is a concept seed. Most are CF working-capital wordings ("(Increase)/decrease in provisions / other assets / trade payables and other liabilities", "Proceeds from/(repayment of) short-term borrowings"), with no concept to point at. That's the concept gap already listed below. They're still evidence that the two labels are one row, which wave 2 could use as a label key for untagged rows if chat approves them.
- **Seed pairs that conflict with arithmetic tags (likely wrong, or not one item):**

| Pair | Evidence | What happens | Recommendation |
|---|---|---|---|
| `cf` "cash generated from operations" = "cash generated from (used in) operations" → `cf.cash_generated_ops` | 5 / 4 cos | TTKPRESTIG prints "Cash generated from / (used in) operations [A]" for its **CFO** total (the net change's first member). Approving the pair would lose CFO in 9 reports. | Reject, or approve only with chat's note that the arithmetic wins. |
| `pl` "net profit year" = "profit year" → `pl.pat` | 3 / 2 cos | KOTAKBANK (a bank: out of scope) prints "Net Profit for the year" before tax items. 4 rows contradict the chain. | Reject (the evidence comes from financial companies). |
| `bs` "current tax liabilities (net)" = "income tax liabilities (net)" → `bs.current_tax_liabilities` | 7 / 5 cos | SHRIRAMFIN (NBFC, out of scope): 2 rows where the footing puts the line under deferred tax. | Approve; the conflict is from an out-of-scope company. |
| `cf` net-change wordings ("net increase", "net (decrease)/increase", "net decrease" = "net increase/(decrease)") → `cf.net_change` | 18 / 11, 15 / 8, 7 / 7 cos | One row (PIIND FY2025) where the arithmetic reads the line as closing cash; elsewhere the pairs only add tags, or move the tag to the first of two repeated net-change lines (NESTLEIND), which is right. | Approve. |
| `cf` "Operating profit before working capital changes" = "Subtotal" | 3 / 2 cos | A bare "Subtotal" names no line: approving it would tag every CF "Subtotal" as `op_profit_before_wc`. The engine now refuses such pairs. | Reject. |
| `pl` "profit for the year" = "year" | 4 / 2 cos | Same problem: "For the year" is a current-tax line (IRCTC). The engine now refuses such pairs. | Reject. |

- **Engine guards added for this** (any approved list, not only these seeds):
  1. Approved pairs never give an id to a bare generic label ("Subtotal", "Total", "Year").
  2. No P&L tag is accepted outside its section inside the tax, OCI, EPS or attributable blocks.
  3. When two rows tie on evidence, the row whose section allows the tag keeps it.
  - Two new tests cover this. Coverage moved by at most 0.1 point (N50 P&L 75.2% → 75.1%), and REG P&L misplaced fell from 0.6% to 0.5%.

**Usage:** caps are lifted; no limit was hit. The session stopped once at about 08:51 and was resumed at 20:11, with nothing lost.

## LEAD review (2026-11-27): what changed
1. **HIGH, PBT when tax and exceptional items come in one step: fixed.**
   - When the step to PAT also adds exceptional items or the share of associates, the line before it is `pl.pbt_before_exceptional` or `pl.profit_before_assoc_exceptional`, never `pl.pbt`.
   - The chain no longer overrides a synonym tag, except within the after-tax family (`pl.pat` ↔ `pl.pat_continuing`). RELIANCE needs that exception: "Profit for the year" is printed for both lines. The chain still overrides weaker evidence (position, or label resemblance).
   - Lines under an "Exceptional items" heading count as exceptional, even when their label says "taxes" (ULTRACEMCO "Rates and Taxes").
   - Check across N50 + REG: 0 `pl.pbt` tags on a "before exceptional items" line (2 before this fix).
2. **MEDIUM, owners/NCI when OCI = 0: fixed.**
   - A heading that names its total ("Profit … attributable to", "Total comprehensive income attributable to") decides.
   - A bare "Attributable to" heading (ADANIPORTS prints three) or no heading: the total the pair adds up to decides. When several fit (they're then equal), profit comes first, and a second pair takes the next total.
   - A valued line saying "attributable" is a split, not a profit line ("Profit attributable to owners of the parent").
   - A run of split lines ends when owners or NCI repeats.
3. **MEDIUM, queue size: fixed.** `engine/tag_queue.json` went from 7 MB / 284k lines to 0.96 MB / ~1,220 lines. It's compact JSON with one line per label (labels at 2+ companies) or per company (`singles`), and short keys explained in the file's `keys`.
4. **Low items: all done.**
   - The share of associates after tax is now tagged `pl.share_assoc_jv`; the share of associates' OCI is an OCI item, not a share of profit.
   - Conflicts are no longer a `_conflicts` key on the first row. They go to an optional argument: `tag_statement(..., conflicts=[])`.
   - The dead `pass` and the unused `CHAIN` set are removed.
- **New tests:** PBT/exceptional/associates in one step (2 tests), synonym kept against the chain, share of associates after tax, owners split by heading, the tie with OCI = 0, bare "Attributable to" headings, the ULTRACEMCO-like exceptional block, conflicts outside the rows, and the compact queue.

## Files
- `engine/tagging.py`: the engine (new).
- `dev/tests/test_tagging.py`: unit tests (new). Synthetic statements only, so no PDFs are needed.
- `dev/scripts/seed_review.py`: what approving the pending seed candidates would do (new, measurement only).
- `dev/scripts/measure_tagging.py`: the measuring script (new). Modes: `--parse-only`, `--queue`, `--pending`, `--backfill-pages`. It reads cached PDFs only and never uses HOLDOUT. Its parse cache is `dev/test_output/parsed_tag/`; the cache key is a hash of the engine code without `tagging.py`.
- `engine/tag_queue.json`: the leftovers (see below).

## Interface (for wave 2, `merge_years`)
- `tagging.tag_rows(parsed, kind, synonyms=None) -> [(tag or None, how or None)]`, one entry per row of `parsed["rows"]`. `how` is `synonym`, `arithmetic` or `position`.
- `tagging.tag_statement(parsed, kind, synonyms=None, conflicts=None)` returns `[{"tag", "how", "parent", "section"}]`. For an untagged row, `parent` is its likely parent concept (2.3 step 5).
- `parsed` is one report's statement exactly as `extract_report` leaves it. The rows carry `groups` from `quality.check_statement`; if the groups are missing, tagging computes them with `quality._foot_column`. Nothing in `parsed` is changed.
- A report never has two rows with the same tag. When two rows claim one tag, the one with the stronger evidence keeps it: profit-chain arithmetic, then synonym, then arithmetic resemblance, then position.
- `tagging.load_synonyms()` reads `engine/synonyms.json`, the approved list. A missing file counts as an empty list, and a label approved for two ids is ignored. The engine has no path to `synonyms_pending.json`; a test checks this. Load the synonyms once per run and pass them as `synonyms=`.
- `tagging.is_per_share_tag(tag)` is True for EPS, share counts and face value (no ₹-unit conversion).
- `tagging.queue_entries(...)` and `tagging.write_queue(...)` build the queue.

## How rows are tagged (in this order)
1. **Synonym:** an exact match of the normalised label against `synonyms.json` plus the seed labels in `concepts.json`. A label several concepts share is decided by the row's section. In the cash-flow working-capital section, "(Increase)/decrease in X" matches X (chat, 2026-11-26).
2. **Arithmetic:**
   - *Profit chain:* it starts from total income − total expenses, and each next profit line equals the previous one plus or minus the items between them, checked in every year column. The items added name the line.
   - *Totals and parts:* totals come from their parts (one common parent), and parts take their total as parent.
   - *Owners/NCI splits:* as described in review item 2 above.
   - *Cash flow:* CFO/CFI/CFF are the members of the net change; the closing cash members are opening cash and the FX effect.
3. **Position:** EPS variants follow their heading. The cash flow's first line is the starting profit. A bare "Total" closing a balance-sheet section gets that section's total. Otherwise a row can take the closest-resembling concept allowed in its section (≥ 0.67; never for opposites).
4. **Leftovers:** written to `engine/tag_queue.json`.
5. **Still untagged:** the tag is None (today's logic applies), with a likely `parent`.

## Numbers (consolidated; parses from this worktree's engine `ba9b38877633`)
Coverage is the % of line-item rows with at least one value.

| Set | Statement | Reports | Rows | synonym | arithmetic | position | Tagged |
|---|---|---|---|---|---|---|---|
| N50 | P&L | 356 | 14,132 | 46.9% | 24.6% | 3.7% | **75.1%** |
| N50 | BS | 361 | 16,714 | 75.4% | 13.3% | 0.8% | **89.5%** |
| N50 | CF | 360 | 20,244 | 25.1% | 20.0% | 2.2% | **47.3%** |
| N50 | all | 1,077 | 51,090 | 47.6% | 19.1% | 2.2% | **68.8%** |
| REG | P&L | 865 | 29,931 | 46.7% | 23.1% | 3.6% | **73.4%** |
| REG | BS | 871 | 36,102 | 73.5% | 11.8% | 0.9% | **86.2%** |
| REG | CF | 856 | 44,687 | 24.9% | 19.2% | 2.5% | **46.6%** |
| REG | all | 2,592 | 110,720 | 46.7% | 17.9% | 2.3% | **66.8%** |

Before the review fixes: N50 P&L 74.3%, REG P&L 72.8%. BS and CF are unchanged.

- **If `synonyms_pending.json` were approved in full** (measurement only): N50 P&L 76.2%, BS 90.6%, CF 49.8%; REG P&L 74.1%, BS 87.1%, CF 48.8%.
- **Conflicts:** 0 left after settling, by construction. Before settling, (report, tag) pairs with 2+ claimants:
  - N50: P&L 207 in 356 reports, BS 57, CF 17.
  - REG: P&L 393, BS 164, CF 81.
  - Most are a total printed twice, or two lines for one concept (`pl.share_assoc_jv`: associates and JVs printed separately).
- **Consistency:** the same tag and year, from its own report vs the next report's comparative column.
  - N50: P&L 90.1% agree / 9.3% restated / **0.5% misplaced**; BS 88.8 / 10.8 / **0.4**; CF 87.6 / 11.6 / **0.8**.
  - REG: P&L 91.4 / 8.0 / **0.6**; BS 89.5 / 10.1 / **0.5**; CF 88.1 / 11.2 / **0.7**.
  - Baseline: rows with the same normalised label in both reports agree 90.7% (P&L), 90.1% (BS) and 90.1% (CF) on N50. The ~10% that differs is restatement or parsing, not tagging.

## Tag queue (`engine/tag_queue.json`, N50 + REG, format `finxl-tag-queue/2`)
- 36,309 untagged rows under about 8,300 normalised labels.
- `entries`: about 1,110 labels found at 2+ companies, sorted by number of companies. Each has the label, count, number of companies, 3 example companies, likely parent, and 2 examples (company, FY, page, previous and next label, own-year value).
- `singles`: about 7,190 labels found at one company only, grouped by company (statement, label, rows, parent, FY, page).
- Bare "Subtotal"/"Total" rows are left out.

## Requests for the LEAD (`concepts.json` is read-only for D)
1. **`sum_of` has no signs.** Examples: `pl.profit_before_assoc_exceptional` = total_income − total_expenses, and `pl.pat_continuing` = pbt − tax_total.
2. **Missing or wrong `parent`:**
   - `cf.op_profit_before_wc` has `parent: null`, but it's a member of `cf.cash_generated_ops`.
   - `cf.cfi`, `cf.cff`, `cf.op_profit_before_wc` and `cf.cash_generated_ops` have an empty `sum_of`.
3. **Missing concepts:**
   - *P&L:*
     - Profit after exceptional items but before the share of associates (ULTRACEMCO, GRASIM-like order).
     - Profit after tax before the share of associates.
     - EPS before exceptional items.
     - The OCI split into continuing and discontinued blocks.
     - Separate share-of-associates and share-of-JVs lines (one id today).
     - Owners/NCI of continuing-operations profit.
   - *BS:*
     - Employee benefit obligations.
     - Unearned and deferred revenue.
     - Trade receivables billed/unbilled.
     - Reserves and surplus.
   - *CF:*
     - (Increase)/decrease in provisions and in other assets.
     - Interest expense as an adjustment.
     - Bad debts written off.
     - Gross short-term borrowings.
     - Investments in associates/JVs.
     - Interest and dividend income combined.
     - The cash components printed under the CF.
4. Labels the parser garbles ("Inventories (b) Financial assets" at 36 companies) are agent C's area.

## Notes for wave 2
- Call `tag_rows` once per (report, kind) in `merge_years`, before keying rows. A row with a tag keys on the tag; an untagged row keeps today's key.
- Tagging takes about 20 ms per statement.
