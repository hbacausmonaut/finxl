"""
Unit tests for engine/tagging.py (PARSER_PLAN 2.3). Synthetic statements only: no PDFs, no network.
Run: .venv/Scripts/python -m pytest dev/tests/test_tagging.py -q
"""

import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))

import pytest  # noqa: E402

import tagging  # noqa: E402


def stmt(rows, years=(2023, 2022)):
    """rows: (label, values) for a line, or a bare label for a heading."""
    out = []
    for r in rows:
        if isinstance(r, str):
            out.append({"label": r, "is_header": True, "values": [None] * len(years)})
        else:
            out.append({"label": r[0], "is_header": False, "values": list(r[1])})
    return {"years": list(years), "unit": "crore", "rows": out}


def tags_by_label(parsed, kind, synonyms=None):
    res = tagging.tag_statement(parsed, kind, synonyms=synonyms if synonyms is not None else {})
    return [(r["label"], o["tag"], o["how"]) for r, o in zip(parsed["rows"], res)]


def tag_of(result, label, nth=0):
    hits = [t for lab, t, _ in result if lab == label]
    return hits[nth]


# A P&L in the RELIANCE FY2023 shape: the comparative year (FY2022) has two rows both meaning
# profit, 66,184 from continuing operations and 67,845 including discontinued ones.
RELIANCE_LIKE = [
    "Income",
    ("Revenue from Operations", (891311, 717635)),
    ("Other Income", (11734, 14943)),
    ("Total Income", (903045, 732578)),
    "Expenses",
    ("Cost of Materials Consumed", (450241, 360784)),
    ("Employee Benefits Expense", (24872, 18758)),
    ("Finance Costs", (19571, 14584)),
    ("Depreciation / Amortisation and Depletion Expense", (40303, 29782)),
    ("Other Expenses", (274036, 229647)),
    ("Total Expenses", (809023, 653555)),
    ("Profit Before Share of Profit / (Loss) of Associates and Joint Ventures, Exceptional Item and Tax",
     (94022, 79023)),
    ("Share of Profit / (Loss) of Associates and Joint Ventures", (24, 295)),
    ("Profit Before Exceptional Item and Tax", (94046, 79318)),
    ("Exceptional Item (Net of Tax)", (None, 2836)),
    ("Profit Before Tax", (94046, 82154)),
    "Tax Expenses",
    ("Current Tax", (8398, 2837)),
    ("Deferred Tax", (11978, 13133)),
    ("Profit for the Year", (73670, 66184)),  # continuing operations, worded like the total
    ("Profit from Discontinued Operations (Net of Tax)", (418, 1661)),
    ("Profit for the Year", (74088, 67845)),
    "Other Comprehensive Income",
    ("Items that will not be reclassified to Profit or Loss", (-11140, 24550)),
    ("Income Tax relating to items that will not be reclassified to Profit or Loss", (-13, -232)),
    ("Items that will be reclassified to Profit or Loss", (-9488, -2578)),
    ("Income Tax relating to items that will be reclassified to Profit or Loss", (1829, 520)),
    ("Total Other Comprehensive Income for the Year (Net of Tax)", (-18812, 22260)),
    ("Total Comprehensive Income for the Year", (55276, 90105)),
    "Net Profit Attributable to",
    ("Owners of the Company", (66702, 60705)),
    ("Non-Controlling Interest", (7386, 7140)),
    "Other Comprehensive Income Attributable to",
    ("Owners of the Company", (-18783, 22185)),
    ("Non-Controlling Interest", (-29, 75)),
    "Total Comprehensive Income attributable to",
    ("Owners of the Company", (47919, 82890)),
    ("Non-Controlling Interest", (7357, 7215)),
    "Earnings Per Equity Share of Face Value of ₹ 10 each",
    "Continuing Operations",
    ("Basic (in ₹)", (97.97, 89.48)),
    ("Diluted (in ₹)", (97.97, 88.37)),
    "Continuing and Discontinued Operations",
    ("Basic (in ₹)", (98.59, 92.0)),
    ("Diluted (in ₹)", (98.59, 90.86)),
]


