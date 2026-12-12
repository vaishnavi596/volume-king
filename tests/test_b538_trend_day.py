"""B538 (owner 12 Dec, test): safe zone on a one-sided NIFTY day lets trades WITH NIFTY's direction through, up to TREND_DIR_MAX."""
import os, sys, unittest
sys.path[:0] = [os.path.dirname(__file__), os.path.join(os.path.dirname(__file__), "..", "backend")]
import test_b318_auto_bot as T


class TrendDayTests(unittest.TestCase):
    def _opened(self, move, trend_real=True):
        ab = T.ab
        old = ab.TREND_REAL
        try:
            ab.TREND_REAL = trend_real
            t = [T.ts(10, 0)]
            bot, opened, _ = T.make(lambda: t[0], agree=80)   # the default fake market is bullish (CE)
            bot._regime = lambda now: {"level": 2, "move_pct": move, "max_swing": 1.0, "range_pct": 2.0}
            bot.set_config(True, 4, 3, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}])
            for _ in range(6):
                bot.step(); t[0] += 20
            return len(opened)
        finally:
            ab.TREND_REAL = old

    def test_with_trend_allowed_against_blocked(self):
        self.assertEqual(self._opened(0.8), 1)
        self.assertEqual(self._opened(-0.8), 0)
        self.assertEqual(self._opened(0.2), 0)
        self.assertEqual(self._opened(0.8, trend_real=False), 0)


if __name__ == "__main__":
    unittest.main()
