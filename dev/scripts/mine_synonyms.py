"""
mine_synonyms.py: the parser teaches itself which labels mean the same thing (PARSER_PLAN 2.2).

Every year is printed twice: in its own annual report, and as the comparative column of the
next year's report. When a row of report FY prints, for FY-1, the same value as a row of report
FY-1 prints for its own year, at a compatible position in the statement, the two rows are the
same line item. If their normalised labels differ, that pair is evidence of a synonym.

    python dev/scripts/mine_synonyms.py N50 REG N100       mine across sets (consolidated)
    python dev/scripts/mine_synonyms.py N50 --only INFY     a few companies

Reads cached PDFs only (it never downloads); run the scoreboard first. Each report's parse is
cached in dev/test_output/parsed/<TICKER>/<FY>.json, keyed by a hash of the engine code, so a
parser change re-parses automatically.

Output: engine/synonyms_pending.json, entries
    {statement, label_a, label_b, proposed_id, evidence_count, companies, example_companies,
     examples, seed_candidate, source: "mined"}
proposed_id: the concept (engine/concepts.json) whose seed labels match either label, if exactly one.
Pairs are dropped when they conflict (a label pairing with labels that propose different concepts)
or name opposite items ("purchase" vs "sale"). seed_candidate: evidence >= 3 across >= 2 companies.
Nothing here is used by the engine: entries reach engine/synonyms.json only after chat review (2.4).
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "engine"))
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "tests"))
import glob
import hashlib
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENGINE = os.path.join(ROOT, "engine")
PARSED = os.path.join(ROOT, "dev", "test_output", "parsed")
OUT = os.path.join(ENGINE, "synonyms_pending.json")
SCOPE = "consolidated"
KINDS = ("pl", "bs", "cf")
POS_TOL = 0.2  # rows must sit at about the same relative place in their statements


def engine_hash():
    h = hashlib.sha1()
    for p in sorted(glob.glob(os.path.join(ENGINE, "*.py"))):
        with open(p, "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:12]


def pdf_path(ticker, fy):
    import finxl
    return os.path.join(finxl.CACHE_DIR, ticker, "AnnualReports", f"Annual Report {fy}.pdf")


def parse(ticker, fy, code):
    """{kind: {"years", "unit", "rows": [{label, is_header, values}]}} for one report, cached."""
    cache = os.path.join(PARSED, ticker.replace("&", "_"), f"{fy}.json")
    if os.path.exists(cache):
        with open(cache, encoding="utf-8") as f:
            c = json.load(f)
        if c.get("code") == code:
            return c["statements"]
    pdf = pdf_path(ticker, fy)
    if not os.path.exists(pdf):
        return None
    import finxl
    try:
        res = finxl.extract_report(pdf, fy, [SCOPE])
    except Exception:
        return None
    out = {}
    for kind in KINDS:
        p = (res.get((SCOPE, kind)) or {}).get("parsed")
        if p:
            out[kind] = {"years": list(p.get("years") or []), "unit": p.get("unit"),
                         "rows": [{"label": r["label"], "is_header": bool(r["is_header"]), "values": r["values"]}
                                  for r in p["rows"]]}
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    with open(cache, "w", encoding="utf-8") as f:
        json.dump({"code": code, "ticker": ticker, "fy": fy, "statements": out}, f, ensure_ascii=False)
    return out


def column(stmt, year):
    """[(row index, relative position, label, value in ₹ crore)] for one year of one report."""
    import finxl
    if not stmt or year not in stmt["years"]:
        return []
    c = stmt["years"].index(year)
    factor = finxl.TO_CRORE.get(stmt.get("unit"), 1.0)
    rows, n, out, head = stmt["rows"], max(1, len(stmt["rows"]) - 1), [], ""
    for i, r in enumerate(rows):
        nl = finxl.norm_label(r["label"])
        if r["is_header"]:
            head = nl
            continue
        v = r["values"][c] if c < len(r["values"]) else None
        if v is None or not nl:
            continue
        f = 1.0 if finxl.is_per_share(nl, head) else factor
        out.append((i, i / n, r["label"], nl, v * f))
    return out


def same(a, b):
    return abs(a - b) <= max(0.011, abs(b) * 1e-4)


def pairs_for(ticker, years, code):
    """Evidence pairs [(kind, raw_a, norm_a, raw_b, norm_b)] for one company."""
    found = []
    parsed = {fy: parse(ticker, fy, code) for fy in years}
    for fy in sorted(parsed):
        newer, older = parsed.get(fy), parsed.get(fy - 1)
        if not newer or not older:
            continue
        for kind in KINDS:
            a_col, b_col = column(newer.get(kind), fy - 1), column(older.get(kind), fy - 1)
            for ia, pa, ra, na, va in a_col:
                if abs(va) < 1:
                    continue
                hits = [(ib, pb, rb, nb) for ib, pb, rb, nb, vb in b_col if same(va, vb) and abs(pa - pb) <= POS_TOL]
                if len(hits) != 1:
                    continue  # ambiguous (or no) partner: not evidence
                # the partner must also pick this row back
                ib, pb, rb, nb = hits[0]
                back = [ia2 for ia2, pa2, _, _, va2 in a_col if same(va2, va) and abs(pa2 - pb) <= POS_TOL]
                if len(back) == 1 and na != nb:
                    found.append((kind, ra, na, rb, nb))
    return found


def concept_index():
    import finxl
    with open(os.path.join(ENGINE, "concepts.json"), encoding="utf-8") as f:
        concepts = json.load(f)["concepts"]
    idx = {}
    for c in concepts:
        for lab in c["labels"] + [c["label"]]:
            idx.setdefault((c["statement"], finxl.norm_label(lab)), set()).add(c["id"])
    return idx


def main():
    args = sys.argv[1:]
    sets = [a.upper() for a in args if not a.startswith("--") and a.upper() in ("N50", "N100", "REG", "HOLDOUT", "GOLD")]
    if not sets or "HOLDOUT" in sets:
        sys.exit(__doc__ + "\n(HOLDOUT is never used for mining.)")
    import finxl
    import scoreboard
    only = {t.strip().upper() for t in args[args.index("--only") + 1].split(",")} if "--only" in args else None
    companies = {}
    for s in sets:
        for c in scoreboard.load_set(s):
            if not only or c["ticker"] in only:
                companies.setdefault(c["ticker"], c["years"])
    code = engine_hash()
    print(f"Mining {len(companies)} companies (engine {code}) ...", flush=True)
    evidence = {}
    for n, (t, (lo, hi)) in enumerate(sorted(companies.items()), 1):
        ps = pairs_for(t, range(lo, hi + 1), code)
        for kind, ra, na, rb, nb in ps:
            key = (kind,) + tuple(sorted((na, nb)))
            e = evidence.setdefault(key, {"count": 0, "companies": set(), "examples": []})
            e["count"] += 1
            e["companies"].add(t)
            if len(e["examples"]) < 3:
                e["examples"].append({"company": t, "a": ra, "b": rb})
        print(f"  [{n}/{len(companies)}] {t}: {len(ps)} pairs", flush=True)

    idx = concept_index()
    propose = lambda kind, nl: idx.get((kind, nl), set())
    # conflicts: a label whose partners propose different concepts
    partner_ids = {}
    for (kind, a, b) in evidence:
        ids = propose(kind, a) | propose(kind, b)
        for lab in (a, b):
            partner_ids.setdefault((kind, lab), set()).update(ids)
    entries, dropped = [], {"conflict": 0, "opposed": 0}
    for (kind, a, b), e in sorted(evidence.items(), key=lambda kv: -kv[1]["count"]):
        if finxl.opposed(a, b):
            dropped["opposed"] += 1
            continue
        ids = propose(kind, a) | propose(kind, b)
        if len(partner_ids[(kind, a)]) > 1 or len(partner_ids[(kind, b)]) > 1 or len(ids) > 1:
            dropped["conflict"] += 1
            continue
        entries.append({"statement": kind, "label_a": a, "label_b": b,
                        "proposed_id": next(iter(ids)) if ids else None,
                        "evidence_count": e["count"], "companies": len(e["companies"]),
                        "example_companies": sorted(e["companies"])[:5], "examples": e["examples"],
                        "seed_candidate": e["count"] >= 3 and len(e["companies"]) >= 2, "source": "mined"})
    # keep entries resolved by Claude Code earlier (source "claude-code")
    kept = []
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            kept = [x for x in json.load(f).get("entries", []) if x.get("source") != "mined"]
    doc = {"format": "finxl-synonyms-pending/1", "mined_at": time.strftime("%Y-%m-%d %H:%M"), "engine": code,
           "sets": sets, "companies": len(companies), "dropped": dropped, "entries": entries + kept}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1, ensure_ascii=False)
    seeds = sum(1 for x in entries if x["seed_candidate"])
    print(f"\n{len(entries)} synonym pairs ({seeds} seed candidates, "
          f"{sum(1 for x in entries if x['proposed_id'])} with a proposed tag); dropped {dropped}. Wrote {OUT}")


if __name__ == "__main__":
    main()
