"""B650 (owner 21 Dec "हाँ, जोड़ो"): PG shadow - a trade the premium gate stopped, counted at the market premium (once per name+side per 20 min)."""
import pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import auto_bot as ab  # noqa: E402


def test_pg_twin_at_gate_and_lines():
    src = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
    seg = src[src.index("# B650 (owner 21 Dec"):src.index("partial = None if (simple and PLAIN_EXITS)", src.index("# B650 (owner 21 Dec"))]
    assert '"kind": "PG"' in seg and "PG_EVERY_S" in seg and '"pgw": 1 if (wait_px is not None and not sig_lim) else 0' in seg
    assert ab.PG_EVERY_S == 1200
    lines = ab.compact_lines([], [{"kind": "PG", "t": 100, "entry": 80.0, "qty": 75, "exit": {"pnl": 250.0}}], [], 0)
    assert any(l.startswith("K|PG|n1|w1|+250") for l in lines)
    assert "|SB|PG|TB|" in (ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")
