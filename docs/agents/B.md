# Agent B: Symbols (branch `b-glyphs`)

**Task:** PARSER_PLAN 1.1: one general glyph-repair mechanism replacing the per-company maps; keep the HCLTECH tests passing.

**Status:** WIP: measuring (raw-token scan, GOLD, affected companies).

**Last checkpoint:** `fe33958`

## What changed
- New `engine/glyphs.py`:
  - `repair(text)` (called by `ar_extract.norm_text`): (1) drop the space a font puts after a ligature code point ("Cash ﬂ ows"); (2) any word with characters outside ASCII / ₹ / typographic punctuation: its odd runs are replaced by each of `fi, fl, ff, ffi, ffl` and the one replacement that makes a dictionary word wins ("Eႇect", "reclassi昀椀ed", "proˢt", "Áow"); NFKC first if that already gives a word ("Eﬀect"); a fallback table of known ligature codes (`Á` = fl, U+1087 = ff) only when the dictionary has no answer; (3) superscript/subscript digits and signs dropped (footnote marks) so NFKC can't turn them into digits; (4) NFKC; (5) ASCII words with the wrong ligature ("Proflt", "reclassifled"): the old fixed rule, then a dictionary swap.
  - Dictionary: `quality.vocab()` + `ar_extract.BASE_VOCAB` + `LIGATURE_WORDS` (ligature words seen in N50/REG/GOLD labels of 2+ companies, plus common statement words).
  - `rupee(label)` (called by `ar_extract.rupee_glyphs`): ₹ by context, not by a fixed letter: "(in X)" for any capital; on EPS / face-value lines, a letter after "value" / "value:" / "of" / "@" before an amount and "each"/"per"/")" ("Face Value G 2 each", "of R 2 each", "(in L) of face value of L 2 each"); a bare "(X)" on an EPS line for the rupee letters `` ` H J D K C I R L``; the old any-context rule for `` ` H J D K C I``.
  - `SHIFT_LIGATURES` lives here; `ar_extract.SHIFT_LIGATURES` is the same dict.
- `engine/ar_extract.py`: only `SHIFT_LIGATURES`, `norm_text`, `rupee_glyphs` (bodies now call `glyphs`), plus `import glyphs` next to `SHIFT_LIGATURES`.
- New `dev/tests/test_glyphs.py` (38 cases).

## Counts (before → after)
(pending)

## Scores
(pending)

## Requests for the LEAD (files I don't own)
(pending)

## Usage
- Session start 2026-11-27.
