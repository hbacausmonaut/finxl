"""
glyphs.py: one general repair for characters that PDF fonts extract wrongly (PARSER_PLAN 1.1).

Annual-report fonts draw "fi", "fl", "ff", "ffi" and "ffl" as one glyph, and each font
maps that glyph to its own code point: U+FB01 ("ﬁ"), "Á" ("Cash Áow"), U+1087 ("Eႇect"),
two CJK characters ("reclassi昀椀ed"), a modifier letter ("proˢt"). Rather than one map per
company, a word holding such an odd run is checked against the dictionary with the run
replaced by each ligature; the replacement that makes a known word wins.

The rupee sign drawn in a symbol font extracts as a letter or a backtick ("Face value G 2
each", "(in L)", "Basic (R)"); it is put back from the context, whatever the letter.

repair(text) is what ar_extract.norm_text calls on every line and label:
  1. "ﬁ " / "ﬂ " followed by a lowercase letter: the font put a space after the ligature.
  2. words with odd characters: dictionary ligature repair (above).
  3. superscript / subscript characters still left are footnote marks: dropped, so NFKC
     can't turn "Revenue¹" into "Revenue1" (a note reference or a value).
  4. NFKC (full-width letters, ligature code points, non-breaking spaces). ₹ and é survive.
  5. ASCII words where the extractor gave the wrong ligature ("Proflt", "reclassifled").
"""

import re
import unicodedata

LIGATURES = ("fi", "fl", "ff", "ffi", "ffl")

# Ligature codes of the +29 shifted fonts ("3UR¿W" = "Profit"): used by ar_extract's
# span decoding, where the rest of the word is decoded by the shift.
SHIFT_LIGATURES = {"¿": "fi", "À": "fl", "Ë": "ffi"}

# Code points known to stand for a ligature in some report font, used only when the
# dictionary has no answer: "Á" = fl ("Cash Áow"), U+1087 = ff ("Eႇect").
KNOWN_CODES = {"Á": "fl", "ႇ": "ff"}

# Words with a ligature that label_words.txt doesn't hold: those seen in line-item names
# of 2+ companies in the test outputs (N50, REG, GOLD snapshots, 2026-11-27), plus common
# words of financial statements. Only a word with a ligature can be the result of a
# repair, so only those are needed here.
LIGATURE_WORDS = set("""
off offs cashflow cashflows certificate certificates classification classifications financials firm
outflows qualified significant specific affiliates affiliate offices officers
efficiency sufficient insufficient beneficiary beneficial benefited specified identified
identifiable unclassified classified reclassify reclassifications deficiency deficits
fluctuation fluctuations inflow inflows outflow flow flows fixed final finance financed
financial financing finished fiscal fire floating fleet influence differ different
difference differences differential effect effective effectively effects effected affect
affected staff tariff tariffs traffic offer offering offset offsets officer office suffix
profit profits profitability profitable unprofitable benefit benefits deficit defined
undefined modified modification modifications notified ratified justified diversified
amplified simplified quantified verified unverified certified uncertified fifty field fields
file filed filing filings fine fines figure figures firms first flat flexi flexible
flight flights flood floor flown fluid flux fuel buffer cliff efforts effort sheriff
""".split())

# Characters that are never part of a damaged word: ASCII, the rupee sign, and typographic
# punctuation / spaces (curly quotes, dashes, NBSP).
_PUNCT = set("₹’‘“”–—‑‐′″…•·   ")


def _odd(c):
    return ord(c) > 126 and c not in _PUNCT and not unicodedata.category(c).startswith("Z")


def _is_mark(c):
    """Superscript / subscript digits and signs ("¹", "⁽²⁾", "₃"): footnote marks."""
    d = unicodedata.decomposition(c)
    return d.startswith(("<super>", "<sub>")) and not unicodedata.category(c).startswith("L")


_vocab = None


