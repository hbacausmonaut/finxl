"""
measure_tagging.py: how well engine/tagging.py tags parsed reports (PARSER_PLAN 2.3, wave 1).

    python dev/scripts/measure_tagging.py N50 REG                 parse (cached) + measure
    python dev/scripts/measure_tagging.py N50 --parse-only        only fill the parse cache
    python dev/scripts/measure_tagging.py N50 --only INFY,TCS     a few companies
    python dev/scripts/measure_tagging.py N50 REG --queue         also write engine/tag_queue.json
    python dev/scripts/measure_tagging.py N50 --pending           also measure what approving
                                                                  synonyms_pending.json would add
    python dev/scripts/measure_tagging.py N50 --stale-ok          accept parses cached by older engine code

Reads cached PDFs only (never downloads) and never HOLDOUT. Each report's parse is cached in
dev/test_output/parsed_tag/<TICKER>/<FY>.json, keyed by a hash of the engine code (tagging.py
excluded, so a tagging change doesn't re-parse). Unlike mine_synonyms' cache, it keeps what
tagging needs: the footing groups quality.py built, and the PDF pages.

Scores (consolidated, P&L / BS / CF):
  coverage     % of line-item rows (with at least one value) tagged, by method
  conflicts    two rows of one report with the same tag (excluding tags that legitimately repeat)
  consistency  per (company, tag): reports where the tag's own-year value equals the next report's
               comparative value for the same tag (same row read twice) / reports where both exist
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
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENGINE = os.path.join(ROOT, "engine")
PARSED = os.path.join(ROOT, "dev", "test_output", "parsed_tag")
# a git worktree (.claude/worktrees/<name>) can also read the main folder's mine_synonyms cache
MAIN_PARSED = os.path.normpath(os.path.join(ROOT, "..", "..", "..", "dev", "test_output", "parsed"))
SCOPE = "consolidated"
KINDS = ("pl", "bs", "cf")
YEARS = range(2017, 2027)


def engine_hash():
    h = hashlib.sha1()
    for p in sorted(glob.glob(os.path.join(ENGINE, "*.py"))):
        if os.path.basename(p) == "tagging.py":
            continue
        with open(p, "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:12]


def pdf_path(ticker, fy):
    import finxl
    return os.path.join(finxl.CACHE_DIR, ticker, "AnnualReports", f"Annual Report {fy}.pdf")


def parse(ticker, fy, code, stale_ok=False):
    """{kind: {"years", "unit", "pages", "rows": [{label, is_header, values, groups}]}} for one report."""
    cache = os.path.join(PARSED, ticker.replace("&", "_"), f"{fy}.json")
    if os.path.exists(cache):
        for attempt in range(5):  # --backfill-pages may be rewriting the file right now
            try:
                with open(cache, encoding="utf-8") as f:
                    c = json.load(f)
                break
            except (json.JSONDecodeError, OSError):
                if attempt == 4:
                    raise
                time.sleep(1)
        if c.get("code") == code or stale_ok:
            return c["statements"]
    if stale_ok:  # mine_synonyms' parse cache (no footing groups: tagging recomputes them)
        for base in (os.path.join(ROOT, "dev", "test_output", "parsed"), MAIN_PARSED):
            old = os.path.join(base, ticker.replace("&", "_"), f"{fy}.json")
            if os.path.exists(old):
                with open(old, encoding="utf-8") as f:
                    return json.load(f)["statements"]
        return None
    pdf = pdf_path(ticker, fy)
    if not os.path.exists(pdf):
        return None
    import finxl
    try:
        res = finxl.extract_report(pdf, fy, [SCOPE])
    except Exception as e:
        print(f"    {ticker} FY{fy}: parse failed ({e})", flush=True)
        return None
    out = {}
    for kind in KINDS:
        p = (res.get((SCOPE, kind)) or {}).get("parsed")
        if p:
            # extract_report's page names ("212, 213" or "126L"); parsed["_pages"] is gone by now
            out[kind] = {"years": list(p.get("years") or []), "unit": p.get("unit"), "ok": p.get("ok", True),
                         "pages": _page_list(res[(SCOPE, kind)].get("pages")),
                         "rows": [{"label": r["label"], "is_header": bool(r["is_header"]), "values": r["values"],
                                   "groups": r.get("groups")} for r in p["rows"]]}
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    with open(cache, "w", encoding="utf-8") as f:
        json.dump({"code": code, "ticker": ticker, "fy": fy, "statements": out}, f, ensure_ascii=False)
    return out


def _page_list(names):
    return [x.strip() for x in (names or "").split(",") if x.strip()]


def backfill_pages(ticker, fy):
    """Statement page names for a report cached before pages were kept: locate the pages only (no parse)."""
    cache = os.path.join(PARSED, ticker.replace("&", "_"), f"{fy}.json")
    pdf = pdf_path(ticker, fy)
    if not os.path.exists(cache) or not os.path.exists(pdf):
        return False
    with open(cache, encoding="utf-8") as f:
        c = json.load(f)
    st = c.get("statements") or {}
    if not st or all(s.get("pages") for s in st.values()):
        return False
    import fitz
    import ar_extract
    doc = fitz.open(pdf)
    try:
        loc = ar_extract.locate_statements(doc)
        for kind, s in st.items():
            s["pages"] = [ar_extract.vp_name(vp, doc) for vp in loc.get((SCOPE, kind)) or []]
    finally:
        ar_extract.forget_doc(doc)
        doc.close()
    with open(cache, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False)
    return True


def companies_for(sets, only=None):
    import scoreboard
    with open(os.path.join(ROOT, "dev", "tests", "sets", "holdout.json"), encoding="utf-8") as f:
        holdout = {c["ticker"] for c in json.load(f)["companies"]}
    out = []
    for s in sets:
        for c in scoreboard.load_set(s):
            t = c["ticker"]
            if t in holdout or t in out or (only and t not in only):
                continue
            out.append(t)
    return out


# ── Measuring ────────────────────────────────────────────────────────────────
def _factor(stmt, row_i, tag):
    import finxl
    import tagging
    if tag and tagging.is_per_share_tag(tag):
        return 1.0
    return finxl.TO_CRORE.get(stmt.get("unit"), 1.0)


def measure(companies, code, stale_ok=False, pending=False, queue=False):
    import tagging
    syn = tagging.load_synonyms()
    # measurement only: what approving every pending pair would add (the engine never reads this file)
    syn_pending = tagging.load_synonyms(os.path.join(ENGINE, "synonyms_pending.json")) if pending else None
    cov = {k: Counter() for k in KINDS}       # kind -> how -> rows
    cov_pending = {k: Counter() for k in KINDS}
    conflicts = {k: Counter() for k in KINDS}  # kind -> tag -> reports with that tag twice
    conflict_examples = []
    left_over = Counter()
    reports = {k: 0 for k in KINDS}
    cons = {k: Counter() for k in KINDS}       # "agree" / "differ"
    cons_examples = []
    tag_counts = Counter()
    queue_items = []
    for n, t in enumerate(companies, 1):
        tagged = {}  # fy -> kind -> (stmt, tags)
        for fy in YEARS:
            st = parse(t, fy, code, stale_ok)
            if not st:
                continue
            for kind in KINDS:
                s = st.get(kind)
                if not s or not s.get("rows"):
                    continue
                raw = []
                full = tagging.tag_statement(s, kind, synonyms=syn, conflicts=raw)
                tags = [(o["tag"], o["how"]) for o in full]
                tagged.setdefault(fy, {})[kind] = (s, tags)
                reports[kind] += 1
                for c in raw:
                    conflicts[kind][c["tag"]] += 1
                    if len(conflict_examples) < 400:
                        conflict_examples.append({"company": t, "fy": fy, "tag": c["tag"],
                                                  "rows": [(s["rows"][i]["label"], how, full[i]["tag"])
                                                           for i, how in c["rows"]]})
                seen = Counter()
                for r, (tag, how) in zip(s["rows"], tags):
                    if r["is_header"] or not any(v is not None for v in r["values"]):
                        continue
                    cov[kind][how or "untagged"] += 1
                    if tag:
                        seen[tag] += 1
                        tag_counts[tag] += 1
                if any(k > 1 for k in seen.values()):
                    left_over[kind] += 1  # never: tag_statement settles every conflict
                if syn_pending is not None:
                    for r, (tag, how) in zip(s["rows"], tagging.tag_rows(s, kind, synonyms=syn_pending)):
                        if not r["is_header"] and any(v is not None for v in r["values"]):
                            cov_pending[kind][how or "untagged"] += 1
                if queue:
                    queue_items.extend(tagging.queue_entries(s, kind, full, company=t, fy=fy))
        # consistency: a tag's FY value in report FY vs the same tag's FY value in report FY+1
        for fy in sorted(tagged):
            nxt = tagged.get(fy + 1)
            if not nxt:
                continue
            for kind, (s_old, tags_old) in tagged[fy].items():
                if kind not in nxt:
                    continue
                s_new, tags_new = nxt[kind]
                if fy not in s_old["years"] or fy not in s_new["years"]:
                    continue
                co, cn = s_old["years"].index(fy), s_new["years"].index(fy)
                old = _tag_values(s_old, tags_old, co)
                new = _tag_values(s_new, tags_new, cn)
                new_all = _all_values(s_new, tags_new, cn)
                for tag in set(old) & set(new):
                    a, b = old[tag], new[tag]
                    if close(a, b):
                        cons[kind]["agree"] += 1
                        continue
                    # the own-year value printed on another row of the next report: the tag moved
                    # (a tagging error); printed nowhere: the next report restated the figure
                    elsewhere = [lab for v, tg, lab in new_all if tg != tag and abs(a) >= 1 and close(a, v)]
                    what = "misplaced" if elsewhere else "restated"
                    cons[kind][what] += 1
                    if len(cons_examples) < 2000:
                        cons_examples.append({"company": t, "fy": fy, "tag": tag, "own": a, "next_report": b,
                                              "kind": what, "found_on": elsewhere[:2]})
        print(f"  [{n}/{len(companies)}] {t}: {len(tagged)} reports", flush=True)
    return {"coverage": cov, "coverage_pending": cov_pending if pending else None, "conflicts": conflicts,
            "reports": reports, "consistency": cons, "conflict_examples": conflict_examples,
            "consistency_examples": cons_examples, "tag_counts": tag_counts, "queue": queue_items,
            "left_over": left_over}


def close(a, b):
    return abs(a - b) <= max(0.02, 0.002 * max(abs(a), abs(b)))


def _all_values(stmt, tags, col):
    """[(value in ₹ crore, tag, label)] for every row of one column."""
    import finxl
    import tagging
    factor = finxl.TO_CRORE.get(stmt.get("unit"), 1.0)
    out = []
    for r, (tg, _) in zip(stmt["rows"], tags):
        v = r["values"][col] if col < len(r["values"]) else None
        if v is not None and not r["is_header"]:
            out.append((v * (1.0 if tagging.is_per_share_tag(tg) else factor), tg, r["label"]))
    return out


def _tag_values(stmt, tags, col):
    """{tag: value in ₹ crore} for one column, only tags that occur once in the report."""
    import finxl
    import tagging
    factor = finxl.TO_CRORE.get(stmt.get("unit"), 1.0)
    count = Counter(tg for tg, _ in tags if tg)
    out = {}
    for r, (tg, _) in zip(stmt["rows"], tags):
        if not tg or count[tg] > 1:
            continue
        v = r["values"][col] if col < len(r["values"]) else None
        if v is not None:
            out[tg] = v * (1.0 if tagging.is_per_share_tag(tg) else factor)
    return out


def pct(a, b):
    return f"{100.0 * a / b:.1f}%" if b else "-"


def report(res, label):
    lines = [f"## Tagging measurement: {label}", ""]
    lines.append("| Statement | Reports | Rows | synonym | arithmetic | position | untagged | Tagged |")
    lines.append("|---|---|---|---|---|---|---|---|")
    tot = Counter()
    for k in KINDS:
        c = res["coverage"][k]
        n = sum(c.values())
        tot.update(c)
        lines.append(f"| {k} | {res['reports'][k]} | {n} | {pct(c['synonym'], n)} | {pct(c['arithmetic'], n)} | "
                     f"{pct(c['position'], n)} | {pct(c['untagged'], n)} | {pct(n - c['untagged'], n)} |")
    n = sum(tot.values())
    lines.append(f"| all | {sum(res['reports'].values())} | {n} | {pct(tot['synonym'], n)} | {pct(tot['arithmetic'], n)} | "
                 f"{pct(tot['position'], n)} | {pct(tot['untagged'], n)} | {pct(n - tot['untagged'], n)} |")
    if res.get("coverage_pending"):
        lines.append("")
        lines.append("With synonyms_pending.json approved in full (measurement only):")
        for k in KINDS:
            c = res["coverage_pending"][k]
            n = sum(c.values())
            lines.append(f"- {k}: tagged {pct(n - c['untagged'], n)} (synonym {pct(c['synonym'], n)})")
    lines.append("")
    lines.append("Conflicts: (report, tag) pairs where 2+ rows claimed one tag before tagging settled them "
                 "(the stronger evidence keeps the tag; after settling there are none: "
                 f"{sum(res['left_over'].values())} left):")
    for k in KINDS:
        c = res["conflicts"][k]
        top = ", ".join(f"{t} {v}" for t, v in c.most_common(8))
        lines.append(f"- {k}: {sum(c.values())} in {res['reports'][k]} reports; most often {top or '-'}")
    lines.append("")
    lines.append("Consistency (same tag, same year, own report vs next report's comparative):")
    for k in KINDS:
        c = res["consistency"][k]
        n = c["agree"] + c["misplaced"] + c["restated"]
        lines.append(f"- {k}: {n} (company, year, tag) readings: {pct(c['agree'], n)} agree, "
                     f"{pct(c['restated'], n)} restated (value printed nowhere in the next report), "
                     f"{pct(c['misplaced'], n)} misplaced (value on another row of the next report)")
    return "\n".join(lines)


def main():
    args = sys.argv[1:]
    sets = [a.upper() for a in args if not a.startswith("--") and a.upper() in ("N50", "N100", "REG", "GOLD", "HOLDOUT")]
    if not sets or "HOLDOUT" in sets:
        sys.exit(__doc__ + "\n(HOLDOUT is never used.)")
    only = {t.strip().upper() for t in args[args.index("--only") + 1].split(",")} if "--only" in args else None
    code = engine_hash()
    companies = companies_for(sets, only)
    stale_ok = "--stale-ok" in args
    if "--backfill-pages" in args:
        print(f"Backfilling statement pages for {len(companies)} companies ...", flush=True)
        for n, t in enumerate(companies, 1):
            t0 = time.time()
            got = sum(1 for fy in YEARS if backfill_pages(t, fy))
            print(f"  [{n}/{len(companies)}] {t}: {got} reports ({time.time() - t0:.0f}s)", flush=True)
        return
    if "--parse-only" in args:
        print(f"Parsing {len(companies)} companies (engine {code}) ...", flush=True)
        for n, t in enumerate(companies, 1):
            t0 = time.time()
            got = sum(1 for fy in YEARS if parse(t, fy, code, stale_ok))
            print(f"  [{n}/{len(companies)}] {t}: {got} reports ({time.time() - t0:.0f}s)", flush=True)
        return
    res = measure(companies, code, stale_ok, pending="--pending" in args, queue="--queue" in args)
    label = "+".join(sets) + (f" ({','.join(sorted(only))})" if only else "") + f", engine {code}"
    text = report(res, label)
    print("\n" + text)
    out_dir = os.path.join(ROOT, "dev", "test_output", "tagging")
    os.makedirs(out_dir, exist_ok=True)
    name = "_".join(sets) + ("_only" if only else "")
    with open(os.path.join(out_dir, f"{name}.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    with open(os.path.join(out_dir, f"{name}_examples.json"), "w", encoding="utf-8") as f:
        json.dump({"conflicts": res["conflict_examples"], "consistency": res["consistency_examples"],
                   "tag_counts": res["tag_counts"].most_common()}, f, indent=1, ensure_ascii=False)
    if "--queue" in args:
        import tagging
        tagging.write_queue(res["queue"], sets=sets, engine=code)
        print(f"\nWrote {len(res['queue'])} leftovers to {tagging.QUEUE_FILE}")


if __name__ == "__main__":
    main()
