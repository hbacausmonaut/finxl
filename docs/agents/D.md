# Agent D: Tagging (branch `d-tagging`)

**Task (wave 1):** PARSER_PLAN 2.3, the tagging engine `engine/tagging.py` with unit tests, not wired into the parser. Measured on N50 and REG (parsed reports, cached PDFs only, never HOLDOUT).

**Status:** WIP: unit tests (`dev/tests/test_tagging.py`), then the N50 + REG measurement on fresh parses and `engine/tag_queue.json`.

**Last checkpoint:** see `git log` on `d-tagging` (first checkpoint: engine + measuring script).

**Usage:** caps lifted; not limited so far.

## Interface (for wave 2)
- `tagging.tag_rows(parsed, kind, synonyms=None) -> [(tag or None, how or None)]`, one per `parsed["rows"]`; how is `synonym` / `arithmetic` / `position`.
- `tagging.tag_statement(...)` gives the same plus `parent` (likely parent concept of an untagged row) and `section`.
- `parsed` is one report's statement as `extract_report` leaves it (rows with `groups` from `quality.check_statement`; computed on the fly when missing). Nothing in `parsed` is changed.
- One report never gets two rows with one tag (the stronger evidence keeps it).
- `engine/synonyms.json` (approved list) is read if present; a missing file is an empty list. `synonyms_pending.json` is never read by the engine.

## Numbers
*(filled in at READY)*

## Requests for the LEAD (concepts.json, read-only for D)
*(filled in at READY)*