def vocab():
    """label_words.txt (quality.vocab()) + the parser's base words + LIGATURE_WORDS."""
    global _vocab
    if _vocab is not None:
        return _vocab
    import sys
    import quality
    words = set(quality.vocab()) | LIGATURE_WORDS
    # ar_extract's BASE_VOCAB: take the loaded module (or ar_extract run as a script),
    # never import a second copy; import it only if nothing has loaded it yet
    base = None
    for name in ("ar_extract", "__main__"):
        base = getattr(sys.modules.get(name), "BASE_VOCAB", None)
        if base is not None:
            break
    if base is None and "ar_extract" not in sys.modules:
        import ar_extract
        base = getattr(ar_extract, "BASE_VOCAB", None)
    words = {w.lower() for w in words | set(base or ())}
    if base is not None:
        _vocab = words  # cache only the complete set (not while ar_extract is half-imported)
    return words


def _known(word):
    w = word.lower()
    v = vocab()
    return w in v or (w.endswith("s") and w[:-1] in v) or (w.endswith("es") and w[:-2] in v)


def _recase(rep, before, after, run):
    # "Eႇect" -> "Effect"; an all-caps word ("PROˢT") gets "FI". The case of the code point
    # itself says nothing ("Cash Áow" = "Cash flow"), so it is ignored.
    letters = before + after
    if letters and letters.isupper() and len(letters) >= 2:
        return rep.upper()
    return rep


def repair_word(word):
    """
    The dictionary word made by replacing the word's odd runs with ligatures, or the word
    itself. "Eႇect" -> "Effect", "reclassi昀椀ed" -> "reclassified", "proˢt" -> "profit".
    """
    if not any(_odd(c) for c in word):
        return word
    runs = [(m.start(), m.end()) for m in re.finditer(r"[^\x00-\x7e]+", word)
            if any(_odd(c) for c in m.group(0))]
    if not runs or len(runs) > 3:
        return word
    nfkc = unicodedata.normalize("NFKC", word)
    if nfkc.isascii() and _known(nfkc):
        return nfkc  # "Eﬀect": the code point is a real ligature
    found = set()

    def build(i, prefix, pos):
        if i == len(runs):
            cand = prefix + word[pos:]
            if cand.isascii() and cand.isalpha() and _known(cand):
                found.add(cand)
            return
        s, e = runs[i]
        before = word[max(0, s - 2):s]
        after = word[e:e + 2]
        for lig in LIGATURES:
            build(i + 1, prefix + word[pos:s] + _recase(lig, before, after, word[s:e]), e)
    build(0, "", 0)
    if len(found) == 1:
        return found.pop()
    if not found:
        # a word the dictionary doesn't hold: code points known to be a ligature in
        # some font, followed by a lowercase letter ("Áoating", "diႇering")
        fixed = re.sub("[" + "".join(KNOWN_CODES) + "](?=[a-z])",
                       lambda m: _recase(KNOWN_CODES[m.group(0)], word[:m.start()], "", m.group(0)), word)
        if fixed != word and not any(_odd(c) for c in fixed):
            return fixed
    return word  # ambiguous, or nothing fits: leave it


def _fix_words(t):
    out, pos = [], 0
    for m in re.finditer(r"[^\s\d()\[\]{}/,;:.\-–—&+=*\"'’‘“”]+", t):
        w = m.group(0)
        out.append(t[pos:m.start()])
        out.append(repair_word(w) if any(_odd(c) for c in w) else w)
        pos = m.end()
    out.append(t[pos:])
    return "".join(out)


def _swap_ascii(t):
    """An ASCII word that isn't a word, but is with another ligature: "reclassifled"."""
    def fix(m):
        w = m.group(0)
        if len(w) < 5 or _known(w):
            return w
        lw = w.lower()
        found = set()
        for a in LIGATURES:
            i = lw.find(a)
            while i >= 0:
                for b in LIGATURES:
                    if b != a:
                        cand = w[:i] + (b.upper() if w[i:i + len(a)].isupper() else b) + w[i + len(a):]
                        if _known(cand):
                            found.add(cand)
                i = lw.find(a, i + 1)
        return found.pop() if len(found) == 1 else w
    return re.sub(r"[A-Za-z]*f[A-Za-z]*", fix, t)


