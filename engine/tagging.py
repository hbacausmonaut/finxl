"""
tagging.py: tag each parsed row of one report's statement with its meaning (PARSER_PLAN 2.3).

A tag is a concept id from engine/concepts.json (e.g. "pl.pbt", "bs.c_borrowings"). Rows are tagged
in this order, and each tag records how it was found:

  1. synonym     the row's normalised label is an exact match for an approved synonym
                 (engine/synonyms.json, approved by chat; a missing file is an empty list) or for a
                 seed label of a concept. A label that several concepts share ("Borrowings",
                 "Owners of the Company") is decided by the section the row sits in.
  2. arithmetic  the row's role in the statement's own arithmetic, from the footing groups that
                 quality._foot builds (checked again on every year column):
                 - the profit chain: total income - total expenses, then each profit line that is the
                   previous one plus/minus the items printed between them. Which items were added
                   (share of associates, exceptional items, tax, discontinued operations, OCI) names the
                   line: PBT is the last line before tax, the first line after tax is pl.pat or, when
                   a discontinued line is added after it, pl.pat_continuing. Two rows both called
                   "Profit for the year" get different ids when the arithmetic says so.
                 - a total whose footing group is made of tagged lines with one common parent is that
                   parent ("Total" = current + deferred tax -> pl.tax_total);
                 - the lines inside a tagged total's group belong under it, and take the child concept
                   whose label they resemble;
                 - owners / non-controlling splits take the total they add up to (profit, OCI, TCI);
                 - cash flow: the three members of the net change are CFO, CFI and CFF, in order.
  3. position    the section heading the row is under and its place (EPS block, the cash flow's
                 first line, a bare "Total" closing a balance-sheet section), plus a closer label
                 resemblance to a concept of that section.
  4. leftovers   untagged rows with values go to the tag queue (queue_entries / write_queue,
                 engine/tag_queue.json) for resolution outside the runtime.
  5. untagged    rows keep tag None; wave 2's merge falls back to today's label logic for them.
                 Their likely parent concept is still reported (tag_statement()["parent"]).

One report never has two rows with one tag: if two rows claim a tag, the one with the stronger
evidence keeps it (arithmetic chain > synonym > arithmetic resemblance > position) and the other is
left untagged.

Interface (wave 2 calls this from finxl.merge_years):
    tag_rows(parsed, kind, synonyms=None) -> [(tag or None, how or None)] per parsed["rows"]
    tag_statement(parsed, kind, synonyms=None) -> [{"tag", "how", "parent", "section"}]
parsed is one report's statement as extract_report leaves it: {"years", "rows": [{"label",
"is_header", "values", "groups"?}]}. Without "groups" (footing not run) the footing is computed here.
Nothing in parsed is changed.
"""

import copy
import itertools
import json
import os
import re
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CONCEPTS_FILE = os.path.join(HERE, "concepts.json")
SYNONYMS_FILE = os.path.join(HERE, "synonyms.json")  # approved list only
QUEUE_FILE = os.path.join(HERE, "tag_queue.json")

# strength of evidence, for settling two rows that claim one tag
RANK = {"chain": 4, "synonym": 3, "arithmetic": 2, "position": 1}


# ── Labels ────────────────────────────────────────────────────────────────────
def _norm_label(s):
    import finxl  # finxl imports this module in wave 2: import lazily
    return finxl.norm_label(s)


UNIT_WORDS = {"rs", "inr", "crore", "crores", "lakh", "lakhs", "million", "millions", "thousand", "thousands"}
SAME_WORD = {"period": "year", "amortization": "amortisation", "expenditure": "expense",
             "liabilitie": "liability", "liabilities": "liability", "companie": "company"}


def _sing(w):
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):  # surplus, basis
        return w[:-1]
    return w


def canon(label):
    """
    The normalised label used for exact matching: finxl.norm_label (lower case, no note references,
    no roman-numeral cross references, stop words dropped), then singular words, "period" = "year",
    no unit words, and "profit/(loss)" = "profit".
    """
    words = [_sing(w) for w in _norm_label(label).split() if w not in UNIT_WORDS]
    words = [SAME_WORD.get(w, w) for w in words]
    if "profit" in words or "income" in words:
        words = [w for w in words if w != "loss"]
    return " ".join(words)


GENERIC = {"net", "item", "year", "expense", "company"}


def _tokens(c):
    return {w for w in c.split() if w not in GENERIC} or set(c.split())


SECTION_WORDS = {"non", "current", "long", "short", "term"}


def similarity(a, b, section_words=False):
    """
    Jaccard similarity of two canonical labels' content words (0..1); 0 for opposite items.
    section_words=True ignores "non-current / current / long-term / short-term", for a balance-sheet
    row whose section already says which ("Other assets" under Non-current assets).
    """
    import finxl
    if finxl.opposed(a, b) and not section_words:
        return 0.0
    ta, tb = _tokens(a), _tokens(b)
    if section_words:
        ta, tb = (ta - SECTION_WORDS) or ta, (tb - SECTION_WORDS) or tb
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


# ── Concepts and synonyms ─────────────────────────────────────────────────────
class Concepts:
    def __init__(self, path=CONCEPTS_FILE):
        with open(path, encoding="utf-8") as f:
            self.items = json.load(f)["concepts"]
        self.by_id = {c["id"]: c for c in self.items}
        self.children = {}
        for c in self.items:
            if c["parent"]:
                self.children.setdefault(c["parent"], []).append(c["id"])
        self.seed = {}  # (statement, canon label) -> {ids}
        self.seed_canon = {}  # id -> [canon labels]
        for c in self.items:
            for lab in [c["label"]] + c["labels"]:
                cl = canon(lab)
                if cl:
                    self.seed.setdefault((c["statement"], cl), set()).add(c["id"])
                    self.seed_canon.setdefault(c["id"], [])
                    if cl not in self.seed_canon[c["id"]]:
                        self.seed_canon[c["id"]].append(cl)

    def ancestors(self, cid):
        out, c = [], self.by_id.get(cid)
        while c and c["parent"]:
            out.append(c["parent"])
            c = self.by_id.get(c["parent"])
        return out

    def descendants(self, cid):
        out, todo = set(), [cid]
        while todo:
            for k in self.children.get(todo.pop(), []):
                if k not in out:
                    out.add(k)
                    todo.append(k)
        return out

    def under(self, *roots):
        out = set()
        for r in roots:
            out |= {r} | self.descendants(r)
        return out

    def statement_ids(self, kind):
        return {c["id"] for c in self.items if c["statement"] == kind}


