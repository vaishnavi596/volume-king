"""B654 (owner 22 Dec): data for the weekly stop/target study - 60-minute after-exit premium path, day range of each traded name's ATM CE/PE and
underlying, and the DC / OD report lines. Records only."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))
import auto_bot as ab  # noqa: E402
from test_b318_auto_bot import make, ts  # noqa: E402


class WeekData(unittest.TestCase):
    def test_post_exit_path(self):
        bot, _o, _l = make(lambda: ts(10, 0))
        px = [101.0]
        bot.deps["post_px"] = lambda pid: px[0]
        t0 = ts(10, 0)
        j = {"id": "a", "post2": {"p0": 100.0, "t": t0, "hi": 100.0, "hi_t": t0, "lo": 100.0, "lo_t": t0, "end": None}}
        for i, p in enumerate((101.0, 97.0, 104.0)):
            px[0] = p
            bot._post2_update(j, t0 + 60 * (i + 1))
        bot._post2_update(j, t0 + 200)   # under a minute after the last sample: not stored
        self.assertEqual(j["post2"]["path"], [[int(t0 + 60), 101.0], [int(t0 + 120), 97.0], [int(t0 + 180), 104.0]])
        self.assertEqual((j["post2"]["hi"], j["post2"]["lo"]), (104.0, 97.0))

    def test_day_range_recorder_and_lines(self):
        t = [ts(9, 20)]
        bot, _o, _l = make(lambda: t[0])
        prices = {"CE": 100.0, "PE": 80.0}
        bot.deps.update({"contract": lambda n, e, k, s: {"seg": "NSE_FNO", "sid": s}, "watch_raw": lambda *a: None,
                         "px_raw": lambda seg, sid: prices[sid]})
        bot._odr_tick(t[0], 9 * 60 + 20)
        prices.update(CE=110.0, PE=72.0)
        t[0] += 60
        bot._odr_tick(t[0], 9 * 60 + 21)
        nd = bot.state["odr"]["2026-12-02"]["NIFTY"]
        self.assertEqual(nd["k"], 24500.0)
        self.assertEqual((nd["CE"]["f"], nd["CE"]["h"], nd["CE"]["l"], nd["CE"]["c"]), (100.0, 110.0, 100.0, 110.0))
        self.assertEqual((nd["PE"]["h"], nd["PE"]["l"]), (80.0, 72.0))
        bot._odr_tick(t[0] + 10, 9 * 60 + 21)   # under a minute: no new sample
        self.assertEqual(nd["CE"]["n"], 2)
        lines = ab.compact_lines([{"t": ts(10, 0), "path": [[1, 1], [2, 2]], "post2": {"path": [[3, 1]], "end": 1.0}}], [], [], ts(9, 0), bot.state)
        self.assertIn("DC|सौदे1|पाथ1|बाद60:1(1पॉइंट)|पूरे60:1", lines)
        od = [l for l in lines if l.startswith("OD|12-02|")]
        self.assertTrue(od and "NIFTY u0.0/c10.0/p10.0" in od[0], od)

    def test_outside_market_nothing(self):
        bot, _o, _l = make(lambda: ts(9, 0))
        bot._odr_tick(ts(9, 0), 9 * 60)
        self.assertNotIn("odr", bot.state)


if __name__ == "__main__":
    unittest.main()
