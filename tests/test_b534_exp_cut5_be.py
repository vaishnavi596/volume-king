"""B534 (owner 12 Dec): simple-mode trades - -3% any time in minutes 1-5 -> out; +3% -> stop to the entry price."""
import os, sys, unittest
sys.path[:0] = [os.path.dirname(__file__), os.path.join(os.path.dirname(__file__), "..", "backend")]
import test_b318_auto_bot as T
T.ab.EARLY_CUT_ON = True   # B559: these tests exercise the early-cut code (switched off by default since 14 Dec)


class Cut5BeTests(unittest.TestCase):
    def _run(self, path):
        ab = T.ab
        old = (ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT, ab.ALT_ONLY_INV)
        try:
            ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT, ab.ALT_ONLY_INV = True, "2000-01-01", 5.0, True
            t = [T.ts(10, 0)]
            bot, opened, live = T.make(lambda: t[0], agree=80)
            px, closed, stops = {"v": 100.0}, [], []
            pos = {"entry": 100.0, "fills": [{"price": 100.0}], "stop": 95.0, "booked": False}
            bot.deps["position"] = lambda i: (pos, px["v"]) if i in live else (None, None)
            bot.deps["close"] = lambda i, p, reason=None: (closed.append(reason), live.discard(i))
            bot.deps["edit_stop"] = lambda i, s: (stops.append(s), pos.update(stop=s))
            bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "15:10"}])
            bot.step(); t[0] += 20; bot.step()
            self.assertEqual(len(opened), 1)
            for dt, v in path:
                px["v"] = v; t[0] += dt; bot.step()
            return closed, stops
        finally:
            ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT, ab.ALT_ONLY_INV = old

    def test_cut_at_90_seconds(self):
        self.assertEqual(self._run([(90, 96.9)])[0], ["BOT_EARLY_CUT5"])

    def test_no_cut_after_5_minutes(self):
        self.assertNotIn("BOT_EARLY_CUT5", self._run([(320, 98.0), (20, 96.5)])[0])

    def test_stop_to_entry_at_plus_3(self):
        closed, stops = self._run([(60, 103.2)])
        self.assertEqual(closed, [])
        self.assertEqual(stops, [100.0])


if __name__ == "__main__":
    unittest.main()
