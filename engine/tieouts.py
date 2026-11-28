"""
tieouts.py: make each number prove itself (PARSER_PLAN Phase 3).

After finxl.merge_years, every figure of the merged workbook gets a status:

    green  proved: a total it belongs to adds up in its report (quality.py footing),
           a tie-out between two statements holds, or two reports print the same figure
    amber  only one source: nothing checks it (or two reports differ: a restatement)
    red    a conflict: a total that doesn't add up, a tie-out that fails, an EPS figure
           far off profit ÷ shares, or a report whose unit is unclear (scale_guard)

Tie-outs between statements, per scope and year:
    P&L profit        = the cash flow's starting profit (when the CF starts from PBT or PAT)
    CF closing cash   = BS cash and cash equivalents (also allowing for other bank balances,
                        bank overdrafts and the CF's own reconciliation lines below the closing figure)
    BS total assets   = BS total equity and liabilities

A failing tie-out is only a conflict when both figures come from the same annual report:
across reports, a difference can be a restatement.

Rows are found by meaning. Until row tags (engine/tagging.py, agent D) are merged into the
merged rows, find_row() falls back to label patterns; a row carrying row["tag"] (a concept
id from concepts.json) is preferred whenever one is present.

Writes into each merged row (year maps, like "values"):
    row["proof"]     {year: "green" | "amber" | "red"}
    row["proof_why"] {year: short reason}
and per source (report × statement) into source["quality"]:
    proof_green, proof_amber, proof_red: merged cells whose figure came from that report
    tieouts_ok, tieouts_conflict:        tie-outs checked on that report's figures
"""

import re

import ar_extract
import finxl

GREEN, AMBER, RED = "green", "amber", "red"
RANK = {AMBER: 0, GREEN: 1, RED: 2}


RESTATED_TOL = 0.011  # ₹ crore: two reports' figures for one year differ by more than this = a restatement


def reports_agree(own, newest):
    """The one rule for "two reports agree" here and for the restated marker (api/serialize.py)."""
    return abs(own - newest) <= RESTATED_TOL


def close(a, b):
    """Two printings of one figure: equal to the printed rounding (₹ crore, 2 decimals)."""
    return a is not None and b is not None and abs(a - b) <= max(0.011, 1e-4 * max(abs(a), abs(b)))


# ── Finding rows (tags first, label patterns until tags are merged) ───────────
_PREFIX = r"^(?:(?:[ivx]{1,4}|[a-h]) )?"  # "(i) Cash and cash equivalents", "b Other bank balances"
PATTERNS = {
    "pl.pbt": _PREFIX + r"(net )?(profit|profit loss|loss profit|loss) before (tax|taxation|income tax)$",
    "pl.pat": None,  # finxl.pick_row("Net profit")
    "bs.cash": _PREFIX + r"cash cash equivalents$|" + _PREFIX + r"cash bank balances$",
    "bs.other_bank_balances": _PREFIX + r"(other )?bank balances( other than .*)?$",
    "bs.assets_total": None,  # finxl.pick_row("Total assets")
    "bs.equity_liabilities_total": r"^total (equity liabilities|liabilities equity|equity liability)$",
    "cf.cash_closing": r"^(closing )?cash cash equivalents.*\b(end|close|closing)\b|^closing cash cash equivalents"
                       r"|^cash cash equivalents as at (march|year end|end)",
}
PROFIT_RX = re.compile(r"^(net )?(profit|loss|profit loss|loss profit)\b")
OPENING_RX = re.compile(r"beginning|opening|start")
OVERDRAFT_RX = re.compile(r"overdraft|cash credit")
DISCONTINUED_RX = re.compile(r"discontinu")
EXPLAINS_CASH_GAP_RX = re.compile(r"held (for )?sale|disposal group|^(other )?current investments")  # norm_label drops "for"


def _rownum(rows):
    return [(finxl.norm_label(r["label"]), i, r["values"]) for i, r in enumerate(rows)]


def find_row(rows, concept, y, rownum=None):
    """Index of the row holding `concept` for year y (with a value), or None."""
    for i, r in enumerate(rows):
        if r.get("tag") == concept and not r.get("is_header") and r["values"].get(y) is not None:
            return i
    rownum = rownum or _rownum(rows)
    if concept == "pl.pat":
        hit = finxl.pick_row("Net profit", rownum, y)
        return hit[1] if hit else None
    if concept == "bs.assets_total":
        hit = finxl.pick_row("Total assets", rownum, y)
        return hit[1] if hit else None
    rx = PATTERNS.get(concept)
    if not rx:
        return None
    for nl, i, vals in rownum:
        if vals.get(y) is None or rows[i].get("is_header") or not re.search(rx, nl):
            continue
        if concept == "cf.cash_closing" and OPENING_RX.search(nl):
            continue
        return i
    return None


