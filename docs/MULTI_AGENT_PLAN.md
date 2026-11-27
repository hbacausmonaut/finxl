# MULTI_AGENT_PLAN.md: running item 7 with 6 parallel agents (approved by Harsh, 2026-11-27)

*Written by the planning chat. This is CHAT_HANDOFF item 8. It changes **how** item 7 (`docs/PARSER_PLAN.md`) is executed, not **what** it builds. Every rule, score and "done when" in PARSER_PLAN still applies, except the usage rules below.*

## Why
One agent spends most of a regression run waiting on downloads and PDF processing, so the 5-hour windows reset at under 70% use. Six agents working on separate files at the same time finish item 7 sooner, with no change to the quality rules.

## Usage (replaces PARSER_PLAN "Running schedule and usage budget", rules 1 and 3)
- **No caps.** Harsh lifted the 95% session cap and the 80% weekly cap. The weekly limit resets Saturday 2026-11-28 at about 14:30 IST.
- **If a limit is actually hit:** every agent commits its last checkpoint, writes "WIP: <next step>" in its status file, and resumes after the reset. Nothing is ever left uncommitted.
- Keep logging usage per chunk in the status files (for calibration only).

## Team, models and file ownership
| Agent | Worktree / branch | Model / effort | Work | Owns (only this agent edits) |
|---|---|---|---|---|
| **LEAD** | main folder, branch `loop/integration` | Opus, **high** | Setup; hands out tasks; merges one branch at a time; runs full tests; reviews every diff; writes `docs/LOOP_REPORT.md`; downloads all new reports | `main`/`loop/integration`, `docs/*` logs, `dev/tests/scoreboard.py`, `dev/tests/sets/`, baselines |
| **A: Units** | `a-units` | Opus, medium | PARSER_PLAN 1.6 (continue the started scale guard) | `engine/scale_guard.py`; in `ar_extract.py`: `detect_unit`, `UNIT_RE`, `UNIT_EXTRA`; in `finxl.py`: `fill_missing_units` |
| **B: Symbols** | `b-glyphs` | Opus, medium | PARSER_PLAN 1.1 (general glyph repair) | new `engine/glyphs.py`; in `ar_extract.py`: only the ligature helpers (`SHIFT_LIGATURES` and the ligature-undo function), whose bodies become calls into `glyphs.py` |
| **C: Rows** | `c-rows` | Opus, **high** | PARSER_PLAN 1.2–1.5 (wrapped labels, page furniture, repeated headings, rows from other statements, period header) | `ar_extract.py` line/row building and page-band logic (everything not owned by A or B); in `finxl.py`: `fix_years`, `col_label` |
| **D: Tagging** | `d-tagging` | Opus, **high** | PARSER_PLAN 2.3 engine (wave 1); 2.5–2.6 merge by tag and Summary from tags (wave 2) | new `engine/tagging.py`, `dev/tests/test_tagging.py`; read-only use of `concepts.json` and `quality._foot`. Wave 1: **no edits to `merge_years`**. |
| **E: Cross-checks** | `e-tieouts` | Opus, medium | PARSER_PLAN Phase 3 (tie-outs, two-report agreement, green/amber/red, `green_pct`) | new `engine/tieouts.py`; `api/serialize.py` status fields; in `finxl.py`: `write_statement_sheet` colours and the Quality legend; the `web/` status-colour components |

If an agent needs to change a file it doesn't own, it writes the request in its status file and the LEAD decides: either the owner does it, or the LEAD does it on `loop/integration`.

## Setup (LEAD, before anything else)
1. **Commit the work in progress on `main` first** (A's started scale guard: `engine/scale_guard.py` and the unit changes in `ar_extract.py`/`finxl.py`), with a "WIP C1.3" message, so every worktree starts from it. Create `loop/integration` from that commit.
2. Create 5 worktrees with `claude --worktree <name>`: `a-units`, `b-glyphs`, `c-rows`, `d-tagging`, `e-tieouts`. Start each session with the model and effort in the table, and its prompt (below).
3. **Shared environment:**
   - All agents use the main folder's `.venv` Python by absolute path (worktrees don't contain `.venv`).
   - `DOCFETCHER_CACHE` points at the one shared PDF cache (`~/DocFetcherData`), so reports are downloaded once, for everyone.
   - Copy `.env` where it's needed (`.worktreeinclude`).
4. **Laptop and Screener protection:**
   - Fix agents run tests with `--workers 1` and **only on reports already in the cache**. A missing report goes into their status file, and the LEAD downloads it.
   - Only the LEAD runs full sets (N50, HOLDOUT, REG), with `--workers 2`.
5. **Status files:** each agent keeps `docs/agents/<name>.md` on its own branch with: current task, last checkpoint, usage, "READY for merge" or "BLOCKED: <why>". The LEAD reads them with `git show <branch>:docs/agents/<name>.md`.

