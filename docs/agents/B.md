# Agent B: Symbols (branch `claude/b-glyphs-d93289`)

**Task:** PARSER_PLAN 1.1: one general glyph-repair mechanism replacing the per-company maps; keep the HCLTECH tests passing.

**Status:** READY for merge again, after the LEAD review fixes (see "LEAD review"). One request for the LEAD below, in agent C's code; not needed for this merge.

**Last checkpoint:** see `git log -1 claude/b-glyphs-d93289` (code at `5f454c6`, this file after it). Base: `56c597f`.

## What changed
- New `engine/glyphs.py`:
  - `repair(text)`, called by `ar_extract.norm_text` on every line and label:
    1. drop the space a font puts after a ligature code point ("Cash ﬂ ows");
    2. a word with characters outside ASCII / ₹ / typographic punctuation: each odd run is replaced by `fi, fl, ff, ffi, ffl`, and the one replacement that makes a dictionary word wins ("Eႇect", "reclassi昀椀ed", "proˢt", "Áow", "ƪnancial", "Ɖnancial", "ȴ", "ë"). NFKC goes first if it already gives a word ("Eﬀect"). Known ligature codes (`Á` = fl, U+1087 = ff) are a fallback only when the dictionary has no answer. Ambiguous or no match: left alone;
    3. superscript/subscript digits and signs are dropped (footnote marks), so NFKC can't turn "Revenue¹" into a note reference or value;
    4. NFKC, except spacing accents ("˜" would become a space plus a combining mark) and vulgar fractions ("7½%" would become "71⁄2%"). ₹ and é survive;
    5. ASCII words with the wrong ligature: the old fixed rule ("Proflt", "flnancial"), then a dictionary swap ("reclassifled");
    6. a space after an ASCII ligature when only the join is a word ("diff erence").
  - Dictionary: `quality.vocab()` + `ar_extract.BASE_VOCAB` + `LIGATURE_WORDS` (ligature words seen in N50/REG/GOLD labels of 2+ companies, plus common statement words).
  - `rupee(label)`, called by `ar_extract.rupee_glyphs`, works from context with restricted letters: "(in X)" for `` ` H J D K C I R L`` or an odd glyph (never M or B, which are scales); on EPS / face-value lines, one of `` ` H J D K C I R L`` + `G F E B` (the four seen as ₹ in exactly this context: GRASIM, BHARTIARTL, KAJARIACER; never A) or a lone odd glyph after "value" / "value:" / "of" / "@" and before an amount plus "each"/"per"/")" ("Face Value G 2 each", "of R 2 each", "Face value H 2 Per Share", "of ൘ 2 each"); a bare "(X)" on an EPS line for `` ` H J D K C I R L`` or an odd glyph; the old any-context rule for `` ` H J D K C I``. Serials such as "(B)" and "(I)" outside EPS lines are left alone.
  - `SHIFT_LIGATURES` lives here; `ar_extract.SHIFT_LIGATURES` is the same dict.
- `engine/ar_extract.py`: only `SHIFT_LIGATURES`, `norm_text`, `rupee_glyphs` (their bodies now call `glyphs`), plus `import glyphs` next to `SHIFT_LIGATURES`.
- New `dev/tests/test_glyphs.py`: 47 cases (HCLTECH ႇ, CJK fi, modifier letter, U+FB0x, Á, wrong ASCII ligature, é/₹/quotes survive, superscripts, NFKC, rupee by context, serials untouched).

## LEAD review (2026-11-27), fixed in `5f454c6`
1. NFKC broke vulgar fractions ("7½%" → "71⁄2%"): fractions are now left out of NFKC, like spacing accents. Tests: "7½% Cumulative Preference Shares", "1½ 2,345".
2. "(in X)" took any capital: now only `` ` H J D K C I R L`` or an odd glyph. Tests: "Revenue (in M)", "EPS (in B)" unchanged.
3. The "value / of X 2 each" rule took any capital: now `` ` H J D K C I R L`` + `G F E B`. I kept those four because they are the letters actually seen as ₹ in that context (GRASIM "Face Value G/F 2 each", BHARTIARTL "Face value: E 5 each", KAJARIACER "face value of B 1 each"); with only `HJDKCIRL`, those 4 companies' EPS rows would go back to letters. A and the other capitals are never taken. Test: "Earnings per share of A 10 each" unchanged. If the LEAD prefers the strict set, drop `GFEB` from `_VALUE_LETTERS` (one line).
4. Vocab cache: built only once `BASE_VOCAB` is found (from the loaded `ar_extract` or `__main__`); `ar_extract` is imported only if nothing has loaded it, so no second copy. Test: the cached vocab contains `BASE_VOCAB`.
5. "written off sets": "off"/"offs" added to the ligature words, so the pair counts as two words and isn't joined. Test added.
- After the fixes: `pytest dev/tests` 48 passed; GOLD rerun unchanged (PASS); the 18 companies rerun: same scores and counts as below.

