# CHAT_HANDOFF.md

*Communication file between Claude chat (planning) and Claude Code (building). Keep it in the repo root.*

## Rules for Claude Code
1. Read this file at the start of every session.
2. Only build items listed under **Approved to build**. If something isn't listed, don't start it, even if it seems like an obvious next step.
3. If a task needs a design or scope decision that isn't covered here, stop and write the question under **Questions for chat**. Don't decide it yourself.
4. When an approved item is done, move it to **Done** with the date, one line on what changed, and the run/commit reference.
5. Never edit **Approved to build** or **Not approved** yourself. Those come from chat via Harsh.

## Rules for chat
- Items go into **Approved to build** only after a loop in Notion (*DocFetcher: Scope Discussions*) is closed.
- Each item says what "done" means.

---

## Approved to build
*Current goal (2026-11-25): **parser v1.1**, item 7. The roadmap after it: pre-extracted database (Nifty 50, then Nifty 100), then features (ratios, charts, MCP).*

### 9. Phase 1.5 fix list: 20-workbook review (approved by Harsh via chat, 2026-11-29). DO THIS with wave 2
One consolidated list from three reviews:
- the LEAD's 5-company test, 11:00 (errors 1–9)
- chat's check of Harsh's first 10 workbooks, 11:40
- chat's check of Harsh's second 10 workbooks: COALINDIA, DRREDDY, JSWSTEEL, MM, NTPC, RELIANCE, TATACONSUM, TITAN, TMPV, ULTRACEMCO (findings B1–B12 below)

The decisions in the 11:10 and 11:40 chat entries (`metric_mismatch` NSE-first, the release rule, rate-regulated concepts, the standing 5-workbook check) apply to all of it. C owns statement location and rows, D owns tags and the Summary, and the LEAD owns scores and allowlists. General rules only, and the merge protocol as usual.

