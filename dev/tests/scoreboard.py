"""
scoreboard.py: item 7 scores (PARSER_PLAN 0.3), judged on what a user sees in the workbook.

Two stages, so scores can be recomputed without re-reading PDFs:
  run    finxl.run on each company (consolidated, FY2017-26) and save a compact snapshot,
         plus the NSE XBRL / Screener revenue figures used by the scale check.
  score  compute the scores from the snapshots (offline, seconds).

Usage (from the repository root, with .venv):
    python dev/tests/scoreboard.py N50                      run + score a set
    python dev/tests/scoreboard.py N50 --score-only         rescore saved snapshots
    python dev/tests/scoreboard.py N50 --only INFY,TCS      a few companies of the set
    python dev/tests/scoreboard.py GOLD                     gold companies, around each gold year
    python dev/tests/scoreboard.py N50 --workers 3 --years 2017-2026 --refresh-external --tag before-c1

Sets: N50, N100, HOLDOUT (dev/tests/sets/*.json), REG (dev/tests/companies.json), GOLD (dev/tests/gold).
Snapshots: dev/test_output/scoreboard/<SET>/<TICKER>.json (not committed).
    python dev/tests/scoreboard.py N100 --download-only          download a set's PDFs only, no parsing
    python dev/tests/scoreboard.py N50 --save-latest            also update <SET>_latest.json (LEAD only)
Results:   a dated copy dev/tests/results/scoreboard/<SET>_<date>[_tag].json; <SET>_latest.json (the committed
           reference) only with --save-latest. Screener pages and reference revenue are cached under
           <DocFetcherData>/_scoreboard/ and shared by all git worktrees.

Scores (per set):
  headline_fill   % of (company, year) cells filled, over the 13 Summary metrics. Years a company has
                  no annual report for (and no later report's comparative) are left out, and so are years
                  whose reports have no consolidated statements (standalone-only companies).
  scale_errors    (company, year) whose revenue differs from NSE XBRL (else Screener) by a factor
                  outside 0.5-2.
  split_rows      pairs of rows in one statement with near-identical names and no year in common
                  (before tags exist). For GOLD: gold line items whose years land on more than one row.
  junk_rows       rows flagged junk, plus rows with no value in any year that are not a section heading
                  (a heading is an empty row that heads valued rows below it; wrapped-label fragments and
                  repeated statement titles are not headings).
  empty_rows_pct  % of line-item rows filled in under half of the years their statement covers.
  confirmed_pct   % of figures confirmed by the reports' own totals (quality.py).
  gold            gold check (dev/gold.py): number of gold statements that differ; Symphony #96 is known.
  green_pct       Phase 3 (not yet).
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "engine"))
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import difflib
import json
import os
import re
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
DEV = os.path.dirname(HERE)
SNAP_ROOT = os.path.join(DEV, "test_output", "scoreboard")
RESULTS = os.path.join(HERE, "results", "scoreboard")
YEARS = (2017, 2026)
SCOPE = "consolidated"
KNOWN_GOLD_FAILURES = {"SYMPHONY"}  # ERROR_LOG #96
HEADLINE = ["Revenue from operations", "Total income", "Total expenses", "Finance costs",
            "Depreciation & amortisation", "Profit before tax", "Net profit", "Basic EPS (₹)",
            "Total equity", "Total assets", "Cash from operations", "Cash from investing", "Cash from financing"]
REPORTS_RE = re.compile(r": \d+ annual report\(s\): ([\d, ]+)$")
# Shared across git worktrees (item 8: several agents test at once): the Screener company page and the
# NSE/Screener reference revenue are fetched once per company, not once per agent and run.
SHARED = os.path.join(os.environ.get("DOCFETCHER_CACHE", os.path.join(os.path.expanduser("~"), "DocFetcherData")),
                      "_scoreboard")
SCREENER_MAX_AGE = 3 * 86400


# ── Sets ─────────────────────────────────────────────────────────────────────
def load_set(name):
    """[{"ticker", "years": (from, to)}] for a set."""
    name = name.upper()
    if name in ("N50", "N100", "HOLDOUT", "SAMPLE20"):
        with open(os.path.join(HERE, "sets", f"{name.lower()}.json"), encoding="utf-8") as f:
            return [{"ticker": c["ticker"], "years": YEARS} for c in json.load(f)["companies"]]
    if name == "REG":
        with open(os.path.join(HERE, "companies.json")) as f:
            return [{"ticker": c["ticker"], "years": YEARS} for c in json.load(f)]
    if name == "GOLD":
        import gold
        fys = {}
        for _, path in gold.reference_copies("gold"):
            with open(path, encoding="utf-8") as f:
                c = json.load(f)
            fys.setdefault(c["ticker"], set()).add(c["fy"])
        # two reports (the gold year and the one before), so a split across reports can show
        return [{"ticker": t, "years": (min(f) - 2, max(f))} for t, f in sorted(fys.items())]
    sys.exit(f"Unknown set {name}. Use N50, N100, HOLDOUT, SAMPLE20, REG or GOLD.")


def snap_path(set_name, ticker):
    return os.path.join(SNAP_ROOT, set_name.upper(), f"{ticker.replace('&', '_')}.json")


# ── Run stage ────────────────────────────────────────────────────────────────
def _row(r):
    keep = lambda d: {str(y): v for y, v in (d or {}).items() if v is not None}
    return {"label": r["label"], "is_header": bool(r["is_header"]), "junk": r.get("junk"),
            "label_ok": r.get("label_ok", True), "values": keep(r["values"]), "own": keep(r.get("own"))}


def external_revenue(ticker):
    """{"nse": {year: revenue}, "screener": {year: revenue}} in ₹ crore, consolidated."""
    import accuracy_check
    out = {"nse": {}, "screener": {}}
    keep = lambda d: {m: {str(y): v for y, v in (vals or {}).items()} for m, vals in (d or {}).items()}
    try:
        n = accuracy_check.nse_source(ticker).get(SCOPE, {})
        out["nse"], out["nse_all"] = keep(n).get("Revenue", {}), keep(n)
    except Exception as e:
        out["nse_error"] = f"{type(e).__name__}: {e}"
    try:
        s = accuracy_check.screener_source(ticker).get(SCOPE, {})
        out["screener"], out["screener_all"] = keep(s).get("Revenue", {}), keep(s)
    except Exception as e:
        out["screener_error"] = f"{type(e).__name__}: {e}"
    return out


def _shared(kind, ticker, ext):
    d = os.path.join(SHARED, kind)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, ticker.replace("&", "_") + ext)


def use_screener_cache():
    """Serve fetchdocs.fetch_screener_page from the shared disk cache (refetched after 3 days)."""
    import fetchdocs
    if getattr(fetchdocs.fetch_screener_page, "_cached", False):
        return
    orig = fetchdocs.fetch_screener_page

    def cached(ticker):
        p = _shared("screener", ticker.upper().strip(), ".json")
        if os.path.exists(p) and time.time() - os.path.getmtime(p) < SCREENER_MAX_AGE:
            with open(p, encoding="utf-8") as f:
                c = json.load(f)
            return c["html"], c["url"]
        html, url = orig(ticker)
        if html:
            tmp = p + f".{os.getpid()}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"html": html, "url": url}, f)
            os.replace(tmp, p)
        return html, url
    cached._cached = True
    fetchdocs.fetch_screener_page = cached


THROTTLE_WAITS = (60, 180, 420)  # Screener refuses bursts of lookups for a while ("Could not find ...")


def run_one(set_name, ticker, years, refresh_external=False):
    import finxl
    use_screener_cache()
    lines, t0 = [], time.time()
    snap = {"ticker": ticker, "set": set_name, "years_range": list(years), "run_at": time.strftime("%Y-%m-%d %H:%M")}
    try:
        for wait in THROTTLE_WAITS + (None,):
            try:
                finxl.list_reports(ticker)
                break
            except RuntimeError as e:
                if wait is None or "Could not find" not in str(e):
                    raise
                time.sleep(wait)
        _, merged, sources, ys, _ = finxl.run(ticker, years[0], years[1], scope=SCOPE,
                                             out_dir=os.path.join(SNAP_ROOT, set_name, "xlsx", ticker), log=lines.append)
        snap["years"] = ys
        snap["sources"] = [{"fy": s["fy"], "statement": s["statement"], "scope": s["scope"], "check": s["check"],
                            "quality": s.get("quality")} for s in sources]
        snap["statements"] = {kind: [_row(r) for r in rows] for (sc, kind), rows in merged.items() if sc == SCOPE}
        snap["summary"] = [{"label": m["label"], "values": {str(y): v for y, v in m["values"].items()}}
                           for m in finxl.summary_values(merged, SCOPE, ys)]
    except Exception as e:
        snap["error"] = f"{type(e).__name__}: {e}"
        snap["trace"] = traceback.format_exc()[-1500:]
    m = next((REPORTS_RE.search(l) for l in lines if REPORTS_RE.search(l)), None)
    snap["report_years"] = [int(y) for y in m.group(1).split(",")] if m else []
    snap["log_tail"] = lines[-30:]
    ext_file = snap_path(set_name, ticker).replace(".json", ".ext.json")
    shared_ext = _shared("ext", ticker, ".ext.json")
    if not refresh_external and not (os.path.exists(ext_file) and _ext_ok(ext_file)) \
            and os.path.exists(shared_ext) and _ext_ok(shared_ext):
        with open(shared_ext, encoding="utf-8") as f, open(ext_file, "w", encoding="utf-8") as g:
            g.write(f.read())
    if refresh_external or not os.path.exists(ext_file) or not _ext_ok(ext_file):
        ext = external_revenue(ticker)
        for path in (ext_file, shared_ext):
            with open(path, "w", encoding="utf-8") as f:
                json.dump(ext, f, indent=1)
    snap["seconds"] = round(time.time() - t0)
    with open(snap_path(set_name, ticker), "w", encoding="utf-8") as f:
        json.dump(snap, f, indent=1, ensure_ascii=False)
    return ticker, snap.get("error"), snap["seconds"]


def _ext_ok(path):
    with open(path, encoding="utf-8") as f:
        ext = json.load(f)
    # metric_mismatch (2026-11-29) needs every metric, not only revenue: older files are refetched
    return bool(ext.get("nse") or ext.get("screener")) and ("nse_all" in ext or "screener_all" in ext)


def done_ok(set_name, ticker, years):
    """A snapshot from an earlier, successful run of the same years (so a run can resume)."""
    p = snap_path(set_name, ticker)
    if not os.path.exists(p):
        return False
    with open(p, encoding="utf-8") as f:
        s = json.load(f)
    return not s.get("error") and s.get("years_range") == list(years)


# ── Score stage ──────────────────────────────────────────────────────────────
def _vals(d):
    return {int(y): v for y, v in (d or {}).items()}


def expected_years(snap):
    """Years the company should have figures for: its reports, plus the comparative year before the first."""
    lo, hi = snap["years_range"]
    reps = [y for y in snap.get("report_years", []) if lo <= y <= hi]
    if not reps:
        return set()
    exp = set(reps)
    if min(reps) - 1 >= lo:
        exp.add(min(reps) - 1)
    # reports with no consolidated statements at all (standalone-only company that year)
    na = {}
    for s in snap.get("sources", []):
        if s["scope"] == SCOPE:
            na.setdefault(s["fy"], []).append(s["check"].startswith("N/A"))
    standalone_only = {fy for fy, flags in na.items() if flags and all(flags)}
    exp -= standalone_only
    if min(reps) in standalone_only:
        exp.discard(min(reps) - 1)
    return exp


SECTION_WORDS = re.compile(r"\b(income|expenses?|assets|liabilities|equity|tax|comprehensive|attributable|earnings|share|"
                           r"activities|adjustments?|changes|movements?|operations|working capital|investments?|"
                           r"proceeds|payments?|receipts?|borrowings|provisions|reserves|capital|inventor)", re.I)
# a line cut off mid-label ("Changes in inventories of finished goods,"); "attributable to" is a real heading
WRAP_END = re.compile(r"(,|-|–|\band|\bof|\bor|\(|/)\s*$", re.I)


def junk_rows(rows, years):
    """Indices of junk rows: flagged junk, or empty and not a section heading."""
    import ar_extract
    out = []
    filled = [any(int(y) in years for y in r["values"]) for r in rows]
    for i, r in enumerate(rows):
        if r.get("junk"):
            out.append(i)
            continue
        if filled[i] or r["values"]:
            # chat 2026-11-27: a row whose only values are outside the scored years (e.g. FY2016, the
            # FY2017 report's comparative) is a real line, not junk
            continue
        lab = r["label"].strip()
        nxt = next((j for j in range(i + 1, min(len(rows), i + 5)) if filled[j]), None)
        heads = nxt is not None and all(not rows[k]["junk"] for k in range(i + 1, nxt))
        fragment = bool(WRAP_END.search(lab)) or (i + 1 < len(rows) and rows[i + 1]["label"][:1].islower())
        title = bool(ar_extract.TITLE_RE.search(lab) or any(rx.search(lab) for rx in ar_extract.HEADING_RE.values()))
        if not heads or fragment or title or not r.get("label_ok", True):
            out.append(i)
    return out


def split_pairs(rows, years):
    """Pairs of line-item rows with near-identical names and no year in common."""
    import finxl
    items = [(i, finxl.norm_label(r["label"]), {int(y) for y in r["values"]} & years)
             for i, r in enumerate(rows) if not r["is_header"]]
    items = [x for x in items if x[1] and x[2]]
    pairs = []
    for a in range(len(items)):
        for b in range(a + 1, len(items)):
            (i, na, ya), (j, nb, yb) = items[a], items[b]
            if ya & yb or finxl.opposed(na, nb):
                continue
            if na == nb or difflib.SequenceMatcher(None, na, nb).ratio() >= 0.92:
                pairs.append((i, j))
    return pairs


SUSPECT_RATIO = 0.8
PAIRS_FILE = os.path.join(HERE, "sets", "score_pairs.json")
_pairs = None


def mined_pairs():
    """Frozen copy of the first mined synonym pairs (N50, 2026-11-26), so split_suspect_pct stays comparable."""
    global _pairs
    if _pairs is None:
        _pairs = set()
        if os.path.exists(PAIRS_FILE):
            with open(PAIRS_FILE, encoding="utf-8") as f:
                _pairs = {(p[0], *sorted(p[1:])) for p in json.load(f)["pairs"]}
    return _pairs


def split_partner(kind, row, ys, cover, items):
    """
    A short-lived row is a split suspect (chat review 2026-11-26) when another row of the statement, with a
    similar label or a mined synonym pair, fills at least one of its missing years and shares none of its years.
    Otherwise it is a genuinely short-lived line (partial).
    """
    import finxl
    na = finxl.norm_label(row["label"])
    missing = cover - ys
    for other, oys in items:
        if other is row or oys & ys or not oys & missing:
            continue
        nb = finxl.norm_label(other["label"])
        if not na or not nb or finxl.opposed(na, nb):
            continue
        if na == nb or (kind, *sorted((na, nb))) in mined_pairs() \
                or difflib.SequenceMatcher(None, na, nb).ratio() >= SUSPECT_RATIO:
            return other["label"]
    return None


def gold_splits(snap):
    """GOLD: gold line items whose two years (gold year, year before) sit on different rows."""
    import finxl
    import gold
    out, checked = [], 0
    ticker = snap["ticker"]
    for _, path in gold.reference_copies("gold"):
        with open(path, encoding="utf-8") as f:
            c = json.load(f)
        if c["ticker"] != ticker or c.get("scope", SCOPE) != SCOPE:
            continue
        rows = snap.get("statements", {}).get(c["statement"], [])
        fy, factor = c["fy"], finxl.TO_CRORE.get(c.get("unit"), 1.0)
        yi = {y: k for k, y in enumerate(c["years"])}
        if fy not in yi or fy - 1 not in yi:
            continue
        for g in c["rows"]:
            vals = g.get("values") or []
            v0, v1 = (vals[yi[fy]] if yi[fy] < len(vals) else None), (vals[yi[fy - 1]] if yi[fy - 1] < len(vals) else None)
            if v0 is None or v1 is None or abs(v0) < 1 or abs(v1) < 1:
                continue
            checked += 1
            near = lambda a, b: a is not None and abs(a - b) <= max(0.011, abs(b) * 1e-4)
            for f in {factor, 1.0}:
                home = [k for k, r in enumerate(rows) if near(_vals(r["values"]).get(fy), v0 * f)]
                if not home:
                    continue
                # the year before, as printed by its own report, on another row than the gold year's
                prev = [k for k, r in enumerate(rows) if near(_vals(r["own"]).get(fy - 1), v1 * f)]
                if prev and not set(prev) & set(home) and not any(_vals(rows[k]["own"]).get(fy - 1) is not None for k in home):
                    out.append({"statement": c["statement"], "label": g["label"], "rows": sorted(set(home) | set(prev))})
                break
    return out, checked


# metric_mismatch (chat 2026-11-29 11:10/11:40): Summary metrics vs NSE XBRL first, Screener where NSE has none
MM_METRICS = {"Revenue from operations": "Revenue", "Net profit": "Net profit", "Total assets": "Total assets",
              "Cash from operations": "Cash from operations"}
MM_FLAG, MM_ERR = 0.05, 0.15
ALLOWLIST_FILE = os.path.join(HERE, "sets", "metric_allowlist.json")
_allow = None


def allowlist():
    """{(ticker, metric, year): reason} of definition gaps that are not errors (reviewed by chat)."""
    global _allow
    if _allow is None:
        _allow = {}
        if os.path.exists(ALLOWLIST_FILE):
            with open(ALLOWLIST_FILE, encoding="utf-8") as f:
                for a in json.load(f)["entries"]:
                    _allow[(a["ticker"], a["metric"], int(a["year"]))] = a["reason"]
    return _allow


def metric_checks(res, summ, ext, exp, ticker):
    """metric_mismatch, the profit ÷ EPS share-count check, and the sanity flags, per company."""
    ext = ext or {}
    nse_all, scr_all = ext.get("nse_all") or {}, ext.get("screener_all") or {}
    res["mm_checked"], res["mm"], res["mm_allowed"] = 0, [], []
    for label, metric in MM_METRICS.items():
        ours_all = summ.get(label, {})
        for y in sorted(exp):
            ours = ours_all.get(y)
            ref, src = _vals(nse_all.get(metric)).get(y), "NSE"
            if not ref:
                ref, src = _vals(scr_all.get(metric)).get(y), "Screener"
            if ours is None or not ref:
                continue
            res["mm_checked"] += 1
            d = ours / ref - 1
            if abs(d) > MM_FLAG:
                e = {"metric": label, "year": y, "ours": round(ours, 2), "ref": ref, "source": src, "diff": round(d, 3)}
                why = allowlist().get((ticker, label, y))
                (res["mm_allowed"] if why else res["mm"]).append({**e, **({"allowed": why} if why else {})})
    # share count implied by profit ÷ EPS must agree with the neighbouring years (it flags a wrong EPS or profit line)
    np_, eps = summ.get("Net profit", {}), summ.get("Basic EPS (₹)", {})
    shares = {y: np_[y] / eps[y] for y in exp if np_.get(y) and eps.get(y) and abs(eps[y]) > 0.01}
    res["eps_profit_flags"] = []
    for y, s in shares.items():
        near = [shares[z] for z in (y - 1, y + 1) if z in shares]
        if near and all(not (0.75 <= s / n <= 1.33) for n in near if n):
            res["eps_profit_flags"].append({"year": y, "implied_shares_cr": round(s, 2),
                                            "neighbours": [round(n, 2) for n in near]})
    # sanity flags: net profit above PBT (a tax credit can explain it, so it's a flag, not an error);
    # identical consecutive balance-sheet totals (a copied value)
    pbt = summ.get("Profit before tax", {})
    res["sanity_flags"] = [{"year": y, "check": "net profit > PBT", "net_profit": np_[y], "pbt": pbt[y]}
                           for y in sorted(exp) if np_.get(y) and pbt.get(y) and pbt[y] > 0 and np_[y] > pbt[y] * 1.001]
    for label in ("Total equity", "Total assets"):
        v = summ.get(label, {})
        res["sanity_flags"] += [{"year": y, "check": f"{label} equals the year before", "value": v[y]}
                                for y in sorted(exp) if v.get(y) and v.get(y - 1) == v[y]]


def score_company(snap, ext):
    lo, hi = snap["years_range"]
    rng = set(range(lo, hi + 1))
    res = {"ticker": snap["ticker"], "error": snap.get("error")}
    exp = expected_years(snap)
    res["expected_years"] = sorted(exp)
    # headline_fill
    summ = {m["label"]: _vals(m["values"]) for m in snap.get("summary", [])}
    missing = {}
    for label in HEADLINE:
        for y in sorted(exp):
            if summ.get(label, {}).get(y) is None:
                missing.setdefault(label, []).append(y)
    res["headline_cells"] = len(HEADLINE) * len(exp)
    res["headline_filled"] = res["headline_cells"] - sum(len(v) for v in missing.values())
    res["headline_missing"] = missing
    # scale_errors
    rev = summ.get("Revenue from operations", {})
    nse, scr = _vals((ext or {}).get("nse")), _vals((ext or {}).get("screener"))
    res["scale_errors"], res["scale_checked"], res["reference_outliers"] = [], 0, []
    within = lambda a, b: bool(a and b) and 0.5 <= a / b <= 2
    for y in sorted(exp):
        ours, ref, src = rev.get(y), nse.get(y), "NSE"
        if ref is None:
            ref, src = scr.get(y), "Screener"
        if ours is None or not ref:
            continue
        res["scale_checked"] += 1
        ratio = ours / ref
        if not 0.5 <= ratio <= 2:
            err = {"year": y, "ours": ours, "ref": ref, "source": src, "ratio": round(ratio, 3)}
            # chat 2026-11-27: NSE is the outlier when it disagrees with Screener and with the neighbouring
            # years' references, and our figure matches Screener
            near = [v for yy in (y - 1, y + 1) for v in (nse.get(yy), scr.get(yy)) if v]
            if src == "NSE" and within(ours, scr.get(y)) and not within(ref, scr.get(y)) \
                    and near and not any(within(ref, v) for v in near):
                res["reference_outliers"].append(err)
            else:
                res["scale_errors"].append(err)
    metric_checks(res, summ, ext, exp, snap["ticker"])
    # per statement: split, junk, empty rows
    res["split_rows"], res["junk_rows"], res["rows"], res["sparse_rows"] = [], [], 0, []
    for kind, rows in snap.get("statements", {}).items():
        cover = {y for r in rows for y in _vals(r["values"]) if y in rng}
        for i, j in split_pairs(rows, cover):
            res["split_rows"].append({"statement": kind, "a": rows[i]["label"], "b": rows[j]["label"]})
        for i in junk_rows(rows, rng):
            res["junk_rows"].append({"statement": kind, "label": rows[i]["label"], "why": rows[i].get("junk") or "empty"})
        items = [(r, {y for y in _vals(r["values"]) if y in cover}) for r in rows if not r["is_header"]]
        items = [(r, ys) for r, ys in items if ys]
        for r, ys in items:
            res["rows"] += 1
            if len(ys) < len(cover) / 2:
                sus = split_partner(kind, r, ys, cover, items)
                res["sparse_rows"].append({"statement": kind, "label": r["label"], "years": len(ys), "of": len(cover),
                                           "split_suspect": sus})
    # confirmed_pct (in-range consolidated statements)
    qs = [s["quality"] for s in snap.get("sources", []) if s["scope"] == SCOPE and s.get("quality") and s["fy"] in rng]
    res["cells"] = sum(q.get("cells", 0) for q in qs)
    res["confirmed"] = sum(q.get("confirmed", 0) for q in qs)
    # green_pct (Phase 3, agent E): merged-workbook figures proved by a total, a tie-out or two reports
    try:
        import tieouts
        p = tieouts.counts_from_sources([s for s in snap.get("sources", []) if s["scope"] == SCOPE], years=rng)
        res["proof_green"], res["proof_amber"], res["proof_red"], res["proof_cells"] = \
            p["green"], p.get("amber", 0), p.get("red", 0), p["cells"]
    except Exception:
        res["proof_green"] = res["proof_amber"] = res["proof_red"] = res["proof_cells"] = 0
    if snap["set"] == "GOLD":
        res["gold_splits"], res["gold_items"] = gold_splits(snap)
    return res


def aggregate(results, gold_result=None):
    ok = [r for r in results if not r.get("error")]
    hc = sum(r["headline_cells"] for r in ok)
    rows = sum(r["rows"] for r in ok)
    cells = sum(r["cells"] for r in ok)
    agg = {
        "companies": len(results), "errors": [r["ticker"] for r in results if r.get("error")],
        "headline_fill": round(100 * sum(r["headline_filled"] for r in ok) / hc, 1) if hc else None,
        "scale_errors": sum(len(r["scale_errors"]) for r in ok),
        "scale_checked": sum(r["scale_checked"] for r in ok),
        "reference_outliers": sum(len(r.get("reference_outliers", [])) for r in ok),
        "split_rows": sum(len(r["split_rows"]) for r in ok),
        "junk_rows": sum(len(r["junk_rows"]) for r in ok),
        "empty_rows_pct": round(100 * sum(len(r["sparse_rows"]) for r in ok) / rows, 1) if rows else None,
        # empty_rows_pct = split_suspect_pct + partial_rows_pct; only split suspects are a target
        "split_suspect_pct": round(100 * sum(1 for r in ok for s in r["sparse_rows"] if s.get("split_suspect")) / rows, 1)
        if rows else None,
        "partial_rows_pct": round(100 * sum(1 for r in ok for s in r["sparse_rows"] if not s.get("split_suspect")) / rows, 1)
        if rows else None,
        "confirmed_pct": round(100 * sum(r["confirmed"] for r in ok) / cells, 1) if cells else None,
        "green_pct": (round(100 * sum(r.get("proof_green", 0) for r in ok) / pc, 1)
                      if (pc := sum(r.get("proof_cells", 0) for r in ok)) else None),
        "red_cells": sum(r.get("proof_red", 0) for r in ok),
        "mm_checked": sum(r.get("mm_checked", 0) for r in ok),
        "metric_mismatch_5": sum(1 for r in ok for m in r.get("mm", []) if abs(m["diff"]) > MM_FLAG),
        "metric_mismatch_15": sum(1 for r in ok for m in r.get("mm", []) if abs(m["diff"]) > MM_ERR),
        "mm_allowlisted": sum(len(r.get("mm_allowed", [])) for r in ok),
        "eps_profit_flags": sum(len(r.get("eps_profit_flags", [])) for r in ok),
        "sanity_flags": sum(len(r.get("sanity_flags", [])) for r in ok),
    }
    worst = sorted(((r["ticker"], m) for r in ok for m in r.get("mm", [])),
                   key=lambda tm: -abs(tm[1]["ours"] - tm[1]["ref"]))[:20]
    agg["mm_worst20"] = [{"ticker": t, **m} for t, m in worst]
    per_metric = {}
    for r in ok:
        n = len(r["expected_years"])
        for m in HEADLINE:
            d = per_metric.setdefault(m, [0, 0])
            d[0] += n - len(r["headline_missing"].get(m, []))
            d[1] += n
    agg["headline_fill_by_metric"] = {m: round(100 * a / b, 1) if b else None for m, (a, b) in per_metric.items()}
    if any("gold_splits" in r for r in ok):
        agg["gold_split_items"] = sum(len(r.get("gold_splits", [])) for r in ok)
        agg["gold_items_checked"] = sum(r.get("gold_items", 0) for r in ok)
    if gold_result is not None:
        fails = gold_result["failures"]
        agg["gold"] = {"statements": gold_result["statements"], "failures": len(fails),
                       "unexpected_failures": [f for f in fails if f.split("_")[0] not in KNOWN_GOLD_FAILURES],
                       "pass": not [f for f in fails if f.split("_")[0] not in KNOWN_GOLD_FAILURES]}
    return agg


def print_scores(set_name, agg):
    print(f"\n=== {set_name}: {agg['companies']} companies ({len(agg['errors'])} errors{': ' + ', '.join(agg['errors']) if agg['errors'] else ''}) ===")
    for k in ("headline_fill", "scale_errors", "split_rows", "junk_rows", "empty_rows_pct", "split_suspect_pct",
              "partial_rows_pct", "confirmed_pct", "green_pct", "metric_mismatch_15", "metric_mismatch_5",
              "eps_profit_flags", "sanity_flags"):
        print(f"  {k:16} {agg[k]}" + (f"  (of {agg['scale_checked']} checked; {agg['reference_outliers']} reference "
                                      f"outlier(s) not counted)" if k == "scale_errors" else ""))
    if "gold_split_items" in agg:
        print(f"  {'gold split items':16} {agg['gold_split_items']} of {agg['gold_items_checked']}")
    if "gold" in agg:
        g = agg["gold"]
        print(f"  {'gold':16} {'PASS' if g['pass'] else 'FAIL'} ({g['failures']} of {g['statements']} statements differ; "
              f"unexpected: {g['unexpected_failures'] or 'none'})")
    worst = sorted(agg["headline_fill_by_metric"].items(), key=lambda kv: kv[1] if kv[1] is not None else 101)[:5]
    print("  lowest fill:     " + ", ".join(f"{m} {v}%" for m, v in worst))


def main():
    for stream in (sys.stdout, sys.stderr):  # the log is a file on Windows (cp1252): print ₹ safely
        stream.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    if not args or args[0].startswith("--"):
        sys.exit(__doc__)
    set_name = args[0].upper()
    opt = lambda k, d=None: args[args.index(k) + 1] if k in args else d
    companies = load_set(set_name)
    if opt("--only"):
        only = {t.strip().upper() for t in opt("--only").split(",")}
        companies = [c for c in companies if c["ticker"] in only]
    if opt("--years"):
        a, b = (int(x) for x in opt("--years").split("-"))
        companies = [{**c, "years": (a, b)} for c in companies]
    if opt("--snapshots"):  # score saved snapshots from another folder (e.g. the baseline copy); implies --score-only
        global SNAP_ROOT
        SNAP_ROOT = os.path.abspath(opt("--snapshots"))
        args.append("--score-only")
    os.makedirs(os.path.join(SNAP_ROOT, set_name), exist_ok=True)

    if "--download-only" in args:
        download_set(companies)
        return
    if "--ext-only" in args:  # (re)fetch the NSE/Screener references, no parsing
        use_screener_cache()
        for c in companies:
            t = c["ticker"]
            ext_file, shared_ext = snap_path(set_name, t).replace(".json", ".ext.json"), _shared("ext", t, ".ext.json")
            if os.path.exists(shared_ext) and _ext_ok(shared_ext) and "--refresh-external" not in args:
                ext = json.load(open(shared_ext, encoding="utf-8"))
            else:
                ext = external_revenue(t)
            for path in (ext_file, shared_ext):
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(ext, f, indent=1)
            print(f"  {t:12} nse {len(ext.get('nse_all', {}).get('Net profit', {}))} yrs, screener "
                  f"{len(ext.get('screener_all', {}).get('Net profit', {}))} yrs", flush=True)
        return
    if "--score-only" not in args:
        workers = int(opt("--workers", 3))
        todo = companies if "--rerun" in args else [c for c in companies if not done_ok(set_name, c["ticker"], c["years"])]
        print(f"Running {len(todo)} of {len(companies)} companies of {set_name} with {workers} workers "
              f"({len(companies) - len(todo)} already done; --rerun redoes them) ...", flush=True)
        with ProcessPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(run_one, set_name, c["ticker"], c["years"], "--refresh-external" in args) for c in todo]
            for f in as_completed(futs):
                t, err, secs = f.result()
                print(f"  {t:12} {'ERROR ' + err if err else 'ok'}  ({secs}s)", flush=True)

    results = []
    for c in companies:
        p = snap_path(set_name, c["ticker"])
        if not os.path.exists(p):
            results.append({"ticker": c["ticker"], "error": "no snapshot (not run yet)"})
            continue
        with open(p, encoding="utf-8") as f:
            snap = json.load(f)
        ext = None
        if os.path.exists(p.replace(".json", ".ext.json")):
            with open(p.replace(".json", ".ext.json"), encoding="utf-8") as f:
                ext = json.load(f)
        results.append(score_company(snap, ext))

    gold_result = None
    if set_name == "GOLD" and "--no-gold" not in args:
        import gold
        gold_result = gold.gold_check("gold", tickers=[c["ticker"] for c in companies])
    agg = aggregate(results, gold_result)
    print_scores(set_name, agg)

    os.makedirs(RESULTS, exist_ok=True)
    out = {"set": set_name, "at": time.strftime("%Y-%m-%d %H:%M"), "scores": agg,
           "companies": {r["ticker"]: r for r in results}}
    tag = f"_{opt('--tag')}" if opt("--tag") else ""
    # <SET>_latest.json is the committed reference: only the LEAD updates it (--save-latest)
    names = [f"{set_name}_{time.strftime('%Y%m%d_%H%M')}{tag}.json"]
    if "--save-latest" in args:
        names.insert(0, f"{set_name}_latest.json")
    for name in names:
        with open(os.path.join(RESULTS, name), "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1, ensure_ascii=False, default=str)
    print(f"\nSaved {', '.join(os.path.join(RESULTS, n) for n in names)}")


def download_set(companies):
    """--download-only: fetch a set's report PDFs into the shared cache, no parsing."""
    import finxl
    use_screener_cache()
    for c in companies:
        t, (lo, hi) = c["ticker"], c["years"]
        reports = []
        for wait in THROTTLE_WAITS + (None,):
            try:
                _, _, reports = finxl.list_reports(t)
                break
            except RuntimeError as e:
                if wait is None or "Could not find" not in str(e):
                    print(f"  {t:12} ERROR {e}", flush=True)
                    break
                time.sleep(wait)
        got = 0
        for r in reports:
            if lo <= r["year"] <= hi:
                try:
                    got += bool(finxl.download_report(r, os.path.join(finxl.CACHE_DIR, t, "AnnualReports")))
                except Exception as e:
                    print(f"  {t:12} FY{r['year']} download failed ({e})", flush=True)
        print(f"  {t:12} {got} report(s)", flush=True)


if __name__ == "__main__":
    main()