def cf_start(rows, y):
    """The cash flow's starting profit: the first figure of the statement, when it is a profit line."""
    seen = 0
    for i, r in enumerate(rows):
        if r.get("is_header") or r["values"].get(y) is None:
            continue
        nl = finxl.norm_label(r["label"])
        if r.get("tag") in ("cf.start_pbt", "cf.start_pat") or (PROFIT_RX.search(nl) and "per share" not in nl):
            return i
        seen += 1
        if seen >= 2:  # the first figure or two (a "Cash flow from operating activities" line with a value)
            return None
    return None


# ── Tie-outs ──────────────────────────────────────────────────────────────────
def _same_report(*cells):
    srcs = {rows[i].get("src", {}).get(y) for rows, i, y in cells}
    return len(srcs) == 1 and None not in srcs


def tie_profit(pl, cf, y):
    """P&L profit = CF starting profit. Returns (result, cells, note) or None if not checkable."""
    ci = cf_start(cf, y)
    if ci is None:
        return None
    v = cf[ci]["values"][y]
    nl = finxl.norm_label(cf[ci]["label"])
    rn = _rownum(pl)
    profits = [i for (l, i, vals) in rn if vals.get(y) is not None and not pl[i].get("is_header")
               and (PROFIT_RX.search(l) or (pl[i].get("tag") or "").startswith(("pl.pbt", "pl.pat")))
               and "per share" not in l]
    for i in profits:
        if close(pl[i]["values"][y], v):
            return "ok", [(pl, i, y), (cf, ci, y)], f"equals the P&L's {pl[i]['label']!r}"
    # continuing + discontinued operations
    disc = [i for i in profits if DISCONTINUED_RX.search(rn[i][0])]
    for i in profits:
        for j in disc:
            if i != j and close(pl[i]["values"][y] + pl[j]["values"][y], v):
                return "ok", [(pl, i, y), (pl, j, y), (cf, ci, y)], \
                    f"equals the P&L's {pl[i]['label']!r} + {pl[j]['label']!r}"
    # a conflict only when the CF clearly starts from PBT / PAT and the P&L line is there, in the same report
    want = "pl.pbt" if re.search(r"before tax", nl) else ("pl.pat" if re.search(r"\b(year|period|after tax)\b", nl)
                                                         and "before" not in nl else None)
    pi = find_row(pl, want, y, rn) if want else None
    if pi is None or not _same_report((pl, pi, y), (cf, ci, y)):
        return None
    if disc:  # the CF may start from total PBT while the P&L shows discontinued operations only net of tax
        return None
    if close(abs(pl[pi]["values"][y]), abs(v)):  # "Loss before tax" printed unsigned on one side: can't tell
        return None
    return "conflict", [(pl, pi, y), (cf, ci, y)], \
        f"P&L {pl[pi]['label']!r} {pl[pi]['values'][y]:,.2f} ≠ cash flow {cf[ci]['label']!r} {v:,.2f}"


