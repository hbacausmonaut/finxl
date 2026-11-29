"""
tieouts.py (PARSER_PLAN Phase 3): tie-outs between statements, two-report agreement and the
green / amber / red cell status, on small hand-made merged statements (no PDFs needed).

Run: .venv/Scripts/python -m pytest dev/tests/test_tieouts.py -q
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
sys.path.insert(0, os.path.join(HERE, "..", ".."))

import ar_extract  # noqa: E402
import finxl  # noqa: E402
import tieouts  # noqa: E402

Y = 2025


def row(label, v=None, src=Y, status=None, header=False, own=None, newest=None, newest_src=None, tag=None, **kw):
    """A merged row (finxl.merge_years shape) with one figure for year Y."""
    r = {"label": label, "level": 0, "is_header": header, "values": {}, "status": {}, "src": {},
         "own": {}, "newest": {}, "newest_src": {}, "label_ok": True}
    if v is not None:
        r["values"][Y], r["src"][Y] = v, src
        r["status"][Y] = status
        if own is not None:
            r["own"][Y] = own
        if newest is not None:
            r["newest"][Y], r["newest_src"][Y] = newest, newest_src
    if tag:
        r["tag"] = tag
    r.update(kw)
    return r


def book(pl=None, bs=None, cf=None, scope="consolidated"):
    out = {}
    for kind, rows in (("pl", pl), ("bs", bs), ("cf", cf)):
        if rows is not None:
            out[(scope, kind)] = rows
    return out


def pl_rows(pbt=120.0, pat=90.0):
    return [row("Revenue from operations", 1000.0), row("Total expenses", 880.0),
            row("Profit before tax", pbt), row("Tax expense", pbt - pat), row("Profit for the year", pat)]


def bs_rows(cash=50.0, other_bank=10.0, assets=500.0, eq_liab=500.0):
    return [row("ASSETS", header=True), row("(i) Cash and cash equivalents", cash),
            row("(ii) Bank balances other than (i) above", other_bank), row("Total assets", assets),
            row("Total equity and liabilities", eq_liab)]


def cf_rows(start=("Profit before tax", 120.0), closing=50.0, tail=()):
    return [row("Cash flow from operating activities", header=True), row(*start),
            row("Net cash generated from operating activities", 150.0),
            row("Cash and cash equivalents at the beginning of the year", 40.0),
            row("Cash and cash equivalents at the end of the year", closing)] + list(tail)


def proof(rows, label):
    r = next(r for r in rows if r["label"] == label)
    return r["proof"].get(Y), r["proof_why"].get(Y)


# ── tie-outs ─────────────────────────────────────────────────────────────────
def test_all_three_tieouts_hold():
    m = book(pl_rows(), bs_rows(), cf_rows())
    ties = tieouts.apply(m)
    assert {(t["check"], t["result"]) for t in ties} == {("profit", "ok"), ("cash", "ok"), ("balance", "ok")}
    assert proof(m[("consolidated", "pl")], "Profit before tax")[0] == "green"
    assert proof(m[("consolidated", "cf")], "Profit before tax")[0] == "green"
    assert proof(m[("consolidated", "bs")], "(i) Cash and cash equivalents")[0] == "green"
    assert proof(m[("consolidated", "bs")], "Total assets")[0] == "green"
    assert proof(m[("consolidated", "pl")], "Revenue from operations") == ("amber", "one source")


def test_cf_starting_from_pat():
    m = book(pl_rows(), None, cf_rows(start=("Profit for the year", 90.0)))
    ties = tieouts.apply(m)
    assert [(t["check"], t["result"]) for t in ties] == [("profit", "ok")]
    assert proof(m[("consolidated", "pl")], "Profit for the year")[0] == "green"


def test_profit_conflict_is_red_only_within_one_report():
    m = book(pl_rows(pbt=120.0), None, cf_rows(start=("Profit before tax", 125.0)))
    ties = tieouts.apply(m)
    assert [(t["check"], t["result"]) for t in ties] == [("profit", "conflict")]
    st, why = proof(m[("consolidated", "cf")], "Profit before tax")
    assert st == "red" and "120.00" in why and "125.00" in why
    # the same difference across two reports may be a restatement: no verdict
    cf = cf_rows(start=("Profit before tax", 125.0))
    cf[1]["src"][Y] = Y + 1
    m = book(pl_rows(pbt=120.0), None, cf)
    assert tieouts.apply(m) == []
    assert proof(m[("consolidated", "cf")], "Profit before tax")[0] == "amber"


def test_profit_sign_only_difference_is_no_verdict():
    # "Loss before tax" printed unsigned in the P&L and bracketed in the cash flow
    pl = [row("Revenue from operations", 100.0), row("Loss before tax", 20.0), row("Loss for the year", 20.0)]
    m = book(pl, None, cf_rows(start=("Loss before tax", -20.0)))
    assert tieouts.apply(m) == []


def test_profit_from_continuing_plus_discontinued():
    pl = pl_rows(pbt=100.0) + [row("Profit before tax from discontinued operations", 20.0)]
    m = book(pl, None, cf_rows(start=("Profit before tax", 120.0)))
    assert [t["result"] for t in tieouts.apply(m)] == ["ok"]


def test_profit_with_discontinued_net_of_tax_is_not_a_conflict():
    # P&L: continuing PBT, discontinued only net of tax; CF starts from total PBT
    pl = pl_rows(pbt=100.0) + [row("Profit from discontinued operations (net of tax)", 3.0)]
    m = book(pl, None, cf_rows(start=("Profit before tax", 104.0)))
    assert tieouts.apply(m) == []


def test_second_total_assets_line_that_ties():
    bs = bs_rows(assets=320.0, eq_liab=600.0)
    bs.insert(4, row("TOTAL ASSETS", 600.0))
    m = book(None, bs, None)
    res = sorted((t["result"], t["note"][:20]) for t in tieouts.apply(m))
    assert [r for r, _ in res] == ["conflict", "ok"]
    assert proof(bs, "Total assets")[0] == "red"
    assert proof(bs, "TOTAL ASSETS")[0] == "green" and proof(bs, "Total equity and liabilities")[0] == "green"


def test_cf_not_starting_from_profit_is_not_checked():
    cf = [row("Cash receipts from customers", 900.0), row("Cash paid to suppliers", -700.0),
          row("Profit before tax", 1.0)]
    assert tieouts.tie_profit(pl_rows(), cf, Y) is None


def test_cash_with_other_bank_balances():
    m = book(None, bs_rows(cash=50.0, other_bank=10.0), cf_rows(closing=60.0))
    t = [t for t in tieouts.apply(m) if t["check"] == "cash"]
    assert t[0]["result"] == "ok" and "other bank balances" in t[0]["note"]


def test_cash_with_overdraft_in_cf_reconciliation():
    tail = [row("Cash and cash equivalents as per balance sheet", 50.0), row("Less: Bank overdraft", -8.0)]
    m = book(None, bs_rows(cash=50.0, other_bank=0.0), cf_rows(closing=42.0, tail=tail))
    t = [t for t in tieouts.apply(m) if t["check"] == "cash"]
    assert t[0]["result"] == "ok"


def test_cash_reconciliation_line_does_not_prove_closing_cash():
    # a line below closing cash equals BS cash, but closing cash itself equals nothing: only that line and BS cash
    tail = [row("Cash and cash equivalents as per balance sheet", 50.0)]
    m = book(None, bs_rows(cash=50.0, other_bank=0.0), cf_rows(closing=44.0, tail=tail))
    t = [t for t in tieouts.apply(m) if t["check"] == "cash"]
    assert t[0]["result"] == "ok"
    cf, bs = m[("consolidated", "cf")], m[("consolidated", "bs")]
    assert proof(cf, "Cash and cash equivalents at the end of the year")[0] == "amber"
    assert proof(cf, "Cash and cash equivalents as per balance sheet")[0] == "green"
    assert proof(bs, "(i) Cash and cash equivalents")[0] == "green"


def test_cash_gap_equal_to_held_for_sale_is_no_verdict():
    bs = bs_rows(cash=50.0, other_bank=0.0) + [row("Assets classified as held for sale", 30.0)]
    m = book(None, bs, cf_rows(closing=62.0, tail=[row("Cash included in assets held for sale", 12.0)]))
    assert [t for t in tieouts.apply(m) if t["check"] == "cash"] == []
    bs = bs_rows(cash=50.0, other_bank=0.0) + [row("Current investments", 12.0)]
    m = book(None, bs, cf_rows(closing=62.0))
    assert [t for t in tieouts.apply(m) if t["check"] == "cash"] == []
    # an unrelated row of the same size explains nothing
    bs = bs_rows(cash=50.0, other_bank=0.0) + [row("Inventories", 12.0)]
    m = book(None, bs, cf_rows(closing=62.0))
    assert [t["result"] for t in tieouts.apply(m) if t["check"] == "cash"] == ["conflict"]


def test_cash_lower_than_bs_is_unexplained_not_red():
    # an overdraft netted in the cash flow but not printed: can't tell, so no verdict
    m = book(None, bs_rows(cash=50.0, other_bank=0.0), cf_rows(closing=30.0))
    assert [t for t in tieouts.apply(m) if t["check"] == "cash"] == []


def test_cash_higher_than_bs_is_a_conflict():
    m = book(None, bs_rows(cash=50.0, other_bank=5.0), cf_rows(closing=80.0))
    t = [t for t in tieouts.apply(m) if t["check"] == "cash"]
    assert t[0]["result"] == "conflict"
    assert proof(m[("consolidated", "cf")], "Cash and cash equivalents at the end of the year")[0] == "red"


def test_balance_conflict():
    m = book(None, bs_rows(assets=500.0, eq_liab=505.0), None)
    t = tieouts.apply(m)
    assert [(x["check"], x["result"]) for x in t] == [("balance", "conflict")]
    assert proof(m[("consolidated", "bs")], "Total equity and liabilities")[0] == "red"


def test_tags_are_preferred_over_labels():
    bs = bs_rows(cash=50.0)
    bs.insert(1, row("Cash and cash equivalents", 999.0))  # first by label, but not the tagged one
    bs[2]["tag"] = "bs.cash"
    assert tieouts.find_row(bs, "bs.cash", Y) == 2


# ── two reports, footing, conflicts ──────────────────────────────────────────
def test_two_reports_agree_is_green_and_restated_is_amber():
    pl = [row("Other income", 30.0, src=Y + 1, own=30.0, newest=30.0, newest_src=Y + 1),
          row("Other expenses", 45.0, src=Y + 1, own=40.0, newest=45.0, newest_src=Y + 1),
          row("Finance costs", 5.0, own=5.0, newest=5.0, newest_src=Y)]  # only its own report: one source
    m = book(pl)
    tieouts.apply(m)
    assert proof(pl, "Other income") == ("green", f"FY{Y} and FY{Y + 1} reports agree")
    st, why = proof(pl, "Other expenses")
    assert st == "amber" and why.startswith("restated")
    assert proof(pl, "Finance costs")[0] == "amber"


def test_reports_agree_and_restated_share_one_rule():
    from api import serialize
    # 0.05 apart on 1,000 is within 0.01% of the figure, but more than the restated marker's 0.011
    pl = [row("Other expenses", 1000.05, src=Y + 1, own=1000.0, newest=1000.05, newest_src=Y + 1)]
    tieouts.apply(book(pl))
    st, why = proof(pl, "Other expenses")
    assert st == "amber" and why.startswith("restated")
    assert Y in serialize._row("pl", pl[0])["restated"]
    pl = [row("Other income", 30.0, src=Y + 1, own=30.0, newest=30.005, newest_src=Y + 1)]
    tieouts.apply(book(pl))
    assert proof(pl, "Other income")[0] == "green" and "restated" not in serialize._row("pl", pl[0])


def test_footing_and_red_reasons():
    pl = [row("Revenue from operations", 100.0, status="ok"), row("Total income", 101.0, status="fail"),
          row("Basic EPS", 9.0, eps_flag={Y: "EPS off"}), row("Total expenses", 80.0, status="ok")]
    m = book(pl)
    tieouts.apply(m, per_key={("consolidated", "pl"): {Y: {"unit_unclear": False}}})
    assert proof(pl, "Revenue from operations")[0] == "green"
    assert proof(pl, "Total income")[0] == "red"
    assert proof(pl, "Basic EPS")[0] == "red"
    # unit unclear in the source report: every figure from it is red, even a confirmed one
    tieouts.apply(m, per_key={("consolidated", "pl"): {Y: {"unit_unclear": True}}})
    assert proof(pl, "Revenue from operations") == ("red", f"unit unclear in the FY{Y} report")


def test_headers_and_blank_cells_get_no_status():
    pl = [row("INCOME", header=True), row("Revenue from operations", 100.0), row("Exceptional items")]
    tieouts.apply(book(pl))
    assert pl[0]["proof"] == {} and pl[2]["proof"] == {}


# ── counts, sources, outputs ─────────────────────────────────────────────────
def test_counts_and_sources():
    m = book(pl_rows(), bs_rows(), cf_rows())
    sources = [{"fy": Y, "scope": "consolidated", "statement": ar_extract.KINDS[k], "quality": {"cells": 1}}
               for k in ("pl", "bs", "cf")]
    tieouts.apply(m, sources=sources)
    c = tieouts.counts(m)
    assert c["cells"] == 5 + 4 + 4 and c["red"] == 0
    assert tieouts.counts_from_sources(sources) == c
    cfq = next(s["quality"] for s in sources if s["statement"] == ar_extract.KINDS["cf"])
    bsq = next(s["quality"] for s in sources if s["statement"] == ar_extract.KINDS["bs"])
    assert cfq["tieouts_ok"] == 2 and bsq["tieouts_ok"] == 1
    assert tieouts.counts(m, years={Y - 1})["cells"] == 0


def test_excel_and_run_json(tmp_path):
    from openpyxl import load_workbook
    from api import serialize
    m = book(pl_rows(pbt=120.0), bs_rows(), cf_rows(start=("Profit before tax", 125.0)))
    sources = [{"fy": Y, "scope": "consolidated", "statement": ar_extract.KINDS[k], "pages": "1", "method": "text",
                "check": "OK", "url": "", "quality": {"cells": 5, "confirmed": 0, "failed_totals": 0, "bad_labels": 0}} for k in ("pl", "bs", "cf")]
    tieouts.apply(m, sources=sources)
    out = tmp_path / "t.xlsx"
    finxl.write_workbook(str(out), "Co", "CO", "", [Y], m, sources, ["consolidated"])
    wb = load_workbook(out)
    cf = wb[finxl.SHEET_NAMES[("consolidated", "cf")]]
    cell = next(c for c in cf["B"] if c.value == 125.0)
    # chat 2026-11-29: no status colours for users; the status stays in run.json
    status_rgb = {"E2EFDA", "FFF2CC", "FFC7CE", "FFF2A8", "FCD5B4", "C00000", "375623", "9C5700"}
    for ws in wb.worksheets:
        for line in ws.iter_rows():
            for c in line:
                assert str(c.fill.fgColor.rgb)[-6:] not in status_rgb, (ws.title, c.coordinate)
                assert c.font.color is None or str(c.font.color.rgb)[-6:] not in status_rgb, (ws.title, c.coordinate)
    assert cell.comment is None or "Red" not in cell.comment.text
    bsh = wb[finxl.SHEET_NAMES[("consolidated", "bs")]]
    assert next(c for c in bsh["B"] if c.value == 500.0).fill.fgColor.rgb.endswith(finxl.DGREY)  # totals stay grey
    line = finxl.quality_line([{"quality": {**sources[0]["quality"], "failed_totals": 1}}] + sources)
    assert not any(w in line for w in ("red", "yellow", "orange", "green", "amber"))
    assert not any(isinstance(c.value, str) and "colour" in c.value.lower() for c in wb["Quality"]["A"])
    r = serialize._row("cf", m[("consolidated", "cf")][1])
    assert r["proof"] == {Y: "red"} and "125.00" in r["proofWhy"][Y]
    # engine.json round trip keeps int years
    eng = {"merged": {"consolidated|cf": [{"label": "x", "is_header": False, "values": {str(Y): 1.0},
                                            "proof": {str(Y): "green"}, "proof_why": {str(Y): "t"}}]}}
    merged, _ = serialize.load_engine(eng)
    assert merged[("consolidated", "cf")][0]["proof"] == {Y: "green"}


def test_failed_total_has_a_note_and_no_fill(tmp_path):
    from openpyxl import load_workbook
    pl = [row("Revenue from operations", 100.0), row("Total income", 101.0, status="fail")]
    out = tmp_path / "t.xlsx"
    finxl.write_workbook(str(out), "Co", "CO", "", [Y], book(pl), [], ["consolidated"])
    ws = load_workbook(out)[finxl.SHEET_NAMES[("consolidated", "pl")]]
    c = next(c for c in ws["B"] if c.value == 101.0)
    assert c.fill.fgColor.rgb[-6:] != "FFF2A8" and "does not equal" in c.comment.text


def test_unit_warning_only_for_years_from_an_unclear_report(tmp_path):
    from openpyxl import load_workbook
    pl = [row("Revenue from operations", 100.0, src=Y), row("Total income", 100.0, src=Y)]
    pl[0]["values"][Y - 1], pl[0]["src"][Y - 1] = 90.0, Y  # comparative from the FY report: verified
    src = lambda fy, check: {"fy": fy, "scope": "consolidated", "statement": ar_extract.KINDS["pl"], "pages": "1",
                             "method": "text", "check": check, "url": "", "quality": None}
    sources = [src(Y, "CHECK: unit unclear (revenue doesn't match Screener at any standard unit)"), src(Y - 1, "OK")]
    m = book(pl)
    assert finxl.unit_unverified(m, sources) == {("consolidated", "pl"): [Y - 1, Y]}
    sources[0]["check"] = "OK"
    assert finxl.unit_warnings(m, sources) == []
    sources[0]["check"] = "CHECK: unit unclear (revenue doesn't match Screener at any standard unit)"
    pl[0]["src"][Y - 1] = Y - 1
    assert finxl.unit_warnings(m, sources) == [f"FY{Y}: the unit of this year's figures could not be verified."]
    out = tmp_path / "t.xlsx"
    finxl.write_workbook(str(out), "Co", "CO", "", [Y - 1, Y], m, sources, ["consolidated"])
    q = [c.value for c in load_workbook(out)["Quality"]["A"] if c.value]
    assert f"FY{Y}: the unit of this year's figures could not be verified." in q
