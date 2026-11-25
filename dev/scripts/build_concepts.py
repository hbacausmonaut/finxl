"""
build_concepts.py: writes engine/concepts.json, the tag list for item 7 Phase 2 (PARSER_PLAN 2.1).

The standard line items of non-financial Ind AS statements (Schedule III, Division II), one tag per
meaning. Continuing, discontinued and total profit are separate tags. Each concept:
    id         "<statement>.<name>"
    statement  pl | bs | cf
    label      display name
    parent     the line it sits under (None for top level)
    sign       +1 if it adds to its parent, -1 if it is deducted
    sum_of     ids that add up to it (its arithmetic role); [] if it is a leaf
    labels     a few seed labels (as printed). The full vocabulary comes from synonym mining (2.2).

Edit the table below, then run:  python dev/scripts/build_concepts.py
"""

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "engine", "concepts.json")

# (id, label, parent, sign, sum_of, seed labels)
P = [
    # ── Statement of profit and loss ─────────────────────────────────────────
    ("pl.revenue_ops", "Revenue from operations", "pl.total_income", 1, [], ["Revenue from operations", "Income from operations", "Revenue from operations (net)"]),
    ("pl.sale_products", "Sale of products", "pl.revenue_ops", 1, [], ["Sale of products", "Sales", "Value of sales"]),
    ("pl.sale_services", "Sale of services", "pl.revenue_ops", 1, [], ["Sale of services", "Income from services"]),
    ("pl.other_operating_revenue", "Other operating revenue", "pl.revenue_ops", 1, [], ["Other operating revenue", "Other operating revenues", "Other operating income"]),
    ("pl.gross_revenue", "Gross revenue (before indirect taxes)", "pl.revenue_ops", 1, [], ["Value of sales & services (revenue)", "Gross revenue from operations"]),
    ("pl.indirect_taxes_on_revenue", "Less: GST / excise recovered", "pl.revenue_ops", -1, [], ["Less: GST recovered", "Less: Excise duty / service tax recovered"]),
    ("pl.other_income", "Other income", "pl.total_income", 1, [], ["Other income", "Other income, net"]),
    ("pl.total_income", "Total income", None, 1, ["pl.revenue_ops", "pl.other_income"], ["Total income", "Total revenue"]),

    ("pl.cost_materials", "Cost of materials consumed", "pl.total_expenses", 1, [], ["Cost of materials consumed", "Cost of raw materials consumed", "Raw materials consumed"]),
    ("pl.purchases_stock", "Purchases of stock-in-trade", "pl.total_expenses", 1, [], ["Purchases of stock-in-trade", "Purchase of traded goods"]),
    ("pl.change_inventories", "Changes in inventories", "pl.total_expenses", 1, [], ["Changes in inventories of finished goods, work-in-progress and stock-in-trade", "(Increase)/decrease in inventories"]),
    ("pl.excise_duty", "Excise duty", "pl.total_expenses", 1, [], ["Excise duty", "Excise duty on sale of goods"]),
    ("pl.employee", "Employee benefits expense", "pl.total_expenses", 1, [], ["Employee benefits expense", "Employee benefit expenses", "Employee cost"]),
    ("pl.finance_costs", "Finance costs", "pl.total_expenses", 1, [], ["Finance costs", "Finance cost", "Interest and finance charges"]),
    ("pl.dna", "Depreciation and amortisation", "pl.total_expenses", 1, [], ["Depreciation and amortisation expense", "Depreciation and amortization expenses", "Depreciation, amortisation and depletion expense"]),
    ("pl.impairment", "Impairment losses", "pl.total_expenses", 1, [], ["Impairment loss on financial assets", "Impairment losses"]),
    ("pl.other_expenses", "Other expenses", "pl.total_expenses", 1, [], ["Other expenses"]),
    ("pl.total_expenses", "Total expenses", None, 1, ["pl.cost_materials", "pl.purchases_stock", "pl.change_inventories", "pl.excise_duty", "pl.employee", "pl.finance_costs", "pl.dna", "pl.impairment", "pl.other_expenses"], ["Total expenses"]),

    ("pl.profit_before_assoc_exceptional", "Profit before share of associates/JVs, exceptional items and tax", None, 1, ["pl.total_income", "pl.total_expenses"], ["Profit before share of profit/(loss) of associates and joint ventures, exceptional items and tax"]),
    ("pl.share_assoc_jv", "Share of profit/(loss) of associates and joint ventures", None, 1, [], ["Share of profit/(loss) of associates and joint ventures", "Share of net profit of associates and joint ventures accounted for using the equity method"]),
    ("pl.pbt_before_exceptional", "Profit before exceptional items and tax", None, 1, ["pl.total_income", "pl.total_expenses", "pl.share_assoc_jv"], ["Profit before exceptional items and tax", "Profit before exceptional item and tax"]),
    ("pl.exceptional", "Exceptional items", None, 1, [], ["Exceptional items", "Exceptional item"]),
    ("pl.pbt", "Profit before tax", None, 1, ["pl.pbt_before_exceptional", "pl.exceptional"], ["Profit before tax", "Profit/(loss) before tax"]),
    ("pl.tax_current", "Current tax", "pl.tax_total", 1, [], ["Current tax"]),
    ("pl.tax_deferred", "Deferred tax", "pl.tax_total", 1, [], ["Deferred tax", "Deferred tax charge/(credit)"]),
    ("pl.tax_earlier_years", "Tax relating to earlier years", "pl.tax_total", 1, [], ["Tax relating to earlier years", "Tax adjustments of earlier years"]),
    ("pl.tax_total", "Total tax expense", None, 1, ["pl.tax_current", "pl.tax_deferred", "pl.tax_earlier_years"], ["Total tax expense", "Tax expense", "Income tax expense"]),
    ("pl.pat_continuing", "Profit from continuing operations", None, 1, ["pl.pbt", "pl.tax_total"], ["Profit for the year from continuing operations", "Profit from continuing operations"]),
    ("pl.discontinued_pbt", "Profit before tax from discontinued operations", "pl.pat_discontinued", 1, [], ["Profit/(loss) from discontinued operations before tax"]),
    ("pl.discontinued_tax", "Tax on discontinued operations", "pl.pat_discontinued", -1, [], ["Tax expense of discontinued operations"]),
    ("pl.pat_discontinued", "Profit from discontinued operations (after tax)", None, 1, ["pl.discontinued_pbt", "pl.discontinued_tax"], ["Profit/(loss) from discontinued operations (after tax)", "Profit from discontinued operations (net of tax)"]),
    ("pl.pat", "Profit for the year", None, 1, ["pl.pat_continuing", "pl.pat_discontinued"], ["Profit for the year", "Profit for the period", "Net profit"]),

    ("pl.oci_not_reclass", "Items that will not be reclassified to profit or loss", "pl.oci_total", 1, [], ["Items that will not be reclassified to profit or loss"]),
    ("pl.oci_remeasurement_db", "Remeasurement of defined benefit plans", "pl.oci_not_reclass", 1, [], ["Remeasurement of the defined benefit plans", "Remeasurement gains/(losses) on defined benefit plans"]),
    ("pl.oci_equity_fvoci", "Equity instruments through OCI", "pl.oci_not_reclass", 1, [], ["Equity instruments through other comprehensive income"]),
    ("pl.oci_not_reclass_tax", "Income tax on items that will not be reclassified", "pl.oci_not_reclass", 1, [], ["Income tax relating to items that will not be reclassified to profit or loss"]),
    ("pl.oci_reclass", "Items that will be reclassified to profit or loss", "pl.oci_total", 1, [], ["Items that will be reclassified to profit or loss"]),
    ("pl.oci_fx_translation", "Exchange differences on translation of foreign operations", "pl.oci_reclass", 1, [], ["Exchange differences in translating the financial statements of foreign operations"]),
    ("pl.oci_cash_flow_hedge", "Cash flow hedges", "pl.oci_reclass", 1, [], ["Effective portion of gains/(losses) on cash flow hedges", "Fair value changes on derivatives designated as cash flow hedge"]),
    ("pl.oci_debt_fvoci", "Debt instruments through OCI", "pl.oci_reclass", 1, [], ["Debt instruments through other comprehensive income", "Fair value changes on investments, net"]),
    ("pl.oci_share_assoc", "Share of OCI of associates and joint ventures", "pl.oci_total", 1, [], ["Share of other comprehensive income of associates and joint ventures"]),
    ("pl.oci_reclass_tax", "Income tax on items that will be reclassified", "pl.oci_reclass", 1, [], ["Income tax relating to items that will be reclassified to profit or loss"]),
    ("pl.oci_total", "Other comprehensive income", None, 1, ["pl.oci_not_reclass", "pl.oci_reclass", "pl.oci_share_assoc"], ["Other comprehensive income for the year, net of tax", "Total other comprehensive income"]),
    ("pl.tci", "Total comprehensive income", None, 1, ["pl.pat", "pl.oci_total"], ["Total comprehensive income for the year"]),

    ("pl.pat_owners", "Profit attributable to owners", "pl.pat", 1, [], ["Owners of the Company", "Equity holders of the parent"]),
    ("pl.pat_nci", "Profit attributable to non-controlling interests", "pl.pat", 1, [], ["Non-controlling interests"]),
    ("pl.oci_owners", "OCI attributable to owners", "pl.oci_total", 1, [], ["Owners of the Company"]),
    ("pl.oci_nci", "OCI attributable to non-controlling interests", "pl.oci_total", 1, [], ["Non-controlling interests"]),
    ("pl.tci_owners", "Total comprehensive income attributable to owners", "pl.tci", 1, [], ["Owners of the Company"]),
    ("pl.tci_nci", "Total comprehensive income attributable to non-controlling interests", "pl.tci", 1, [], ["Non-controlling interests"]),

    ("pl.eps_basic", "Basic EPS (₹)", None, 1, [], ["Basic (₹)", "Basic", "Basic earnings per share"]),
    ("pl.eps_diluted", "Diluted EPS (₹)", None, 1, [], ["Diluted (₹)", "Diluted", "Diluted earnings per share"]),
    ("pl.eps_basic_continuing", "Basic EPS, continuing operations (₹)", None, 1, [], ["Basic (continuing operations)"]),
    ("pl.eps_diluted_continuing", "Diluted EPS, continuing operations (₹)", None, 1, [], ["Diluted (continuing operations)"]),
    ("pl.eps_basic_discontinued", "Basic EPS, discontinued operations (₹)", None, 1, [], ["Basic (discontinued operations)"]),
    ("pl.eps_diluted_discontinued", "Diluted EPS, discontinued operations (₹)", None, 1, [], ["Diluted (discontinued operations)"]),
    ("pl.shares_basic", "Weighted average shares, basic", None, 1, [], ["Weighted average number of equity shares (basic)", "Basic (in shares)"]),
    ("pl.shares_diluted", "Weighted average shares, diluted", None, 1, [], ["Weighted average number of equity shares (diluted)", "Diluted (in shares)"]),
    ("pl.face_value", "Face value per share (₹)", None, 1, [], ["Face value per share", "Equity shares of par value ₹ 5/- each"]),

    # ── Balance sheet ────────────────────────────────────────────────────────
    ("bs.ppe", "Property, plant and equipment", "bs.nc_assets_total", 1, [], ["Property, plant and equipment"]),
    ("bs.cwip", "Capital work-in-progress", "bs.nc_assets_total", 1, [], ["Capital work-in-progress"]),
    ("bs.investment_property", "Investment property", "bs.nc_assets_total", 1, [], ["Investment property", "Investment properties"]),
    ("bs.goodwill", "Goodwill", "bs.nc_assets_total", 1, [], ["Goodwill", "Goodwill on consolidation"]),
    ("bs.other_intangibles", "Other intangible assets", "bs.nc_assets_total", 1, [], ["Other intangible assets", "Intangible assets"]),
    ("bs.intangibles_under_dev", "Intangible assets under development", "bs.nc_assets_total", 1, [], ["Intangible assets under development"]),
    ("bs.rou_assets", "Right-of-use assets", "bs.nc_assets_total", 1, [], ["Right-of-use assets"]),
    ("bs.biological_assets", "Biological assets other than bearer plants", "bs.nc_assets_total", 1, [], ["Biological assets other than bearer plants"]),
    ("bs.equity_method_investments", "Investments accounted for using the equity method", "bs.nc_assets_total", 1, [], ["Investments accounted for using the equity method", "Investment in associates and joint ventures"]),
    ("bs.nc_investments", "Non-current investments", "bs.nc_assets_total", 1, [], ["Investments"]),
    ("bs.nc_trade_receivables", "Non-current trade receivables", "bs.nc_assets_total", 1, [], ["Trade receivables"]),
    ("bs.nc_loans", "Non-current loans", "bs.nc_assets_total", 1, [], ["Loans"]),
    ("bs.nc_other_financial_assets", "Other non-current financial assets", "bs.nc_assets_total", 1, [], ["Other financial assets"]),
    ("bs.deferred_tax_assets", "Deferred tax assets (net)", "bs.nc_assets_total", 1, [], ["Deferred tax assets (net)"]),
    ("bs.nc_income_tax_assets", "Income tax assets (net), non-current", "bs.nc_assets_total", 1, [], ["Income tax assets (net)", "Non-current tax assets (net)"]),
    ("bs.other_nc_assets", "Other non-current assets", "bs.nc_assets_total", 1, [], ["Other non-current assets"]),
    ("bs.nc_assets_total", "Total non-current assets", "bs.assets_total", 1, ["bs.ppe", "bs.cwip", "bs.investment_property", "bs.goodwill", "bs.other_intangibles", "bs.intangibles_under_dev", "bs.rou_assets", "bs.biological_assets", "bs.equity_method_investments", "bs.nc_investments", "bs.nc_trade_receivables", "bs.nc_loans", "bs.nc_other_financial_assets", "bs.deferred_tax_assets", "bs.nc_income_tax_assets", "bs.other_nc_assets"], ["Total non-current assets"]),
    ("bs.inventories", "Inventories", "bs.c_assets_total", 1, [], ["Inventories"]),
    ("bs.c_investments", "Current investments", "bs.c_assets_total", 1, [], ["Investments", "Current investments"]),
    ("bs.trade_receivables", "Trade receivables", "bs.c_assets_total", 1, [], ["Trade receivables"]),
    ("bs.cash", "Cash and cash equivalents", "bs.c_assets_total", 1, [], ["Cash and cash equivalents"]),
    ("bs.other_bank_balances", "Bank balances other than cash and cash equivalents", "bs.c_assets_total", 1, [], ["Bank balances other than cash and cash equivalents", "Other bank balances"]),
    ("bs.c_loans", "Current loans", "bs.c_assets_total", 1, [], ["Loans"]),
    ("bs.c_other_financial_assets", "Other current financial assets", "bs.c_assets_total", 1, [], ["Other financial assets"]),
    ("bs.c_income_tax_assets", "Current tax assets (net)", "bs.c_assets_total", 1, [], ["Current tax assets (net)", "Income tax assets (net)"]),
    ("bs.other_c_assets", "Other current assets", "bs.c_assets_total", 1, [], ["Other current assets"]),
    ("bs.c_assets_total", "Total current assets", "bs.assets_total", 1, ["bs.inventories", "bs.c_investments", "bs.trade_receivables", "bs.cash", "bs.other_bank_balances", "bs.c_loans", "bs.c_other_financial_assets", "bs.c_income_tax_assets", "bs.other_c_assets"], ["Total current assets"]),
    ("bs.assets_held_for_sale", "Assets classified as held for sale", "bs.assets_total", 1, [], ["Assets classified as held for sale", "Assets held for sale"]),
    ("bs.assets_total", "Total assets", None, 1, ["bs.nc_assets_total", "bs.c_assets_total", "bs.assets_held_for_sale"], ["Total assets", "TOTAL ASSETS"]),

    ("bs.share_capital", "Equity share capital", "bs.equity_owners", 1, [], ["Equity share capital", "Share capital"]),
    ("bs.other_equity", "Other equity", "bs.equity_owners", 1, [], ["Other equity"]),
    ("bs.equity_owners", "Equity attributable to owners", "bs.equity_total", 1, ["bs.share_capital", "bs.other_equity"], ["Equity attributable to equity holders of the parent", "Total equity attributable to equity holders of the Company"]),
    ("bs.nci", "Non-controlling interests", "bs.equity_total", 1, [], ["Non-controlling interests", "Non-controlling interest"]),
    ("bs.equity_total", "Total equity", "bs.equity_liabilities_total", 1, ["bs.equity_owners", "bs.nci"], ["Total equity"]),
    ("bs.nc_borrowings", "Non-current borrowings", "bs.nc_liabilities_total", 1, [], ["Borrowings", "Long-term borrowings"]),
    ("bs.nc_lease_liabilities", "Non-current lease liabilities", "bs.nc_liabilities_total", 1, [], ["Lease liabilities"]),
    ("bs.nc_trade_payables", "Non-current trade payables", "bs.nc_liabilities_total", 1, [], ["Trade payables"]),
    ("bs.nc_other_financial_liabilities", "Other non-current financial liabilities", "bs.nc_liabilities_total", 1, [], ["Other financial liabilities"]),
    ("bs.nc_provisions", "Non-current provisions", "bs.nc_liabilities_total", 1, [], ["Provisions", "Long-term provisions"]),
    ("bs.deferred_tax_liabilities", "Deferred tax liabilities (net)", "bs.nc_liabilities_total", 1, [], ["Deferred tax liabilities (net)"]),
    ("bs.other_nc_liabilities", "Other non-current liabilities", "bs.nc_liabilities_total", 1, [], ["Other non-current liabilities"]),
    ("bs.nc_liabilities_total", "Total non-current liabilities", "bs.liabilities_total", 1, ["bs.nc_borrowings", "bs.nc_lease_liabilities", "bs.nc_trade_payables", "bs.nc_other_financial_liabilities", "bs.nc_provisions", "bs.deferred_tax_liabilities", "bs.other_nc_liabilities"], ["Total non-current liabilities"]),
    ("bs.c_borrowings", "Current borrowings", "bs.c_liabilities_total", 1, [], ["Borrowings", "Short-term borrowings"]),
    ("bs.c_lease_liabilities", "Current lease liabilities", "bs.c_liabilities_total", 1, [], ["Lease liabilities"]),
    ("bs.trade_payables", "Trade payables", "bs.c_liabilities_total", 1, [], ["Trade payables"]),
    ("bs.trade_payables_msme", "Trade payables: micro and small enterprises", "bs.trade_payables", 1, [], ["Total outstanding dues of micro enterprises and small enterprises"]),
    ("bs.trade_payables_others", "Trade payables: others", "bs.trade_payables", 1, [], ["Total outstanding dues of creditors other than micro enterprises and small enterprises"]),
    ("bs.c_other_financial_liabilities", "Other current financial liabilities", "bs.c_liabilities_total", 1, [], ["Other financial liabilities"]),
    ("bs.other_c_liabilities", "Other current liabilities", "bs.c_liabilities_total", 1, [], ["Other current liabilities"]),
    ("bs.c_provisions", "Current provisions", "bs.c_liabilities_total", 1, [], ["Provisions", "Short-term provisions"]),
    ("bs.current_tax_liabilities", "Current tax liabilities (net)", "bs.c_liabilities_total", 1, [], ["Current tax liabilities (net)", "Income tax liabilities (net)"]),
    ("bs.c_liabilities_total", "Total current liabilities", "bs.liabilities_total", 1, ["bs.c_borrowings", "bs.c_lease_liabilities", "bs.trade_payables", "bs.c_other_financial_liabilities", "bs.other_c_liabilities", "bs.c_provisions", "bs.current_tax_liabilities"], ["Total current liabilities"]),
    ("bs.liabilities_held_for_sale", "Liabilities directly associated with assets held for sale", "bs.liabilities_total", 1, [], ["Liabilities directly associated with assets classified as held for sale"]),
    ("bs.liabilities_total", "Total liabilities", "bs.equity_liabilities_total", 1, ["bs.nc_liabilities_total", "bs.c_liabilities_total", "bs.liabilities_held_for_sale"], ["Total liabilities"]),
    ("bs.equity_liabilities_total", "Total equity and liabilities", None, 1, ["bs.equity_total", "bs.liabilities_total"], ["Total equity and liabilities", "TOTAL EQUITY AND LIABILITIES"]),

    # ── Cash flow statement (indirect method; only section totals are fixed by Ind AS 7) ──
    ("cf.start_pbt", "Profit before tax (starting point)", "cf.op_profit_before_wc", 1, [], ["Profit before tax", "Net profit before tax"]),
    ("cf.start_pat", "Profit for the year (starting point)", "cf.op_profit_before_wc", 1, [], ["Profit for the year"]),
    ("cf.adj_tax_expense", "Adjustment: income tax expense", "cf.op_profit_before_wc", 1, [], ["Income tax expense", "Tax expense"]),
    ("cf.adj_dna", "Adjustment: depreciation and amortisation", "cf.op_profit_before_wc", 1, [], ["Depreciation and amortisation expense", "Depreciation and amortization"]),
    ("cf.adj_finance_costs", "Adjustment: finance costs", "cf.op_profit_before_wc", 1, [], ["Finance costs", "Finance cost"]),
    ("cf.adj_interest_income", "Adjustment: interest income", "cf.op_profit_before_wc", 1, [], ["Interest income"]),
    ("cf.adj_dividend_income", "Adjustment: dividend income", "cf.op_profit_before_wc", 1, [], ["Dividend income"]),
    ("cf.adj_fx", "Adjustment: unrealised exchange differences", "cf.op_profit_before_wc", 1, [], ["Unrealised foreign exchange (gain)/loss", "Effect of exchange rate change"]),
    ("cf.adj_share_based", "Adjustment: share-based payments", "cf.op_profit_before_wc", 1, [], ["Share-based payment expense", "Stock compensation expense"]),
    ("cf.adj_ppe_disposal", "Adjustment: (gain)/loss on disposal of PPE", "cf.op_profit_before_wc", 1, [], ["(Profit)/loss on sale of property, plant and equipment"]),
    ("cf.adj_investment_gains", "Adjustment: gains on investments", "cf.op_profit_before_wc", 1, [], ["Net gain on financial assets", "Net gain on sale of investments"]),
    ("cf.adj_impairment", "Adjustment: impairment and allowances", "cf.op_profit_before_wc", 1, [], ["Impairment loss on financial assets", "Allowance for doubtful debts"]),
    ("cf.adj_share_assoc", "Adjustment: share of profit of associates/JVs", "cf.op_profit_before_wc", 1, [], ["Share of (profit)/loss of associates and joint ventures"]),
    ("cf.adj_exceptional", "Adjustment: exceptional items", "cf.op_profit_before_wc", 1, [], ["Exceptional items"]),
    ("cf.op_profit_before_wc", "Operating profit before working capital changes", None, 1, [], ["Operating profit before working capital changes"]),
    ("cf.wc_receivables", "Change in trade receivables", "cf.cash_generated_ops", 1, [], ["Trade receivables", "Trade and other receivables"]),
    ("cf.wc_inventories", "Change in inventories", "cf.cash_generated_ops", 1, [], ["Inventories"]),
    ("cf.wc_payables", "Change in trade payables", "cf.cash_generated_ops", 1, [], ["Trade payables", "Trade and other payables"]),
    ("cf.wc_other_assets", "Change in other assets", "cf.cash_generated_ops", 1, [], ["Other financial assets and other assets", "Loans, other financial assets and other assets"]),
    ("cf.wc_other_liabilities", "Change in other liabilities and provisions", "cf.cash_generated_ops", 1, [], ["Other financial liabilities, other liabilities and provisions"]),
    ("cf.cash_generated_ops", "Cash generated from operations", "cf.cfo", 1, [], ["Cash generated from operations"]),
    ("cf.taxes_paid", "Income taxes paid", "cf.cfo", 1, [], ["Income taxes paid", "Taxes paid (net)", "Direct taxes paid"]),
    ("cf.cfo", "Net cash from operating activities", "cf.net_change", 1, ["cf.cash_generated_ops", "cf.taxes_paid"], ["Net cash generated from operating activities", "Net cash flow from operating activities"]),
    ("cf.capex", "Purchase of PPE and intangibles", "cf.cfi", 1, [], ["Purchase of property, plant and equipment", "Expenditure on property, plant and equipment and intangibles"]),
    ("cf.ppe_disposal", "Proceeds from disposal of PPE", "cf.cfi", 1, [], ["Proceeds from sale of property, plant and equipment"]),
    ("cf.purchase_investments", "Purchase of investments", "cf.cfi", 1, [], ["Purchase of investments", "Payments to acquire investments"]),
    ("cf.sale_investments", "Proceeds from sale of investments", "cf.cfi", 1, [], ["Proceeds from sale of investments", "Proceeds on sale of investments"]),
    ("cf.acquisitions", "Acquisition of subsidiaries/businesses", "cf.cfi", 1, [], ["Payment towards acquisition of business, net of cash acquired", "Acquisition of subsidiaries"]),
    ("cf.bank_deposits", "Bank deposits (net)", "cf.cfi", 1, [], ["Bank deposits not considered as cash and cash equivalents (net)", "Investment in bank deposits"]),
    ("cf.loans_given", "Loans given / repaid (net)", "cf.cfi", 1, [], ["Loans given", "Loans repaid"]),
    ("cf.interest_received", "Interest received", "cf.cfi", 1, [], ["Interest received"]),
    ("cf.dividends_received", "Dividends received", "cf.cfi", 1, [], ["Dividend received", "Dividends received"]),
    ("cf.cfi", "Net cash from investing activities", "cf.net_change", 1, [], ["Net cash used in investing activities", "Net cash flow from investing activities"]),
    ("cf.share_issue", "Proceeds from issue of shares", "cf.cff", 1, [], ["Proceeds from issue of equity shares", "Shares issued on exercise of employee stock options"]),
    ("cf.borrowings_proceeds", "Proceeds from long-term borrowings", "cf.cff", 1, [], ["Proceeds from non-current borrowings", "Proceeds from long-term borrowings"]),
    ("cf.borrowings_repayment", "Repayment of long-term borrowings", "cf.cff", 1, [], ["Repayment of non-current borrowings", "Repayment of long-term borrowings"]),
    ("cf.borrowings_current_net", "Short-term borrowings (net)", "cf.cff", 1, [], ["Proceeds from/(repayment of) current borrowings (net)", "Short-term borrowings (net)"]),
    ("cf.lease_payments", "Payment of lease liabilities", "cf.cff", 1, [], ["Payment of lease liabilities", "Repayment of lease liabilities"]),
    ("cf.interest_paid", "Interest paid", "cf.cff", 1, [], ["Interest paid", "Finance costs paid"]),
    ("cf.dividends_paid", "Dividends paid to owners", "cf.cff", 1, [], ["Dividends paid", "Payment of dividends"]),
    ("cf.dividends_nci", "Dividends paid to non-controlling interests", "cf.cff", 1, [], ["Dividend paid to non-controlling interests"]),
    ("cf.buyback", "Buyback of shares", "cf.cff", 1, [], ["Buyback of equity shares", "Buyback of equity shares including transaction costs"]),
    ("cf.cff", "Net cash from financing activities", "cf.net_change", 1, [], ["Net cash used in financing activities", "Net cash flow from financing activities"]),
    ("cf.net_change", "Net increase/(decrease) in cash and cash equivalents", None, 1, ["cf.cfo", "cf.cfi", "cf.cff"], ["Net increase/(decrease) in cash and cash equivalents"]),
    ("cf.cash_opening", "Cash and cash equivalents at the beginning of the year", "cf.cash_closing", 1, [], ["Cash and cash equivalents at the beginning of the year"]),
    ("cf.fx_effect_cash", "Effect of exchange rate changes on cash", "cf.cash_closing", 1, [], ["Effect of exchange rate changes on cash and cash equivalents"]),
    ("cf.cash_closing", "Cash and cash equivalents at the end of the year", None, 1, ["cf.net_change", "cf.cash_opening", "cf.fx_effect_cash"], ["Cash and cash equivalents at the end of the year"]),
]


def main():
    ids = [p[0] for p in P]
    assert len(ids) == len(set(ids)), "duplicate id"
    for cid, _, parent, sign, sum_of, _ in P:
        assert parent is None or parent in ids, f"{cid}: unknown parent {parent}"
        assert all(s in ids for s in sum_of), f"{cid}: unknown sum_of"
        assert sign in (1, -1)
    concepts = [{"id": cid, "statement": cid.split(".")[0], "label": label, "parent": parent, "sign": sign,
                 "sum_of": sum_of, "labels": labels} for cid, label, parent, sign, sum_of, labels in P]
    doc = {"format": "finxl-concepts/1",
           "standard": "Ind AS, Schedule III Division II (non-financial companies)",
           "note": "Generated by dev/scripts/build_concepts.py. Seed labels only; mined synonyms live in "
                   "synonyms.json (approved) and synonyms_pending.json.",
           "concepts": concepts}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1, ensure_ascii=False)
    n = {k: sum(1 for c in concepts if c["statement"] == k) for k in ("pl", "bs", "cf")}
    print(f"Wrote {OUT}: {len(concepts)} concepts (P&L {n['pl']}, BS {n['bs']}, CF {n['cf']})")


if __name__ == "__main__":
    main()
