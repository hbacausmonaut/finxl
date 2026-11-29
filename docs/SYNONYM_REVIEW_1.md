# Synonym review 1 (PARSER_PLAN 2.4): seed candidates, for chat

*Prepared by the LEAD, 2026-11-29, while Phase 1 waits for review. Source: `engine/synonyms_pending.json`, mined on the cleaned parser (`loop/integration` `c414330`) over N50 + REG + N100 (133 companies, never HOLDOUT). Only seed candidates are listed (evidence ≥ 3 across ≥ 2 companies), as chat asked; the other 6,106 pairs stay pending. Measured with `dev/scripts/seed_review.py` (agent D). Nothing here is used by the engine until chat approves; approved entries go to `engine/synonyms.json`.*

## LEAD recommendation
- **Approve** the seed pairs that only add tags (89 pairs), except those listed under "Reject".
- **Conflicting pairs (10):**
  - The 7 `cf.net_change` pairs ("Net increase/(decrease) in cash…" wordings): **approve**. Their only conflict is one row (PIIND FY2025), where the arithmetic step reads the net-change line as closing cash; that is an arithmetic-tag bug to fix, not a wrong synonym.
  - "tax expense (credit) discontinued operations" = "tax expense discontinued operations" (`pl.discontinued_tax`): **approve**; the labels name discontinued tax, and the arithmetic's `pl.tax_total` on TATAPOWER FY2018 is the wrong one.
  - "profit before exceptional items tax" = "profit before tax" (`cf.start_pbt`): **reject**. They are different lines (PBT before vs after exceptional items), paired only because a report had no exceptional item.
  - "cash cash equivalents" = "cash cash equivalents at end year" (`cf.cash_closing`): **reject**. A bare "Cash and cash equivalents" can be the opening or the closing line.
- **Also reject** (not flagged by the tool, but wrong): "proceeds from borrowings" = "proceeds from repayment borrowings". The second is a net line ("Proceeds from / (repayment of) borrowings"), not gross proceeds.
- **Pairs with no id (100):** they can't be used by tagging (neither label is a concept seed); leave them pending.
- CF working-capital wording pairs ("(Increase)/decrease" vs "Increase/(decrease)") share a tag but keep their printed sign, as chat specified; only value-matched pairs were mined.

---

## Seed candidates from synonyms_pending.json: 289 pairs (N50+REG+N100)

| Statement | Rows | Tagged now | With the seeds approved | Gain |
|---|---|---|---|---|
| pl | 42751 | 71.5% | 71.6% | +41 rows |
| bs | 50334 | 87.6% | 87.6% | +26 rows |
| cf | 60808 | 47.9% | 48.7% | +478 rows |
| all | 153893 | 67.4% | 67.8% | +545 rows |

- Pairs that add tags: 89; pairs that change or contradict a tag: 10; pairs tagging can't use (no id, neither label a concept seed): 100.

### Seed pairs that conflict with existing tags (likely wrong, or not one item)

| Statement | label_a | label_b | proposed_id | evidence | What happens | Example |
|---|---|---|---|---|---|---|
| cf | net increase cash cash equivalents | net increase decrease cash cash equivalents | cf.net_change | 51 / 32 cos | arithmetic cf.cash_closing vs pair cf.net_change (1 rows) | PIIND FY2025 "Net increase (decrease) in Cash & Cash equivalents" |
| cf | net decrease increase cash cash equivalents | net increase decrease cash cash equivalents | cf.net_change | 37 / 22 cos | arithmetic cf.cash_closing vs pair cf.net_change (1 rows) | PIIND FY2025 "Net increase (decrease) in Cash & Cash equivalents" |
| cf | net decrease cash cash equivalents | net increase decrease cash cash equivalents | cf.net_change | 20 / 18 cos | arithmetic cf.cash_closing vs pair cf.net_change (1 rows) | PIIND FY2025 "Net increase (decrease) in Cash & Cash equivalents" |
| cf | net increase decrease cash cash equivalents | net increase decrease cash cash equivalents b c d | cf.net_change | 6 / 2 cos | arithmetic cf.cash_closing vs pair cf.net_change (1 rows) | PIIND FY2025 "Net increase (decrease) in Cash & Cash equivalents" |
| cf | d net increase decrease cash cash equivalents | net increase decrease cash cash equivalents | cf.net_change | 4 / 2 cos | arithmetic cf.cash_closing vs pair cf.net_change (1 rows) | PIIND FY2025 "Net increase (decrease) in Cash & Cash equivalents" |
| cf | net increase decrease cash cash | net increase decrease cash cash equivalents | cf.net_change | 4 / 4 cos | arithmetic cf.cash_closing vs pair cf.net_change (1 rows) | PIIND FY2025 "Net increase (decrease) in Cash & Cash equivalents" |
| cf | profit before exceptional items tax | profit before tax | cf.start_pbt | 4 / 3 cos | cf.start_pat -> cf.start_pbt (23 rows) | CIPLA FY2022 "Profit before exceptional items and tax" |
| cf | net increase cash cash equivalent | net increase decrease cash cash equivalent | None | 3 / 2 cos | arithmetic cf.cash_closing vs pair cf.net_change (1 rows) | PIIND FY2025 "Net increase (decrease) in Cash & Cash equivalents" |
| cf | cash cash equivalents | cash cash equivalents at end year | cf.cash_closing | 3 / 3 cos | cf.cash_opening -> cf.cash_closing (1 rows); arithmetic cf.cash_opening vs pair cf.cash_closing (1 rows) | BRITANNIA FY2020 "Cash and cash equivalents" |
| pl | tax expense credit discontinued operations | tax expense discontinued operations | pl.discontinued_tax | 3 / 2 cos | pl.tax_total -> pl.discontinued_tax (2 rows); arithmetic pl.tax_total vs pair pl.discontinued_tax (2 rows) | TATAPOWER FY2018 "Tax Expense/(Credit) on Discontinued Operations...................................................................................................................................................." |