_CONCEPTS = None


def concepts():
    global _CONCEPTS
    if _CONCEPTS is None:
        _CONCEPTS = Concepts()
    return _CONCEPTS


GENERIC_LABEL_WORDS = {"subtotal", "sub", "total", "year", "net", "amount", "other", "others", "a", "b", "c"}


def load_synonyms(path=SYNONYMS_FILE):
    """
    {(statement, canon label): concept id} from a synonyms file (entries {statement, label_a,
    label_b, proposed_id} as written by mine_synonyms.py, or {statement, label, id}). A pair without
    an id takes the id that a seed label gives either side. A missing file is an empty list.
    Bare generic labels ("Subtotal", "Total", "Year") never get an id this way, even if a pair says so:
    they name no line item.
    """
    if not path or not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    entries = doc.get("entries", doc) if isinstance(doc, dict) else doc
    cs = concepts()
    out, ambiguous = {}, set()

    def put(stmt, lab, cid):
        k = (stmt, canon(lab))
        if not k[1] or cid not in cs.by_id or set(k[1].split()) <= GENERIC_LABEL_WORDS:
            return
        if out.get(k, cid) != cid:
            ambiguous.add(k)
        out[k] = cid

    for e in entries:
        stmt = e.get("statement")
        if "label" in e and e.get("id"):
            put(stmt, e["label"], e["id"])
            continue
        a, b, cid = e.get("label_a"), e.get("label_b"), e.get("proposed_id")
        if not a or not b:
            continue
        if not cid:
            ids = cs.seed.get((stmt, canon(a)), set()) | cs.seed.get((stmt, canon(b)), set())
            cid = next(iter(ids)) if len(ids) == 1 else None
        if cid:
            put(stmt, a, cid)
            put(stmt, b, cid)
    for k in ambiguous:  # a label approved for two ids is no evidence for either
        out.pop(k, None)
    return out


def is_per_share_tag(tag):
    return bool(tag) and (".eps_" in tag or ".shares_" in tag or tag.endswith(".face_value"))


# ── Statement context ─────────────────────────────────────────────────────────
SPLIT_RE = re.compile(r"owners|equity\s+holders|shareholders|holders\s+of|parent|non[\s-]*controlling|minority", re.I)
NCI_RE = re.compile(r"non[\s-]*controlling|minority", re.I)
ASSOC_RE = re.compile(r"associate|joint\s+venture|equity\s+method|equity[\s-]+accounted|investees", re.I)
EXC_RE = re.compile(r"exceptional", re.I)
DISC_RE = re.compile(r"discontinu", re.I)
OCI_RE = re.compile(r"comprehensive|reclassified", re.I)
TAX_RE = re.compile(r"\btax(es|ation)?\b|\bmat\b", re.I)
NOT_TAX_RE = re.compile(r"before\s+tax|after\s+tax|net\s+of\s+tax|profit|comprehensive|reclassified|discontinued", re.I)
EPS_RE = re.compile(r"earnings?\s+per|per\s+(equity\s+|ordinary\s+)?share|\beps\b", re.I)


class _Ctx:
    def __init__(self, parsed, kind, synonyms):
        self.kind = kind
        self.rows = parsed.get("rows") or []
        self.n = len(self.rows)
        self.ncol = max((len(r.get("values") or []) for r in self.rows), default=0)
        vals = [v for r in self.rows for v in (r.get("values") or []) if v is not None]
        self.integer = bool(vals) and all(abs(v - round(v)) < 1e-9 for v in vals)
        self.syn = synonyms if synonyms is not None else load_synonyms()
        self.cs = concepts()
        self.canon = [canon(r["label"]) if r.get("label") else "" for r in self.rows]
        self.valued = [not r.get("is_header") and any(v is not None for v in (r.get("values") or []))
                       for r in self.rows]
        self.groups = self._groups(parsed)
        self.tag = [None] * self.n
        self.how = [None] * self.n
        self.parent = [None] * self.n
        self.section = [None] * self.n

    def _groups(self, parsed):
        """Per row: the first footing group that added up ({"ok": True, "members": [[row, sign]]})."""
        rows = self.rows
        if not any("groups" in r for r in rows):
            import quality
            tmp = {"rows": copy.deepcopy(rows), "years": parsed.get("years")}
            for r in tmp["rows"]:
                r.setdefault("is_header", False)
                r["status"] = [None] * len(r["values"])
                r["groups"] = [None] * len(r["values"])
            for c in range(self.ncol):
                _, grp = quality._foot_column(self.kind, tmp["rows"], c, self.integer)
                for i, g in grp.items():
                    if c < len(tmp["rows"][i]["groups"]):
                        tmp["rows"][i]["groups"][c] = g
            rows = tmp["rows"]
        out = []
        for r in rows:
            g = next((g for g in (r.get("groups") or []) if g and g.get("ok") and g.get("members")), None)
            out.append(g)
        return out

    def members(self, i):
        g = self.groups[i]
        return [(m, s) for m, s in g["members"] if 0 <= m < self.n and m != i] if g else []

    def val(self, i, c):
        v = self.rows[i]["values"]
        return v[c] if c < len(v) else None

    def vec(self, i):
        return [self.val(i, c) for c in range(self.ncol)]

    def holds(self, target, terms, base=None):
        """target row (or value vector) = base + sum(sign * row) in every column where all are printed."""
        tv = self.vec(target) if isinstance(target, int) else target
        cols = 0
        for c in range(self.ncol):
            t = tv[c] if c < len(tv) else None
            b = 0.0 if base is None else (base[c] if c < len(base) else None)
            xs = [self.val(j, c) for j, _ in terms]
            if t is None or b is None or any(x is None for x in xs):
                continue
            s = b + sum(sg * x for (_, sg), x in zip(terms, xs))
            unit = 1.0 if self.integer else 0.01
            if abs(s - t) > max(unit * (0.6 + 0.5 * len(terms)), 1e-6 * abs(t)):
                return False
            cols += 1
        return cols > 0

    def set(self, i, tag, how, override=False):
        if tag is None or not self.valued[i]:
            return False
        if self.tag[i] == tag:
            if RANK[how] > RANK[self.how[i]]:
                self.how[i] = how
            return False
        if self.tag[i] is not None and not override:
            return False
        self.tag[i], self.how[i] = tag, how
        return True

    def find(self, tag):
        return next((i for i in range(self.n) if self.tag[i] == tag), None)


