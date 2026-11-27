# Agent C: Rows (CHAT_HANDOFF item 8)

**Task:** PARSER_PLAN 1.2–1.5: wrapped labels, page furniture and repeated headings, rows from another
statement, period header from the balance-sheet date.
**Branch:** `claude/c-rows-153202` (worktree `c-rows-153202`), from `loop/integration` `56c597f`.
**Status:** WIP: rule C-2 (cash-flow reconciliation tail), then measure rules 1–2 on N50.

## Baseline pattern survey (N50 junk_rows 338, from the C0.4 snapshots)
| Pattern | N50 rows | Owner |
|---|---|---|
| empty heading rows stranded by the year merge (headings whose items moved) | 108 | mostly merge (D, Phase 2); part furniture/tables (C) |
| wrapped-label fragments ("…reclassified subsequently to" / "profit or loss") | 105 | C (rule 1) |
| garbled glyph text (MARUTI shifted font, EICHERMOT) | 72 | B |
| row filled only in FY2016 (the FY2017 report's comparative, outside the scored range) | 38 | wording splits, Phase 2 |
| flagged junk (repeated words, headings) | 15 | C |

Tables printed below the cash flow (Ind AS 7 financing-liabilities reconciliation, cash components)
account for about 60 of the N50 junk rows across the first two groups (SUNPHARMA, HINDUNILVR, HCLTECH,
ASIANPAINT, NTPC, NESTLEIND, JSWSTEEL, GRASIM, TITAN …).

## Rules (before → after)
| # | Rule | Commit | Counts |
|---|---|---|---|
| 1 | Wrapped labels: a heading wrapped over two lines without amounts; amounts printed midway between the two lines of a label | (this commit) | GOLD pass (1 of 15 differ: SYMPHONY, known); N50 pending |

## Usage
Not readable from this session (no usage tool); logged as n/a.

## Notes for the LEAD
- `junk_rows` counts rows filled only in FY2016 (outside 2017–26) as empty junk: 38 on N50, 170 on REG. They are real
  lines of the FY2017 report whose wording changed later (Phase 2 tags), not parser junk.