## Counts (before → after)
**Final labels**, REG snapshots of the 18 affected companies, branch base `56c597f` vs this branch:

| Pattern | Before | After |
|---|---|---|
| ligature code point (`ﬀ`) | 16 labels (MAXHEALTH, MOTHERSON, SHRIRAMFIN, SUNTV, VOLTAS) | 0 |
| rupee as a letter ("Face Value G 2", "(in L)", "(R)", "H 2 Per Share") | 21 (BHARTIARTL, CROMPTON, GRASIM, HDFCBANK, IRCTC, KAJARIACER, LT, RELIANCE) | 0 |
| wrong ASCII ligature ("reclassifled") | 2 (KPITTECH) | 0 |
| modifier letter ("proˢt") | 1 (VEDL) | 0 |
| space after ligature ("diff erence") | 1 (MOTHERSON) | 0 |
| odd glyph in brackets | 2 (VEDL) | 1 (VEDL "(ɦ)", a footnote mark, left alone) |
| **total** | **43** | **1** |

**Raw word tokens** on statement pages (106 companies of N50/REG/GOLD, 4 reports each, before any cleanup):
- `U+FB0x` ligatures: 1,302 tokens in 24 companies, 1,302 repaired.
- Latin-1/Extended code points: 436 tokens in 15 companies, 164 repaired to real words (`ƪnancial`, `Ɖnancial`, `ënancing`, `InÁow`). The rest are Hindi in legacy fonts or shifted-font text, left alone. **But see request 1: `parse_page` drops these words before `norm_text` sees them.**
- Not glyph repair, left as is: HCLTECH ₹ as `৷`/`൘` in unit headers (agent A's `detect_unit`); AUBANK Greek `Ζ` for roman "I" in serials; FINEORG / GODREJPROP / BPCL / FEDERALBNK text in other shifted fonts (shift ≠ 29); MOTHERSON `€`.

## Scores
- **GOLD** (`--rerun`, code `5f454c6`): headline_fill 90.8, scale_errors 0/15, split_rows 0, junk_rows 1, empty_rows_pct 6.3, confirmed_pct 96.7, gold split items 4 of 561, gold **PASS** (only SYMPHONY #96). Identical to the baseline.
- **REG, 18 affected companies** (MAXHEALTH, SUNTV, VOLTAS, MOTHERSON, SHRIRAMFIN, VEDL, KPITTECH, LT, GRASIM, BHARTIARTL, KAJARIACER, IRCTC, HDFCBANK, CROMPTON, RELIANCE, HCLTECH, NESTLEIND, FINEORG), compared with the same companies run at the branch base `56c597f`:

| | base `56c597f` | b-glyphs |
|---|---|---|
| headline_fill | 90.1 | 90.1 |
| scale_errors | 5 | 5 |
| split_rows | 169 | 169 |
| junk_rows | 193 | **189** |
| empty_rows_pct | 36.0 | **35.9** |
| confirmed_pct | 92.6 | 92.6 |

  No company is worse on any score. junk_rows went down in KPITTECH, GRASIM, BHARTIARTL and KAJARIACER. HCLTECH is unchanged (its tests pass).
- Note for the LEAD: against the *C0.4 baseline* snapshots, these 18 companies show MOTHERSON scale_errors 2 → 4 and confirmed_pct 95.0 → 92.6. Those come from the branch base (the C1.3 scale-guard WIP `e40aedf`), not from this branch: the base run shows the same numbers.
- `pytest dev/tests`: 48 passed (`test_glyphs.py` 47 cases).

## Requests for the LEAD (files I don't own)
1. **Agent C's `parse_page`** (`ar_extract.py:1020`, `if LEGACY_GLYPHS.search(w[4]): continue`): it drops a word with a Latin-1/Extended character before `norm_text` runs, so ligature words in those code points are lost from the label. Example: MARICO "Other ƪnancial assets" becomes "Other assets". 165 tokens: MARICO 65, SIEMENS 62, AUBANK 25, KPITTECH 6, CROMPTON 4. Proposed one-line change: test the repaired text, `if LEGACY_GLYPHS.search(glyphs.repair(w[4])): continue` (or `norm_text(w[4])`). The word itself is repaired later by `clean_label` → `norm_text`. Not tested here, since it's outside my files.
2. Agent A, for information: HCLTECH FY2020 prints the unit as "(All amounts in crores of ৷)", with ₹ as `৷`; `glyphs.rupee` would read "(in ৷)" but not "crores of ৷)".

## Usage
- Session 2026-11-27: scans + 3 REG-subset runs + 2 GOLD runs. The session was cut off twice by limits; the runs had finished, nothing was lost.