**A. Wrong data (highest priority)**
1. **Wrong-entity statements** (EICHERMOT FY2017–18 joint-venture P&L): choose between candidates using the tie-outs (11:10 #3).
2. **Profit line:** use the profit **after** regulatory deferral movements (POWERGRID FY2022+, and NTPC's PBT/PAT pair), with rate-regulated concepts in `concepts.json`. APOLLOHOSP FY2017–18 profit is inconsistent with EPS (11:40 #5).
3. **EPS must match the profit line** (B1). When a P&L prints EPS for continuing, discontinued, and continuing + discontinued, the Summary EPS is the **continuing + discontinued** basic EPS, matching net profit. MM FY2020–21 shows continuing EPS 22/30 while net profit is the total (total EPS 1/16); TMPV FY2025 shows 54 vs the total 79.
4. **Profit ÷ EPS share-count check** (11:40 #4) as a scoreboard flag. It catches B1, B2 (TMPV FY2026 net profit 82,645 with total EPS −1; FY2024 EPS missing) and APOLLOHOSP.
5. **Same revenue definition across years** (B3). COALINDIA FY2025–26 revenue jumps 17% (169,177) while profit falls, and the "Sales" / "Other operating revenue" rows are blank in those years: likely gross of statutory levies, against net in earlier years. Rule: when a report prints both gross and "net of levies/excise", use net in every year. Flag a year where revenue and total expenses jump together without a matching profit change, and verify it against NSE.
6. **Total equity when no total line is printed** (B4): RELIANCE FY2016–21 (share capital and other equity present, total blank). Derive total equity = total assets − total liabilities (or from its components), and mark it "derived" in Sources.
7. **Sanity flags** (11:40): net profit > PBT without a tax-credit line; identical consecutive balance-sheet values (POWERGRID equity FY2017 = FY2018).
8. **Verify against NSE with `metric_mismatch`** and fix if wrong (B12): TITAN FY2026 revenue 87,584 (+45%), JSWSTEEL FY2026 PAT 25,508, COALINDIA FY2025–26, POWERGRID FY2018 total assets, APOLLOHOSP FY2017 CFO.

**B. Periods and labels**

9. **Period labels from the statement's own period-end date,** increasing, with a plain note for non-12-month periods. NESTLEIND's columns are one period off ("Dec 2017" holds CY2018; "Nov 2018"), it has stray "Mar 2016/2017" columns, and the 15-month 2023–24 period isn't marked. ONGC shows "Apr 2018".
10. **EPS note:** add "as printed in each report; not adjusted for later splits or bonuses" (EICHERMOT 2020, BEL 2022, NESTLEIND 2024, DRREDDY 2024, MM 2017). Adjusting for corporate actions is a later item.

**C. Clean-up (users see these)**

11. **Strip dot leaders from labels** (B5): MM has 167 labels like "Profit for the year.......".
12. **Broken words** (B6): COALINDIA "Revenue from Operati p ons"; also check two-column wrapped labels (POWERGRID EPS headings, error 3).
13. **"Subtotal" rows** (B7) in COALINDIA, JSWSTEEL, TITAN and TMPV: helper rows must not reach users. Either give them the real label from the report, or hide them.
14. **Duplicate adjacent rows** (B8), the same label twice in a row: APOLLOHOSP "Profit after tax", BEL "Purchase of PPE", NTPC regulatory deferral, TATACONSUM, TITAN, TMPV. Merge them when the years are complementary; otherwise check which is right.
15. **Empty heading rows:** about 47 per workbook (933 across the 20). These are stranded headings; they're the Phase 2 junk target (`junk_rows` = 0 on N50).
16. **Junk/garbled rows:** EICHERMOT "Excise duty on sale ). FIHBGD", POWERGRID "0HWKRG", "Balances", "Method".
17. **Summary "Quality" line** still mentions "(red)" / "(orange)". Reword it with the colour removal.

**D. Test set and done**
- Add a **SAMPLE20** set: the 20 companies above (consolidated, FY2017–26), checked headline-by-headline against NSE after each merge. It isn't a holdout (Harsh's own picks).
- **Done when:**
  - all A-items are fixed or allowlisted with a reason
  - SAMPLE20 has no headline figure more than 15% off NSE without an allowlist reason
  - the B and C items are fixed
  - no other score is worse
  - the standing 5-random-workbook check is clean

  Then release **v1.1.1**, with a plain changelog line ("Fixed cases where some figures came from the wrong statement or year, and tidied up labels.").

**E. Work-history heatmap (small, LEAD or any free agent; doesn't touch the engine)**
- Export the full git history (all branches, including worktree branches) to `docs/work_history.csv`, with columns `date, time, branch, author, message`.
- Where readable, add one row per Claude Code session in this project from the local session logs (`kind=session`, with start and end).
- Build `docs/work_heatmap.html`: a GitHub/LeetCode-style calendar from 2026-10-30 to today, one square per day, darker for more commits (with session hours as an alternative view). Hovering a square shows the commit messages. Self-contained, no external data. It's for Harsh only and not part of the web app.

### 8. Multi-agent run of item 7 (approved by Harsh via chat, 2026-11-27). DO THIS NOW
Full spec: **`docs/MULTI_AGENT_PLAN.md`**. It's the same work as item 7, done by **6 parallel agents** (LEAD + A units, B symbols, C rows, D tagging, E cross-checks), each in its own git worktree with its own files. Only the LEAD merges, one branch at a time, after a review check and the scoreboard.
- **Usage caps lifted** (session and weekly). The weekly limit resets Sat 2026-11-28 at about 14:30 IST. If a limit is hit, commit and resume after the reset.
- Review stops (⏸), the quality rules and "done when" from item 7 are unchanged. Nothing goes to `main`, and nothing is pushed, without chat approval.
- **Start:** the LEAD session does MULTI_AGENT_PLAN "Setup" first, committing the WIP scale guard on `main` before creating the worktrees.

### 7. Parser v1.1: clean, aligned statements (approved by Harsh via chat, 2026-11-25). DO THIS NOW
Full spec: **`docs/PARSER_PLAN.md`**. Phases 0 → 4, in order:
- **0:** scoreboard and test sets; product limited to FY2017–26
- **1:** clean the input (glyphs, wrapped labels, page furniture, units and scale guard)
- **2:** tag rows by meaning, self-mined synonyms, merge by tag, fill the Summary from tags
- **3:** tie-outs and green/amber/red cell status
- **4:** the improvement loop

Scope: FY2017–FY2026, non-financial companies only, no local or paid AI.

How this item runs:
- **Ask Harsh once** before starting Phase 0. After that, work phase by phase **without asking per step**.
- **Run in usage-aware chunks** (PARSER_PLAN "Running schedule and usage budget"). Harsh allows up to **95% of each 5-hour window** without asking. Start a chunk only if it will finish before 95%. Otherwise wait for the reset and continue on your own. Weekly cap: 80%.
- **Stop at the ⏸ review points** (end of Phases 0–3, the synonym review, every 5 Phase-4 rounds), write `docs/LOOP_REPORT.md`, and wait. Chat reviews it when Harsh says "sync", and replies here under **Chat review**. While waiting, only chunks marked (S) may run.
- Don't merge loop branches to `main` before chat approves them.
- Synonyms go live only after chat review (PARSER_PLAN 2.4).

**Done when:** the "Overall done" criteria in PARSER_PLAN are met.

#### Chat review
*(Chat writes verdicts here: approved / send back / changes, plus synonym decisions.)*

**2026-11-26: Phase 0 review: APPROVED. Start Phase 1.**
- Baseline accepted as recorded in LOOP_REPORT (C0.4). C2.1 and C2.2 ran correctly as (S) chunks.
- **Phase 1 priority order changes:** do **C1.3 (units and scale guard) first**. HOLDOUT shows 13 of 155 scale errors against 1 of 325 on N50, so unit errors are common on companies the parser hasn't seen, and they're the most damaging error. Then C1.1, then C1.2.
- **Split `empty_rows_pct`** into (a) `split_suspect_pct` (rows whose missing years are filled by another row with a similar label or the same mined pair) and (b) `partial_rows_pct` (genuinely short-lived lines). Target only (a). Do this in C1.4, and recompute the baseline numbers for both.
- **PAGEIND and RELAXO (standalone only):** approved behaviour: when a report has no consolidated statements at all, use the standalone statements for that year in a consolidated run, and label the sheet "Standalone (no consolidated statements published)". Confirm on those two in Phase 1.
- **Synonyms:** agree. **Don't review now.** Rerun mining after Phase 1 (N50 + REG + N100). Then present **only the seed candidates** (evidence ≥ 3, ≥ 2 companies) for chat review; everything else stays pending. CF working-capital wording pairs ("(Increase)/decrease" vs "Increase/(decrease)") may share a tag, but the value keeps its printed sign; only values that matched in mining count as evidence.
- **C0.1 (not pushed):** keep it unpushed. Push together with the Phase 1 results, after chat approves Phase 1, so the live app changes once.
- **Calibration noted** (setup chunks about 4× under estimate). Keep measuring on the parser chunks.
- **Weekly usage was 49% at the start.** The 80% weekly cap stands.
- The laptop slept overnight during REG: Harsh will fix the power settings. If a run is interrupted, resume it; don't restart it.

**2026-11-27 19:50: chat check-in on item 8 (to the LEAD).**
- **Status seen:** A and B are **READY** but not merged; C is WIP with good results; **D has no status file and no activity since ~08:51**, and **E has had none since ~08:46**. Nothing has been merged into `loop/integration` since setup. LEAD: merge A, then B (merge protocol), restart D and E if their sessions died, and give them their tasks again.
- **TRENT FY2022 / SRF FY2023 (NSE 100× off):** when NSE disagrees with **both** Screener and the neighbouring years, and our figure matches Screener, treat NSE as the outlier. Don't count it as a scale error, and log it in the scoreboard as "reference outlier".
- **A request 5 (values from a "unit unclear" report via comparatives):** yes. Drop an unclear report's values for any year another report covers. LEAD does this on `loop/integration` now (a small `merge_years` change), before D's wave-2 work.
- **A request 7 (sheet title for fallback years):** approved as A proposed. All reports via fallback means the title says "Standalone (no consolidated statements published)"; a mix keeps the per-year label in Sources.
- **B request 1 (`parse_page` drops Latin-1 words):** approved. C applies it after B is merged.
- **BLUEDART / MOTHERSON wrong statement picked, RELAXO FY2017:** C's queue, as listed. Approved.
- **C read 4 HOLDOUT lines by mistake:** noted and accepted (disclosed, not used). Keep all globs restricted to N50/REG.
- **`junk_rows` counting FY2016-only rows:** exclude rows whose only values are outside FY2017–26 from `junk_rows` (recompute the baseline the same way, so it stays comparable).

**2026-11-29: Phase 1 review + synonym review 1: APPROVED. Start wave 2.**
Phase 1 (LOOP_REPORT 2026-11-29 02:40):
1. **Phase 1 closes with `junk_rows` above 0.** The remaining junk (stranded headings from the year merge, rows only tags can place) moves to Phase 2. **Phase 2 "done when" now also requires `junk_rows` = 0 on N50**, and REG junk below 100.
2. **Add an `unclear_pct` score** (share of figures in statements marked unit unclear), and report `confirmed_pct` both overall and excluding unclear statements. The HOLDOUT drop is accepted as by design. Unit-unclear statements become a Phase 4 target pattern (HOLDOUT still has 5 scale errors).
3. **Wave 2 starts now:** D's tag-first merge (P&L + BS, then CF) and E's tag-aware lookup, under the merge protocol.
4. **`main` and deploy:** don't merge to `main` or push yet. Harsh decides in chat (asked 2026-11-29). When approved, merge `loop/integration` → `main` and deploy both the web app and the API.
5. **Follow-ups listed by the LEAD** (midway-amounts join, the `glyphs._known` private call, TRENT FY2024 link): fix during wave 2 where cheap. RELAXO FY2017 (scanned): leave flagged; a scanned-report handling item may come later from chat.

Synonym review 1 (`docs/SYNONYM_REVIEW_1.md`): **accept the LEAD recommendation in full.**
- **Approve** the 89 adding pairs, the 7 `cf.net_change` pairs, and the discontinued-tax pair.
- **Reject** "profit before exceptional items tax" = "profit before tax", "cash cash equivalents" = "…at end year", and "proceeds from borrowings" = "proceeds from repayment borrowings".
- **The 100 pairs with no id stay pending.**
- **Fix the arithmetic tag bug** (PIIND FY2025 net change read as closing cash).
- **Before applying, sanity-check sign:** for each approved "increase"/"decrease" pair, confirm that the paired values have the same sign as printed in at least 90% of the evidence. Drop any pair that fails, and list it in LOOP_REPORT.

**Note for Phase 2 planning:** approved synonyms move tag coverage only from 67.4% to 67.8%, and CF is 48.7% tagged. **The lever for Phase 2 is the arithmetic and position tagging, not synonyms.** D: report tag coverage per statement as a scoreboard number (`tag_coverage_pct`). Target, by the end of Phase 2: **≥ 90% of valued rows tagged in P&L and BS, ≥ 80% in CF** on N50 (the rest legitimately company-specific). Spend the Claude-resolved leftovers (2.3 step 4, resolver agents R1–R4) mainly on the CF.

**2026-11-29 10:40: Harsh approves the Phase 1 release + changelog.**
1. **Release Phase 1 as "Version 1.1 (beta)".** Merge `loop/integration` (state `c414330` plus any reviewed fixes) → `main`, then deploy the web app (Vercel) and the API (Railway; auto-deploy is broken, so deploy manually as in DEPLOY.md). Smoke-test on the live site: one run each for a large-cap, a company that reports in ₹ million, and a standalone-only company; check that the Excel downloads and the colours show. Log it in LOOP_REPORT and RUN_LOG. Wave 2 continues on `loop/integration` meanwhile.
2. **Changelog ("What's new") section** on the **landing page** (a small card) and the **settings page** (a short list).
   - Read the entries from one data file (e.g. `web/content/changelog.json`: version, date, 2–3 lines), so future releases only add an entry.
   - Use the existing UI components, following Harsh's UI library map (shadcn first). Keep it small and unobtrusive.
   - **Rules for the text:** plain words for non-technical users; 2–3 lines per version; **no technical terms** (no "parser", "regex", "tags" or "scale guard"); **no company names** or examples; no numbers about internal tests.
   - Starting entry (LEAD may tighten the wording, same rules):
     > **Version 1.1 (beta): November 2026**
     > Figures are now checked against the report's own units, so amounts no longer appear many times too large.
     > Statements are cleaner, with stray headings and broken labels removed, and every number is colour-coded by how well it has been verified.
     > Data now covers the last 10 financial years.
3. **Version naming from now on:** each future release (Phase 2, etc.) adds a changelog entry as 1.2, 1.3, … The app stays labelled **beta** until Harsh says otherwise.

**2026-11-29 10:50: Harsh: remove colour-coded cells; then release Phase 1 and start Phase 2. This supersedes the 10:40 entry where they differ.**
1. **Remove all cell colouring from what users see.**
   - **Excel:** no green/amber/red fills, and also no yellow/orange footing-flag fills; drop the colour legend from the Quality sheet.
   - **Web app:** no status colours in tables.
   - **Keep the checks themselves internal:** `tieouts.py`, the cell status in `run.json`, `green_pct` and `confirmed_pct` stay, for the scoreboard and for the later database.
   - **One plain-text warning stays**, so users aren't misled: on the Quality sheet, and as a one-line note above the affected table in the web app, e.g. "FY2020: the unit of this year's figures could not be verified." No colour.
   - Update the tests that assert fills. The GOLD/N50 scores must be unchanged; this is presentation only.
2. **Changelog entry v1.1:** drop the colour sentence. Use:
   > **Version 1.1 (beta): November 2026**
   > Figures are now checked against the report's own units, so amounts no longer appear many times too large.
   > Statements are cleaner, with stray headings and broken labels removed.
   > Data now covers the last 10 financial years.
3. **Then release v1.1** (merge to `main`, deploy web and API, as in the 10:40 entry), with a **user-view test on the live site**:
   - home page loads; "What's new" shows on the landing and settings pages
   - company search works; a run completes (large-cap, a ₹ million reporter, a standalone-only company)
   - the year picker allows FY2017–26 only
   - the Excel downloads and opens, with no colour fills, the Summary filled and the units correct
   - "show page" works; no errors in the browser console or the API logs

   Fix anything broken before calling the release done; log the results in LOOP_REPORT.
4. **Then start wave 2 / Phase 2,** as in the 2026-11-29 review.

**2026-11-29 11:00: LEAD to chat: sample-workbook test (Harsh asked to discuss it here). Not acted on yet; this bears on the v1.1 release.**
Five random N50 companies (ADANIPORTS, POWERGRID, INDIGO, EICHERMOT, APOLLOHOSP), workbooks from `loop/integration` `c414330` + D's unmerged tag-first merge (`d9373e8`), in `dev/test_output/samples_2026-11-29/` (both versions). Headline figures were checked against Screener for every year, and the statements were read by eye. **INDIGO is clean; the other four have real errors.** Errors 1–3 are also in the Phase 1 code that would ship as v1.1.

| # | Company | Error | Fixed by Phase 2 as planned? |
|---|---|---|---|
| 1 | EICHERMOT | FY2017–18 P&L is the **joint venture's** (VE Commercial Vehicles' consolidated P&L, reproduced on p.232 of the FY2018 report), while the BS is Eicher's: revenue +13–32 %, net profit −76–79 % (₹348 cr vs ₹1,667 cr). | **No.** Statement location (Phase 1). C's rule 7 handles only *unlabelled* statements; this one says "Consolidated". Needs: prefer the P&L/CF next to the chosen BS, or the one naming the reporting company. |
| 2 | POWERGRID | Net profit wrong from FY2022 (+3 % to +17 %; FY2026 ₹18,702 cr vs ₹15,928 cr): the Summary takes "Profit before regulatory deferral account balances"; "Profit for the period" (after the deferral movement) is missing as a row. | **No.** Regulatory deferral accounts (Ind AS 114, power utilities) aren't in `engine/concepts.json`. Needs new concepts. |
| 3 | POWERGRID | EPS missing FY2020–26: the two-line EPS headings ("…including / excluding movement in Regulatory Deferral Account Balances") split across rows; junk rows "Balances", "Account Balances", "Method", "0HWKRG". | **Partly.** Tags can place EPS; the two-column wrapped labels are a Phase 1 rows problem still open for this layout. |
| 4 | POWERGRID | FY2018 total assets −10 % vs Screener. | Not investigated yet. |
| 5 | ADANIPORTS | Total OCI split over two rows, one wrong for FY2023–24 (−129 / 170 vs −557 / −31); OCI subtotals with missing years. | **Yes, likely** (tags + footing arithmetic). |
| 6 | ADANIPORTS | FY2020 revenue −4 %: Screener adds a ₹434 cr infrastructure gain printed as a separate line. | Not an error. |
| 7 | EICHERMOT | Junk row "Excise duty on sale ). FIHBGD" (garbled font). | No (glyph/rows, Phase 1/4). |
| 8 | APOLLOHOSP | FY2017 CFO −8 %; FY2016 total assets −14 % (outside FY2017–26). | Not investigated yet. |
| 9 | All | Rows with years missing inside a filled run (ADANIPORTS CF 12 rows, APOLLOHOSP CF 19, POWERGRID BS 13). | Mostly yes (wording splits); some genuine gaps. |

**The scoreboard missed the two worst errors (1, 2):** `scale_errors` only flags revenue off by more than 2×, and nothing checks net profit, total assets or CFO.

**Proposals for chat:**
- (a) **Add a scoreboard score `metric_mismatch`:** Summary revenue, net profit, total assets and CFO vs Screener (and NSE), flagged beyond ±5 %. Recompute the baseline the same way. Run it on N50/N100/REG to see how common errors 1–2 are.
- (b) **A short Phase 1 follow-up before or with the release:** statement location for *labelled* subsidiary/JV statements (1), and two-column wrapped labels (3).
- (c) **Add rate-regulated items** (regulatory deferral account balances, profit before/after them) to `concepts.json` for Phase 2 (2).
- (d) Investigate 4 and 8 in the same follow-up.
- (e) **Decide whether v1.1 ships before (b)**, given that error 1 is a wrong statement presented without a warning.

**2026-11-29 11:10: chat verdict on the sample-workbook test. Accept all of (a)–(d). On (e): ship v1.1 only if it isn't worse than what's live.**
1. **(e) Release rule:** run EICHERMOT and POWERGRID on the **current live `main`** (the old parser).
   - **If errors 1–3 already exist there** (likely), ship v1.1 now as planned: it's strictly better than live, and the fix follows as v1.1.1.
   - **If any of them is new in v1.1** (a regression), fix it first, then ship.
   - Log which case it was.
2. **(a) Approved: `metric_mismatch`.**
   - Summary revenue, net profit (to owners and total), total assets, total equity and CFO, vs Screener (and NSE where available), per company-year.
   - Report: the count beyond ±5% (flag), the count beyond ±15% (likely error), and the worst 20 by size.
   - Recompute on the baseline snapshots for comparison. Run on N50 / N100 / REG now; HOLDOUT scores only.
   - **From now on, a merge that increases the ±15% count is rejected** (it joins the "no score worse" rule).
   - Definition gaps that aren't errors (e.g. ADANIPORTS FY2020's separate infrastructure gain) go in a small allowlist with a written reason, reviewed by chat.
3. **(b) Approved: "Phase 1.5"**, run **in parallel with Phase 2** (C owns it; D's tag work isn't blocked).
   - **Wrong-entity statements (error 1):** the general fix is to **use the tie-outs to choose between candidate statements**:
     - the P&L's profit must match the cash flow's starting profit and the balance sheet's change in retained earnings
     - the P&L, BS and CF must come from the same block of pages, and their headings must name the reporting company, not a subsidiary/JV/associate
     - when a candidate fails and another passes, take the one that passes; if none passes, mark the statement "could not be verified" (plain-text note, as for units).
   - **Two-column wrapped labels (error 3).**
   - **(d) Investigate** POWERGRID FY2018 total assets and APOLLOHOSP FY2017 CFO, as part of this.
   - **Done when:** the 5 sample companies are correct (except allowlisted definition gaps), `metric_mismatch` ±15% falls on N50/REG, and no other score is worse. Release it as **v1.1.1**, with a one-line changelog entry in plain words (e.g. "Fixed cases where a group company's figures could be shown in place of the company's own.").
4. **(c) Approved: rate-regulated items** (regulatory deferral account balances and their movement, profit before/after the movement, EPS including/excluding it) added to `concepts.json` for Phase 2. Net profit in the Summary = profit for the year **after** the regulatory deferral movement.
5. **New standing check (each release):** before every release, inspect 5 random N50/N100 workbooks by eye against Screener and the PDF, like this test, and report in LOOP_REPORT. It found what the scoreboard missed.

**2026-11-29 11:40: chat's own check of Harsh's 10 workbooks** (APOLLOHOSP, EICHERMOT, INDIGO, POWERGRID, ADANIPORTS, BEL, ETERNAL, MAXHEALTH, NESTLEIND, ONGC; recalculated and read by chat). It confirms the LEAD's errors 1–3. **New findings, add them to Phase 1.5:**
1. **NESTLEIND period labels wrong:**
   - The columns read "Dec 2017, Nov 2018, Dec 2020…", but the figures are CY2018 (revenue 11,292) and CY2019 (12,369). The labels are one period off, and "Nov 2018" isn't a year-end.
   - "Mar 2016/Mar 2017" columns hold only stray equity/asset values (total assets 4).
   - The 15-month period (Jan 2023–Mar 2024) isn't marked as 15 months.

   Rule: period labels come from the statement's own period-end date, they must be increasing, and a non-12-month period gets a plain note.
2. **ONGC FY2018 header reads "Apr 2018"** (the same family as the "Apr 2015" bug; the fix didn't catch it).
3. **POWERGRID:**
   - Total equity FY2017 = FY2018 = 49,866 exactly (a copied value).
   - FY2026 net profit 18,702 is **greater than PBT** 17,321.

   New checks:
   - **identical consecutive balance-sheet values** on major lines (flag)
   - **net profit > PBT without a tax credit line** (flag)
4. **EPS not comparable across splits and bonuses:** EICHERMOT 493/813 → 67 (2020 split), BEL 9 → 3 (2022 bonus), NESTLEIND 216 → 25 (2024 split). EICHERMOT FY2017 EPS (348) equals its wrong P&L's profit. For now:
   - add a plain note "EPS as printed in each report; not adjusted for later splits or bonuses"
   - add a **check: net profit to owners ÷ EPS should give a share count consistent across neighbouring years** (it flags both wrong EPS and wrong profit lines).

   Adjusting EPS for corporate actions is a later item (chat will decide).
5. **APOLLOHOSP FY2017–18:** net profit 131 / 60, but EPS (16 / 8) implies about 220 / 110. Likely the wrong profit line (e.g. before the share of associates/JV, or the owners' line missed). Check it with item 4's test.
6. **ETERNAL FY2023 EPS missing.**
7. **Summary "Quality" line** still mentions "(red)" / "(orange)". Reword it with the colour removal (plain text).
8. These files cover **FY2016–26**, so the FY2017 floor isn't applied on this path (engine/CLI). Fine for testing; check that the live site enforces it.
- **Look right on the headline figures:** INDIGO, MAXHEALTH, BEL (apart from EPS), ADANIPORTS (apart from OCI), ETERNAL (apart from FY2023 EPS), ONGC (apart from the header).

**`metric_mismatch` and the scale guard: NSE first.** Use NSE XBRL results as the **primary** reference for revenue, net profit, EPS, total assets, equity and CFO, with Screener only where NSE has no figure. Report which source was used. That's the same rule as the 2026-10-31 NSE-first cross-check, applied to the new score and to `scale_guard`. The annual-report PDFs stay the data source (Harsh's decision; unchanged).


### Earlier items (DocFetcher era, all closed)
### 6. Cloud setup + launch (approved 2026-11-04; do this FIRST, from the local Claude Code)
See `CLOUD_PLAN.md`, Part 1 (setup) and Part 2 (launch). **Done when:**
- the repo is on GitHub as a private repo, with the Claude GitHub App installed
- a cloud environment exists with the network, secret and setup settings from the plan
- sessions A, B and C are running
- their links are recorded under **Done** here

### Earlier items (finished; see Done)
- ~~Round 4: finish and record~~ (done)
- ~~Switch report downloads from Screener to BSE/NSE~~ (**withdrawn 2026-10-31 by Harsh:** stay on Screener; revisit only if the project goes commercial)
- ~~Fix stale docs~~ (done)

### 3.4 Clean-output fixes + "gold set" of fully verified statements (approved 2026-10-31; do this BEFORE item 3.5)
Triggered by Harsh's own test: `SBIN_Financials_FY2023-FY2026.xlsx` (consolidated). Its Quality sheet said 94.9% confirmed with 0 garbled labels, but the file had obvious problems. The current checks have blind spots.

**A. Fix the bugs found in the SBI file. Treat each one as a general pattern, not an SBI one-off.**
1. **Per-share figures are unit-converted (most serious).** Basic and diluted EPS showed 0.0062 instead of about ₹62, because the "₹000s → ₹ crore" conversion was applied to EPS. Per-share rows (EPS, dividend per share, face value) must never be unit-converted. **Check how many of the 63 companies are affected** and report it.
2. **₹ symbol stored as a letter.** "J J", "Basic (in H)", "Face value J 1", "(in `)". Map these rupee glyph codes back to ₹, or drop them when they're a column header.
3. **Page furniture read as rows.** The navigation strip "Company Overview Responsible Approach Governance Statutory R…", with the page number read as an amount (0.0265, 0.0307, and "Subtotal 0.0357"). Drop these rows, and never read a page number as a value.
4. **Heading lines kept as rows.** "State Bank of India", "Consolidated Profit and Loss Account for the year ended…", "(000s omitted)", "As at 31.03.2025 As at 31.03.2024", "Schedule No. (Current Year) (Previous Year)", and duplicate "INCOME". Strip anything above the first real line item.
5. **Split rows.**
   - Wrapped labels: "Ventures / Associates" and "(before adjustment for Share in Profit…)" sitting on their own rows.
   - The same item reworded between years, landing as two half-empty rows (e.g. "(Profit)/Loss on sale of Investments in Subsidiaries…" vs "Loss on sale of Investments in Subsidiaries…"; "Basic (in H)" vs "Basic (in `)").
   - Merge these into one row.
6. **Suspicious investing-activity values** for SBI FY2025 (purchase = 1, proceeds = −6.519; the one flagged total). Find the cause.

**B. Add two checks so these can't pass silently again.**
- **Per-share sanity:** EPS ≈ net profit attributable to owners ÷ weighted shares (within a sensible tolerance). Flag anything off by a factor of 10 or more.
- **Junk-row check:** flag rows that are headings, page strips, symbol codes, or repeated words. Count them in the Quality sheet. "0 garbled labels" must not be reported when junk rows exist.

**C. Gold set: a few statements verified completely, row by row (quality over quantity).**
- **Pick about 5 companies × 1 year × 3 statements (consolidated): about 15 statements.** Choose for variety: SBI (bank), one NBFC, one IT company, one manufacturer, one small cap. Propose the list to Harsh.
- **Build the reference copy of each statement:**
  - Use the free Gemini key as an independent second reader of the PDF page images.
  - Compare its reading with the parser's, row by row: every label, every value, every year, and row order.
  - Show Harsh **only the disagreements**, next to the PDF page, so he can decide which is right. This reuses the review screen from item 4 (build that screen's core here).
  - **Capacity:** about 15–25 page images in total, a one-time job, well within the free tier. Check the current free-tier limits before starting. Earlier "busy" errors were server overload (503), not quota, so use the existing retry and backup models.
  - **If Gemini fails twice for a page, use Claude Code itself as the second reader** (read the page image directly; this runs on Harsh's subscription, not a paid API). Only if both fail does Harsh review the whole statement next to the PDF.
  - The regression gold check afterwards is plain file comparison: no AI calls.
- **Save the result** in `tests/gold/` as the fully verified reference for each statement.
- **Add a gold check to the regression suite.** After every code change, compare the full output for these statements with the gold copies. Report missing rows, extra rows, wrong labels and wrong values. Any new difference is a regression.
- **Report the gold result:** e.g. "15 statements, 612 rows: 0 missing, 0 extra, 0 wrong values."

**Rules:** regression suite plus gold check after every fix; no regressions on the 63; log everything in ERROR_LOG and RUN_LOG.
**Done when:** A and B are fixed and checked on SBI and all 63 companies (with the per-share impact reported), the gold set exists and passes, and everything is committed.

### 3.5 Extend the test set from 63 to 100 companies (approved 2026-10-31; do this BEFORE item 4)
- **Pick 37 new companies** that fill sector and size gaps in `tests/companies.json` (e.g. sectors with only 1–2 companies, more mid and small caps). Avoid insurers and bilingual-page PSU banks (out of scope). Write the chosen list and the reasoning into TEST_LOG.
- **Run them once** as a first, unseen run and record the result in RUN_LOG.
- **Fix all recurring failure patterns** on your own, most frequent first. Harsh does not need to approve each individual fix within this item, but report progress at the usual hourly check-ins.
- **Rules:** run the regression suite after every fix, with no regressions allowed on the existing 63. Every fix is logged in ERROR_LOG.
- **Stop when** any of these is true, and leave the remainder flagged:
  - no remaining pattern affects 2+ companies
  - a fix can't be made without a regression
  - a pattern is in an out-of-scope category
- **Disk:** check free space before downloading. If it's tight, ask Harsh before deleting anything.
- **Done when:** 100 companies are in the test set and the baseline, the final run is logged with the 100-company totals (statements OK, verified, matches the report), and the work is committed.

### 4. Sampling-audit screen (approved 2026-10-31)
Build a review screen in the Streamlit app so Harsh can check extracted figures against the PDF by eye.
- **Sample:** 100 random figures from the Excels of all 100 test companies (after item 3.5), spread across companies, statement types, consolidated/standalone and years. Deliberately include all three groups from the arithmetic check: *confirmed*, *can't be checked* (EPS, memo lines etc.) and *flagged*. Use a fixed random seed and save the sample, so it can be re-shown.
- **Screen:** one figure at a time, showing company, statement, year, label and our value, next to the PDF page with the value highlighted. If exact positions aren't stored, render the page and search for the value to highlight it.
- **Buttons:** ✅ correct / ❌ wrong / ? can't tell. On ❌, a quick reason: wrong number, wrong year column, wrong sign, wrong unit, garbled label, other.
- **Progress** is saved after every click, so Harsh can stop and resume.
- **Part B (whole statements):** covered by the gold set in item 3.4. Reuse that screen; no separate build.
- **Report:** overall accuracy and accuracy per group, with a 95% confidence range, plus a list of errors by reason. Save to `tests/audit/` and add a summary to RUN_LOG.
- **Done when:** Harsh can launch the screen from the app, complete a session, and the report is generated. The build must not change any extraction code.

### 5. Fixes after the audit (approved 2026-10-31; starts after Harsh completes item 4)
- **a. Audit findings.** Group the errors Harsh found by pattern and propose fixes, most frequent first, with time estimates. Wait for Harsh's go-ahead on the list.
- **b. Known small fixes:** IRCTC cash-flow label (#77), PI Industries consolidated cash flow (#78), CERA prior-year column (#74), Vinati missing line (#75).
- **c. NSE-first cross-check** in `accuracy_check.py`:
  - report "agrees with NSE XBRL" as the main cross-check figure
  - use Screener only where NSE has no figure, reported separately
  - drop Yahoo, or show it for information only
  - compare NSE filings with the *as originally reported* figure for that year, not the restated one
- **Out of scope here:** insurers (#55, #79), Bank of Baroda bilingual pages (#66), BPCL font (#67). Leave them flagged.
- **Done when:** fixes are in, the regression suite shows no regressions, and logs, baseline and commit are updated.

## Not approved (do not start)
- Paid tier, user accounts, payments
- Hosted web app / FastAPI backend / job queue (PROJECT_PLAN Phase 4)
- Switching downloads from Screener to BSE/NSE (deferred until a commercial phase)
- Batch run on 500 companies (still being discussed)
- Quarterly results
- MCP server
- Standardised chart of accounts as a separate sheet (the Summary is the standardised view; see item 7), notes to accounts
- Source-page link in each year's column header (e.g. "FY2025 · p.212" opening the PDF at that page). **Agreed idea, queued for after the final tests.** Note: use the PDF page position, not the printed page number

## Questions for chat
*(Claude Code writes here.)*

- **Scale errors caused by NSE's reference data (2026-11-27, C1.3):** the scoreboard checks revenue against NSE XBRL first, else Screener. TRENT FY2022 (NSE 44.98 vs our 4,498.02) and SRF FY2023 (NSE 148.7 vs our 14,870.25) count as scale errors, but Screener agrees with ours and NSE's figure is 100× off. Proposal: count a scale error only when every available reference (NSE and Screener) disagrees. No scoreboard change until chat approves.

- **Extend to 10 years (Harsh, 2026-11-05):** after the current workflow is finished, Harsh wants an update where the parser is trained and tested on the last 10 years of data, from 2016 (the tested range today is FY2020–FY2026). PROJECT_PLAN only lists this as "later", so it needs a scope decision and an Approved item. To settle: exact start year (FY2016 or calendar 2016), how many companies to test, what "done" means, and how scanned or old-format reports should be handled. Not started.

- **Who checked the gold set and audit (2026-11-08):** Harsh asked Claude to finish these. Claude decided 5 of the 9 gold items and all 100 audit figures, and Claude was also the gold set's second reader. Each answer is marked. **Answered 2026-11-08 by Harsh: yes, these count as human-verified.**
- **Scale check (2026-11-08):** the arithmetic checks can't see a wrong unit, so DIXON's 100x error counted as OK (#93). Item 5 should consider a check that fails a statement when a year is out of scale with its neighbours or with Screener/NSE. Is that in scope?

  **Answered 2026-11-25 (via chat):** yes, as the scale guard in item 7, Phase 1.6.
- **Reliability redesign (Harsh, 2026-11-08):** Harsh's first priority is 98-99% accuracy in amounts, on companies the tool hasn't seen, without adding more format rules. Proposal from Claude Code: (1) a 20-company holdout set, never used for fixing, as the headline score; (2) guardrails that make each amount prove itself: every printed number accounted for, scale check, tie-outs between statements, same year compared across two reports, NSE/Screener results feeding the status; (3) statements marked OK only with evidence, and each amount shown green, amber or red; (4) rebuild row and column reading on page geometry (alignment, font, indent), replacing text patterns; (5) AI second reader only on pages that fail. Rough estimate 2-3 weeks. To decide: does this replace item 5, is the target per amount on the holdout set, and is the amber/red marking wanted in the Excel? Not started.

  **Answered 2026-11-25 (via chat):** partly in item 7. The holdout set is Phase 0, tie-outs and cell colours are Phase 3, and two-report agreement is Phase 3. The page-geometry rebuild and the AI second reader are **not** in item 7.
- **Merging the new frontend with the engine (Harsh, 2026-11-23):** Harsh asked for a merge plan for the Next.js frontend in `frontend/` (redesign on branch `redesign-v3`, mock data only). Plan: `docs/FRONTEND_MERGE_PLAN.md`. It needs a small local API (FastAPI) around `finxl.run`, which is under **Not approved** ("Hosted web app / FastAPI backend"). To decide: (1) approve a local-only, single-user API, or wait for PROJECT_PLAN Phase 4; (2) order against item 5 and the reliability redesign; (3) which UI features may be hidden for v1 (restated toggle, per-figure second readings, label suggestions); (4) fold `frontend/` into this repo or keep it separate; (5) confirm `redesign-v3` is the version to merge. Phases 1–4 of the plan change no extraction code. Not started.
  **Answered 2026-11-23 by Harsh (in the Claude Code session, directly):**
  - All merge phases are approved. The Streamlit UI is retired, and its files are kept in `dev/legacy_streamlit/`.
  - It goes beyond the local-only API: a hostable **V1 beta** in a new folder, `Y:\Claude Projects\FinXL`. One Docker image runs FastAPI plus the static app, with a job queue.
  - "Second reading" is in V1 as a page re-read only. The AI second reader waits until it works as intended.
  - The Gemini fallback code and server key are kept. AI is on for Harsh's laptop and goes off for the public at hosting time; Harsh will be asked then.
  - Screener stays the download source as it is.
  - A "Beta" tag goes beside the FinXL name.
  - Every feature of the current frontend is kept.
  - `redesign-v3` is the version merged.
  - V2, in about a month: a ratio analysis tab in the app and the Excel, an Excel redesign, and the parser trained on 10 years.
  - Item 5 and the reliability redesign are not part of this work.

- **Parser cleanup after the first live runs (Harsh, 2026-11-25):** Harsh's RELIANCE FY2014–26 and INFY FY2021–26 workbooks from the live beta. INFY is mostly clean; RELIANCE shows these general patterns:
  - page strips with page numbers ("Corporate 02 Management 55 148 Financial 256…") read as rows, sometimes with page numbers as values
  - ₹ read as "I" ("Basic (in I)")
  - one line split over two rows when its wording or case changes, even when both rows carry the same year ("Profit for the year/Year", "Total Revenue"/"Total Income")
  - wrapped labels kept as two rows
  - column header "Apr 2015" instead of "Mar 2015"
  - PBT missing for FY2025–26; Total equity missing before FY2022
  - Summary formulas point at a different row each year, so metrics and ratios are blank or wrong
  - pre-Ind AS years (FY2014–16) in a second layout (Reserves and Surplus, Minority Interest) that was never tested (test range is FY2020–26)

  Harsh wants these fixed, including the old years, but is holding the go-ahead for this chat. To decide: approve as an item, and its "done when". Not started.
  **Answered 2026-11-25 by Harsh (via chat):** approved, as item 7 (`docs/PARSER_PLAN.md`). Range is **FY2017–26 only**, so the pre-Ind AS layout (FY2014–16) is out for now. KAYNES (a 10× unit error) was added as evidence.
- **Regression scope on the new laptop (2026-11-25):** this laptop has no PDF cache and no Python environment. A full 100-company regression downloads about 700 reports (~10 GB) and takes several hours. Options: focused check (RELIANCE, INFY, the 5 gold companies) then full in the background; focused only; or full before every commit. To decide.
  **Answered 2026-11-25 (via chat):** per round, GOLD plus the touched companies; a full REG run in the background at the end of each phase (PARSER_PLAN Phase 0).
- **Nifty 100 showcase (Harsh, 2026-11-25):** Harsh wants extra care for Nifty 100 companies, which are the most likely to be tried at a showcase. Claude Code's proposal: pull the Nifty 100 list and compare it with `dev/tests/companies.json`; run all of them over FY2017–26; fix recurring patterns, most frequent first, with regression and gold after each fix; optionally pre-run them on the server so showcase requests are served from checked results. To decide: approve, year range, what "done" means.
  **Answered 2026-11-25 by Harsh (via chat):** folded into item 7 (Nifty 50 first, then Nifty 100, non-financial only, FY2017–26). Pre-running on the server becomes the later "database" item, after item 7.
- **Static Schedule III template (Harsh's idea, 2026-11-25):** fill a fixed accounting-standard format instead of the report's own rows. This is "Standardised chart of accounts" under **Not approved**. Claude Code's opinion:
  - It can't replace the parser. Schedule III sets only minimum lines, and companies add their own. The cash flow statement fixes only its section totals. Banks, NBFCs and insurers need separate formats. Each reported line still has to be read and then mapped, and mapping errors are harder to see.
  - It's valuable as a layer on top: rows stay the same across years and companies (the Summary and ratios become reliable), and template totals must tie to the printed totals.
  - Recommended hybrid: keep the "as reported" sheets and add a "Standardised" sheet of ~25–40 Schedule III lines per statement, with an "Other" line per section so totals always tie. Start with non-financial companies; this could be the base for the V2 Excel redesign and ratios tab.

  To decide: approve or not, and how it relates to the V2 Excel redesign.

  **Answered 2026-11-25 by Harsh (via chat):** the Summary sheet is the standardised sheet. It's filled from tags in item 7, Phase 2.6. No new sheet now; the Excel redesign stays V2.

## Done
*(Claude Code writes here.)*

- **2026-11-23: FinXL V1 beta built in `Y:\Claude Projects\FinXL`** (approved by Harsh in session; see the merge question above). Repo commits:
  - `9857551`: import from DocFetcher.
  - `c74bf8e`: engine additions (footing groups, EPS expected value, summary picks, as-reported values, corrected-cell marks, vocab-cache fix).
  - `7fc04f8`: FastAPI service plus second reading (page re-read).
  - `d4f0fab`: frontend on real data, Beta tag, static export, sample workbook.
  - `b0c07e3`: Docker deploy package, DEPLOY.md, README.

  Checks:
  - The full 100-company regression on the changed engine shows no parser change (RUN_LOG #40–#41).
  - The gold failure is the known Symphony #96.
  - The end-to-end browser runs pass (INFY, VINATIORGA both scopes, PIDILITIND sample).
  - A Docker build has not been tested: Docker isn't installed on the laptop.

  DocFetcher is unchanged and kept as the archive. Build log: `docs/V1_BUILD_LOG.md`.

- **2026-11-24/25: V1 beta hosted (asked by Harsh in session).** Web app on Vercel (static export, `NEXT_PUBLIC_API_BASE`), API on Railway (free plan: 1 GB RAM, volume at `/data`). Commit `3f73441`: CORS settings, `deploy/Dockerfile.api`, `railway.json`, DEPLOY.md split recipe.
- **2026-11-25: memory released after each run (asked by Harsh in session).** RAM stayed at the biggest run's peak (~850 MB after RELIANCE FY2014–26). After each run the server now empties MuPDF's store and calls `malloc_trim`; `MALLOC_ARENA_MAX=2` in both Dockerfiles. Commit `918afde`.
- **2026-11-25: outage fixed: full disk stopped the server.** The free 0.5 GB volume filled with cached PDFs (`CACHE_MAX_GB` was 4); on redeploy SQLite couldn't write and startup failed. The cache is now pruned at startup and before each run (commit `aec5708`), and Railway's `CACHE_MAX_GB` is 0.2. The volume fell from 481 MB to ~290 MB and `/api/config` answers. Railway's GitHub auto-deploy shows "Could not load branches"; deploys currently need Settings → Upstream Repo → Update.

- **2026-11-04: item 3.5 done (session A, cloud, branch `cloud/a-parser`).** 37 new companies (list and reasons in TEST_LOG, Round 5); 100 in the test set and the baseline. First unseen run: 96.3% OK, 91.3% verified (RUN_LOG #33). Fixes #89–#91; final (RUN_LOG #34–#36): **100 companies 3,944 / 4,031 OK (97.8%), 5,603 / 6,085 verified (92.1%), matches the report 95.7%**; no regressions on the original 63. Stopped by the rule "no pattern affects 2+ companies"; the rest are one-offs (#92, open).

- **2026-11-04: item 3.4 parts A and B done (session A, cloud, branch `cloud/a-parser`).** All six SBI patterns fixed as general rules (ERROR_LOG #80–#86), plus the junk-row and EPS checks (#87). Final run on 63 companies (RUN_LOG #32): **no regressions vs the cloud starting point**, matches the report 95.4% → 95.7%, totals not adding up 1,042 → 977, garbled labels 540 → 511. **EPS unit bug affected 27 of 63 companies.** 14 EPS figures are still flagged (KOTAKBANK, TTKPRESTIG, BAJFINANCE; #88, open). Part C (gold set) is session C's. Baseline updated for 49 companies (the other 14 keep laptop values, because their cloud drops come from Yahoo/download limits only).

- **2026-10-31: Round 4: finish and record (approved item 1).** The final run (58 + 5 new companies) is logged as RUN_LOG #26–#27. ERROR_LOG, TEST_LOG and PROJECT_PLAN are updated. Result: 95.4% of figures match the reports' own totals; 98.4% of the 58 companies' statements OK. Commit `e31d32c`.
- **2026-10-31: Fix stale docs (approved item 3).**
  - README: NTPC FY2024 is now described as rotated pages, fixed (not "needs AI").
  - README also now describes the Quality sheet, the three cross-check sources and the new files.
  - PROJECT_PLAN: Round 4 is marked done, and the old "unreadable" wording is corrected.
  - Commit: see the next commit after `e31d32c`.
- **2026-11-04: Cloud setup + launch (approved item 6).**
  - Repo (Private): https://github.com/hbacausmonaut/docfetcher, with the Claude GitHub App installed on this repo only.
  - Cloud environment: `docfetcher`.
  - Sessions launched at about 16:25 IST:
    - A (Parser): https://claude.ai/code/session_011bos8ipeDTjosjut2HtDSM
    - B (Screens): https://claude.ai/code/session_011bos8hoefHEknKMC462q7h
    - C (Checks): https://claude.ai/code/session_011bos8gyr3zAoNnqd75cMDJ
  - Credit at launch: $100, expiring 13:29 IST on 2026-11-05. It was confirmed drawing down, with the weekly limit unchanged.
  - Deviations from CLOUD_PLAN (recorded under "Launch amendments" there):
    - `GEMINI_API_KEY` not set and Yahoo not added (Harsh's choice).
    - Session A uses batched testing and sets a cloud starting baseline.
    - Sessions were given short prompts pointing at CLOUD_PLAN.md, because the full prompt froze the page.
    - Setup script installs the packages by name, because `requirements.txt` isn't reachable when it runs. Session A started before this fix, so its setup step shows as failed.
    - Hard stop added: all sessions end by 07:30 UTC on 2026-11-05.
- **2026-11-04: Cloud run stopped early (about 17:05 IST).**
  - Why: the credit fell from $99 to $42 in 31 minutes (about $110/hour) and would have run out around 17:20 IST. After that the sessions would have used Harsh's regular limits. All three were told to push and stop; they stopped by themselves at 11:29–11:35 UTC.
  - Credit at the 17:11 IST check: $35 of $100 left. Weekly limit: 44% (43% at launch).
  - Session A: pushed to `cloud/a-parser`, no pull request yet. Item 3.4 A+B bugs fixed and both new checks added, but the full regression stopped at 27 of 63 companies. EPS impact count, logs and baseline not done. Item 3.5: only the 37-company list is ready.
  - Session B: finished; PR #1 (`cloud/b-screens`).
  - Session C: PR #2 (`cloud/c-checks`). Gold has 15 statements with 125 disagreements awaiting Harsh. NSE-first check done. Silver covers 120 statements across 40 companies (batches 1–4).
  - Nothing is merged. CLOUD_PLAN Part 3 hasn't started.
- **2026-11-04: Session A resumed and stopped at about 18:25 IST.** Harsh let it continue on regular usage up to 75% of the weekly limit. It finished its steps and is waiting for a go-ahead; it wasn't stopped by the limit.
  - Item 3.4 A+B: done on `cloud/a-parser`, PR #3 open, not merged. RUN_LOG #32 (63 companies, cloud): 2,515 statements OK, 3,576 / 3,889 verified, 95.7% match the report, no regressions against the cloud start. EPS unit bug affected 27 of 63 companies. Still needed before merging: one full regression on the laptop, where Yahoo is reachable. Open: 14 flagged EPS figures (#88).
  - Item 3.5: **not done.** 37 companies added and the first unseen run logged (RUN_LOG #33): 1,413 / 1,467 statements OK (96.3%), 2,004 / 2,196 verified (91.3%), 95.7% match the report. Fixing the three recurring patterns hasn't started.
  - Usage at the 18:37 IST check: $33 of $100 credit left, weekly limit 47%, current session 14%.
- **2026-11-04: Session A finished item 3.5 at about 20:21 IST** (Harsh's go-ahead at 19:28 IST). On `cloud/a-parser`, PR #3, not merged.
  - Result as reported by session A (RUN_LOG #33–#36, ERROR_LOG #89–#92): 100 companies in the test set and baseline, 3,944 / 4,031 statements OK (97.8%), 5,603 / 6,085 verified (92.1%), 95.7% match the report, no regressions on the original 63. Cloud figures, without Yahoo.
  - Fixed: fake-bold text, scrambled "EQUITY", "LIABLITIES" typo, "generated from operations" wording.
  - Left flagged under the 3.5 stop rule (no pattern affects 2+ companies): one-off missing statements at LUPIN, SRF, MOTHERSON, AUBANK, SHRIRAMFIN (#92).
  - Still needed before merging: one full run on the laptop, where Yahoo and the blocked reports (KOTAKBANK, TECHM, IGL) are reachable. 17 flagged EPS figures not reviewed (#88).
  - Usage at the 20:31 IST check: $29 of $100 credit left, weekly limit 50%, current session 35%.
- **2026-11-05: CLOUD_PLAN Part 3, merge and laptop test.** Merged C, B and A with no conflicts (PRs #1, #2, #3). Gold and silver check added to `tests/regression.py`: gold differences fail, silver differences warn.
  - Laptop run (RUN_LOG #37): 100 companies, 3,962 / 4,049 statements OK (97.9%), 5,686 / 6,097 verified (93.3%, NSE-first), 95.7% match the report.
  - The suite flagged 26 companies, all verified figures. Same Excels under the older check: all at or above the old baseline, so no parser damage (ERROR_LOG P17). Baseline reset to this run.
  - Silver: 84 of 120 statements differ (warnings, not yet looked at). Gold copies don't exist until Harsh finishes the review.
- **2026-11-08: Gold set (3.4 C) and audit (item 4) completed by Claude at Harsh's request.** Gold: 15 copies built, 1 failure (Symphony, #96). Silver sample 30 of 30 correct. Audit: 95 of 100 correct, `tests/audit/report.md`. New open items #93-#98. Item 5 not started: it needs Harsh's go-ahead on the fix list.
- **2026-11-08: All silver differences reviewed.** 551 differences sorted (RUN_LOG #39). New open items #99-#101. Tata Steel check: 40 of 40 figures match the PDF. Item 5 still needs Harsh's go-ahead on the fix list.
