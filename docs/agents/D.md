# Agent D: Tagging (branch `d-tagging`)

**Task (wave 1):** PARSER_PLAN 2.3: the tagging engine `engine/tagging.py` with unit tests. It is **not wired into the parser**: no edits to `merge_years`, `finxl.py` or `ar_extract.py`. It was measured on N50 and REG from parsed reports (cached PDFs only, never HOLDOUT).

**Status: READY** (wave 1). `pytest dev/tests` passes (23 tests: 21 new in `dev/tests/test_tagging.py`, plus the 2 existing ones). Waiting for the LEAD to say wave 2. Before wave 2 I rebase onto `loop/integration`, which has the LEAD's "unit unclear" change in `merge_years`.

**Last checkpoint:** the commit that adds this READY file (see `git log d-tagging`). Earlier checkpoints: `bd63f9b` (engine and measuring script), `57df40f` (profit-chain fixes), `76c211c` (unit tests).

**Usage:** caps are lifted. No limit was hit. The session stopped once at about 08:51 and was resumed at 20:11. The N50 + REG parse cache was complete by then, so no work was lost.

## Files
- `engine/tagging.py`: the engine (new).
- `dev/tests/test_tagging.py`: unit tests (new). Synthetic statements only, so no PDFs are needed.
- `dev/scripts/measure_tagging.py`: the measuring script (new). It reads cached PDFs only and refuses HOLDOUT; it also drops any HOLDOUT ticker from other sets. Its parse cache is `dev/test_output/parsed_tag/` and keeps the footing groups and pages. The cache key is a hash of the engine code without `tagging.py`, so a tagging change doesn't trigger a re-parse.
- `engine/tag_queue.json`: the leftovers (see below).

## Interface (for wave 2, `merge_years`)
- `tagging.tag_rows(parsed, kind, synonyms=None) -> [(tag or None, how or None)]`, one entry per row of `parsed["rows"]`. `how` is `synonym`, `arithmetic` or `position`.
- `tagging.tag_statement(parsed, kind, synonyms=None)` returns `[{"tag", "how", "parent", "section"}]`. For an untagged row, `parent` is the likely parent concept (for 2.3 step 5: "company-specific rows under their parent tag").
- `parsed` is one report's statement exactly as `extract_report` leaves it. The rows carry `groups` from `quality.check_statement`; if the groups are missing, tagging computes them with `quality._foot_column`. Nothing in `parsed` is changed.
- A report never has two rows with the same tag. When two rows claim one tag, the one with the stronger evidence keeps it: profit-chain arithmetic, then synonym, then arithmetic resemblance, then position. The other row is left untagged.
- `tagging.load_synonyms()` reads `engine/synonyms.json`, the approved list. A missing file counts as an empty list, and a label approved for two different ids is ignored. The engine never reads `synonyms_pending.json`; a test checks this. Load the synonyms once per run and pass them in as `synonyms=`.
- `tagging.is_per_share_tag(tag)` is True for EPS, share counts and face value (no ₹-unit conversion).
- `tagging.queue_entries(parsed, kind, tags, company, fy)` and `tagging.write_queue(entries, path)` build the queue.

## How rows are tagged (in this order)
1. **Synonym:** an exact match of the normalised label against `synonyms.json` plus the seed labels in `concepts.json`. Normalisation is `finxl.norm_label`, then singular word forms, "period" = "year", no unit words, and "profit/(loss)" = "profit". A label that several concepts share ("Borrowings", "Investments", "Owners of the Company", "Basic") is decided by the section the row is in: non-current vs current, the attributable-to block, the continuing/discontinued EPS block. In the cash-flow working-capital section, "(Increase)/decrease in X" matches X, and the printed sign is kept (chat, 2026-11-26).
2. **Arithmetic:**
   - *Profit chain:* it starts from total income − total expenses. Each next profit line equals the previous one plus or minus the items between them, checked in every year column. What was added (associates, exceptional items, tax, discontinued operations, OCI) decides the id: `profit_before_assoc_exceptional`, `pbt_before_exceptional`, `pbt`, `pat_continuing`, `pat`, `tci`, `oci_total`.
   - *Totals and parts:* a sum whose tagged members share one parent concept becomes that parent (for example Equity attributable = share capital + other equity). The members of a tagged total get it as their parent, plus the child concept their label resembles.
   - *Owners/NCI pairs:* each pair gets the total it adds up to.
   - *Cash flow:* the members of the net change are CFO, CFI and CFF, in that order. The closing cash members are opening cash and the FX effect. CFO = cash generated from operations + taxes paid.
