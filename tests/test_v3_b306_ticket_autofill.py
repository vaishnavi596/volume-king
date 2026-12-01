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