def test_profit_chain_separates_continuing_and_total_profit():
    res = tags_by_label(stmt(RELIANCE_LIKE), "pl")
    assert tag_of(res, "Profit for the Year", 0) == "pl.pat_continuing"
    assert tag_of(res, "Profit for the Year", 1) == "pl.pat"
    assert tag_of(res, "Profit Before Tax") == "pl.pbt"
    assert tag_of(res, "Profit Before Exceptional Item and Tax") == "pl.pbt_before_exceptional"
    assert tag_of(res, "Profit Before Share of Profit / (Loss) of Associates and Joint Ventures, "
                       "Exceptional Item and Tax") == "pl.profit_before_assoc_exceptional"
    assert tag_of(res, "Total Comprehensive Income for the Year") == "pl.tci"
    assert tag_of(res, "Total Other Comprehensive Income for the Year (Net of Tax)") == "pl.oci_total"
    # the arithmetic, not the label, decided the two "Profit for the Year" rows
    hows = [h for lab, _, h in res if lab == "Profit for the Year"]
    assert hows == ["arithmetic", "arithmetic"]


def test_owner_splits_take_the_total_they_add_up_to():
    res = tags_by_label(stmt(RELIANCE_LIKE), "pl")
    assert [t for lab, t, _ in res if lab == "Owners of the Company"] == \
        ["pl.pat_owners", "pl.oci_owners", "pl.tci_owners"]
    assert [t for lab, t, _ in res if lab == "Non-Controlling Interest"] == \
        ["pl.pat_nci", "pl.oci_nci", "pl.tci_nci"]


def test_owner_splits_without_headings_use_arithmetic():
    rows = [("Total Income", (100, 90)), ("Other Expenses", (60, 55)), ("Total Expenses", (60, 55)),
            ("Profit before tax", (40, 35)), ("Current tax", (10, 9)), ("Profit for the year", (30, 26)),
            ("Total comprehensive income for the year", (30, 26)),
            ("Owners of the Company", (28, 25)), ("Non-controlling interests", (2, 1))]
    res = tags_by_label(stmt(rows), "pl")
    # PAT = TCI here: the nearest preceding total that the pair adds up to is TCI
    assert tag_of(res, "Owners of the Company") in ("pl.tci_owners", "pl.pat_owners")
    assert tag_of(res, "Non-controlling interests").endswith("_nci")


def test_no_pbt_line_when_tax_and_exceptional_items_come_in_one_step():
    """LEAD review 1: PAT = profit before exceptional items and tax + exceptional - tax, no PBT line."""
    rows = [("Total income", (1000, 900)), ("Other expenses", (800, 750)), ("Total expenses", (800, 750)),
            ("Profit before exceptional items and tax", (200, 150)), ("Exceptional items", (-20, 10)),
            ("Current tax", (40, 35)), ("Deferred tax", (5, 4)), ("Profit for the year", (135, 121))]
    res = tags_by_label(stmt(rows), "pl")
    assert tag_of(res, "Profit before exceptional items and tax") == "pl.pbt_before_exceptional"
    assert "pl.pbt" not in [t for _, t, _ in res]
    assert tag_of(res, "Profit for the year") == "pl.pat"
    assert tag_of(res, "Exceptional items") == "pl.exceptional"


def test_no_pbt_line_when_tax_and_share_of_associates_come_in_one_step():
    rows = [("Total income", (1000, 900)), ("Other expenses", (800, 750)), ("Total expenses", (800, 750)),
            ("Profit before share of profit of associates and tax", (200, 150)),
            ("Share of profit of associates", (12, 9)), ("Tax expense", (50, 40)),
            ("Profit for the year", (162, 119))]
    res = tags_by_label(stmt(rows), "pl")
    assert tag_of(res, "Profit before share of profit of associates and tax") == "pl.profit_before_assoc_exceptional"
    assert "pl.pbt" not in [t for _, t, _ in res]
    assert tag_of(res, "Share of profit of associates") == "pl.share_assoc_jv"


def test_chain_never_overrules_a_before_tax_label():
    """
    A line labelled "Profit before tax" keeps its synonym tag even where the chain would call it
    something else; the chain may only switch pat <-> pat_continuing (same family).
    """
    rows = [("Total income", (1000, 900)), ("Other expenses", (800, 750)), ("Total expenses", (800, 750)),
            ("Profit before tax", (200, 150)), ("Exceptional items", (-20, 10)),
            ("Tax expense", (45, 39)), ("Profit for the year", (135, 121))]
    res = tags_by_label(stmt(rows), "pl")
    assert tag_of(res, "Profit before tax") == "pl.pbt"
    assert [h for lab, _, h in res if lab == "Profit before tax"] == ["synonym"]


