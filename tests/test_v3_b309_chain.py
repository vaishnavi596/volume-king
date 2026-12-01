"""B309: option chain colours (ATM, ITM, OI-lean), spot divider, expiry chips; display only."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import chain_tint as ct  # noqa: E402

SRC = open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8").read()


def rows(ce_d, pe_d, prev=1000):
    return [{"strike": 25000 + 50 * i, "ce": {"oi": prev + ce_d, "previous_oi": prev}, "pe": {"oi": prev + pe_d, "previous_oi": prev}} for i in range(7)]


def test_side_change_and_raw_lean():
    ce, pe = ct.side_change(rows(0, 100))
    assert (round(ce, 1), round(pe, 1)) == (0.0, 10.0)
    assert ct.raw_lean(ce, pe) == "BULL" and ct.raw_lean(10, 0) == "BEAR" and ct.raw_lean(1, 2) == "NONE"
    assert ct.side_change([]) == (None, None) and ct.raw_lean(None, 5) == "NONE"


def test_lean_flips_only_after_two_equal_readings():
    st = ct.LeanState()
    assert st.update("k", 0, 10) == "NONE"      # first BULL reading: not yet
    assert st.update("k", 0, 10) == "BULL"      # second: flips
    assert st.update("k", 10, 0) == "BULL"      # one BEAR reading does not flip
    assert st.update("k", 0, 10) == "BULL"
    assert st.update("k", 10, 0) == "BULL"
    assert st.update("k", 10, 0) == "BEAR"


def test_cell_colours():
    assert ct.is_itm(25900, 26000, True) and not ct.is_itm(25900, 26000, False)
    assert ct.is_itm(26100, 26000, False) and not ct.is_itm(26100, 26000, True)
    assert ct.cell_colour(25900, 26000, True, "BULL") == ct.BULL_ITM
    assert ct.cell_colour(26100, 26000, True, "BULL") == ct.BULL_FAINT
    assert ct.cell_colour(26100, 26000, False, "BEAR") == ct.BEAR_ITM
    assert ct.cell_colour(25900, 26000, True, "NONE") == ct.NEUTRAL_ITM
    assert ct.cell_colour(26100, 26000, True, "NONE") is None
    assert ct.cell_colour(25900, None, True, "NONE") is None      # no spot: no shading


def test_hooks_in_app():
    assert "◀ATM" not in SRC and "chain_tint.cell_colour" in SRC and "chain_lean_state.update" in SRC
    assert "ticket_expiry_date" in SRC and "Dhan-style live-price divider" in SRC
    assert "वोट में नहीं" in SRC
    for p in ("trade_advisor.py", "scanner_engine.py", "five_engine.py"):
        for base in ("src", "backend"):
            f = os.path.join(ROOT, base, p)
            if os.path.exists(f):
                assert "chain_tint" not in open(f, encoding="utf-8").read(), f


def test_index_strip_and_market_state_present():
    assert "def index_strip()" in SRC and "def market_state_chip()" in SRC and "index_strip(),symbol_search(chain_symbol)" in SRC
    for name in ("Nifty 50", "Sensex", "Nifty Bank", "Finnifty"):
        assert name in SRC
    assert "बाज़ार खुला" in SRC and "खुलने वाला" in SRC and "बाज़ार बंद" in SRC


def test_fallback_fills_waiting_price_in_order():
    import ticket_study as ts
    fb = ts.auto_levels(160.0, 1, None, "NIFTY", 0.5, with_wait=True)
    assert fb["wait"] < 160.0 and fb["avg1"] < fb["wait"] and fb["avg2"] < fb["avg1"] and fb["sl"] < fb["avg2"] and fb["tg"] > 160.0
    assert ts.auto_levels(160.0, 1, None, "NIFTY", 0.5)["wait"] is None      # old callers unchanged
    assert "with_wait=True" in SRC and "फ़ॉलबैक" not in SRC


def test_order_latency_shown():
    assert SRC.count("order_latency.append(") == 2 and "ऑर्डर की रफ़्तार" in SRC and "सेकंड" in SRC
