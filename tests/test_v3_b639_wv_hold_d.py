"""B639 (owner 21 Dec "सलाह मानें"): the D box does not vote until 24 Dec; its weight comes back by itself from that day."""
import sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import wv_engine as wv


def _w():
    return {k: {"CE": 5.0, "PE": 4.0} for k in wv.INPUTS}


def test_d_held_before_24_dec():
    w = wv.apply_holds(_w(), "2026-12-21")
    assert w["D"]["CE"] == 0 and w["D"]["PE"] == 0 and w["D"]["hold"] == "2026-12-24"
    assert w["T"]["CE"] == 5.0   # others untouched
    assert "D:0/0(रुका<12-24)" in wv.wv_line(w)


def test_d_back_from_24_dec():
    w = wv.apply_holds(_w(), "2026-12-24")
    assert w["D"]["CE"] == 5.0 and "hold" not in w["D"]


def test_d_vote_has_no_weight_in_decide():
    w = wv.apply_holds(_w(), "2026-12-22")
    votes = {"D": 1, "T": -1, "C": -1, "F": -1}
    d, share, nin, up, dn = wv.decide(votes, w)
    assert up == 0 and d == -1


def test_wired_in_bot_and_report():
    src = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
    assert src.count("wv_engine.apply_holds(") == 2