### Seed pairs that add the most tags

| Statement | label_a | label_b | id used | rows gained |
|---|---|---|---|---|
| cf | purchase fixed assets | purchase property plant equipment | cf.capex | 100 |
| cf | proceeds from borrowings | proceeds from long term borrowings | cf.borrowings_proceeds | 83 |
| cf | proceeds from borrowings | proceeds from repayment borrowings | cf.borrowings_proceeds | 83 |
| cf | cash cash equivalents | cash cash equivalents at end year | cf.cash_closing | 65 |
| cf | dividend paid | dividend paid including dividend distribution tax | cf.dividends_paid | 44 |
| cf | depreciation amortisation impairment | depreciation amortisation impairment expense | cf.adj_dna | 41 |
| cf | proceeds from sale property plant equipment | sale fixed assets | cf.ppe_disposal | 36 |
| cf | net decrease increase cash cash equivalents | net increase cash cash equivalents | cf.net_change | 31 |
| cf | depreciation amortisation expense | depreciation amortisation impairment expense | cf.adj_dna | 30 |
| cf | net increase cash cash equivalents | net increase decrease cash cash equivalents | cf.net_change | 19 |
| cf | net increase cash cash equivalent | net increase decrease cash cash equivalent | cf.net_change | 19 |
| pl | revenue | revenue from operations | pl.revenue_ops | 17 |
| cf | net cash generated from used financing activities | net cash used generated from financing activities | cf.cff | 17 |
| cf | proceeds from current borrowings net | proceeds from repayment current borrowings net | cf.borrowings_current_net | 17 |
| cf | proceeds from current borrowings net | repayment proceeds from current borrowings net | cf.borrowings_current_net | 17 |
| cf | net decrease cash cash equivalents | net decrease increase cash cash equivalents | cf.net_change | 15 |
| cf | net cash generated from used investing activities | net cash used generated from investing activities | cf.cfi | 15 |
| cf | net cash flow from operating activities | net cash flow from used operating activities | cf.cfo | 14 |
| cf | net cash flows from operating activities | net cash flows generated from operating activities | cf.cfo | 13 |
| cf | net cash flow from operating activities | net cash flow generated from operating activities | cf.cfo | 13 |
| cf | net decrease increase cash cash equivalents | net increase decrease cash cash equivalents | cf.net_change | 12 |
| cf | direct taxes paid | direct taxes paid net refunds | cf.taxes_paid | 12 |
| cf | depreciation amortisation | depreciation amortisation impairment | cf.adj_dna | 11 |
| cf | depreciation amortisation expense | depreciation amortisation impairment | cf.adj_dna | 11 |
| cf | net cash generated from used financing activities | net cash used financing activities | cf.cff | 10 |

### Seed pairs tagging can't use (no proposed id, neither label is a concept seed)

