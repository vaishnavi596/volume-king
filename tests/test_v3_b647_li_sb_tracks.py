"""B647 (owner 21 Dec "हाँ, लागू कर दें"): LI = LF in the other direction, SB = the single strongest box picks the side."""
import pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import auto_bot as ab  # noqa: E402


def test_strongest_box():
    row = {"T": {"b": 60, "s": 40}, "C": {"b": 12, "s": 88}, "F": {"b": 50, "s": 50}, "O": {"b": 70, "s": 30}}
    assert ab.strongest_box(row) == ("C", -1, 88.0)
    assert ab.strongest_box({"T": {"b": 50, "s": 50}}) is None
    assert ab.strongest_box(None) is None


def test_li_sb_in_code_and_lines():
    src = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
    assert '"kind": "LI"' in src and '"kind": "SB"' in src
    twins = [{"kind": "LI", "t": 100, "entry": 50.0, "qty": 75, "exit": {"pnl": -200.0}},
             {"kind": "SB", "t": 100, "entry": 50.0, "qty": 75, "exit": {"pnl": 300.0}}]
    lines = ab.compact_lines([], twins, [], 0)
    assert any(l.startswith("K|LI|n1|w0|-200") for l in lines) and any(l.startswith("K|SB|n1|w1|+300") for l in lines)