def repair(t):
    """General glyph repair of one line of text or a label (see module doc)."""
    if not t:
        return t
    # 1. a space the font put after a ligature: "Cash ﬂ ows"
    t = re.sub(r"([ﬀ-ﬄ])\s(?=[a-z])", r"\1", t)
    # 2. odd characters inside words
    if any(_odd(c) for c in t):
        t = _fix_words(t)
        # 3. footnote marks
        t = "".join(c for c in t if not _is_mark(c))
        # 4. NFKC
        t = _nfkc(t)
    # 5. wrong ASCII ligature: the old fixed rule ("Proflt", "flnancial"), then the dictionary
    t = re.sub(r"(?<=[A-Za-z])fl(?=[nctxsrd])|\bfl(?=[nr][a-z])", "fi", t)
    t = _swap_ascii(t)
    # 6. a space after an ASCII ligature: "diff erence" (only when the join alone is a word)
    return _join_after_ligature(t)


def _keep(c):
    # left out of NFKC: spacing accents ("˜" -> " ̃") and vulgar fractions ("7½%" -> "71⁄2%",
    # which would change a number)
    if ord(c) <= 126 or unicodedata.category(c).startswith("Z"):
        return False
    n = unicodedata.normalize("NFKC", c)
    return n[:1] == " " or "⁄" in n


def _nfkc(t):
    """NFKC, leaving spacing accents and fractions as they are."""
    if not any(_keep(c) for c in t):
        return unicodedata.normalize("NFKC", t)
    parts = re.split(r"(\S)", t)
    return "".join(p if len(p) == 1 and _keep(p) else unicodedata.normalize("NFKC", p) for p in parts)


def _join_after_ligature(t):
    def fix(m):
        a, b = m.group(1), m.group(2)
        if _known(a) or _known(b) or not _known(a + b):
            return m.group(0)
        return a + b
    return re.sub(r"\b([A-Za-z]*(?:fi|fl|ff))\s([a-z]{2,})\b", fix, t)


# ── Rupee sign ────────────────────────────────────────────────────────────────
# Letters a symbol font's ₹ extracts as. Never M or B in "(in X)" (millions, billions).
_RUPEE_LETTERS = "`HJDKCIRL"
# In "face value X 2 each" / "of X 2 each" also G, F, E, B, seen there as ₹ (GRASIM,
# BHARTIARTL, KAJARIACER); never A ("of A 10 each") or the other capitals
_VALUE_LETTERS = _RUPEE_LETTERS + "GFEB"
_ODD_SIGN = r"[^\x00-\x7e₹é’‘“”–—\s]"  # a lone odd glyph (some fonts draw ₹ as "൘" or "৷")
_EPS_RE = re.compile(r"per\s+(equity\s+)?share|^(basic|diluted)\b|\beps\b|face\s+value", re.I)
_AMOUNT_AFTER = r"(?=\d+(\.\d+)?\s*(/\s*-?)?(\s*(?i:per|each)\b|\s*\)|\s*$))"


def rupee(label):
    """
    Put ₹ back where a symbol font drew it as a letter: "Basic (in H)", "(in L)",
    "Face value G 2 each", "(of I 5 each)", "per share C 1)", "face value of H2/- each",
    "Basic earnings per equity share (R)".
    """
    label = re.sub(rf"(?i:\(\s*in\s+)(?:[{_RUPEE_LETTERS}]|{_ODD_SIGN})\s*\)", "(in ₹)", label)
    eps = _EPS_RE.search(label)
    if eps:
        # "Basic (C)", "Basic and Diluted earnings per share (I)": a bare letter in brackets
        label = re.sub(rf"\(\s*(?:[{_RUPEE_LETTERS}]|{_ODD_SIGN})\s*\)", "(₹)", label)
        # "Face value G 2 each", "of face value of L 2 each", "Face value: E 5 each", "of ൘ 2 each"
        label = re.sub(r"(?i:(?<=\bvalue)|(?<=\bvalue:)|(?<=\bof)|(?<=@))(\s*)(?:[" + _VALUE_LETTERS + "]|"
                       + _ODD_SIGN + r")\s?" + _AMOUNT_AFTER, r"\1₹ ", label)
    # the letters that are a rupee anywhere: "Face value J 1", "(of I 5 each)", "per share C 1)"
    label = re.sub(r"(?<![A-Za-z])[`HJDKCI]\s?(?=\d+(\.\d+)?(/-)?(\s+(per|each)\b|\s*\)|\s+each|$|\s*/-))", "₹ ", label)
    return label.replace("`", "₹")