def test_share_of_associates_after_tax_is_tagged():
    rows = [("Total income", (1000, 900)), ("Other expenses", (800, 750)), ("Total expenses", (800, 750)),
            ("Profit before tax", (200, 150)), ("Tax expense", (50, 40)),
            ("Profit after tax before share of associates", (150, 110)),
            ("Add: Share of net profit of associates", (7, 5)), ("Profit for the year", (157, 115))]
    res = tags_by_label(stmt(rows), "pl")
    assert tag_of(res, "Add: Share of net profit of associates") == "pl.share_assoc_jv"
    assert tag_of(res, "Profit for the year") == "pl.pat"
    assert tag_of(res, "Profit after tax before share of associates") is None


OCI_ZERO = [("Total income", (100, 90)), ("Other expenses", (60, 55)), ("Total expenses", (60, 55)),
            ("Profit before tax", (40, 35)), ("Tax expense", (10, 9)), ("Profit for the year", (30, 26)),
            ("Other comprehensive income", (0, 0)), ("Total comprehensive income for the year", (30, 26))]


def test_owner_split_heading_decides():
    """LEAD review 2: with OCI = 0, PAT = TCI; the heading says which split it is."""
    rows = OCI_ZERO + ["Profit for the year attributable to", ("Owners of the Company", (28, 25)),
                       ("Non-controlling interests", (2, 1)),
                       "Total comprehensive income attributable to", ("Owners of the Company", (28, 25)),
                       ("Non-controlling interests", (2, 1))]
    res = tags_by_label(stmt(rows), "pl")
    assert [t for lab, t, _ in res if lab == "Owners of the Company"] == ["pl.pat_owners", "pl.tci_owners"]
    assert [t for lab, t, _ in res if lab == "Non-controlling interests"] == ["pl.pat_nci", "pl.tci_nci"]


def test_owner_split_without_heading_prefers_profit_on_a_tie():
    rows = OCI_ZERO + [("Owners of the Company", (28, 25)), ("Non-controlling interests", (2, 1))]
    res = tags_by_label(stmt(rows), "pl")
    assert tag_of(res, "Owners of the Company") == "pl.pat_owners"
    assert tag_of(res, "Non-controlling interests") == "pl.pat_nci"
    # a second unheaded pair is the next total that fits (OCI is 0, so TCI)
    rows2 = rows + [("Owners of the Company", (28, 25)), ("Non-controlling interests", (2, 1))]
    res2 = tags_by_label(stmt(rows2), "pl")
    assert [t for lab, t, _ in res2 if lab == "Owners of the Company"] == ["pl.pat_owners", "pl.tci_owners"]
    assert [t for lab, t, _ in res2 if lab == "Non-controlling interests"] == ["pl.pat_nci", "pl.tci_nci"]


def test_bare_attributable_to_headings_follow_the_arithmetic():
    """ADANIPORTS-like: three "Attributable to" headings that don't name their total."""
    rows = [("Total income", (100, 90)), ("Other expenses", (60, 55)), ("Total expenses", (60, 55)),
            ("Profit before tax", (40, 35)), ("Tax expense", (10, 9)), ("Profit for the Year (A)", (30, 26)),
            "Attributable to", ("Equity holders of the parent", (28, 25)), ("Non-controlling interests", (2, 1)),
            "Other Comprehensive Income", ("Re-measurement gains on defined benefit plans", (3, -1)),
            ("Total Other Comprehensive Income for the year (net of tax) (B)", (3, -1)),
            "Attributable to", ("Equity holders of the parent", (2, -1)), ("Non-controlling interests", (1, 0)),
            ("Total Comprehensive income for the year (net of tax) (A)+(B)", (33, 25)),
            "Attributable to", ("Equity holders of the parent", (30, 24)), ("Non-controlling interests", (3, 1))]
    res = tags_by_label(stmt(rows), "pl")
    assert [t for lab, t, _ in res if lab == "Equity holders of the parent"] == \
        ["pl.pat_owners", "pl.oci_owners", "pl.tci_owners"]
    assert [t for lab, t, _ in res if lab == "Non-controlling interests"] == ["pl.pat_nci", "pl.oci_nci", "pl.tci_nci"]


