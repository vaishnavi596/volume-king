"""B502: in the straight/inverted experiment both trades get the same +-5% stop/target."""
import os, sys, unittest
sys.path[:0] = [os.path.dirname(__file__), os.path.join(os.path.dirname(__file__), "..", "backend")]
import test_b318_auto_bot as T


class SimpleLevelsTests(unittest.TestCase):
    def test_straight_and_inverted_have_same_levels(self):
        ab = T.ab
        old = (ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT)
        try:
            ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT = True, "2000-01-01", 5.0
            t = [T.ts(10, 0)]
            bot, opened, _ = T.make(lambda: t[0], agree=80)
            bot.set_config(True, 4, 3, [{"name": n, "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"} for n in ("NIFTY", "BANKNIFTY")])
            for _ in range(6):
                bot.step(); t[0] += 20
            self.assertEqual(len(opened), 2)
            self.assertTrue(all("उल्टा" in j["label"] for j in bot.state["journal"]))   # B503: inverted only
            for o in opened:
                self.assertEqual((o[4], o[5]), (95.0, 105.0))
        finally:
            ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT = old


if __name__ == "__main__":
    unittest.main()