# ── Sections ──────────────────────────────────────────────────────────────────
def _pl_sections(cx):
    sec, eps_var = "income", None
    for i, r in enumerate(cx.rows):
        c, lab = cx.canon[i], r["label"]
        header = not cx.valued[i]
        if header:
            if re.search(r"^(expense|expenditure)", c) or re.match(r"^(less )?expense", c):
                sec = "expenses"
            elif EPS_RE.search(lab) or sec == "eps" and re.search(r"continu", lab, re.I):
                if EPS_RE.search(lab):
                    sec, eps_var = "eps", None
                eps_var = _variant(lab, eps_var)
            elif re.search(r"attributable|attributed", lab, re.I):
                # a bare "Attributable to:" doesn't say which total: "attr_any", the arithmetic decides
                sec = "attr_tci" if re.search(r"total\s+comprehensive", lab, re.I) else \
                    "attr_oci" if OCI_RE.search(lab) else \
                    "attr_pat" if re.search(r"profit|loss|net\s+income|earnings", lab, re.I) else "attr_any"
            elif OCI_RE.search(lab):
                sec = "oci"
            elif TAX_RE.search(lab) and not NOT_TAX_RE.search(lab) and sec in ("profit", "expenses"):
                sec = "tax"
            cx.section[i] = sec if sec != "eps" else ("eps" if not eps_var else f"eps_{eps_var}")
            continue
        if sec == "tax" and re.search(r"\bprofit\b|\bloss\b", lab, re.I):
            sec = "profit"
        if sec.startswith("attr_") and not SPLIT_RE.search(lab):
            sec = "eps" if EPS_RE.search(lab) else "profit"
        if EPS_RE.search(lab) and sec != "eps":
            sec = "eps"
        cx.section[i] = sec if sec != "eps" else ("eps" if not eps_var else f"eps_{eps_var}")
        if re.match(r"^total (income|revenue)\b", c) or cx.tag[i] == "pl.total_income":
            sec = "expenses"
        elif re.match(r"^total expense", c) or cx.tag[i] == "pl.total_expenses":
            sec = "profit"
        elif re.match(r"^total comprehensive", c):
            sec = "profit"


def _variant(text, current=None):
    """continuing / discontinued / None (both, i.e. the total) from a heading or label."""
    cont = re.search(r"(?<!dis)continu", text, re.I)
    disc = DISC_RE.search(text)
    if cont and disc:
        return None
    if disc:
        return "discontinued"
    if cont:
        return "continuing"
    return current


def _bs_sections(cx):
    sec = "nca"
    for i, r in enumerate(cx.rows):
        c = cx.canon[i]
        if not cx.valued[i]:
            if "total" not in c.split():
                if re.search(r"\bnon current asset", c):
                    sec = "nca"
                elif re.search(r"\bcurrent asset", c):
                    sec = "ca"
                elif re.search(r"\bnon current liabilit", c):
                    sec = "ncl"
                elif re.search(r"\bcurrent liabilit", c):
                    sec = "cl"
                elif re.match(r"^(equity|shareholder fund|equity and liabilit|equity share capital and)", c) \
                        or c in ("equity", "equity and liability"):
                    sec = "eq"
                elif c in ("liability",):
                    sec = "ncl"
            cx.section[i] = sec
            continue
        cx.section[i] = sec
        if re.match(r"^total non current asset", c):
            sec = "ca"
        elif re.match(r"^total current asset", c):
            sec = "assets_end"
        elif re.match(r"^total equity$", c) or re.match(r"^total equity (attributable|shareholder)", c) and sec == "eq":
            sec = "eq_end" if c == "total equity" else sec
        elif re.match(r"^total non current liabilit", c):
            sec = "cl"
        elif re.match(r"^total current liabilit", c):
            sec = "liab_end"
        elif re.match(r"^total asset", c):
            sec = "eq"


def _cf_sections(cx):
    sec = "op_adj"
    for i, r in enumerate(cx.rows):
        c, lab = cx.canon[i], r["label"]
        if not cx.valued[i]:
            if re.search(r"investing activit", c):
                sec = "inv"
            elif re.search(r"financing activit", c):
                sec = "fin"
            elif re.search(r"operating activit", c):
                sec = "op_adj"
            elif sec == "op_adj" and i > 0 and re.search(r"working\s+capital|changes?\s+in\b|movements?\s+in\b"
                                                        r"|adjustments?\s+for\s+\(?(increase|decrease)", lab, re.I):
                sec = "op_wc"
            cx.section[i] = sec
            continue
        cx.section[i] = sec
        if re.match(r"^operating (profit|cash flow|income) before", c):
            sec = "op_wc"
        elif re.match(r"^cash (generated|flow|from) .*operation|^cash generated", c) and sec.startswith("op"):
            sec = "op_tail"
        elif re.match(r"^net cash", c) and "operating" in c:
            sec = "inv"
        elif re.match(r"^net cash", c) and "investing" in c:
            sec = "fin"
        elif re.match(r"^net cash", c) and "financing" in c:
            sec = "end"
        elif re.match(r"^net (increase|decrease|change)", c):
            sec = "end"


