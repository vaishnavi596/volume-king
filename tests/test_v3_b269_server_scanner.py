import json, sys, tempfile, time, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "src"))
import clone_signal_runner as r  # noqa: E402


def trend_bars(n, end):
    out, p = [], 100.0
    for i in range(n):
        t = end - (n - i) * 60
        o, c = p, p + 0.3
        out.append([t, o, c + 0.1, o - 0.1, c, 1000 + i])
        p = c
    return out


class Agg(unittest.TestCase):
    def test_five_minute_bars_drop_the_forming_bucket(self):
        base = 1_800_000_000 // 300 * 300
        bars = [[base + i * 60, 10, 11, 9, 10 + i, 5] for i in range(12)]
        got = r.agg_bars(bars, 5, base + 12 * 60)
        self.assertEqual([b[0] for b in got], [base, base + 300])     # third bucket (2 bars) still forming
        self.assertEqual(got[0][5], 25)
        self.assertEqual(got[0][4], 14)


class Publish(unittest.TestCase):
    def test_table_and_top_five(self):
        now = time.time() // 60 * 60 + 5
        with tempfile.TemporaryDirectory() as d:
            old = (r.SCANNER_FILE, dict(r.BOX_STATE["bars"]), r.BOX_STATE.get("last_out"))
            try:
                r.SCANNER_FILE = Path(d) / "s.json"
                r.BOX_STATE["bars"] = {"SBIN": trend_bars(120, now), "ITC": trend_bars(10, now)}
                r.BOX_STATE["last_out"] = {"market_open": True}
                res = r.scanner_publish(now)
                t = json.loads(r.SCANNER_FILE.read_text())
            finally:
                r.SCANNER_FILE, r.BOX_STATE["bars"], r.BOX_STATE["last_out"] = old
        self.assertEqual(len(t["filters"]), 17)
        self.assertIn("1m", t["rows"]["SBIN"])
        self.assertNotIn("ITC", t["rows"])                 # too few candles: no row, never a guess
        self.assertEqual(res["rows"], 1)
        for item in t["top5"]["1m"]:
            self.assertIn(item["bias"], ("BULLISH", "BEARISH"))

    def test_closed_market_has_no_top_five(self):
        now = time.time() // 60 * 60 + 5
        with tempfile.TemporaryDirectory() as d:
            old = (r.SCANNER_FILE, dict(r.BOX_STATE["bars"]), r.BOX_STATE.get("last_out"))
            try:
                r.SCANNER_FILE = Path(d) / "s.json"
                r.BOX_STATE["bars"] = {"SBIN": trend_bars(120, now)}
                r.BOX_STATE["last_out"] = {"market_open": False}
                r.scanner_publish(now)
                t = json.loads(r.SCANNER_FILE.read_text())
            finally:
                r.SCANNER_FILE, r.BOX_STATE["bars"], r.BOX_STATE["last_out"] = old
        self.assertEqual(t["top5"], {"1m": [], "5m": []})


class Wiring(unittest.TestCase):
    def test_route_and_installer(self):
        gw = (ROOT / "backend" / "clone_v2_gateway.py").read_text()
        self.assertIn('"/clone-v2/snapshot/scanner"', gw)
        ins = (ROOT / "ops" / "install_server_away_20261127.sh").read_text()
        self.assertIn("def scanner_publish", ins)


if __name__ == "__main__":
    unittest.main()
