"""B646 (owner 21 Dec "इसे शैडो में चलाओ"): LF कम सौदे twin - 09:45-11:00, first trade of a name+side, stop 5% target 10%."""
import pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import auto_bot as ab  # noqa: E402


def test_lf_twin_rules_in_code():
    src = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
    seg = src[src.index("# B646 (owner 21 Dec"):src.index("_mc = {}", src.index("# B646 (owner 21 Dec"))]
    assert '"kind": "LF"' in seg and '"tpct": 2 * SIMPLE_PCT' in seg and "LF_FROM <= _lm < LF_TO" in seg and "_lfirst" in seg
    assert ab.LF_FROM == 9 * 60 + 45 and ab.LF_TO == 11 * 60
    assert '_tp = w.get("tpct") or (_sp if w.get("spct") else SIMPLE_PCT)' in src


def test_k_and_h_lines_list_lf():
    twins = [{"kind": "LF", "t": 100, "entry": 50.0, "qty": 75, "exit": {"pnl": 325.0}}]
    lines = ab.compact_lines([], twins, [], 0)
    assert any(l.startswith("K|LF|n1|w1|+325") for l in lines)
    rep = (ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")
    assert '"H|दिन|AS|CI|CS|TR|WV|PB|AP|VS|LF|LI|SB|PG|TB|ramMin|bankKB"' in rep