def _allowed(cx, i):
    """Concept ids a row in this section may carry."""
    cs, sec, k = cx.cs, cx.section[i], cx.kind
    if k == "pl":
        income = cs.under("pl.total_income")
        expenses = cs.under("pl.total_expenses")
        tax = cs.under("pl.tax_total")
        oci = cs.under("pl.oci_total") - {"pl.oci_owners", "pl.oci_nci"}
        eps = {x for x in cs.statement_ids("pl") if is_per_share_tag(x)}
        owners = {"pl.pat_owners", "pl.pat_nci", "pl.oci_owners", "pl.oci_nci", "pl.tci_owners", "pl.tci_nci"}
        if sec == "income":
            return income
        if sec == "expenses":
            return expenses | {"pl.exceptional"}
        if sec == "tax":
            return tax
        if sec == "oci":
            return oci | {"pl.tci"}
        if sec == "attr_any":
            return owners
        if sec and sec.startswith("attr_"):
            part = sec[5:]
            return {f"pl.{part}_owners", f"pl.{part}_nci"}
        if sec and sec.startswith("eps"):
            return eps
        return cs.statement_ids("pl") - income - expenses - eps - owners
    if k == "bs":
        top = {"bs.assets_total", "bs.assets_held_for_sale", "bs.liabilities_held_for_sale",
               "bs.liabilities_total", "bs.equity_liabilities_total"}
        root = {"nca": "bs.nc_assets_total", "ca": "bs.c_assets_total", "eq": "bs.equity_total",
                "ncl": "bs.nc_liabilities_total", "cl": "bs.c_liabilities_total"}.get(sec)
        if sec == "eq_end":
            return top | {"bs.nci", "bs.equity_total"}
        return top | (cs.under(root) if root else set())
    if k == "cf":
        op_adj = cs.under("cf.op_profit_before_wc")
        wc = cs.under("cf.cash_generated_ops") - {"cf.cash_generated_ops"} - op_adj
        if sec == "op_adj":
            return op_adj | {"cf.cash_generated_ops"}
        if sec == "op_wc":
            return wc | {"cf.cash_generated_ops"}
        if sec == "op_tail":
            return {"cf.taxes_paid", "cf.cfo", "cf.cash_generated_ops"}
        if sec == "inv":
            return cs.under("cf.cfi") | {"cf.cfo"}
        if sec == "fin":
            return cs.under("cf.cff")
        if sec == "end":
            return {"cf.net_change", "cf.cash_opening", "cf.fx_effect_cash", "cf.cash_closing", "cf.cff"}
    return cs.statement_ids(k)


SECTION_SENSITIVE = {"pl.pat_owners", "pl.pat_nci", "pl.oci_owners", "pl.oci_nci", "pl.tci_owners", "pl.tci_nci"}


# ── 1. Labels ─────────────────────────────────────────────────────────────────
WC_PREFIX_RE = re.compile(r"^(net )?(increase decrease|decrease increase|increase|decrease|movement|change)"
                          r"( decrease| increase)?\s+")


def _label_pass(cx):
    for i in range(cx.n):
        if not cx.valued[i] or not cx.canon[i]:
            continue
        key = (cx.kind, cx.canon[i])
        cands = {cx.syn[key]} if key in cx.syn else set(cx.cs.seed.get(key, ()))
        if not cands and cx.kind == "cf" and cx.section[i] == "op_wc":
            # "(Increase)/decrease in trade receivables" under working capital is the line
            # "Trade receivables" (the printed sign is kept; chat 2026-11-26)
            bare = WC_PREFIX_RE.sub("", cx.canon[i])
            if bare != cx.canon[i]:
                cands = {cx.syn[(cx.kind, bare)]} if (cx.kind, bare) in cx.syn else set(cx.cs.seed.get((cx.kind, bare), ()))
        if not cands:
            continue
        ok = cands & _allowed(cx, i)
        sec = cx.section[i] or ""
        if len(ok) == 1 and next(iter(ok)) in ("pl.eps_basic", "pl.eps_diluted") and sec.startswith("eps_"):
            ok = {next(iter(ok)) + "_" + sec[4:]}  # "Basic" under "Continuing operations"
        if len(ok) == 1:
            cx.set(i, next(iter(ok)), "synonym")
        elif not ok and len(cands) == 1 and cx.kind == "pl" and not cands & SECTION_SENSITIVE \
                and sec in ("income", "expenses", "profit"):
            # P&L layouts vary (exceptional items listed among expenses); balance-sheet and cash-flow
            # sections are fixed by the standard, so a label outside its section stays untagged there.
            # Never inside the tax, OCI, EPS or attributable blocks ("For the year" under Current tax)
            cx.set(i, next(iter(cands)), "synonym")


# ── 2. Arithmetic ─────────────────────────────────────────────────────────────


def _is_split(cx, i):
    """
    An owners / non-controlling line: "Owners of the Company", "Profit attributable to owners of the
    parent", or any line under an "attributable to" heading. "Profit for the year" is not one, even when
    it names the parent somewhere.
    """
    if not cx.valued[i]:
        return False
    if (cx.section[i] or "").startswith("attr_"):
        return True
    lab = cx.rows[i]["label"]
    if not SPLIT_RE.search(lab):
        return False
    return bool(re.search(r"attributable|attributed", lab, re.I)) or not re.match(
        r"^(total )?(profit|loss|net profit|other comprehensive|total comprehensive)", cx.canon[i])


def _split_rows(cx):
    """Owners / non-controlling lines: memos, never items of the profit chain."""
    return {i for i in range(cx.n) if _is_split(cx, i)}


def _adj_type(cx, j):
    lab = cx.rows[j]["label"]
    t = cx.tag[j] or ""
    if t == "pl.share_assoc_jv" or ASSOC_RE.search(lab) and re.search(r"share", lab, re.I) \
            and not OCI_RE.search(lab) and cx.section[j] != "oci":
        return "assoc"  # (the share of associates' OCI is an OCI item)
    if t == "pl.exceptional" or EXC_RE.search(lab):
        return "exc"
    # a line under an "Exceptional items" heading ("Rates and taxes"): the block ends at the next
    # heading or profit/total line above it
    k = next((k for k in range(j - 1, -1, -1) if not cx.valued[k]
              or re.search(r"\bprofit\b|\bloss\b|^total\b", cx.rows[k]["label"], re.I)), None)
    if k is not None and not cx.valued[k] and EXC_RE.search(cx.rows[k]["label"]):
        return "exc"
    if DISC_RE.search(lab) or t.startswith("pl.pat_discontinued"):
        return "disc"
    if t.startswith("pl.oci") or OCI_RE.search(lab) or cx.section[j] == "oci":
        return "oci"
    if t.startswith("pl.tax") or TAX_RE.search(lab) and not NOT_TAX_RE.search(lab):
        return "tax"
    return "other"


def _top_items(cx, lo, hi, skip):
    """Rows strictly between lo and hi that a total between them doesn't already cover."""
    span = [j for j in range(lo + 1, hi) if cx.valued[j] and j not in skip]
    covered = set()
    for j in span:
        # only lines above a total: quality's "parent line = the lines below it" guess also fires on
        # identities such as discontinued profit before tax = its tax + its profit after tax
        covered.update(m for m, _ in cx.members(j) if lo < m < j)
    return [j for j in span if j not in covered]


