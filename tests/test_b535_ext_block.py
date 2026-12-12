"""B535 (owner 12 Dec): no entry when the underlying is more than 3 ATR past VWAP in the trade's direction."""
import os, sys, unittest
sys.path[:0] = [os.path.dirname(__file__), os.path.join(os.path.dirname(__file__), "..", "backend")]
import test_b318_auto_bot as T


class ExtBlockTests(unittest.TestCase):
    def _opened(self, ext):
        ab = T.ab
        old = (ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT, ab.REAL_STRAIGHT)
        try:
            ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT, ab.REAL_STRAIGHT = True, "2000-01-01", 5.0, True
            t = [T.ts(10, 0)]
            bot, opened, _ = T.make(lambda: t[0], agree=80)
            base = bot.deps["plan"]
            bot.deps["plan"] = lambda *a: dict(base(*a), ext=ext)
            bot.set_config(True, 4, 3, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}])
            for _ in range(6):
                bot.step(); t[0] += 20
            return len(opened), bot.state.get("status", {})
        finally:
            ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT, ab.REAL_STRAIGHT = old

    def test_blocks_above_3_atr(self):
        self.assertEqual(self._opened(3.4)[0], 0)

    def test_allows_below_3_atr(self):
        self.assertEqual(self._opened(2.5)[0], 1)


if __name__ == "__main__":
    unittest.main()
