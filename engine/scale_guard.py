"""
scale_guard.py: catch statements read in the wrong unit (PARSER_PLAN 1.6).

A report whose unit isn't printed where the parser looks (or is printed in a form it can't read)
defaults to ₹ crore, so a ₹ lakh report comes out 100× too big (DIXON FY2024, CERA FY2018) and a
₹ million report 10× too big (KAYNES). Each report's unit is checked against two kinds of evidence:

- reference revenue (screener.in, from the company page the run already fetched), per year
- the neighbouring reports: the same year printed in the next or previous report, whose unit is known

A unit "fits" a year when the report's revenue in that unit is within 2% of the evidence.
- The printed (or default) unit fits any evidence: keep it.
- Otherwise, if exactly one other unit fits, and it fits at least 2 pieces of evidence, switch to it
  (for every statement of that report that had the same unit) and log it.
- Otherwise, if the revenue is off the reference by more than a factor of 2 in every year it can be
  checked, the report is "unit unclear": its statements are marked red and claim no confirmed figures.
Per-share rows keep their exemption (finxl.merge_years never scales them).
"""

import re

UNITS = ("crore", "million", "lakh", "thousand", "rupees")
FIT = 0.02           # within 2% of a reference
NEIGHBOUR_FIT = 0.005  # two printings of the same year by the same company must agree closely
REVENUE_RE = re.compile(r"^(total\s+)?(net\s+)?(revenue|income)\s+from\s+(operations|sale\s+of\s+(goods|products))"
                        r"|^(net\s+)?(sales|revenue)(\s+\(net\))?$|^revenue\s+from\s+contracts?\s+with\s+customers", re.I)


def screener_revenue(html):
    """{year: revenue in ₹ crore} from a screener.in company page, or {} if unreadable."""
    if not html:
        return {}
    try:
        import accuracy_check
        return accuracy_check.screener_metrics(html).get("Revenue", {}) or {}
    except Exception:
        return {}


def revenue_values(parsed):
    """{year: [raw values of revenue-like rows]} for one parsed P&L."""
    out = {}
    for r in parsed.get("rows", []):
        if r.get("is_header") or not REVENUE_RE.search(r["label"].strip(" :")):
            continue
        for ci, y in enumerate(parsed.get("years") or []):
            v = r["values"][ci] if ci < len(r["values"]) else None
            if v is not None and v > 0:
                out.setdefault(y, []).append(v)
    return out


def _close(a, b, tol):
    return b > 0 and abs(a / b - 1) <= tol


def check(per_key, scope, refs, to_crore, log=lambda *a: None):
    """
    Adjust parsed["unit"] in place for reports of `scope` read in the wrong unit, and mark the
    ones whose unit can't be settled. Returns {fy: (old unit, new unit or None if unclear, evidence)}.
    """
    pl = per_key.get((scope, "pl")) or {}
    rev = {fy: revenue_values(p) for fy, p in pl.items()}

    def ref_hits(fy, unit):
        f = to_crore[unit]
        return [y for y, vs in rev[fy].items() if refs.get(y) and any(_close(v * f, refs[y], FIT) for v in vs)]

    def checkable(fy):
        return [y for y in rev[fy] if refs.get(y)]

    def far_off(fy, unit):
        """Revenue outside 0.5–2× the reference in every year that can be checked."""
        f, ys = to_crore[unit], checkable(fy)
        return bool(ys) and all(not any(0.5 <= v * f / refs[y] <= 2 for v in rev[fy][y]) for y in ys)

    def neighbour_hits(fy, unit, known):
        f, hits = to_crore[unit], []
        for nfy in (fy - 1, fy + 1):
            if nfy not in known or nfy not in rev:
                continue
            nf = to_crore[known[nfy]]
            for y, vs in rev[fy].items():
                if any(_close(v * f, w * nf, NEIGHBOUR_FIT) for v in vs for w in rev[nfy].get(y, [])):
                    hits.append(f"FY{nfy} report, {y}")
        return hits

    cur = {fy: (p.get("unit") if p.get("unit") in to_crore else None) for fy, p in pl.items()}
    # trusted: the unit fits a reference, or it is printed and nothing contradicts it
    known = {fy: u for fy, u in cur.items() if ref_hits(fy, u) or (u and not far_off(fy, u))}
    changes, pending = {}, [fy for fy in pl if fy not in known]
    progress = True
    while pending and progress:
        progress = False
        for fy in list(pending):
            # a neighbour agreeing on some revenue-like row can't overrule the reference: a report far
            # off Screener at its stated unit is usually the wrong statement (e.g. standalone picked as consolidated)
            if not far_off(fy, cur[fy]) and neighbour_hits(fy, cur[fy], known):
                known[fy] = cur[fy]  # agrees with a trusted neighbour as printed
            else:
                fits = {u: ref_hits(fy, u) + neighbour_hits(fy, u, known) for u in UNITS}
                fits = {u: ev for u, ev in fits.items() if ev and not far_off(fy, u)}
                if len(fits) == 1 and len(next(iter(fits.values()))) >= 2:
                    u, ev = next(iter(fits.items()))
                    known[fy] = u
                    if u != cur[fy]:
                        changes[fy] = (cur[fy], u, ev)
                else:
                    continue
            pending.remove(fy)
            progress = True
    for fy in pending:
        if far_off(fy, cur[fy]):
            changes[fy] = (cur[fy], None, [f"revenue vs Screener {y}" for y in checkable(fy)])

    for fy, (old, new, ev) in sorted(changes.items()):
        for (sc, kind), by_fy in per_key.items():
            p = by_fy.get(fy)
            if sc != scope or not p:
                continue
            if new is None:
                p["unit_unclear"] = True
                if p.get("quality"):
                    p["quality"]["unit_unclear"] = True
                    p["quality"]["confirmed"] = 0  # a figure in an unknown unit is not confirmed
            elif (p.get("unit") if p.get("unit") in to_crore else None) == old:
                p["unit"] = new
                p["unit_corrected"] = f"{old or 'not printed'} → {new}"
        if new is None:
            log(f"  FY{fy} {scope}: unit unclear (revenue is off Screener by more than 2× at the stated unit, "
                f"and no single unit fits: a wrong unit, or the wrong statement picked); figures marked red")
        else:
            log(f"  FY{fy} {scope}: unit corrected from {old or 'not printed (₹ crore assumed)'} to {new} "
                f"(revenue matches: {', '.join(map(str, ev))})")
    return changes
