"""
build_sets.py: the item 7 test sets (PARSER_PLAN 0.2) from NSE index constituent lists.

    python dev/scripts/build_sets.py <ind_nifty50list.csv> <ind_nifty100list.csv> <ind_niftymidcap150list.csv> --as-of 2026-11-25

The CSVs come from https://www.niftyindices.com/IndexConstituent/<name>.csv
(columns: Company Name, Industry, Symbol, Series, ISIN Code).

Writes dev/tests/sets/{n50,n100,holdout}.json. Non-financial means Industry != "Financial Services"
(banks, NBFCs, insurers, AMCs, exchanges are out of item 7); REITs and InvITs are left out too.
HOLDOUT: 20 non-financial Midcap 150 companies in none of N50, N100, REG (dev/tests/companies.json)
or GOLD, drawn once with a fixed seed. It is frozen: never re-draw it (the script refuses unless --force).
"""

import csv
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.join(os.path.dirname(HERE), "tests")
SETS = os.path.join(TESTS, "sets")
SEED = 20261125
HOLDOUT_N = 20
YEARS = [2017, 2026]
FINANCIAL = "Financial Services"
# REITs and InvITs are trusts, not Schedule III companies
TRUST_RE = re.compile(r"\b(REIT|InvIT|Trust)\b", re.I)


def read(path):
    with open(path, encoding="utf-8-sig") as f:
        return [{"ticker": r["Symbol"].strip(), "name": r["Company Name"].strip(), "industry": r["Industry"].strip()}
                for r in csv.DictReader(f) if r.get("Symbol")]


def gold_tickers():
    folder = os.path.join(TESTS, "gold")
    return {n.split("_")[1] for n in os.listdir(folder) if n.startswith("gold_") and n.endswith(".json")}


def write(name, about, companies, as_of, extra=None):
    os.makedirs(SETS, exist_ok=True)
    doc = {"name": name, "about": about, "as_of": as_of, "years": YEARS, "scope": "consolidated",
           **(extra or {}), "companies": companies}
    with open(os.path.join(SETS, f"{name.lower()}.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1, ensure_ascii=False)
    print(f"{name}: {len(companies)} companies")


def main():
    args = sys.argv[1:]
    as_of = args[args.index("--as-of") + 1] if "--as-of" in args else None
    paths = [a for a in args if a.lower().endswith(".csv")]
    if len(paths) != 3 or not as_of:
        sys.exit(__doc__)
    n50_all, n100_all, mid_all = (read(p) for p in paths)
    src = "niftyindices.com IndexConstituent CSV, downloaded " + as_of
    nonfin = lambda rows: [r for r in rows if r["industry"] != FINANCIAL and not TRUST_RE.search(r["name"])]
    n50, n100 = nonfin(n50_all), nonfin(n100_all)
    write("N50", f"Nifty 50 non-financial companies ({len(n50)} of {len(n50_all)}). Source: {src}.", n50, as_of)
    write("N100", f"Nifty 100 non-financial companies ({len(n100)} of {len(n100_all)}). Source: {src}.", n100, as_of)

    holdout_path = os.path.join(SETS, "holdout.json")
    if os.path.exists(holdout_path) and "--force" not in args:
        print("HOLDOUT exists and is frozen; not re-drawn.")
        return
    with open(os.path.join(TESTS, "companies.json")) as f:
        reg = {c["ticker"] for c in json.load(f)}
    used = {r["ticker"] for r in n50_all + n100_all} | reg | gold_tickers()
    pool = sorted((r for r in nonfin(mid_all) if r["ticker"] not in used), key=lambda r: r["ticker"])
    pick = sorted(random.Random(SEED).sample(pool, HOLDOUT_N), key=lambda r: r["ticker"])
    write("HOLDOUT", f"{HOLDOUT_N} non-financial Nifty Midcap 150 companies outside N50, N100, REG and GOLD, "
                     f"drawn from {len(pool)} candidates with seed {SEED}. FROZEN: never look at its outputs "
                     f"while fixing; report scores only. Source: {src}.", pick, as_of,
          {"seed": SEED, "pool_size": len(pool), "frozen": True})


if __name__ == "__main__":
    main()
