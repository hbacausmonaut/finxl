"""
General glyph repair (engine/glyphs.py, PARSER_PLAN 1.1): ligatures in any code point,
rupee glyphs, NFKC, and what must survive it.
Run: .venv/Scripts/python -m pytest dev/tests/test_glyphs.py -q
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))

import pytest  # noqa: E402

import ar_extract  # noqa: E402
import glyphs  # noqa: E402


@pytest.mark.parametrize("raw, fixed", [
    # HCLTECH: "ff" as U+1087 (ERROR_LOG #68)
    ("Eႇect of exchange diႇerences", "Effect of exchange differences"),
    # two CJK code points for "fi"
    ("Items that will not be reclassi昀椀ed to pro昀椀t or loss",
     "Items that will not be reclassified to profit or loss"),
    # a modifier letter for "fi" (VEDL)
    ("Net proˢt/(loss) for the year", "Net profit/(loss) for the year"),
    ("PROˢT BEFORE TAX", "PROFIT BEFORE TAX"),
    # real ligature code points (MAXHEALTH "Eﬀect"), and a space after the ligature
    ("Eﬀect of exchange rate", "Effect of exchange rate"),
    ("Cash ﬂ ows from operating activities", "Cash flows from operating activities"),
    ("Net ﬁnance costs", "Net finance costs"),
    # "Á" = fl
    ("Cash Áow from operations", "Cash flow from operations"),
    ("Net cash inÁows", "Net cash inflows"),
    # the extractor's wrong ASCII ligature
    ("Proflt before tax", "Profit before tax"),
    ("flnancial assets", "financial assets"),
    ("Items that will not be reclassifled to profit or loss",
     "Items that will not be reclassified to profit or loss"),
])
def test_ligatures(raw, fixed):
    assert ar_extract.norm_text(raw) == fixed


@pytest.mark.parametrize("text", [
    "Nestlé India Limited",
    "Face value of ₹ 10 each",
    "Profit for the year",
    "Inflation linked bonds",
    "Bad debts written off",
    "Investments (b)",
    "JV’s/Associate’s share",
])
def test_survives(text):
    assert ar_extract.norm_text(text) == text


def test_unknown_word_left_alone():
    # no dictionary word fits: keep the text (NFKC only)
    assert glyphs.repair_word("Xq昀椀zz") == "Xq昀椀zz"


def test_superscripts_are_not_numbers():
    # NFKC would turn "¹" into "1": a footnote mark must not become a note reference / value
    assert ar_extract.norm_text("Revenue from operations¹") == "Revenue from operations"
    assert ar_extract.clean_label("Other income⁽²⁾") == "Other income"
    assert not any(c.isdigit() for c in ar_extract.norm_text("Finance costs³"))


def test_nfkc():
    assert ar_extract.norm_text("Ｔｏｔａｌ income") == "Total income"
    # a spacing accent stays one character (NFKC alone gives " " + a combining tilde)
    assert ar_extract.norm_text("(˜14%") == "(˜14%"
    # fractions stay as printed: NFKC would make "7½%" into "71⁄2%" (a different number)
    assert ar_extract.norm_text("7½% Cumulative Preference Shares") == "7½% Cumulative Preference Shares"
    assert ar_extract.norm_text("1½ 2,345") == "1½ 2,345"
    assert ar_extract.norm_text("Ｔｏｔａｌ 7½%") == "Total 7½%"


def test_space_after_ascii_ligature():
    assert ar_extract.norm_text("Net foreign exchange diff erence") == "Net foreign exchange difference"
    # both halves are words: leave it
    assert ar_extract.norm_text("Bad debts written off erroneously") == "Bad debts written off erroneously"
    assert ar_extract.norm_text("Amounts written off sets") == "Amounts written off sets"


def test_vocab_has_base_words():
    # the cached dictionary includes ar_extract.BASE_VOCAB
    assert set(w.lower() for w in ar_extract.BASE_VOCAB) <= glyphs.vocab()


def test_shift_ligatures_kept():
    assert ar_extract.SHIFT_LIGATURES is glyphs.SHIFT_LIGATURES
    assert ar_extract._unshift("3UR¿W") == "Profit"


@pytest.mark.parametrize("raw, fixed", [
    ("Basic (in H)", "Basic (in ₹)"),
    ("Basic (in I)", "Basic (in ₹)"),
    ("(in `)", "(in ₹)"),
    ("Face value J 1 per share", "Face value ₹ 1 per share"),
    ("Earnings Per Equity Share (Face Value G 2 each)", "Earnings Per Equity Share (Face Value ₹ 2 each)"),
    ("Earnings per share (Face value: E 5 each)", "Earnings per share (Face value: ₹ 5 each)"),
    ("Earnings per equity share (in L) of face value of L 2 each",
     "Earnings per equity share (in ₹) of face value of ₹ 2 each"),
    ("Earnings per share (EPS) of R 2 each", "Earnings per share (EPS) of ₹ 2 each"),
    ("Basic earnings per equity share (R)", "Basic earnings per equity share (₹)"),
    ("Basic (C)", "Basic (₹)"),
    ("(1) Basic (in ₹) (Face value H 2 Per Share)", "(1) Basic (in ₹) (Face value ₹ 2 Per Share)"),
    # ₹ drawn as an odd code point (HCLTECH FY2020)
    ("Basic (in ൘)", "Basic (in ₹)"),
    ("Earnings per equity share of ൘ 2 each", "Earnings per equity share of ₹ 2 each"),
])
def test_rupee(raw, fixed):
    assert ar_extract.rupee_glyphs(raw) == fixed


@pytest.mark.parametrize("text", [
    "Net Cash used in Investing Activities (B)",
    "Total Income (I)",
    "Profit for the year (H)",
    "Investments in Joint Ventures and Associates (h)",
    "Earnings per share - Basic (B)",  # a serial on an EPS line, not a rupee
    "Revenue (in M)",                  # a scale, not a rupee
    "EPS (in B)",
    "Earnings per share of A 10 each",
])
def test_rupee_leaves_serials(text):
    assert ar_extract.rupee_glyphs(text) == text