def test_exceptional_block_and_attributable_profit_lines():
    """ULTRACEMCO-like: an exceptional block whose line says "taxes", and profit split lines."""
    rows = [("Total income", (1000, 900)), ("Other expenses", (800, 750)), ("Total expenses", (800, 750)),
            ("Profit before exceptional items and tax", (200, 150)), "Exceptional Items",
            ("Rates and Taxes", (-16, None)), ("Profit before tax", (184, 150)), ("Current tax", (46, 37)),
            ("Profit for the year", (138, 113)),
            ("Profit attributable to non-controlling interest", (-1, -4)),
            ("Profit attributable to owners of the parent", (139, 117))]
    res = tags_by_label(stmt(rows), "pl")
    assert tag_of(res, "Rates and Taxes") == "pl.exceptional"
    assert tag_of(res, "Profit before exceptional items and tax") == "pl.pbt_before_exceptional"
    assert tag_of(res, "Profit before tax") == "pl.pbt"
    assert tag_of(res, "Profit for the year") == "pl.pat"
    assert tag_of(res, "Profit attributable to owners of the parent") == "pl.pat_owners"
    assert tag_of(res, "Profit attributable to non-controlling interest") == "pl.pat_nci"


def test_conflicts_are_reported_outside_the_rows():
    rows = [("Total income", (100, 90)), ("Other expenses", (60, 55)), ("Total expenses", (60, 55)),
            ("Profit before tax", (40, 35)), ("Profit before tax", (40, 35)), ("Tax expense", (10, 9)),
            ("Profit for the year", (30, 26))]
    found = []
    out = tagging.tag_statement(stmt(rows), "pl", synonyms={}, conflicts=found)
    assert all(set(o) == {"tag", "how", "parent", "section"} for o in out)
    assert [c["tag"] for c in found] == ["pl.pbt"] and len(found[0]["rows"]) == 2
    assert [o["tag"] for o in out].count("pl.pbt") == 1


def test_eps_variants_follow_their_heading():
    res = tags_by_label(stmt(RELIANCE_LIKE), "pl")
    assert [t for lab, t, _ in res if lab == "Basic (in ₹)"] == ["pl.eps_basic_continuing", "pl.eps_basic"]
    assert [t for lab, t, _ in res if lab == "Diluted (in ₹)"] == ["pl.eps_diluted_continuing", "pl.eps_diluted"]


def test_eps_before_exceptional_items_stays_untagged():
    rows = ["Earnings per equity share", ("Basic - After Exceptional Items", (10.0, 9.0)),
            ("Basic - Before Exceptional Items", (9.5, 8.0))]
    res = tags_by_label(stmt(rows), "pl")
    assert tag_of(res, "Basic - After Exceptional Items") == "pl.eps_basic"
    assert tag_of(res, "Basic - Before Exceptional Items") is None


def test_repeated_profit_without_discontinued_figures():
    rows = [("Total income", (100, 90)), ("Other expenses", (60, 55)), ("Total expenses", (60, 55)),
            ("Profit before tax", (40, 35)), ("Tax expense", (10, 9)),
            ("Profit for the year from continuing operations", (30, 26)),
            ("Profit/(loss) from discontinued operations", (None, None)),
            ("Profit for the period / year", (30, 26))]
    res = tags_by_label(stmt(rows), "pl")
    assert tag_of(res, "Profit for the year from continuing operations") == "pl.pat_continuing"
    assert tag_of(res, "Profit for the period / year") == "pl.pat"


def test_expense_lines_take_their_parent_from_the_total():
    rows = [("Revenue from operations", (100, 90)), ("Total income", (100, 90)),
            ("Cost of materials consumed", (30, 28)), ("Power and fuel", (20, 18)),
            ("Other expenses", (10, 9)), ("Total expenses", (60, 55)), ("Profit before tax", (40, 35)),
            ("Current tax", (10, 9)), ("Profit for the year", (30, 26))]
    out = tagging.tag_statement(stmt(rows), "pl", synonyms={})
    power = out[3]
    assert power["tag"] is None and power["parent"] == "pl.total_expenses"