def _combo(cx, i, base, items):
    """Signs s such that row i = base + sum(s * items), in every column; None if there are none."""
    if len(items) > 8:
        return None
    for signs in itertools.product((1, -1), repeat=len(items)):
        if cx.holds(i, list(zip(items, signs)), base):
            return list(signs)
    if 2 <= len(items) <= 6:
        # some items are memos of the block (a discontinued block printed as before-tax, tax and
        # after-tax lines adds only its last line): allow leaving items out, fewest left out first
        combos = sorted((s for s in itertools.product((1, -1, 0), repeat=len(items)) if 0 in s and any(s)),
                        key=lambda s: s.count(0))
        for signs in combos:
            used = [(j, sg) for j, sg in zip(items, signs) if sg]
            if cx.holds(i, used, base):
                return list(signs)
    return None


def _pl_chain(cx):
    ti, te = cx.find("pl.total_income"), cx.find("pl.total_expenses")
    if te is None:  # an unlabelled expenses total: the first sum of 3+ expense lines
        te = next((i for i in range(cx.n) if cx.valued[i] and cx.section[i] == "expenses"
                   and len(cx.members(i)) >= 3 and all(s == 1 for _, s in cx.members(i))
                   and all(cx.section[m] == "expenses" for m, _ in cx.members(i))), None)
        if te is not None and cx.tag[te] is None:
            cx.set(te, "pl.total_expenses", "arithmetic")
    if ti is None and te is not None:
        ti = next((i for i in range(te - 1, -1, -1) if cx.valued[i] and cx.section[i] == "income"
                   and len(cx.members(i)) >= 2), None)
        if ti is not None and cx.tag[ti] is None:
            cx.set(ti, "pl.total_income", "arithmetic")
    skip = _split_rows(cx)
    nodes = []  # [{"i": row or None, "types": set}]
    if ti is not None and te is not None:
        base = [None if a is None or b is None else a - b for a, b in zip(cx.vec(ti), cx.vec(te))]
        last, nodes = max(ti, te), [{"i": None, "types": set()}]
    else:
        # no total income / expenses: start at the first profit line that a footing group confirms
        first = next((i for i in range(cx.n) if cx.valued[i] and cx.section[i] == "profit"
                      and len(cx.members(i)) >= 2 and re.search(r"profit|loss", cx.rows[i]["label"], re.I)), None)
        if first is None:
            return
        base, last = cx.vec(first), first
        nodes = [{"i": first, "types": {"other"}}]
    for i in range(last + 1, cx.n):
        if not cx.valued[i] or i in skip:
            continue
        sec = cx.section[i] or ""
        if sec.startswith("eps"):
            break
        items = _top_items(cx, last, i, skip)
        signs = _combo(cx, i, base, items)
        if signs is None:
            continue
        items, signs = [j for j, s in zip(items, signs) if s], [s for s in signs if s]
        types = {_adj_type(cx, j) for j in items}
        if not items and nodes[-1]["i"] is None:
            nodes[-1]["i"] = i  # the line printed for total income - total expenses
        elif not items:
            # the same figure printed again ("Profit from continuing operations", then "Profit for
            # the year" with no discontinued figures): a line of its own, nothing added
            nodes.append({"i": i, "types": {"repeat"}, "items": []})
        else:
            nodes.append({"i": i, "types": types, "items": list(zip(items, signs))})
        base, last = cx.vec(i), i
    _name_chain(cx, nodes)


# Families within which the profit chain may overrule a label: "Profit for the year" is printed for
# both the continuing-operations line and the total (RELIANCE FY2022). Before-tax lines name their
# step in words ("before exceptional items"), so a label there is kept.
OVERRIDE_FAMILIES = [{"pl.pat", "pl.pat_continuing"}]


def _may_override(cx, i, tag):
    """May the profit chain replace row i's current tag with tag?"""
    cur = cx.tag[i]
    if cur is None or cur == tag:
        return True
    if cx.how[i] in ("position", "arithmetic"):
        return True  # weaker evidence (a resemblance, a section) than the chain's arithmetic
    return any(cur in f and tag in f for f in OVERRIDE_FAMILIES)


def _name_chain(cx, nodes):
    names = {}
    tax_k = next((k for k, nd in enumerate(nodes) if "tax" in nd["types"]), None)
    if tax_k is None or tax_k == 0:
        return
    pbt_k = tax_k - 1
    # the step to profit after tax can also add exceptional items or the share of associates (no
    # separate PBT line is printed): then the line before it is a before-exceptional / before-associates
    # profit, never PBT
    extra = nodes[tax_k]["types"] & {"exc", "assoc"}
    if not extra:
        names[pbt_k] = "pl.pbt"
    for k in range(pbt_k + (1 if extra else 0)):
        before = set().union(*(nodes[x]["types"] for x in range(k + 1)))
        later = set().union(*(nodes[x]["types"] for x in range(k + 1, pbt_k + 1))) | extra
        if "exc" in later and "exc" not in before:
            if "assoc" in later and "assoc" not in before:
                names[k] = "pl.profit_before_assoc_exceptional"
            elif "assoc" not in later:
                names[k] = "pl.pbt_before_exceptional"
        elif "assoc" in later and "assoc" not in before and "exc" not in before:
            names[k] = "pl.profit_before_assoc_exceptional"
    # two lines with the same role (a subtotal printed twice): the later one, nearest the next step
    last_of = {}
    for k in sorted(names):
        if names[k] != "pl.pbt":
            last_of[names[k]] = k
    names = {k: n for k, n in names.items() if n == "pl.pbt" or last_of[n] == k}
    tci_k = next((k for k in range(tax_k, len(nodes)) if "oci" in nodes[k]["types"]), None)
    after = list(range(tax_k, tci_k if tci_k is not None else len(nodes)))
    if after:
        pat_k = after[-1]
        names[pat_k] = "pl.pat"
        if len(after) >= 2 and "disc" not in nodes[after[-2]]["types"]:
            prev_lab = cx.rows[nodes[after[-2]]["i"]]["label"]
            if "disc" in nodes[pat_k]["types"] or \
                    "repeat" in nodes[pat_k]["types"] and _variant(prev_lab) == "continuing":
                names[after[-2]] = "pl.pat_continuing"
    if tci_k is not None:
        names[tci_k] = "pl.tci"
        oci_items = [j for j, _ in nodes[tci_k].get("items", []) if _adj_type(cx, j) == "oci"]
        if len(oci_items) == 1 and len(nodes[tci_k]["items"]) == 1:
            cx.set(oci_items[0], "pl.oci_total", "chain", override=_may_override(cx, oci_items[0], "pl.oci_total"))
    for k, tag in names.items():
        i = nodes[k]["i"]
        if i is None:
            continue
        cx.set(i, tag, "chain", override=_may_override(cx, i, tag))
    # the items between the profit lines: tax lines under PBT -> PAT, exceptional, share of associates
    for k in range(1, len(nodes)):
        for j, _ in nodes[k].get("items", []):
            t = _adj_type(cx, j)
            if t == "tax" and cx.tag[j] is None:
                cx.parent[j] = "pl.tax_total"
            elif t == "exc":
                cx.set(j, "pl.exceptional", "arithmetic")
            elif t == "assoc":  # before or after tax, it's the same line item
                cx.set(j, "pl.share_assoc_jv", "arithmetic")
            elif t == "disc" and k > pbt_k and len(nodes[k]["items"]) == 1:
                cx.set(j, "pl.pat_discontinued", "arithmetic")


