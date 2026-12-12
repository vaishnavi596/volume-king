"""B394: "आज की चाल" - a wild NIFTY day moves the bot to caution (no averaging, half lots, profits locked) or the safe zone (no new trades)."""
import os
import sys
import tempfile
import unittest

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "backend"))
sys.path.append(os.path.dirname(__file__))
import auto_bot as ab  # noqa: E402
from test_b318_auto_bot import BULL_BOX, BULL_SCAN, make, ts  # noqa: E402


def bars_from(path, start=(9, 15)):
    """1-minute bars from a list of closes (each bar's high/low = +-0.5 point around the close)."""
    t0 = ts(*start)
    out, prev = [], path[0]
    for i, c in enumerate(path):
        out.append([int(t0 + 60 * i), prev, max(prev, c) + 0.5, min(prev, c) - 0.5, c, 100.0])
        prev = c
    return out


def ramp(a, b, n):
    return [a + (b - a) * (i + 1) / n for i in range(n)]


NOW = ts(11, 0)
FLAT = [25600.0 + (3 if i % 2 else -3) for i in range(100)]                       # calm: +-3 points
UP50 = [25600.0] * 10 + ramp(25600.0, 25650.0, 20) + ramp(25650.0, 25620.0, 20)   # ~50 point swing = 0.2%
CAUTION = [25600.0] * 10 + ramp(25600.0, 25730.0, 25) + ramp(25730.0, 25690.0, 15)   # 130-point swing = 0.5%
WILD = [25600.0] * 10 + ramp(25600.0, 25850.0, 25) + ramp(25850.0, 25700.0, 20) + ramp(25700.0, 25790.0, 15)  # 250 up, 150 back, then moving again


class DayRegime(unittest.TestCase):
    def test_normal_day_is_level_zero(self):
        for path in (FLAT, UP50):
            self.assertEqual(ab.day_regime(bars_from(path), NOW)["level"], 0)

    def test_130_point_swing_is_caution(self):
        r = ab.day_regime(bars_from(CAUTION), NOW)
        self.assertEqual(r["level"], 1)
        self.assertGreaterEqual(r["max_swing"], ab.REG_CAUTION_SWING_PCT)

    def test_250_point_swing_is_the_safe_zone(self):
        r = ab.day_regime(bars_from(WILD), NOW)
        self.assertEqual(r["level"], 2)
        self.assertGreaterEqual(r["max_swing"], ab.REG_SAFE_SWING_PCT)
        self.assertGreaterEqual(r["n_big"], 2)

    def test_safe_zone_relaxes_to_caution_when_calm(self):
        path = WILD + [25760.0 + (1 if i % 2 else -1) for i in range(20)]       # then 20 quiet minutes
        r = ab.day_regime(bars_from(path), NOW)
        self.assertEqual((r["level"], r["calm"]), (1, True))

    def test_wide_day_range_alone_is_the_safe_zone(self):
        path = [25600.0] * 5 + ramp(25600.0, 25800.0, 40) + ramp(25800.0, 25980.0, 40)   # 380 points up in a straight line, no reversal
        self.assertEqual(ab.day_regime(bars_from(path), NOW)["level"], 2)       # one 1.5% swing >= 0.78%

    def test_too_little_data_or_other_day_is_level_zero(self):
        self.assertEqual(ab.day_regime(bars_from(WILD)[:5], NOW)["level"], 0)
        self.assertEqual(ab.day_regime(bars_from(WILD), NOW + 86400 * 3)["level"], 0)
        self.assertEqual(ab.day_regime(None, NOW)["level"], 0)


class BotUnderRegime(unittest.TestCase):
    def _run(self, path, vix=None):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0])
        got = []

        def do_open(name, expiry, strike, side, lots, stop, target, partial, limit=None, levels=None, target_avg=None):
            got.append((lots, levels)); live.add("p1"); return {"id": "p1"}
        bot.deps["open"] = do_open
        bars = bars_from(path)
        bot.deps["day_bars"] = lambda n: bars if n == "NIFTY" else None
        t[0] = bars[-1][0] + 30
        if vix:
            bot.deps["vix"] = lambda: vix
        bot.set_config(True, 30, 2, [dict(name="NIFTY", min_box=70, min_filter=70, start="09:20", end="14:30", lots=3)])
        bot.step(); t[0] += 20; bot.step()
        return bot, got

    def test_normal_day_trades_with_averaging(self):
        bot, got = self._run(FLAT, {"ltp": 15.8, "chg": 1.0})
        self.assertTrue(got)
        self.assertTrue(got[0][1])                                    # averaging level present

    def test_safe_zone_blocks_new_trades(self):
        self.addCleanup(setattr, ab, "TREND_REAL", ab.TREND_REAL)
        ab.TREND_REAL = False   # B538: the trend-day exception has its own test
        bot, got = self._run(WILD)
        self.assertFalse(got)
        self.assertIn("सुरक्षित क्षेत्र", bot.status()["names"]["NIFTY"]["why"])
        self.assertEqual(bot.state["regime"]["level"], 2)

    def test_caution_halves_lots_and_removes_averaging(self):
        _b, base = self._run(FLAT)                                     # same setup on a calm day
        bot, got = self._run(CAUTION)
        self.assertTrue(got and base)
        self.assertFalse(got[0][1])
        self.assertLessEqual(got[0][0], max(1, base[0][0] // 2))

    def test_open_trade_on_wild_day_drops_levels_and_locks_profit(self):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0])
        calls = {"drop": [], "stop": []}
        self.addCleanup(setattr, ab, "BE_AT_PCT", ab.BE_AT_PCT)
        ab.BE_AT_PCT = 10.0   # B453: the plain +7% cost-lock would add a second identical stop edit; this test is about the wild-day rule
        bars = bars_from(CAUTION)
        bot.deps.update({"day_bars": lambda n: bars, "drop_levels": lambda i: calls["drop"].append(i),
                         "edit_stop": lambda i, s: calls["stop"].append((i, s)),
                         "position": lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "levels": [{"price": 95, "lots": 1}], "averaged": False, "stop": 80.0}, 108.0)})
        t[0] = bars[-1][0] + 30
        trade = {"id": "p1", "name": "NIFTY", "t": t[0] - 600}
        bot._manage([trade], t[0])
        self.assertEqual(calls["drop"], ["p1"])
        self.assertEqual(calls["stop"], [("p1", 99.0)])               # +8% in profit -> stop to cost
        bot._manage([trade], t[0] + 5)
        self.assertEqual((len(calls["drop"]), len(calls["stop"])), (1, 1))   # only once


class Wiring(unittest.TestCase):
    def test_gateway_and_report_are_wired(self):
        root = os.path.join(os.path.dirname(__file__), "..", "backend")
        gw = open(os.path.join(root, "clone_v2_gateway.py"), encoding="utf-8").read()
        rp = open(os.path.join(root, "server_report.py"), encoding="utf-8").read()
        self.assertIn('"day_bars":', gw)
        self.assertIn("आज की चाल (NIFTY)", rp)


if __name__ == "__main__":
    unittest.main()