def test_balance_sheet_sections_decide_shared_labels():
    rows = ["ASSETS", "Non-current assets", ("Property, plant and equipment", (100, 90)),
            ("Investments", (10, 9)), ("Other assets", (5, 4)), ("Total non-current assets", (115, 103)),
            "Current assets", ("Inventories", (20, 18)), ("Investments", (7, 6)), ("Cash and cash equivalents", (8, 7)),
            ("Other assets", (3, 2)), ("Total current assets", (38, 33)), ("Total assets", (153, 136)),
            "EQUITY AND LIABILITIES", "Equity", ("Equity share capital", (10, 10)), ("Other equity", (90, 80)),
            ("Total equity", (100, 90)), "Non-current liabilities", ("Borrowings", (30, 25)),
            ("Total non-current liabilities", (30, 25)), "Current liabilities", ("Borrowings", (8, 7)),
            ("Trade payables", (15, 14)), ("Total current liabilities", (23, 21)),
            ("Total equity and liabilities", (153, 136))]
    res = tags_by_label(stmt(rows), "bs")
    assert [t for lab, t, _ in res if lab == "Investments"] == ["bs.nc_investments", "bs.c_investments"]
    assert [t for lab, t, _ in res if lab == "Borrowings"] == ["bs.nc_borrowings", "bs.c_borrowings"]
    assert [t for lab, t, _ in res if lab == "Other assets"] == ["bs.other_nc_assets", "bs.other_c_assets"]
    assert tag_of(res, "Total equity and liabilities") == "bs.equity_liabilities_total"


def test_unlabelled_total_from_its_parts():
    rows = ["Equity", ("Equity share capital", (10, 10)), ("Other equity", (90, 80)),
            ("Equity attributable to the shareholders", (100, 90)), ("Non-controlling interests", (5, 4)),
            ("Total equity", (105, 94))]
    res = tags_by_label(stmt(rows), "bs")
    assert tag_of(res, "Equity attributable to the shareholders") == "bs.equity_owners"


CASH_FLOW = [
    "Cash flow from operating activities",
    ("Profit before tax", (100, 90)),
    "Adjustments for",
    ("Depreciation and amortisation expense", (20, 18)),
    ("Finance costs", (5, 4)),
    ("Operating profit before working capital changes", (125, 112)),
    "Changes in working capital",
    ("Trade receivables", (-10, -8)),
    ("Cash generated from operations", (115, 104)),
    ("Income taxes paid", (-25, -22)),
    ("Net cash from operating activities (A)", (90, 82)),
    "Cash flow from investing activities",
    ("Purchase of property, plant and equipment", (-40, -35)),
    ("Net cash used in investing activities (B)", (-40, -35)),
    "Cash flow from financing activities",
    ("Finance costs", (-6, -5)),
    ("Dividends paid", (-30, -28)),
    ("Net cash used in financing activities (C)", (-36, -33)),
    ("Net increase in cash and cash equivalents (A+B+C)", (14, 14)),
    ("Cash and cash equivalents at the beginning of the year", (50, 36)),
    ("Cash and cash equivalents at the end of the year", (64, 50)),
]


def test_cash_flow_roles():
    res = tags_by_label(stmt(CASH_FLOW), "cf")
    assert tag_of(res, "Profit before tax") == "cf.start_pbt"
    assert tag_of(res, "Net cash from operating activities (A)") == "cf.cfo"
    assert tag_of(res, "Net cash used in investing activities (B)") == "cf.cfi"
    assert tag_of(res, "Net cash used in financing activities (C)") == "cf.cff"
    assert tag_of(res, "Net increase in cash and cash equivalents (A+B+C)") == "cf.net_change"
    assert tag_of(res, "Cash and cash equivalents at the end of the year") == "cf.cash_closing"
    assert tag_of(res, "Trade receivables") == "cf.wc_receivables"
    # "Finance costs" is an adjustment in the operating section, interest paid under financing
    assert [t for lab, t, _ in res if lab == "Finance costs"] == ["cf.adj_finance_costs", "cf.interest_paid"]


def test_one_tag_per_row_and_per_report():
    for rows, kind in ((RELIANCE_LIKE, "pl"), (CASH_FLOW, "cf")):
        out = tagging.tag_rows(stmt(rows), kind, synonyms={})
        tags = [t for t, _ in out if t]
        assert len(tags) == len(set(tags))
        assert all(h in ("synonym", "arithmetic", "position") for t, h in out if t)
        assert all(h is None for t, h in out if not t)


