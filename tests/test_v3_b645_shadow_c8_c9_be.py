"""B645 (owner 21 Dec "हाँ, शैडो में जोड़ो"): C8 re-entry within 20 min, C9 T box against, BE +2.5% stop-to-entry. Shadow counts only."""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend"))
import auto_bot as ab  # noqa: E402

BX_T_UP = {"T": 1, "C": 0, "M": -1, "F": -1, "O": -1, "D": 0}
BX_T_DN = {"T": -1, "C": 1, "M": -1, "F": -1, "O": -1, "D": 0}


def tr(name, t, ex_t, reason, pnl, bx, entry=100.0, peak=None):
    return {"name": name, "side": "PE", "t": t, "entry": entry, "stop": 95.0, "target": 105.0, "peak": peak or entry, "bx": bx,
            "exit": {"t": ex_t, "reason": reason, "pnl": pnl}}


def test_flags_and_sh_line():
    js = [tr("BANKNIFTY", 1000, 1120, "TARGET", 757, BX_T_UP),
          tr("BANKNIFTY", 1360, 1540, "STOP_LOSS", -921, BX_T_UP),
          tr("BANKNIFTY", 1600, 1720, "STOP_LOSS", -874, BX_T_UP),
          tr("NIFTY", 1000, 1240, "TARGET", 509, BX_T_DN),
          tr("SENSEX", 9000, 9240, "STOP_LOSS", -531, BX_T_DN, peak=102.8)]
    f2 = ab.shadow_flags(js[1], js[0]); f3 = ab.shadow_flags(js[2], js[1])
    assert f2["C8"] and f3["C8"] and f2["C9"]
    assert not ab.shadow_flags(js[0])["C8"] and ab.shadow_flags(js[3])["C9"] is False
    lines = ab.loss_c_lines(js)
    sh = [l for l in lines if l.startswith("SH|")][0]
    assert "C8 रोकता n2 -1795" in sh
    assert "C9 रोकता n3 -1038" in sh
    assert "BE2.5 बचाता n1 +531" in sh