## Merge protocol (LEAD only, one branch at a time)
1. An agent marks READY: its tests (GOLD + the companies it touched) pass, and it has committed.
2. The LEAD runs a **review subagent** on the diff. Reject if:
   - there's ticker-specific code
   - tests, gold or baselines were edited
   - holdout outputs were read
   - a file outside the agent's ownership was changed without approval
3. Merge it into `loop/integration` (rebase if needed; on a conflict, the agent whose branch merges second redoes its change on top).
4. Run the scoreboard on GOLD + N50 + HOLDOUT (HOLDOUT scores only). **Keep the merge only if no score got worse on any set.** Otherwise revert it, and the agent fixes it.
5. Write a LOOP_REPORT entry per merge.
6. **Nothing goes to `main`, and nothing is pushed (Vercel/Railway), until chat approves.**

## Waves
**Wave 1 (now): A, B, C, D, E in parallel.**
- A, B and C finish Phase 1.
- D builds the tagging engine and its tests against `concepts.json`, without wiring it into `merge_years`.
- E builds the tie-outs and the cell-status plumbing.
- When A, B and C are merged, the LEAD runs the Phase 1 verification (REG in full, plus the split `empty_rows_pct` scores: `split_suspect_pct` / `partial_rows_pct`) and stops at **⏸ Phase 1 review**.
- D and E may keep working during the review.

**Wave 2 (after chat approves Phase 1):**
1. The LEAD reruns synonym mining (N50 + REG + N100) and presents **only the seed candidates** for **⏸ synonym review**.
2. D wires tag-first matching into `merge_years` and the Summary (2.5–2.6). D is the only agent editing `merge_years`.
3. **Resolver agents R1–R4** (Opus, medium, worktrees `r1`…`r4`):
   - The LEAD splits `engine/tag_queue.json` into `tag_queue_<n>.json` by statement and label range.
   - Each resolver writes `synonyms_pending_<n>.json` only, and the LEAD combines them.
   - A, B and C can be closed by then, so the total stays at 6–7 agents.
4. E merges after D (its statuses use the tags), then the **⏸ Phase 2** and **⏸ Phase 3** reviews.

**Wave 3 (Phase 4 rounds, after chat approves Phase 3):**
- Up to **3 pattern agents at once** (Opus, high), each assigned a **different** failure pattern by the LEAD.
- They follow the same merge protocol, one at a time.
- Chat review after every 5 merged rounds.

## Review stops (unchanged from PARSER_PLAN)
⏸ end of Phase 1 · ⏸ synonym review · ⏸ end of Phase 2 · ⏸ end of Phase 3 · ⏸ every 5 Phase-4 rounds. While waiting, agents may only do work for the **next** wave that doesn't touch `loop/integration` results.

## Prompts

**LEAD** (main folder; Opus, high):
```
You are the LEAD for CHAT_HANDOFF item 8. Read CLAUDE.md, docs/CHAT_HANDOFF.md, docs/PARSER_PLAN.md and docs/MULTI_AGENT_PLAN.md. Do the Setup section, then give each agent its prompt from MULTI_AGENT_PLAN (Harsh will paste them into the worktree sessions, or start them yourself if you can). Then run the merge protocol and the waves. You alone merge, run full sets, download new reports, and write LOOP_REPORT. No usage caps; commit at every checkpoint. Stop at each ⏸ for chat review.
```

**Agent template** (replace `<X>`, `<task>`, `<files>`):
```
You are agent <X> for CHAT_HANDOFF item 8, in worktree <branch>. Read CLAUDE.md, docs/PARSER_PLAN.md and docs/MULTI_AGENT_PLAN.md. Your task: <task>. You may edit only: <files>. Test with --workers 1 on cached reports only, on GOLD plus the companies your change touches; never read HOLDOUT outputs; never edit tests, gold or baselines. General rules only, no ticker-specific code. Keep docs/agents/<X>.md updated (task, checkpoint, usage, READY/BLOCKED). Commit at every checkpoint. When done, mark READY and wait for the LEAD.
```

- **A:** task "PARSER_PLAN 1.6, continuing the started scale guard; fix KAYNES, DIXON and TRENT"; files as in the table.
- **B:** task "PARSER_PLAN 1.1: one general glyph-repair mechanism replacing the per-company maps; keep the HCLTECH tests passing"; files as in the table.
- **C:** task "PARSER_PLAN 1.2–1.5; start with MARUTI, EICHERMOT, HINDUNILVR and SUNPHARMA (junk) and GRASIM, ONGC and APOLLOHOSP (splits)"; files as in the table.
- **D:** task "PARSER_PLAN 2.3 tagging engine with unit tests (wave 1); don't touch merge_years until the LEAD says wave 2"; files as in the table.
- **E:** task "PARSER_PLAN Phase 3 tie-outs and cell status, built so it works with or without tags"; files as in the table.
