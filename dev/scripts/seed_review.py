"""
seed_review.py: what approving the seed candidates of engine/synonyms_pending.json would do to tagging
(for the PARSER_PLAN 2.4 synonym review; measurement only, the engine never reads the pending file).

    python dev/scripts/seed_review.py N50 REG          parsed reports from measure_tagging's cache

Tags every statement twice: with the approved list only (engine/synonyms.json, empty today) and with the
approved list plus the seed candidates (evidence >= 3 across >= 2 companies). Reports, per seed pair:
  gain        rows the pair tags that were untagged
  changes     rows whose existing tag the pair changes (tag A -> tag B, or lost)
  moved       rows that lose a tag to another row of the same report (a repeated line; not a conflict)
  disagrees   rows tagged by arithmetic whose label the pair maps to a different id (whether or not
              the arithmetic still wins): the pair is probably wrong, or the two labels aren't one item
  no id       the pair proposes no id and neither label is a concept seed, so tagging can't use it
Writes dev/test_output/tagging/seed_review.md and .json.
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "engine"))
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "tests"))
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import json
import os
import sys
from collections import Counter, defaultdict

import measure_tagging as mt

PENDING = os.path.join(mt.ENGINE, "synonyms_pending.json")
OUT = os.path.join(mt.ROOT, "dev", "test_output", "tagging")


def main():
    import tagging
    sets = [a.upper() for a in sys.argv[1:] if a.upper() in ("N50", "REG", "N100", "GOLD")]
    if not sets:
        sys.exit(__doc__)
    with open(PENDING, encoding="utf-8") as f:
        pending = json.load(f)
    seeds = [e for e in pending["entries"] if e.get("seed_candidate")]
    os.makedirs(OUT, exist_ok=True)
    seed_file = os.path.join(OUT, "seed_candidates.json")
    with open(seed_file, "w", encoding="utf-8") as f:
        json.dump({"entries": seeds}, f, ensure_ascii=False)
    approved = tagging.load_synonyms()
    with_seeds = dict(approved)
    with_seeds.update({k: v for k, v in tagging.load_synonyms(seed_file).items() if k not in approved})
    # which seed pair a (statement, canon label) comes from
    pair_of = defaultdict(list)
    for n, e in enumerate(seeds):
        for lab in (e["label_a"], e["label_b"]):
            pair_of[(e["statement"], tagging.canon(lab))].append(n)
    usable = {n for (k, ns) in pair_of.items() if k in with_seeds for n in ns}

    per = defaultdict(lambda: {"gain": 0, "moved": 0, "changes": Counter(), "disagrees": Counter(), "examples": []})
    cov = {k: Counter() for k in mt.KINDS}
    code = mt.engine_hash()
    for t in mt.companies_for(sets):
        for fy in mt.YEARS:
            st = mt.parse(t, fy, code)
            if not st:
                continue
            for kind in mt.KINDS:
                s = st.get(kind)
                if not s or not s.get("rows"):
                    continue
                base = tagging.tag_statement(s, kind, synonyms=approved)
                new = tagging.tag_statement(s, kind, synonyms=with_seeds)
                new_tags = {w["tag"] for w in new if w["tag"]}
                for r, b, w in zip(s["rows"], base, new):
                    if r["is_header"] or not any(v is not None for v in r["values"]):
                        continue
                    cov[kind]["rows"] += 1
                    cov[kind]["base"] += b["tag"] is not None
                    cov[kind]["seeds"] += w["tag"] is not None
                    key = (kind, tagging.canon(r["label"]))
                    for n in pair_of.get(key, ()):
                        p = per[n]
                        sid = with_seeds.get(key)
                        if b["tag"] is None and w["tag"] is not None:
                            p["gain"] += 1
                        elif b["tag"] and w["tag"] is None and b["tag"] in new_tags:
                            p["moved"] += 1  # the tag went to another row of the report (a repeated line)
                        elif b["tag"] and w["tag"] != b["tag"]:
                            p["changes"][f"{b['tag']} -> {w['tag']}"] += 1
                            if len(p["examples"]) < 3:
                                p["examples"].append([t, fy, r["label"], b["tag"], b["how"], w["tag"]])
                        if sid and b["tag"] and b["how"] == "arithmetic" and sid != b["tag"]:
                            p["disagrees"][f"arithmetic {b['tag']} vs pair {sid}"] += 1
                            if len(p["examples"]) < 3:
                                p["examples"].append([t, fy, r["label"], b["tag"], b["how"], sid])
        print(f"  {t}", flush=True)

    lines = [f"## Seed candidates from synonyms_pending.json: {len(seeds)} pairs ({'+'.join(sets)})", ""]
    lines.append("| Statement | Rows | Tagged now | With the seeds approved | Gain |")
    lines.append("|---|---|---|---|---|")
    for k in mt.KINDS:
        c = cov[k]
        lines.append(f"| {k} | {c['rows']} | {mt.pct(c['base'], c['rows'])} | {mt.pct(c['seeds'], c['rows'])} | "
                     f"+{c['seeds'] - c['base']} rows |")
    tot = Counter()
    for c in cov.values():
        tot.update(c)
    lines.append(f"| all | {tot['rows']} | {mt.pct(tot['base'], tot['rows'])} | {mt.pct(tot['seeds'], tot['rows'])} | "
                 f"+{tot['seeds'] - tot['base']} rows |")
    no_id = [n for n in range(len(seeds)) if n not in usable]
    useful = sorted((n for n in range(len(seeds)) if per[n]["gain"]), key=lambda n: -per[n]["gain"])
    flagged = [n for n in range(len(seeds)) if per[n]["changes"] or per[n]["disagrees"]]
    lines += ["", f"- Pairs that add tags: {len(useful)}; pairs that change or contradict a tag: {len(flagged)}; "
                  f"pairs tagging can't use (no id, neither label a concept seed): {len(no_id)}.", ""]
    lines += ["### Seed pairs that conflict with existing tags (likely wrong, or not one item)", "",
              "| Statement | label_a | label_b | proposed_id | evidence | What happens | Example |",
              "|---|---|---|---|---|---|---|"]
    for n in flagged:
        e, p = seeds[n], per[n]
        what = "; ".join(f"{k} ({v} rows)" for k, v in (p["changes"] + p["disagrees"]).most_common(3))
        ex = p["examples"][0] if p["examples"] else None
        exs = f"{ex[0]} FY{ex[1]} \"{ex[2]}\"" if ex else ""
        lines.append(f"| {e['statement']} | {e['label_a']} | {e['label_b']} | {e['proposed_id']} | "
                     f"{e['evidence_count']} / {e['companies']} cos | {what} | {exs} |")
    lines += ["", "### Seed pairs that add the most tags", "", "| Statement | label_a | label_b | id used | rows gained |",
              "|---|---|---|---|---|"]
    for n in useful[:25]:
        e = seeds[n]
        sid = with_seeds.get((e["statement"], tagging.canon(e["label_a"]))) or \
            with_seeds.get((e["statement"], tagging.canon(e["label_b"])))
        lines.append(f"| {e['statement']} | {e['label_a']} | {e['label_b']} | {sid} | {per[n]['gain']} |")
    lines += ["", "### Seed pairs tagging can't use (no proposed id, neither label is a concept seed)", ""]
    lines += [f"- {seeds[n]['statement']}: \"{seeds[n]['label_a']}\" = \"{seeds[n]['label_b']}\" "
              f"({seeds[n]['evidence_count']} / {seeds[n]['companies']} cos)" for n in no_id]
    text = "\n".join(lines)
    print("\n" + text)
    with open(os.path.join(OUT, "seed_review.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    with open(os.path.join(OUT, "seed_review.json"), "w", encoding="utf-8") as f:
        json.dump({"coverage": cov, "pairs": [{**seeds[n], "gain": per[n]["gain"], "changes": per[n]["changes"],
                                                "disagrees": per[n]["disagrees"], "moved": per[n]["moved"],
                                                "examples": per[n]["examples"],
                                                "usable": n in usable} for n in range(len(seeds))]},
                  f, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