3. **Position:** EPS variants follow their heading. The cash flow's first line is `start_pbt` or `start_pat`. A bare "Total" closing a balance-sheet section gets that section's total. Otherwise a row can take the closest-resembling concept allowed in its section (Jaccard ≥ 0.67; opposites such as asset/liability or purchase/sale never match).
4. **Leftovers:** written to `engine/tag_queue.json`.
5. **Still untagged:** the tag is None (today's merge logic applies), with a `parent` where one is known.

RELIANCE FY2023 (comparative FY2022) checks out: "Profit from continuing operations" 66,184 → `pl.pat_continuing`, "Profit for the year" 67,845 → `pl.pat`. Synthetic tests cover the case where both rows carry the same label ("Profit for the Year" twice); the arithmetic decides there.

## Numbers (consolidated; parses from this worktree's engine `ba9b38877633`)
Coverage is the % of line-item rows with at least one value.

| Set | Statement | Reports | Rows | synonym | arithmetic | position | Tagged |
|---|---|---|---|---|---|---|---|
| N50 | P&L | 356 | 14,132 | 47.1% | 23.4% | 3.9% | **74.3%** |
| N50 | BS | 361 | 16,714 | 75.4% | 13.3% | 0.8% | **89.5%** |
| N50 | CF | 360 | 20,244 | 25.1% | 20.0% | 2.2% | **47.3%** |
| N50 | all | 1,077 | 51,090 | 47.6% | 18.7% | 2.2% | **68.6%** |
| REG | P&L | 865 | 29,931 | 46.9% | 22.3% | 3.7% | **72.8%** |
| REG | BS | 871 | 36,102 | 73.5% | 11.8% | 0.9% | **86.2%** |
| REG | CF | 856 | 44,687 | 24.9% | 19.2% | 2.5% | **46.6%** |
| REG | all | 2,592 | 110,720 | 46.7% | 17.6% | 2.3% | **66.6%** |

- **If `synonyms_pending.json` were approved in full** (measurement only; the engine doesn't use it): N50 P&L 75.4%, BS 90.6%, CF 49.8%; REG P&L 73.5%, BS 87.1%, CF 48.8%. That's only +1–3 points: most of those pairs link labels that tagging already covers.
- **Conflicts:** after settling there are 0 by construction. Before settling, (report, tag) pairs with 2+ claimants were:
  - N50: P&L 196 in 356 reports, BS 57, CF 17.
  - REG: P&L 374, BS 164, CF 81.
  - Most of them are the same total printed twice ("Cash at the end of the year" repeated in the cash reconciliation, a "Subtotal" under "Total current assets") or the profit chain overruling a same-named label. The stronger evidence keeps the tag in each case.
- **Consistency:** the same tag and year, read from its own report and from the next report's comparative column (measured on the rows tagged in both).
  - N50: P&L 90.1% agree / 9.4% restated / **0.6% misplaced**; BS 88.8 / 10.8 / **0.4**; CF 87.6 / 11.6 / **0.8**.
  - REG: P&L 91.4 / 8.0 / **0.6**; BS 89.5 / 10.1 / **0.5**; CF 88.1 / 11.2 / **0.7**.
  - "Restated" means the own-year value appears nowhere in the next report. "Misplaced" means it sits on a different row of the next report, which would be a real tagging error. Some "misplaced" cases are chance value matches.
  - Baseline: rows with the *same normalised label* in both reports agree 90.7% (P&L), 90.1% (BS) and 90.1% (CF) on N50. The ~10% that differs is restatement or parsing, not tagging.

## Tag queue (`engine/tag_queue.json`, N50 + REG)
- 36,500 untagged rows under 8,303 normalised labels.
- 1,114 of those labels appear at 2+ companies and cover 17,202 rows. The file is sorted by number of companies.
- Each entry has statement, normalised label, count, companies, likely parents, and up to 3 occurrences (each with company, FY, PDF pages, label, heading, previous and next label, values by year, and unit).
- Bare "Subtotal"/"Total" rows are left out: they're unlabelled figures with nothing to resolve by label.
- File size about 7 MB. The LEAD splits it into `tag_queue_<n>.json` for R1–R4.

## Requests for the LEAD (`concepts.json` is read-only for D)
1. **`sum_of` has no signs.** Examples: `pl.profit_before_assoc_exceptional` = total_income **−** total_expenses, `pl.pat_continuing` = pbt **−** tax_total, and `pl.pat_discontinued` lists discontinued_tax, whose own sign is −1. Tagging doesn't rely on `sum_of` (it reads signs from the footing groups), but anything else that uses `sum_of` will need signs.
2. **Missing or wrong `parent`:**
   - `cf.op_profit_before_wc` has `parent: null`, but it's a member of `cf.cash_generated_ops`.
   - `cf.cfi`, `cf.cff`, `cf.op_profit_before_wc` and `cf.cash_generated_ops` have an empty `sum_of`.
3. **Missing concepts** seen in N50 and REG. These rows stay untagged or queued:
   - *P&L:*
     - "Profit before share of associates/JVs and tax" when exceptional items come *before* the share (GRASIM-like order).
     - "Profit after tax before share of associates" (ADANIENT FY2020).
     - "EPS before exceptional items" (RELIANCE).
     - OCI split into continuing and discontinued blocks (RELIANCE FY2023). Today only one block takes the `oci_*` ids.
   - *BS:*
     - "Employee benefit obligations" (non-current and current).
     - "Unearned and deferred revenue".
     - Trade receivables "Billed"/"Unbilled" (TCS, IT companies).
     - "Reserves and surplus" (22 companies).
   - *CF:*
     - "(Increase)/decrease in provisions" (26 companies) and "in other assets" (21).
     - "Interest expense" as an adjustment (20).
     - "Bad debts written off" (16).
     - Proceeds/repayment of short-term borrowings shown gross (19).
     - Investments in associates/JVs (18).
     - Interest and dividend income combined (INFY).
     - The cash components printed under the CF: cash on hand, current accounts.
4. Labels that the parser garbles (for example "Inventory (b) Financial asset" at 36 companies) are agent C's area. I've only noted them here.

## Notes for wave 2
- Call `tag_rows` once per (report, kind) inside `merge_years`, before keying rows. A row with a tag keys on the tag; an untagged row keeps today's key.
- The "parent" of an untagged row is the natural place to put a company-specific row (2.3 step 5).
- Tagging takes about 20 ms per statement (N50, 1,077 statements in about 25 s, including JSON loading).