def test_tag_rows_shape_and_input_unchanged():
    p = stmt(RELIANCE_LIKE)
    before = copy.deepcopy(p)
    out = tagging.tag_rows(p, "pl", synonyms={})
    assert len(out) == len(p["rows"]) and all(len(x) == 2 for x in out)
    assert p == before
    # headings are never tagged
    assert all(t is None for r, (t, _) in zip(p["rows"], out) if r["is_header"])


def test_footing_groups_from_the_parser_are_used():
    import quality
    p = stmt(RELIANCE_LIKE)
    quality.check_statement("pl", p)  # what extract_report leaves: rows with "groups"
    assert any(r.get("groups") for r in p["rows"])
    res = tags_by_label(p, "pl")
    assert tag_of(res, "Profit for the Year", 0) == "pl.pat_continuing"
    assert tag_of(res, "Profit for the Year", 1) == "pl.pat"


def test_empty_and_missing_statements():
    assert tagging.tag_rows(None, "pl") == []
    assert tagging.tag_rows({"years": [2023], "rows": []}, "bs") == []


def test_missing_synonyms_file_is_empty(tmp_path):
    assert tagging.load_synonyms(str(tmp_path / "synonyms.json")) == {}
    assert os.path.basename(tagging.SYNONYMS_FILE) == "synonyms.json"


def test_engine_never_reads_pending_synonyms():
    import re
    with open(tagging.__file__, encoding="utf-8") as f:
        src = f.read()
    # no path to the pending file (the queue's note may name it, as a pointer for the resolvers)
    assert not re.search(r"(join|open)\([^)]*synonyms_pending", src)
    assert tagging.SYNONYMS_FILE.endswith(os.path.join("engine", "synonyms.json"))


def test_approved_synonyms_are_used_first(tmp_path):
    path = tmp_path / "synonyms.json"
    path.write_text(json.dumps({"entries": [
        {"statement": "pl", "label_a": "power and fuel", "label_b": "power fuel and water",
         "proposed_id": "pl.other_expenses"},
        {"statement": "pl", "label_a": "income from operations", "label_b": "turnover", "proposed_id": None},
        {"statement": "pl", "label_a": "ambiguous line", "label_b": "x", "proposed_id": "pl.employee"},
        {"statement": "pl", "label_a": "ambiguous line", "label_b": "y", "proposed_id": "pl.dna"},
    ]}), encoding="utf-8")
    syn = tagging.load_synonyms(str(path))
    assert syn[("pl", tagging.canon("Power, fuel and water"))] == "pl.other_expenses"
    assert syn[("pl", "turnover")] == "pl.revenue_ops"  # the id a seed label gives the other side
    assert ("pl", "ambiguous line") not in syn  # approved for two ids: no evidence
    rows = [("Turnover", (100, 90)), ("Total income", (100, 90))]
    res = tags_by_label(stmt(rows), "pl", synonyms=syn)
    assert tag_of(res, "Turnover") == "pl.revenue_ops"


def test_approved_pairs_never_tag_generic_labels(tmp_path):
    path = tmp_path / "synonyms.json"
    path.write_text(json.dumps({"entries": [
        {"statement": "cf", "label_a": "operating profit before working capital changes", "label_b": "subtotal",
         "proposed_id": "cf.op_profit_before_wc"},
        {"statement": "pl", "label_a": "profit year", "label_b": "year", "proposed_id": "pl.pat"}]}), encoding="utf-8")
    syn = tagging.load_synonyms(str(path))
    assert ("cf", "subtotal") not in syn and ("pl", "year") not in syn
    assert syn[("cf", "operating profit before working capital change")] == "cf.op_profit_before_wc"


def test_profit_label_inside_the_tax_block_is_not_profit():
    """IRCTC-like: "For the year" under Current tax must not take pl.pat from the real profit line."""
    syn = {("pl", "year"): "pl.pat"}  # as a wrong approved pair would give (load_synonyms now refuses it)
    rows = [("Total income", (100, 90)), ("Other expenses", (60, 55)), ("Total expenses", (60, 55)),
            ("Profit before tax", (40, 35)), "Tax expense", "Current tax", ("For the year", (9, 8)),
            ("For earlier years", (1, 1)), ("Profit for the period", (30, 26))]
    res = tags_by_label(stmt(rows), "pl", synonyms=syn)
    assert tag_of(res, "Profit for the period") == "pl.pat"
    assert tag_of(res, "For the year") is None


