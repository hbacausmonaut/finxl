"""
Row building (PARSER_PLAN 1.2-1.5, agent C): wrapped labels, page furniture, tables printed
under the cash flow, and the period-end month of an opening-balance column. Synthetic rows
and lines only, no PDFs.

Run: .venv/Scripts/python -m pytest dev/tests/test_rows.py -q
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))

import fitz  # noqa: E402

import ar_extract as ax  # noqa: E402


def row(label, vals=None, y=0.0, x0=50.0, h=12.0):
    vals = vals or [None, None]
    return {"label": label, "x0": x0, "values": vals, "has_val": any(v is not None for v in vals), "y": y, "h": h}


def labels(rows):
    return [r["label"] for r in rows]


# ── 1.2 wrapped labels ────────────────────────────────────────────────────────
def test_heading_wrapped_over_two_lines_without_amounts():
    rows = ax.merge_wrapped([row("Items that will be reclassified subsequently to", y=100),
                             row("profit or loss", y=112),
                             row("Exchange differences on translation", [5.0, 6.0], y=124, x0=60)])
    assert labels(rows) == ["Items that will be reclassified subsequently to profit or loss",
                            "Exchange differences on translation"]


def test_heading_continued_by_bracketed_qualifier():
    rows = ax.merge_wrapped([row("Other comprehensive income/(expense)", y=100),
                             row("(including share of other comprehensive income of joint venture)", y=112),
                             row("Remeasurement gains", [1.0, 2.0], y=124)])
    assert labels(rows)[0] == ("Other comprehensive income/(expense) (including share of other "
                               "comprehensive income of joint venture)")


def test_amounts_centred_between_two_label_lines():
    # "PROFIT BEFORE ... FROM CONTINUING" / amounts 6pt lower / "OPERATIONS" 12pt lower
    rows = ax.merge_wrapped([row("PROFIT BEFORE EXCEPTIONAL ITEMS AND TAX FROM CONTINUING", y=389.1),
                             row("", [14047.0, 14081.0], y=395.1),
                             row("OPERATIONS", y=401.1),
                             row("Exceptional items", [-235.0, 347.0], y=413.9, x0=65)])
    assert labels(rows) == ["PROFIT BEFORE EXCEPTIONAL ITEMS AND TAX FROM CONTINUING OPERATIONS", "Exceptional items"]
    assert rows[0]["values"] == [14047.0, 14081.0]
    assert "_val_y" not in rows[0]


def test_next_heading_is_not_a_continuation():
    # amounts on their own line under a wrapped label, then a real heading one row-pitch further down
    rows = ax.merge_wrapped([row("Profit before tax", y=100),
                             row("", [10.0, 9.0], y=100.5),
                             row("TAX EXPENSE", y=113),
                             row("Current tax", [3.0, 2.0], y=126, x0=60)])
    assert labels(rows) == ["Profit before tax", "TAX EXPENSE", "Current tax"]


def test_separate_headings_stay_separate():
    rows = ax.merge_wrapped([row("OTHER COMPREHENSIVE INCOME", y=100),
                             row("Items that will not be reclassified to profit or loss", y=112, x0=60),
                             row("Remeasurements", [1.0, 2.0], y=124, x0=70)])
    assert labels(rows) == ["OTHER COMPREHENSIVE INCOME", "Items that will not be reclassified to profit or loss",
                            "Remeasurements"]


def test_attributable_to_list_is_not_joined():
    rows = ax.merge_wrapped([row("Profit for the year attributable to:", y=100),
                             row("owners of the Company", [5.0, 4.0], y=112, x0=60)])
    assert labels(rows) == ["Profit for the year attributable to:", "owners of the Company"]


# ── 1.3 page furniture ───────────────────────────────────────────────────────
RECT = fitz.Rect(0, 0, 595, 842)


def line(text, y):
    out, x = [], 300.0
    for t in text.split():
        out.append((x, y - 4, x + 6 * len(t), y + 4, t))
        x += 6 * len(t) + 4
    return out


def test_page_range_strip_is_furniture():
    assert ax.is_page_furniture(line("1 ‒ 46 47 ‒ 183 184 ‒ 257 258 ‒ 439", 40), RECT)


def test_navigation_strip_with_page_numbers_is_furniture():
    assert ax.is_page_furniture(line("Corporate 02 Management 55 148 Financial 256 Notice", 30), RECT)


def test_years_and_amounts_in_the_top_band_are_not_furniture():
    assert not ax.is_page_furniture(line("Note 2025 2024", 40), RECT)
    assert not ax.is_page_furniture(line("Other income 28 751 1,017", 40), RECT)
    assert not ax.is_page_furniture(line("1 ‒ 46 47 ‒ 183", 400), RECT)  # mid-page: not the band


def test_carried_forward_lines():
    assert ax.CARRIED_RE.match("Carried forward - Other comprehensive income")
    assert ax.CARRIED_RE.match("Brought forward")
    assert not ax.CARRIED_RE.match("Balance brought forward from previous year")


def test_glued_column_header():
    assert ax.is_column_header("Current Year PreviousYear")


# ── 1.4 rows from another table under the cash flow ───────────────────────────
def test_cash_flow_reconciliation_tail_dropped():
    rows = [row("Net increase in cash and cash equivalents", [1.0, 2.0]),
            row("Cash and cash equivalents at the end of the year", [10.0, 9.0]),
            row("Cash and cash equivalents comprise:"),
            row("Balances with banks", [10.0, 9.0]),
            row("Borrowings"),
            row("[(liabilities) / asset]"),
            row("Opening balance", [100.0, None]),
            row("Changes from financing cash flows", [-40.0, None]),
            row("Closing balance", [60.0, None])]
    assert labels(ax.trim_cash_flow_tail(rows)) == labels(rows[:4])


def test_cash_flow_without_reconciliation_untouched():
    rows = [row("Cash and cash equivalents at the end of the year", [10.0, 9.0]),
            row("Supplementary information:"),
            row("Restricted cash balance", [1.0, 1.0])]
    assert ax.trim_cash_flow_tail(rows) == rows


def test_reconciliation_rows_without_closing_line_kept():
    rows = [row("Opening balance", [1.0, 2.0]), row("Closing balance", [3.0, 4.0])]
    assert ax.trim_cash_flow_tail(rows) == rows


# ── 1.5 period header ────────────────────────────────────────────────────────
def months_of(text):
    toks = text.split()
    return [m for i in range(len(toks)) for m in [ax.header_month(toks, i)] if m]


def test_year_end_dates():
    assert months_of("As at 31st March, 2017") == [3]
    assert months_of("31.03.2025") == [3]
    assert months_of("As at 31st December 2022") == [12]


def test_opening_balance_date_is_the_previous_year_end():
    assert months_of("As at 1st April, 2015") == [3]   # RELIANCE FY2017: "Apr 2015" in the header
    assert months_of("April 1, 2015") == [3]
    assert months_of("01.04.2015") == [3]
    assert months_of("As at 1st January 2016") == [12]


def test_pl_page_after_balance_sheet_dropped():
    rows = [row("Total assets", [100.0, 90.0]),
            row("Total equity and liabilities", [100.0, 90.0]),
            row("Revenue"), row("Revenue from operations", [50.0, None]),
            row("Other income", [1.0, None]), row("Total income", [51.0, None])]
    assert labels(ax.trim_after_balance_sheet(rows)) == ["Total assets", "Total equity and liabilities"]


def test_liabilities_first_balance_sheet_kept():
    rows = [row("Total equity and liabilities", [100.0, 90.0]),
            row("Assets"), row("Non-current assets"), row("Property, plant and equipment", [40.0, 30.0]),
            row("Other financial assets", [1.0, 1.0]), row("Total assets", [100.0, 90.0]),
            row("Other income", [2.0, 1.0])]
    assert ax.trim_after_balance_sheet(rows) == rows


def test_reconciliation_continued_on_next_page_without_heading():
    rows = [row("Cash and Cash Equivalents as at the end of year", [10.0, 9.0]),
            row("Non Convertible Debentures", [6.7, 284638.8]),
            row("Working capital loan from banks", [770.0, 44877.0]),
            row("Total", [9583.0, 1120293.9])]
    assert labels(ax.trim_cash_flow_tail(rows)) == ["Cash and Cash Equivalents as at the end of year"]


def test_statement_name_line_ends_the_label_above():
    rows = ax.merge_wrapped([row("Cash flow from operating activities"),
                             row("Net Profit Before Tax as per", [10.0, 9.0], y=12),
                             row("Statement of Profit and Loss", y=24),
                             row("Adjusted for", y=36)])
    assert labels(rows) == ["Cash flow from operating activities",
                            "Net Profit Before Tax as per Statement of Profit and Loss", "Adjusted for"]


def test_page_title_is_not_joined():
    rows = ax.merge_wrapped([row("Overview Review Statements"), row("STATEMENT OF PROFIT AND LOSS", y=12),
                             row("Revenue from operations", [1.0, 2.0], y=24)])
    assert labels(rows)[:2] == ["Overview Review Statements", "STATEMENT OF PROFIT AND LOSS"]


def test_policy_line():
    assert ax.POLICY_RE.match("Summary of significant accounting policies (Note 1)")
    assert ax.POLICY_RE.match("Material accounting policies")


def test_reconciliation_header_with_interleaved_words():
    rows = [row("Cash and cash equivalents at the end of the year", [10.0, 9.0]),
            row("Cash on hand", [1.0, 1.0]),
            row("Opening Cash flows Non cash Closing"),
            row("balance changes balance"),
            row("Non-current borrowings", [5.0, 4.0])]
    assert labels(ax.trim_cash_flow_tail(rows)) == labels(rows[:2])
    rows[2] = row("Movement in financial liabilities Non current Current Finance lease")
    assert labels(ax.trim_cash_flow_tail(rows)) == labels(rows[:2])


def test_enumerated_line_after_centred_label_is_a_new_item():
    rows = ax.merge_wrapped([row("(a) Total Outstanding dues of Micro Enterprises and Small", y=444.6, x0=715),
                             row("", [411.33, 257.87], y=449.4),
                             row("Enterprises", y=454.2, x0=732),
                             row("(b) Total Outstanding dues of creditors other than Micro", y=465.7, x0=715),
                             row("", [1438.33, 1137.86], y=470.5),
                             row("Enterprises and Small Enterprises", y=475.3, x0=732)])
    assert labels(rows) == ["(a) Total Outstanding dues of Micro Enterprises and Small Enterprises",
                            "(b) Total Outstanding dues of creditors other than Micro Enterprises and Small Enterprises"]


# ── rule 7: statements of a subsidiary / the other scope ───────────────────────
def test_consolidated_cash_flow_after_a_long_equity_statement_stays():
    # plain standalone set on pages 0-2; labelled consolidated BS/P&L on 10-11; equity statement
    # on 12-15; consolidated cash flow headed only "Cash Flow Statement" on 16
    raw = [(0, "bs", None, None), (1, "pl", None, None), (2, "cf", None, None),
           (10, "bs", "consolidated", None), (11, "pl", "consolidated", None), (16, "cf", None, None)]
    cands = {("standalone", "bs"): [0], ("standalone", "pl"): [1], ("standalone", "cf"): [2],
             ("consolidated", "bs"): [10], ("consolidated", "pl"): [11], ("consolidated", "cf"): [16]}
    soce = {12, 13, 14, 15}

    def dist(i, j):
        a, b = sorted((i, j))
        return b - a - sum(1 for s in soce if a < s < b)

    out = ax.keep_near_labelled(raw, cands, dist)
    assert out[("consolidated", "cf")] == [16]
    assert out[("standalone", "cf")] == [2]


def test_subsidiary_statement_far_from_the_labelled_set_is_dropped():
    raw = [(5, "pl", "standalone", None), (6, "bs", "standalone", None),
           (40, "pl", None, None), (70, "pl", "consolidated", None), (71, "bs", "consolidated", None)]
    cands = {("standalone", "pl"): [5], ("standalone", "bs"): [6],
             ("consolidated", "pl"): [40, 70], ("consolidated", "bs"): [71]}
    out = ax.keep_near_labelled(raw, cands, lambda i, j: abs(i - j))
    assert out[("consolidated", "pl")] == [70]
    assert out[("standalone", "pl")] == [5]   # both scopes labelled: not moved there either


def test_bottom_aligned_amounts_are_not_a_centred_wrap():
    # amounts 4pt below their own label: two separate rows
    rows = ax.merge_wrapped([row("Trade receivables", y=100), row("", [10.0, 20.0], y=104),
                             row("Cash and cash equivalents", y=112), row("", [5.0, 6.0], y=116)])
    assert [(r["label"], r["values"]) for r in rows] == [("Trade receivables", [10.0, 20.0]),
                                                         ("Cash and cash equivalents", [5.0, 6.0])]


# ── rule 8: legacy-font words ─────────────────────────────────────────────────
def test_hindi_legacy_font_word_dropped_ligature_kept():
    words = "Revenue foÙkh; from operations".split()
    assert " ".join(w for w in words if not ax.legacy_word(w)) == "Revenue from operations"
    words = "Other ƪnancial assets".split()
    assert [w for w in words if not ax.legacy_word(w)] == words


def test_bonds_in_cash_components_kept():
    rows = [row("Cash and cash equivalents at the end of the year", [10.0, 9.0]),
            row("Cash and cash equivalents comprise:"),
            row("Balances with banks", [6.0, 5.0]),
            row("Investment in bonds with original maturity of less than 3 months", [4.0, 4.0]),
            row("Total", [10.0, 9.0])]
    assert ax.trim_cash_flow_tail(rows) == rows


def test_borrowing_instruments_after_closing_line():
    for lab in ("Non Convertible Debentures", "Foreign Currency Term Loan (FCTL)", "Rupee Term Loans",
                "Commercial Papers", "Foreign Currency Bonds", "Long-term borrowings"):
        assert ax.RECON_RE.search(lab), lab


def test_two_headings_after_a_conjunction_stay_apart():
    rows = ax.merge_wrapped([row("Exceptional items and", y=100), row("Tax expense", y=112),
                             row("Current tax", [3.0, 2.0], y=124, x0=60)])
    assert labels(rows) == ["Exceptional items and", "Tax expense", "Current tax"]


def test_heading_wrapped_after_a_preposition_joins():
    rows = ax.merge_wrapped([row("Item that will not be reclassified to Consolidated Statement of", y=100),
                             row("Profit and Loss", y=112), row("Remeasurement", [1.0, 2.0], y=124, x0=60)])
    assert labels(rows)[0] == "Item that will not be reclassified to Consolidated Statement of Profit and Loss"


def test_period_range_gives_its_end_month():
    assert months_of("1st January 2024 to 31st March 2025") == [3]
    assert months_of("01.01.2024 to 31.03.2025") == [3]


def test_header_date_line_vs_line_item_with_a_month():
    assert ax.header_date_line("March 31, Flows changes March 2023 2022".split())
    assert ax.header_date_line("As at 31st March 2025 2024".split())
    assert not ax.header_date_line("Dividend for year ended March 2024 2021 1998".split())


def test_brought_forward_line_items_kept():
    assert not ax.CARRIED_RE.match("Brought forward losses set off")
    assert ax.CARRIED_RE.match("Carried forward - Other comprehensive income")
    assert ax.CARRIED_RE.match("Brought forward")


def test_word_repairing_to_a_non_word_dropped():
    assert not ax.legacy_word("ProǇt")          # -> "Profit"
    assert not ax.legacy_word("reclassiǇed")    # -> "reclassified"
    assert ax.legacy_word("expense/(EeneǇt)")   # -> "expense/(EeneLJt)": not a word