def _owner_splits(cx):
    """Owners / NCI lines take the total they add up to: profit, OCI or total comprehensive income."""
    if cx.kind != "pl":
        return
    totals = [(p, cx.find(f"pl.{p}" if p != "oci" else "pl.oci_total")) for p in ("pat", "oci", "tci")]
    totals = [(p, t) for p, t in totals if t is not None]
    i = 0
    while i < cx.n:
        if not _is_split(cx, i):
            i += 1
            continue
        j, sides = i, set()
        while j < cx.n and j - i < 3 and _is_split(cx, j):
            side = "nci" if NCI_RE.search(cx.rows[j]["label"]) else "owners"
            if side in sides or (j > i and cx.section[j] != cx.section[i]):
                break  # the next split starts (owners again, or a new "attributable to" heading)
            sides.add(side)
            j += 1
        run = list(range(i, j))
        adds_up = {p for p, t in totals if t < i and cx.holds(t, [(k, 1) for k in run])}
        sec = cx.section[i] or ""
        if sec.startswith("attr_") and sec != "attr_any":
            # the heading says which ("Profit ... attributable to" / "Total comprehensive income
            # attributable to"); the arithmetic only confirms it
            part = sec[5:]
            how = "arithmetic" if part in adds_up else "position"
        elif adds_up:
            # no heading: the preceding total the pair adds up to. Several can fit only when they're
            # equal (OCI of 0 makes PAT = TCI): then profit first, unless this report's profit split
            # is already tagged (a second pair is then the next total's)
            fits = [p for p in ("pat", "oci", "tci") if p in adds_up]
            free = [p for p in fits if f"pl.{p}_owners" not in cx.tag and f"pl.{p}_nci" not in cx.tag]
            part, how = (free or fits)[0], "arithmetic"
        elif sec == "attr_any" and any(t < i for _, t in totals):
            # a bare "Attributable to:" that the arithmetic can't confirm: the total printed just above
            part, how = max(((t, p) for p, t in totals if t < i))[1], "position"
        else:
            part, how = None, None
        if part:
            for k in run:
                side = "nci" if NCI_RE.search(cx.rows[k]["label"]) else "owners"
                if cx.tag[k] in (None, f"pl.{part}_owners", f"pl.{part}_nci") or cx.tag[k] in SECTION_SENSITIVE:
                    cx.set(k, f"pl.{part}_{side}", how, override=True)
        i = max(j, i + 1)


def _cf_roles(cx):
    nc = cx.find("cf.net_change")
    if nc is None:  # the sum of the three activity totals
        for i in range(cx.n):
            m = [k for k, s in cx.members(i) if re.match(r"^net cash", cx.canon[k])]
            if len(m) == 3 and len(cx.members(i)) == 3:
                nc = i
                cx.set(i, "cf.net_change", "arithmetic")
                break
    if nc is not None:
        ms = [k for k, _ in cx.members(nc)]
        acts = [k for k in ms if re.match(r"^net cash|^cash (flow|generated)", cx.canon[k])] or ms
        if len(acts) == 3:
            for k, tag in zip(sorted(acts), ("cf.cfo", "cf.cfi", "cf.cff")):
                cx.set(k, tag, "arithmetic")
    cc = cx.find("cf.cash_closing")
    if cc is None and nc is not None:
        cc = next((i for i in range(nc + 1, cx.n) if nc in [k for k, _ in cx.members(i)]), None)
        if cc is not None:
            cx.set(cc, "cf.cash_closing", "arithmetic")
    if cc is not None:
        for k, _ in cx.members(cc):
            if k == nc:
                continue
            if re.search(r"beginning|opening|start", cx.canon[k]):
                cx.set(k, "cf.cash_opening", "arithmetic")
            elif re.search(r"exchange|translation|foreign", cx.canon[k]):
                cx.set(k, "cf.fx_effect_cash", "arithmetic")
    cfo = cx.find("cf.cfo")
    if cfo is not None:
        ms = cx.members(cfo)
        sums = [k for k, _ in ms if cx.members(k)]
        if len(ms) >= 2 and len(sums) == 1 and not re.match(r"^operating profit before", cx.canon[sums[0]]):
            cx.set(sums[0], "cf.cash_generated_ops", "arithmetic")
            for k, _ in ms:
                if k != sums[0] and TAX_RE.search(cx.rows[k]["label"]):
                    cx.set(k, "cf.taxes_paid", "arithmetic")
    cg = cx.find("cf.cash_generated_ops")
    if cg is not None:
        for k, _ in cx.members(cg):
            if cx.members(k) and cx.tag[k] is None and \
                    re.search(r"profit before|before working capital|before change", cx.canon[k]):
                cx.set(k, "cf.op_profit_before_wc", "arithmetic")
    # the first line of the operating section is the starting profit
    first = next((i for i in range(cx.n) if cx.valued[i]), None)
    if first is not None and cx.section[first] == "op_adj" and re.search(r"profit|loss|income", cx.canon[first]):
        tag = "cf.start_pbt" if re.search(r"before (income )?tax|before taxation", cx.canon[first]) else "cf.start_pat"
        cx.set(first, tag, "position")