def test_canon_normalises_wording():
    assert tagging.canon("Profit/(Loss) before tax") == tagging.canon("Profit before tax")
    assert tagging.canon("Finance Costs (Refer Note 32)") == tagging.canon("Finance cost")
    assert tagging.canon("Profit for the period") == tagging.canon("Profit for the year")


def test_queue_lists_untagged_rows_with_context(tmp_path):
    rows = [("Revenue from operations", (100, 90)), ("Total income", (100, 90)),
            ("Cost of materials consumed", (30, 28)), ("Power and fuel", (20, 18)),
            ("Other expenses", (10, 9)), ("Total expenses", (60, 55))]
    p = stmt(rows)
    p["pages"] = [212]
    tags = tagging.tag_statement(p, "pl", synonyms={})
    q = tagging.queue_entries(p, "pl", tags, company="TEST", fy=2023)
    assert [e["label"] for e in q] == ["Power and fuel"]
    e = q[0]
    assert e["prev"] == "Cost of materials consumed" and e["next"] == "Other expenses"
    assert e["values"] == {"2023": 20, "2022": 18} and e["pages"] == [212]
    assert e["company"] == "TEST" and e["fy"] == 2023 and e["parent"] == "pl.total_expenses"
    other = dict(e, company="OTHER", fy=2024, values={"2024": 21})
    doc = tagging.write_queue(q + q + [other], path=str(tmp_path / "q.json"), sets=["TEST"])
    on_disk = json.loads((tmp_path / "q.json").read_text(encoding="utf-8"))
    assert on_disk["labels"] == 1 and on_disk["rows"] == 3 == doc["rows"]
    x = on_disk["entries"][0]  # a label at 2 companies: count, companies, parent, 2 examples
    assert x["l"] == "Power and fuel" and x["n"] == 3 and x["c"] == 2 and x["co"] == ["OTHER", "TEST"]
    assert x["p"] == "pl.total_expenses"
    assert x["ex"] == [["TEST", 2023, 212, "Cost of materials consumed", "Other expenses", 20],
                       ["OTHER", 2024, 212, "Cost of materials consumed", "Other expenses", 21]]
    # a label at one company only goes to "singles", by company
    tagging.write_queue(q, path=str(tmp_path / "q1.json"))
    one = json.loads((tmp_path / "q1.json").read_text(encoding="utf-8"))
    assert one["entries"] == [] and one["singles"] == {"TEST": [["pl", "Power and fuel", 1, "total_expenses", 2023, 212]]}


def test_queue_file_is_compact(tmp_path):
    e = {"company": "C", "fy": 2023, "scope": "consolidated", "statement": "cf", "pages": ["10"], "label": "x",
         "norm": "x", "parent": None, "section": None, "heading": None, "prev": "a" * 200, "next": None,
         "unit": "crore", "values": {"2023": 1.0}}
    entries = [dict(e, company=f"C{i}", label=f"Line {k}", norm=f"line {k}") for k in range(50) for i in range(4)]
    tagging.write_queue(entries, path=str(tmp_path / "q.json"))
    text = (tmp_path / "q.json").read_text(encoding="utf-8")
    assert len(text.splitlines()) < 60  # one line per label
    assert "a" * 40 not in text  # neighbour labels are shortened


def test_per_share_tags():
    assert tagging.is_per_share_tag("pl.eps_basic_continuing")
    assert tagging.is_per_share_tag("pl.shares_basic") and tagging.is_per_share_tag("pl.face_value")
    assert not tagging.is_per_share_tag("pl.pat") and not tagging.is_per_share_tag(None)


def test_every_concept_seed_label_tags_itself_somewhere():
    """Each concept's own label, alone in a statement, is recognised (sanity check of concepts.json)."""
    cs = tagging.concepts()
    missed = []
    for c in cs.items:
        key = (c["statement"], tagging.canon(c["label"]))
        if len(cs.seed.get(key, ())) == 1:
            continue
        missed.append(c["id"])
    # labels shared by several concepts are decided by the section, by design
    assert set(missed) <= {x for x in cs.by_id if any(len(v) > 1 and x in v for v in cs.seed.values())}