- cf: "decrease increase inventories" = "increase inventories" (17 / 13 cos)
- cf: "decrease increase trade receivables" = "increase trade receivables" (17 / 13 cos)
- cf: "net increase cash cash equivalents during year" = "net increase decrease cash cash equivalents during year" (14 / 6 cos)
- cf: "increase decrease other assets" = "increase other assets" (13 / 7 cos)
- cf: "net cash flow from used investing activities b" = "net cash flow used investing activities b" (11 / 9 cos)
- cf: "increase decrease provisions" = "increase provisions" (10 / 7 cos)
- cf: "decrease increase provisions" = "increase provisions" (9 / 8 cos)
- cf: "decrease increase provisions" = "increase decrease provisions" (9 / 5 cos)
- cf: "net decrease cash cash equivalents during year" = "net increase decrease cash cash equivalents during year" (9 / 5 cos)
- cf: "increase decrease other liabilities provisions" = "increase other liabilities provisions" (8 / 5 cos)
- cf: "decrease increase other bank balances" = "increase decrease other bank balances" (8 / 2 cos)
- cf: "decrease increase trade payables" = "increase trade payables" (7 / 5 cos)
- cf: "increase decrease other current assets" = "increase other current assets" (7 / 5 cos)
- pl: "foreign exchange gain loss net" = "foreign exchange loss net" (6 / 3 cos)
- cf: "decrease increase other current assets" = "increase decrease other current assets" (6 / 4 cos)
- cf: "increase decrease other current financial liabilities" = "increase other current financial liabilities" (6 / 3 cos)
- cf: "net unrealised foreign exchange gain loss" = "net unrealised foreign exchange loss gain" (6 / 2 cos)
- cf: "unrealised foreign exchange gain net" = "unrealised foreign exchange loss gain net" (6 / 4 cos)
- cf: "increase decrease other current liabilities" = "increase other current liabilities" (6 / 3 cos)
- cf: "decrease increase other assets" = "increase other assets" (5 / 3 cos)
- cf: "increase decrease other financial liabilities" = "increase other financial liabilities" (5 / 4 cos)
- cf: "decrease other assets" = "increase decrease other assets" (5 / 4 cos)
- cf: "decrease increase other current assets" = "increase other current assets" (5 / 4 cos)
- cf: "decrease increase other non current assets" = "increase decrease other non current assets" (5 / 3 cos)
- cf: "unrealised foreign exchange gain loss net" = "unrealised foreign exchange gain net" (5 / 4 cos)
- cf: "unrealised exchange gain loss net" = "unrealised exchange loss gain net" (5 / 2 cos)
- cf: "profit loss sale investments net" = "profit sale investments net" (5 / 4 cos)
- cf: "share profit associates" = "share profit loss associates" (5 / 2 cos)
- pl: "tax credit expense" = "tax expense credit" (5 / 2 cos)
- pl: "tax credit" = "tax credit expense" (5 / 2 cos)
- pl: "income tax relating above item" = "income tax relating above items" (4 / 2 cos)
- cf: "decrease increase other liabilities" = "increase other liabilities" (4 / 3 cos)
- cf: "gain loss sale discard property plant equipment net" = "loss sale discard property plant equipment net" (4 / 3 cos)
- cf: "decrease increase financial assets" = "increase decrease financial assets" (4 / 3 cos)
- cf: "increase decrease other non current financial assets" = "increase other non current financial assets" (4 / 2 cos)
- pl: "re measurement gains defined benefit plans" = "re measurement gains losses defined benefit plans" (4 / 4 cos)
- cf: "net decrease increase cash cash equivalents during year" = "net increase cash cash equivalents during year" (4 / 4 cos)
- cf: "proceeds from repayment short term borrowings net" = "repayment short term borrowings net" (4 / 3 cos)
- cf: "proceeds from repayment short term borrowings net" = "proceeds from short term borrowings net" (4 / 3 cos)
- cf: "increase decrease other non current assets" = "increase other non current assets" (4 / 3 cos)
- cf: "increase decrease other current financial assets" = "increase other current financial assets" (4 / 3 cos)
- pl: "income tax effect" = "income tax effect above" (4 / 2 cos)
- cf: "add cash cash equivalents at beginning period" = "add cash cash equivalents at beginning year" (4 / 2 cos)
- pl: "tax credit" = "tax expense credit" (4 / 2 cos)
- cf: "unrealised foreign exchange gain loss net" = "unrealised foreign exchange loss net" (4 / 2 cos)
- cf: "foreign exchange gain loss net" = "foreign exchange loss net" (4 / 2 cos)
- pl: "loss year from discontinued operations" = "profit loss year from discontinued operations" (3 / 2 cos)
- pl: "remeasurement gain loss defined benefit plans" = "remeasurement loss gain defined benefit plans" (3 / 3 cos)
- pl: "foreign exchange gain loss net" = "foreign exchange loss gain net" (3 / 2 cos)
- cf: "decrease increase financial assets" = "increase financial assets" (3 / 3 cos)
- cf: "decrease financial assets" = "decrease increase financial assets" (3 / 3 cos)
- cf: "decrease financial assets" = "increase decrease financial assets" (3 / 3 cos)
- cf: "decrease increase other assets" = "decrease other assets" (3 / 2 cos)
- cf: "increase decrease financial assets" = "increase financial assets" (3 / 3 cos)
- cf: "decrease increase other financial liabilities" = "increase decrease other financial liabilities" (3 / 2 cos)
- cf: "decrease increase trade payables" = "decrease trade payables" (3 / 3 cos)
- cf: "decrease increase other current financial liabilities" = "increase other current financial liabilities" (3 / 2 cos)
- cf: "decrease increase other current financial liabilities" = "increase decrease other current financial liabilities" (3 / 2 cos)
- cf: "decrease current provisions" = "increase decrease current provisions" (3 / 2 cos)
- bs: "equity attributable owners company" = "total equity attributable owners company" (3 / 3 cos)
- cf: "unrealised exchange gain loss net" = "unrealised exchange loss net" (3 / 3 cos)
- cf: "net unrealised foreign exchange loss" = "net unrealised foreign exchange loss gain" (3 / 2 cos)
- cf: "net unrealised foreign exchange gain loss" = "net unrealised foreign exchange loss" (3 / 2 cos)
- cf: "decrease increase trade other receivables" = "increase decrease trade other receivables" (3 / 3 cos)
- cf: "proceeds from repayment short term borrowings net" = "repayment proceeds from short term borrowings net" (3 / 2 cos)
- bs: "employees stock options outstanding" = "employees stock options units outstanding" (3 / 3 cos)
- pl: "re measurement gains losses defined benefit plans" = "re measurement losses defined benefit plans" (3 / 3 cos)
- cf: "investment associate" = "investment associates" (3 / 3 cos)
- pl: "less minorities interest" = "less minority interest" (3 / 2 cos)
- pl: "re measurement gains defined benefit plans" = "re measurement losses gains defined benefit plans" (3 / 2 cos)
- pl: "share profit associates joint ventures net" = "share profit loss associates joint ventures net" (3 / 3 cos)
- cf: "decrease other current financial assets" = "increase decrease other current financial assets" (3 / 2 cos)
- cf: "decrease increase trade payables other liabilities" = "increase decrease trade payables other liabilities" (3 / 2 cos)
- cf: "purchase sale current investments net" = "sale purchase current investments net" (3 / 2 cos)
- bs: "total outstanding dues micro small medium" = "total outstanding dues micro small medium enterprises" (3 / 2 cos)
- cf: "taxes paid" = "taxes paid net refunds" (3 / 2 cos)
- cf: "decrease increase trade other payables" = "increase decrease trade other payables" (3 / 2 cos)
- cf: "decrease increase other financial non financial liabilities" = "increase decrease other financial non financial liabilities" (3 / 2 cos)
- cf: "increase cash cash equivalents" = "increase decrease cash cash equivalents" (3 / 2 cos)
- cf: "net cash inflow from operating activities" = "net cash inflow outflow from operating activities" (3 / 2 cos)
- cf: "increase decrease other financial assets" = "increase other financial assets" (3 / 2 cos)
- cf: "decrease provisions" = "increase decrease provisions" (3 / 2 cos)
- bs: "contract liabilities" = "contract liability" (3 / 2 cos)
- cf: "decrease other financial assets" = "increase decrease other financial assets" (3 / 3 cos)
- cf: "decrease increase financial liabilities" = "increase decrease financial liabilities" (3 / 2 cos)
- cf: "investment other bank deposits" = "redemption investment other bank deposits" (3 / 2 cos)
- cf: "unrealised exchange gain loss" = "unrealised exchange gain loss net" (3 / 2 cos)
- cf: "increase decrease financial assets" = "increase decrease other financial assets" (3 / 3 cos)
- cf: "increase decrease other current liabilities" = "increase decrease other liabilities" (3 / 2 cos)
- cf: "income tax paid" = "income tax paid net refunds" (3 / 3 cos)
- cf: "decrease increase other current liabilities" = "increase decrease other current liabilities" (3 / 2 cos)
- cf: "net gain sale property plant equipment" = "net loss gain sale property plant equipment" (3 / 2 cos)
- cf: "net decrease increase cash cash equivalents during year" = "net increase decrease cash cash equivalents during year" (3 / 3 cos)
- cf: "capital expenditure property plant equipment including capital advances" = "capital expenditure property plant equipments including capital advances" (3 / 2 cos)
- cf: "increase decrease other liabilities" = "increase other liabilities" (3 / 3 cos)
- pl: "net profit after tax" = "profit after tax" (3 / 3 cos)
- pl: "defined benefit plan actuarial gains" = "defined benefit plan actuarial gains losses" (3 / 2 cos)
- cf: "profit loss sale fixed assets net" = "profit loss sale property plant equipment net" (3 / 2 cos)
- cf: "profit loss sale property plant equipment net" = "profit sale property plant equipment net" (3 / 2 cos)
- cf: "increase decrease trade other receivables" = "increase trade other receivables" (3 / 2 cos)
