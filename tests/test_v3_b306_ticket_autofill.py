import ast, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
import ticket_study

SRC = (pathlib.Path(__file__).resolve().parents[1] / "src" / "main.py").read_text(encoding="utf-8")


def test_auto_levels_fallback_percent():
    r = ticket_study.auto_levels(162.4, 1, None, "NIFTY", 0.5)
    assert r["avg1"] < 162.4 and r["avg2"] < r["avg1"] and r["sl"] < r["avg2"]
    assert (r["lots1"], r["lots2"]) == (1, 1)


def test_auto_levels_lot_caps_and_study():
    st = {"symbols": {"NIFTY": {"swings": {"cdf": [[1, 1]], "p50": 40, "p75": 70, "days": 25}}}}
    r = ticket_study.auto_levels(162.4, 9, st, "NIFTY", 0.5)
    assert (r["lots1"], r["lots2"]) == (6, 4)
    assert "25" in r["basis"]
    assert ticket_study.auto_levels(0, 1, None, "NIFTY", 0.5) is None


def test_main_parses_and_wires_autofill():
    ast.parse(SRC)
    assert "def tk_autofill" in SRC and "tk_autofill(src)" in SRC
    assert 'tk["auto_done"]=False' in SRC
    assert "[ft.Container(height=10)]+list(controls)" in SRC and "border=ft.InputBorder.UNDERLINE" in SRC
    assert '">+999%"' in SRC


def test_auto_levels_has_target_and_pick_hook():
    r = ticket_study.auto_levels(162.4, 1, None, "NIFTY", 0.5)
    assert r["tg"] > 162.4
    assert 'tk_autofill("pick")' in SRC and 'tk_autofill("chip")' in SRC and "sl_touched" in SRC


STUDY = {"symbols": {"NIFTY": {"swings": {"cdf": [[1, 1]], "p50": 52, "p75": 80, "p90": 125, "days": 26}}}}


def test_levels_match_the_hand_calculation():
    r = ticket_study.levels(162.4, 25950, True, 0.44, 0.4, STUDY, "NIFTY", 90, "WAIT", 100000, 65)
    assert 135 <= r["wait"] <= 138 and 122 <= r["avg1"] <= 126 and 103 <= r["avg2"] <= 107 and 84 <= r["sl"] <= 88
    assert r["wait"] > r["avg1"] > r["avg2"] > r["sl"]
    assert (r["lots1"], r["lots2"]) == (min(r["lots0"], 6), min(r["lots0"], 4))


def test_levels_put_and_lot_rules_and_none():
    put = ticket_study.levels(162.4, 25950, False, 0.44, 0.4, STUDY, "NIFTY", 50, "WAIT", 100000, 65)
    assert put["lots0"] == 1 and put["wait"] > put["avg1"] > put["avg2"] > put["sl"]
    mid = ticket_study.levels(162.4, 25950, True, 0.44, 0.4, STUDY, "NIFTY", 70, "WAIT", 10 ** 7, 65)
    top = ticket_study.levels(162.4, 25950, True, 0.44, 0.4, STUDY, "NIFTY", 90, "WAIT", 10 ** 7, 65)
    assert (mid["lots0"], top["lots0"]) == (3, 6)
    assert ticket_study.levels(162.4, 25950, True, 0.44, 0.4, None, "NIFTY", 90, "WAIT", None, 65) is None
    poor = ticket_study.levels(162.4, 25950, True, 0.44, 0.4, STUDY, "NIFTY", 90, "WAIT", 20000, 65)
    assert poor["lots0"] < 6


def test_chain_marks_atm_and_selected_strike_and_advice_hook():
    assert "◀ATM" not in SRC and "def _fl(v)" in SRC   # B309: ATM is shown by colour only, no text that widens the column
    assert 'tk_autofill("advice",tk_adv.get("res"))' in SRC