def tie_cash(bs, cf, y):
    """CF closing cash = BS cash and cash equivalents (± other bank balances, overdrafts, CF reconciliation)."""
    ci = find_row(cf, "cf.cash_closing", y)
    bi = find_row(bs, "bs.cash", y)
    if ci is None or bi is None:
        return None
    c, b = cf[ci]["values"][y], bs[bi]["values"][y]
    cells = [(bs, bi, y), (cf, ci, y)]
    if close(c, b):
        return "ok", cells, "equals the balance sheet's cash and cash equivalents"
    oi = find_row(bs, "bs.other_bank_balances", y)
    if oi is not None and close(c, b + bs[oi]["values"][y]):
        return "ok", cells + [(bs, oi, y)], "equals the balance sheet's cash plus other bank balances"
    # the CF's own reconciliation below the closing figure: "Cash and cash equivalents as per balance sheet",
    # "Less: bank overdraft", ... Closing cash is proved only when it equals BS cash less an identified
    # overdraft line; a reconciliation line equal to BS cash proves that line and BS cash, not closing cash.
    tail = [j for j in range(ci + 1, min(len(cf), ci + 16)) if cf[j]["values"].get(y) is not None]
    for j in tail:
        w = cf[j]["values"][y]
        if OVERDRAFT_RX.search(finxl.norm_label(cf[j]["label"])) and (close(c, b - abs(w)) or close(c, b + w)):
            return "ok", cells + [(cf, j, y)], f"equals the balance sheet's cash less {cf[j]['label']!r}"
    for j in tail:
        if close(cf[j]["values"][y], b):
            return "ok", [(bs, bi, y), (cf, j, y)],                 f"the balance sheet's cash appears in the cash flow's reconciliation ({cf[j]['label']!r})"
    if not _same_report((bs, bi, y), (cf, ci, y)):
        return None
    extra = bs[oi]["values"][y] if oi is not None else 0.0
    if c < b:  # an overdraft netted in the cash flow but not printed on its face: can't tell
        return None
    if c > b + max(extra, 0) and not close(c, b + max(extra, 0)):
        # cash held for sale, or current investments counted as cash equivalents: a known difference
        gaps = {c - b, c - b - max(extra, 0)}
        for rows, nl, w in [(bs, finxl.norm_label(r["label"]), r["values"].get(y)) for r in bs] +                            [(cf, finxl.norm_label(cf[j]["label"]), cf[j]["values"][y]) for j in tail]:
            if w is not None and EXPLAINS_CASH_GAP_RX.search(nl) and any(close(abs(w), g) for g in gaps):
                return None
        return "conflict", cells, f"cash flow closing cash {c:,.2f} ≠ balance sheet cash {b:,.2f}"
    return None


ASSETS_TOTAL_RX = re.compile(r"^total assets( [a-z]{1,5})?$|^total application funds$")


def tie_balance(bs, y):
    """BS total assets = total equity and liabilities. Returns a list of results (or None)."""
    rn = _rownum(bs)
    ai = find_row(bs, "bs.assets_total", y, rn)
    ei = find_row(bs, "bs.equity_liabilities_total", y, rn)
    if ai is None or ei is None or ai == ei:
        return None
    a, e = bs[ai]["values"][y], bs[ei]["values"][y]
    cells = [(bs, ai, y), (bs, ei, y)]
    if close(a, e):
        return "ok", cells, "total assets = total equity and liabilities"
    # a second "Total assets" line that does tie: the first one is the odd one (a misread or a misplaced row)
    other = next((i for nl, i, vals in rn if i != ai and vals.get(y) is not None and not bs[i].get("is_header")
                  and (ASSETS_TOTAL_RX.search(nl) or bs[i].get("tag") == "bs.assets_total")
                  and close(vals[y], e)), None)
    out = []
    if other is not None:
        out.append(("ok", [(bs, other, y), (bs, ei, y)], "total assets = total equity and liabilities"))
        if _same_report((bs, ai, y), (bs, ei, y)):
            out.append(("conflict", [(bs, ai, y)], f"a second 'Total assets' line {a:,.2f} ≠ total equity and "
                                                   f"liabilities {e:,.2f} (the other one ties)"))
        return out
    if not _same_report(*cells):
        return None
    return "conflict", cells, f"total assets {a:,.2f} ≠ total equity and liabilities {e:,.2f}"


STMT_OF = {"profit": "cf", "cash": "cf", "balance": "bs"}  # the statement a tie-out is counted under


def tieouts(merged, scope, years):
    """[(name, year, result, cells, note)] for one scope."""
    pl, bs, cf = (merged.get((scope, k)) for k in ("pl", "bs", "cf"))
    out = []
    for y in years:
        checks = []
        if pl and cf:
            checks.append(("profit", tie_profit(pl, cf, y)))
        if bs and cf:
            checks.append(("cash", tie_cash(bs, cf, y)))
        if bs:
            checks.append(("balance", tie_balance(bs, y)))
        for name, res in checks:
            for one in (res if isinstance(res, list) else [res] if res else []):
                out.append((name, y) + tuple(one))
    return out


# ── Cell status ───────────────────────────────────────────────────────────────
def _set(row, y, status, why):
    p, w = row.setdefault("proof", {}), row.setdefault("proof_why", {})
    if y not in p or RANK[status] > RANK[p[y]]:
        p[y], w[y] = status, why
    elif status == p[y] and why not in w[y]:
        w[y] = f"{w[y]}; {why}"


def two_reports(row, y):
    """'agree' / 'restated' / None: the year's own report against the newest report showing it."""
    own, newest = row.get("own", {}).get(y), row.get("newest", {}).get(y)
    nsrc = row.get("newest_src", {}).get(y)
    if own is None or newest is None or nsrc is None or nsrc == y:
        return None
    return "agree" if reports_agree(own, newest) else "restated"