def _family(cx):
    """
    Totals from their parts and parts from their totals, using the footing groups:
    a sum whose tagged members share one parent concept is that parent; the members of a tagged
    total belong under it (and take the child concept their label resembles).
    """
    cs = cx.cs
    for _ in range(3):
        changed = False
        for i in range(cx.n):
            ms = cx.members(i)
            if not cx.valued[i] or len(ms) < 2 or any(s != 1 for _, s in ms):
                continue
            if cx.tag[i] is None:
                tags = [cx.tag[m] for m, _ in ms if cx.tag[m]]
                if len(tags) >= 2 and len(tags) * 2 >= len(ms):
                    chains = [[t] + cs.ancestors(t) for t in tags]
                    common = [a for a in chains[0][1:] if all(a in ch[1:] for ch in chains)]
                    if common and common[0] not in cx.tag and common[0] in _allowed(cx, i):
                        changed |= cx.set(i, common[0], "arithmetic")
            p = cx.tag[i]
            if p and cs.children.get(p):
                kids = cs.descendants(p)
                for m, _ in ms:
                    if cx.tag[m] is None:
                        cx.parent[m] = cx.parent[m] or p
                        best = _best_child(cx, m, kids & _allowed(cx, m), 0.5)
                        if best:
                            changed |= cx.set(m, best, "arithmetic")
        if not changed:
            break


def _best_child(cx, i, ids, threshold):
    if not ids or not cx.canon[i]:
        return None
    bs = cx.kind == "bs"
    scored = sorted(((max(similarity(cx.canon[i], c, bs) for c in cx.cs.seed_canon.get(k, [""])), k) for k in ids),
                    reverse=True)
    if not scored or scored[0][0] < threshold:
        return None
    if len(scored) > 1 and scored[1][0] >= scored[0][0] - 1e-9:
        return None  # a tie: no evidence for either
    return scored[0][1] if scored[0][1] not in cx.tag else None


# ── 3. Section and position ───────────────────────────────────────────────────
def _position_pass(cx):
    cs = cx.cs
    if cx.kind == "pl":
        for i in range(cx.n):
            sec = cx.section[i] or ""
            if not cx.valued[i] or cx.tag[i] or not sec.startswith("eps"):
                continue
            c, lab = cx.canon[i], cx.rows[i]["label"]
            if re.search(r"before exceptional", c):
                continue  # EPS before exceptional items: no concept
            m = re.match(r"^(basic|diluted)\b", c) or re.search(r"\b(basic|diluted)\b", c)
            if not m:
                continue
            if "basic" in c and "diluted" in c:
                which = "basic"
            else:
                which = m.group(1)
            var = sec[4:] if sec.startswith("eps_") else None
            if DISC_RE.search(lab) and re.search(r"\bcontinuing\b", lab, re.I) and not re.search(r"from continuing", c):
                var = None
            elif DISC_RE.search(lab):
                var = "discontinued"
            elif re.search(r"continuing", lab, re.I):
                var = "continuing"
            cx.set(i, f"pl.eps_{which}" + (f"_{var}" if var else ""), "position")
    if cx.kind == "bs":
        # a bare "Total" / "Subtotal" that adds up its section from the top
        roots = {"nca": "bs.nc_assets_total", "ca": "bs.c_assets_total", "ncl": "bs.nc_liabilities_total",
                 "cl": "bs.c_liabilities_total"}
        for i in range(cx.n):
            sec = cx.section[i]
            if cx.tag[i] or sec not in roots or not re.match(r"^(sub ?)?total$|^subtotal$", cx.canon[i] or "subtotal"):
                continue
            first = next((k for k in range(cx.n) if cx.valued[k] and cx.section[k] == sec), None)
            if first is not None and first in [m for m, _ in cx.members(i)]:
                cx.set(i, roots[sec], "position")
    # a closer resemblance to a concept allowed in the row's section
    for i in range(cx.n):
        if not cx.valued[i] or cx.tag[i]:
            continue
        allowed = _allowed(cx, i)
        if cx.parent[i]:
            allowed = allowed & cs.descendants(cx.parent[i]) or allowed
        best = _best_child(cx, i, allowed, 0.67)
        if best:
            cx.set(i, best, "position")
        if cx.tag[i] is None and cx.parent[i] is None:
            cx.parent[i] = _section_parent(cx, i)


def _section_parent(cx, i):
    sec = cx.section[i] or ""
    return {"income": "pl.total_income", "expenses": "pl.total_expenses", "tax": "pl.tax_total",
            "oci": "pl.oci_total", "nca": "bs.nc_assets_total", "ca": "bs.c_assets_total", "eq": "bs.equity_total",
            "ncl": "bs.nc_liabilities_total", "cl": "bs.c_liabilities_total",
            "op_adj": "cf.op_profit_before_wc", "op_wc": "cf.cash_generated_ops", "op_tail": "cf.cfo",
            "inv": "cf.cfi", "fin": "cf.cff"}.get(sec)


# ── One tag, one row ──────────────────────────────────────────────────────────
def _resolve(cx):
    claims = {}
    for i in range(cx.n):
        if cx.tag[i]:
            claims.setdefault(cx.tag[i], []).append(i)
    for tag, idx in claims.items():
        if len(idx) < 2:
            continue
        # stronger evidence first; on a tie, the row whose section allows the tag, then the first row
        keep = max(idx, key=lambda i: (RANK[cx.how[i]], tag in _allowed(cx, i), -i))
        for i in idx:
            if i != keep:
                cx.parent[i] = cx.parent[i] or cx.cs.by_id[tag]["parent"]
                cx.tag[i], cx.how[i] = None, None


def _conflicts(cx):
    """{tag: [(row, how)]} for tags that 2+ rows claim."""
    seen = {}
    for i, t in enumerate(cx.tag):
        if t:
            seen.setdefault(t, []).append((i, cx.how[i]))
    return {t: v for t, v in seen.items() if len(v) > 1}


# ── Entry points ──────────────────────────────────────────────────────────────
def tag_statement(parsed, kind, synonyms=None, resolve=True, conflicts=None):
    """
    [{"tag", "how", "parent", "section"}] for each row of parsed["rows"] (see the module docstring).
    resolve=False keeps two rows with one tag. conflicts: a list that receives, for measuring, the
    tags 2+ rows claimed before they were settled: [{"tag", "rows": [[row index, how], ...]}].
    """
    if not parsed or not parsed.get("rows"):
        return []
    cx = _Ctx(parsed, kind, synonyms)
    sections = {"pl": _pl_sections, "bs": _bs_sections, "cf": _cf_sections}.get(kind)
    if sections:
        sections(cx)
    _label_pass(cx)
    if sections:
        sections(cx)  # a row the labels named can move a section boundary ("Total income")
    if kind == "pl":
        _pl_chain(cx)
        _owner_splits(cx)
    if kind == "cf":
        _cf_roles(cx)
    _family(cx)
    _position_pass(cx)
    _family(cx)
    if conflicts is not None:
        conflicts.extend({"tag": t, "rows": [[i, "arithmetic" if h == "chain" else h] for i, h in v]}
                         for t, v in _conflicts(cx).items())
    if resolve:
        _resolve(cx)
    out = [{"tag": cx.tag[i], "how": cx.how[i] if cx.tag[i] else None, "parent": cx.parent[i] if not cx.tag[i] else
            cx.cs.by_id[cx.tag[i]]["parent"], "section": cx.section[i]} for i in range(cx.n)]
    for o in out:
        if o["how"] == "chain":
            o["how"] = "arithmetic"
    return out


