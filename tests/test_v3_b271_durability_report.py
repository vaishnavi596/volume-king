import sys, tempfile, time, unittest, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "src"))
import clone_signal_runner as r  # noqa: E402
from server_paper_positions import PaperEngine  # noqa: E402

IST_OFFSET = 19800


def two_day_bars(now, up=True):
    """Yesterday's session then today's, steadily moving in one direction, volume > 0."""
    day0 = (int(now) + IST_OFFSET) // 86400 * 86400 - IST_OFFSET        # IST midnight today
    out, p = [], 100.0
    step = 0.05 if up else -0.05
    for d in (-1, 0):
        start = day0 + d * 86400 + (9 * 60 + 15) * 60
        for i in range(200):
            t = start + i * 60
            if t + 60 > now:
                break
            o, c = p, p + step
            out.append([t, o, max(o, c) + 0.01, min(o, c) - 0.01, c, 1000.0])
            p = c
    return out


def frame(bias):
    return {"bias": bias, "score": 80}


class Durability(unittest.TestCase):
    def setUp(self):
        r.SCAN_HIST.clear()

    def test_needs_directional_5m_and_enough_checks(self):
        now = time.time()
        self.assertIsNone(r.durability("X", two_day_bars(now), now, {"5m": frame("WAIT")}, None, "NEUTRAL"))
        self.assertIsNone(r.durability("X", [], now, {"5m": frame("BULLISH")}, None, "GOOD"))

    def test_aligned_names_score_high_and_conflicts_lower_it(self):
        now = (time.time() // 60) * 60 + 1
        bars = two_day_bars(now - 0, up=True)
        if len(bars) < 20:
            self.skipTest("clock too early in the IST day for two sessions")
        r.SCAN_HIST["X"] = [1] * 6
        box = {"T": {"b": 70, "s": 30}, "C": {"b": 65, "s": 35}, "F": {"b": 60, "s": 40}, "M": {"h60": {"lean": "BULLISH"}}}
        frames = {"1m": frame("BULLISH"), "5m": frame("BULLISH"), "15m": frame("BULLISH")}
        good = r.durability("X", bars, now, frames, box, "GOOD")
        self.assertIsNotNone(good)
        self.assertGreaterEqual(good["score"], 85)
        self.assertIn("15m", good["yes"])
        bad_frames = {"1m": frame("BEARISH"), "5m": frame("BULLISH"), "15m": frame("BEARISH")}
        bad_box = {"T": {"b": 30, "s": 70}, "C": {"b": 35, "s": 65}, "M": {"h60": {"lean": "BEARISH"}}}
        bad = r.durability("X", bars, now, bad_frames, bad_box, "BAD")
        self.assertLess(bad["score"], good["score"])
        self.assertIn("15m", bad["no"])
        self.assertIsNone(bad["horizon"] if bad["score"] < 55 else None)

    def test_no_horizon_name_never_reaches_super_five(self):
        src = Path(r.__file__).read_text()
        block = src[src.index("super5 = []"):src.index('table = {"v": 2')]
        self.assertIn('d["horizon"]', block)
        self.assertIn("[:5]", src[src.index('"super5": super5'):][:40])


class Report(unittest.TestCase):
    def test_report_and_events(self):
        t = [1_800_000_000.0]
        e = PaperEngine(clock=lambda: t[0])
        e.open("SBIN", "BUY", 10, 100.0, 95.0, 110.0)
        e.open("ITC", "SELL", 6, 100.0, 105.0, 90.0)   # B661: a win is counted after the Rs 50 costs
        t[0] += 60
        e.observe({"SBIN": 94, "ITC": 89})
        rep = e.report(5)
        self.assertEqual(rep["days"][0]["trades"], 2)
        self.assertEqual((rep["days"][0]["wins"], rep["days"][0]["losses"]), (1, 1))
        self.assertEqual(rep["days"][0]["stop"], 1)
        self.assertEqual(rep["total_pnl"], e.report(5)["days"][0]["pnl"])
        ev = e.events(0)
        self.assertEqual({x["reason"] for x in ev}, {"STOP_LOSS", "TARGET"})
        self.assertEqual(e.events(t[0] + 1), [])
        self.assertEqual(len(e.report(0)["days"]), 1)     # bad day count falls back to the default


class Wiring(unittest.TestCase):
    def test_routes(self):
        gw = (ROOT / "backend" / "clone_v2_gateway.py").read_text()
        self.assertIn('"/clone-v2/paper/report"', gw)
        self.assertIn('"/clone-v2/paper/events"', gw)


if __name__ == "__main__":
    unittest.main()


class OrderBook(unittest.TestCase):
    def test_seventy_orders_status_and_periods(self):
        t = [1_800_000_000.0]
        e = PaperEngine(clock=lambda: t[0])
        for i in range(70):
            e.open("S%d" % i, "BUY", 1, 100.0, 95.0, 110.0)          # 70 open at once (old limit was 10)
        e.observe({"S0": 94, "S1": 111, "S2": 102})
        book = e.orders()
        self.assertEqual((book["count"], book["open"]), (70, 68))
        by = {o["symbol"]: o for o in book["orders"]}
        self.assertEqual(by["S0"]["reason"], "STOP_LOSS")
        self.assertEqual(by["S1"]["reason"], "TARGET")
        self.assertEqual(by["S2"]["status"], "OPEN")
        self.assertEqual(by["S2"]["floating_pnl"], 2.0)
        self.assertGreater(by["S2"]["to_stop_pct"], 0)
        for period in ("day", "week", "month"):
            rep = e.report(5, period)
            self.assertEqual(rep["days"][0]["trades"], 2)
        self.assertEqual(e.report(5, "day", "LIVE")["days"], [])      # live orders are off: nothing there
        self.assertEqual(e.orders("2001-01-01")["count"], 68)         # open orders always show

    def test_route(self):
        gw = (ROOT / "backend" / "clone_v2_gateway.py").read_text()
        self.assertIn('"/clone-v2/paper/book"', gw)