def apply(merged, per_key=None, sources=None, scopes=None):
    """Set row["proof"] / row["proof_why"] on every figure, and the counts on `sources`. Returns the tie-outs."""
    per_key = per_key or {}
    scopes = scopes or sorted({s for s, _ in merged})
    all_ties = []
    for (scope, kind), rows in merged.items():
        reports = per_key.get((scope, kind), {})
        for r in rows:
            r["proof"], r["proof_why"] = {}, {}
            if r.get("is_header"):
                continue
            for y, v in r["values"].items():
                if v is None:
                    continue
                src = r.get("src", {}).get(y)
                st = r.get("status", {}).get(y)
                _set(r, y, AMBER, "one source")
                if st == "ok":
                    _set(r, y, GREEN, f"part of a total that adds up (FY{src} report)")
                tr = two_reports(r, y)
                if tr == "agree":
                    _set(r, y, GREEN, f"FY{y} and FY{r['newest_src'][y]} reports agree")
                elif tr == "restated" and r["proof"][y] == AMBER:
                    r["proof_why"][y] = (f"restated: FY{y} report {r['own'][y]:,.2f}, "
                                         f"FY{r['newest_src'][y]} report {r['newest'][y]:,.2f}")
                if st == "fail":
                    _set(r, y, RED, f"a total that doesn't add up (FY{src} report)")
                if (r.get("eps_flag") or {}).get(y):
                    _set(r, y, RED, "EPS far off profit ÷ shares")
                if src is not None and (reports.get(src) or {}).get("unit_unclear"):
                    _set(r, y, RED, f"unit unclear in the FY{src} report")
    years = sorted({y for rows in merged.values() for r in rows for y in r["values"]})
    for scope in scopes:
        for name, y, res, cells, note in tieouts(merged, scope, years):
            home = merged.get((scope, STMT_OF[name]))
            src = next((rows[i].get("src", {}).get(yy) for rows, i, yy in cells if rows is home), None)
            all_ties.append({"scope": scope, "check": name, "year": y, "result": res, "note": note, "src": src})
            for rows, i, yy in cells:
                if res == "ok":
                    _set(rows[i], yy, GREEN, f"tie-out: {note}")
                else:
                    _set(rows[i], yy, RED, f"tie-out conflict: {note}")
    if sources is not None:
        _count(merged, sources, all_ties)
    return all_ties


def _count(merged, sources, ties):
    by = {}
    for s in sources:
        if s.get("quality") is not None:
            by[(s["fy"], s["scope"], s["statement"])] = s["quality"]
            for k in ("proof_green", "proof_amber", "proof_red", "tieouts_ok", "tieouts_conflict"):
                s["quality"][k] = 0
    for (scope, kind), rows in merged.items():
        for r in rows:
            for y, st in (r.get("proof") or {}).items():
                q = by.get((r.get("src", {}).get(y), scope, ar_extract.KINDS[kind]))
                if q is not None:
                    q[f"proof_{st}"] += 1
    for t in ties:
        q = by.get((t["src"], t["scope"], ar_extract.KINDS[STMT_OF[t["check"]]]))
        if q is not None:
            q["tieouts_ok" if t["result"] == "ok" else "tieouts_conflict"] += 1


# ── Scores (for the LEAD's scoreboard) ────────────────────────────────────────
def counts(merged, scope=None, years=None):
    """{"green", "amber", "red", "cells", "green_pct"} over the merged workbook (one cell per row and year)."""
    c = {GREEN: 0, AMBER: 0, RED: 0}
    for (sc, _), rows in merged.items():
        if scope and sc != scope:
            continue
        for r in rows:
            for y, st in (r.get("proof") or {}).items():
                if years is None or int(y) in years:
                    c[st] += 1
    n = sum(c.values())
    return {**c, "cells": n, "green_pct": round(100.0 * c[GREEN] / n, 1) if n else None}


def counts_from_sources(sources, scope=None, years=None):
    """Same counts from a run's sources (what scoreboard snapshots keep), e.g. for green_pct per set."""
    c = {GREEN: 0, AMBER: 0, RED: 0}
    for s in sources:
        q = s.get("quality") or {}
        if (scope and s.get("scope") != scope) or (years is not None and s.get("fy") not in years):
            continue
        for k in c:
            c[k] += q.get(f"proof_{k}", 0)
    n = sum(c.values())
    return {**c, "cells": n, "green_pct": round(100.0 * c[GREEN] / n, 1) if n else None}