def tag_rows(parsed, kind, synonyms=None):
    """[(tag or None, how or None)] per row of parsed["rows"]; how is synonym / arithmetic / position."""
    return [(o["tag"], o["how"]) for o in tag_statement(parsed, kind, synonyms)]


# ── 4. The tag queue ──────────────────────────────────────────────────────────
def queue_entries(parsed, kind, tags=None, company=None, fy=None, scope="consolidated"):
    """
    One entry per untagged row with values: label, neighbours, values by year, company, FY, page.
    tags: tag_rows() or tag_statement() output (computed when missing). Junk rows are left out.
    """
    if tags is None:
        tags = tag_statement(parsed, kind)
    rows, years = parsed.get("rows") or [], parsed.get("years") or []
    pages = parsed.get("pages") or [p[0] + 1 if isinstance(p, (list, tuple)) else p for p in parsed.get("_pages") or []]
    out = []
    for i, (r, t) in enumerate(zip(rows, tags)):
        tag = t["tag"] if isinstance(t, dict) else t[0]
        if tag or r.get("is_header") or not any(v is not None for v in r["values"]) or r.get("junk"):
            continue
        if canon(r["label"]) in ("", "subtotal", "sub total", "total"):
            continue  # an unlabelled figure: nothing to resolve by its label
        prev = next((rows[k]["label"] for k in range(i - 1, -1, -1) if rows[k]["label"].strip()), None)
        nxt = next((rows[k]["label"] for k in range(i + 1, len(rows)) if rows[k]["label"].strip()), None)
        head = next((rows[k]["label"] for k in range(i - 1, -1, -1) if rows[k].get("is_header")), None)
        out.append({"company": company, "fy": fy, "scope": scope, "statement": kind, "pages": pages,
                    "label": r["label"], "norm": canon(r["label"]),
                    "parent": t.get("parent") if isinstance(t, dict) else None,
                    "section": t.get("section") if isinstance(t, dict) else None,
                    "heading": head, "prev": prev, "next": nxt, "unit": parsed.get("unit"),
                    "values": {str(y): v for y, v in zip(years, r["values"]) if v is not None}})
    return out


QUEUE_KEYS = {
    "s": "statement (pl / bs / cf)",
    "l": "the label as printed (its most common form)",
    "n": "rows with this normalised label",
    "c": "companies with it",
    "co": "up to 3 of those companies",
    "p": "most common likely parent concept, or null",
    "ex": "2 examples, from different companies: [company, FY, first PDF page, previous label, next label, "
          "own-year value]",
    "singles": "labels found at one company only, by company: {company: [[statement, label, rows, likely parent "
               "without the statement prefix, FY, first PDF page], ...]} (the neighbours are on that page)",
}


def _short(s, n=32):
    return s if s is None or len(s) <= n else s[:n - 1] + "…"


def write_queue(entries, path=QUEUE_FILE, **meta):
    """
    Group queue entries by (statement, normalised label), most companies first, and write them compactly
    (one entry per line, short keys explained in the file's "keys"), so the file stays small in git.
    Returns the document.
    """
    groups = {}
    for e in entries:
        g = groups.setdefault((e["statement"], e["norm"]), {"labels": {}, "n": 0, "companies": [],
                                                             "parents": {}, "examples": []})
        g["n"] += 1
        g["labels"][e["label"]] = g["labels"].get(e["label"], 0) + 1
        if e["company"] not in g["companies"]:
            g["companies"].append(e["company"])
        if e.get("parent"):
            g["parents"][e["parent"]] = g["parents"].get(e["parent"], 0) + 1
        if len(g["examples"]) < 2 and not any(x[0] == e["company"] for x in g["examples"]):
            own = e["values"].get(str(e["fy"])) if e["fy"] is not None else None
            if own is None and e["values"]:
                own = next(iter(e["values"].values()))
            g["examples"].append([e["company"], e["fy"], (e.get("pages") or [None])[0],
                                  _short(e.get("prev")), _short(e.get("next")), own])
    items, singles = [], {}
    for (stmt, _), g in sorted(groups.items(), key=lambda kv: (-len(kv[1]["companies"]), -kv[1]["n"], kv[0])):
        cos = [c for c in g["companies"] if c]
        label = _short(max(g["labels"], key=g["labels"].get), 80)
        parent = max(g["parents"], key=g["parents"].get) if g["parents"] else None
        if len(cos) >= 2:
            items.append({"s": stmt, "l": label, "n": g["n"], "c": len(cos), "co": sorted(cos)[:3],
                          "p": parent, "ex": g["examples"][:2]})
        else:
            co, fy, page = (g["examples"][0] if g["examples"] else [None, None, None])[:3]
            short_parent = parent.split(".", 1)[1] if parent and parent.startswith(stmt + ".") else parent
            singles.setdefault(co or "", []).append([stmt, label, g["n"], short_parent, fy, page])
    doc = {"format": "finxl-tag-queue/2", "written_at": time.strftime("%Y-%m-%d %H:%M"),
           "note": "Untagged rows from tagging.py, one entry per normalised label. Resolve outside the runtime; "
                   "answers go to synonyms_pending.json with source 'claude-code' (PARSER_PLAN 2.3-2.4).",
           **meta, "rows": len(entries), "labels": len(items) + sum(len(v) for v in singles.values()),
           "keys": QUEUE_KEYS}
    head = json.dumps(doc, ensure_ascii=False)[:-1]
    line = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + ',\n"entries": [\n' + ",\n".join(line(x) for x in items) + "\n],\n")
        f.write('"singles": {\n' + ",\n".join(f"{line(co)}:{line(v)}" for co, v in sorted(singles.items()))
                + "\n}}\n")
    doc["entries"], doc["singles"] = items, singles
    return doc
