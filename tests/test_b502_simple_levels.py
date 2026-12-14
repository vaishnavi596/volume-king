"""B502: in the straight/inverted experiment both trades get the same +-5% stop/target."""
import os, sys, unittest
sys.path[:0] = [os.path.dirname(__file__), os.path.join(os.path.dirname(__file__), "..", "backend")]
import test_b318_auto_bot as T
T.ab.EARLY_CUT_ON = True   # B559: these tests exercise the early-cut code (switched off by default since 14 Dec)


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
            self.assertTrue(all("सीधा" in j["label"] and "उल्टा" not in j["label"] for j in bot.state["journal"]))   # B533: real trades straight again (B503 was inverted only)
            for o in opened:
                self.assertEqual((o[4], o[5]), (95.0, 105.0))
        finally:
            ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT = old


if __name__ == "__main__":
    unittest.main()


class ExperimentExitTests(unittest.TestCase):   # B507
    def _run(self, px_after, at=200, hold_to=None, carry=True):
        ab = T.ab
        old = (ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT, ab.ALT_ONLY_INV)
        try:
            ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT, ab.ALT_ONLY_INV = True, "2000-01-01", 5.0, True
            t = [T.ts(10, 0)]
            bot, opened, live = T.make(lambda: t[0], agree=80)
            px = {"v": 100.0}
            closed = []
            bot.deps["position"] = lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "stop": 95.0, "booked": False}, px["v"]) if i in live else (None, None)
            bot.deps["close"] = lambda i, p, reason=None: (closed.append((i, p, reason)), live.discard(i))
            bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "15:10"}])
            bot.cfg["carry"] = carry
            bot.step(); t[0] += 20; bot.step()
            self.assertEqual(len(opened), 1)
            self.assertTrue(bot.state["taken"][0].get("exp"))
            px["v"] = px_after
            t[0] += at; bot.step()
            if hold_to:
                t[0] = hold_to; bot.step()
            return closed
        finally:
            ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT, ab.ALT_ONLY_INV = old

    def test_cut_when_still_3pct_down_after_3_minutes(self):
        closed = self._run(96.5)
        self.assertEqual([c[2] for c in closed], ["BOT_EARLY_CUT5"])

    def test_no_cut_when_only_2pct_down(self):
        self.assertEqual(self._run(98.0), [])

    def test_experiment_trade_closed_at_1515_even_with_carry_on(self):
        closed = self._run(101.0, hold_to=T.ts(15, 16))
        self.assertEqual([c[2] for c in closed], ["BOT_SQUARE_OFF"])


class BoxLeanTests(unittest.TestCase):   # B508
    def test_box_leans_and_report_line(self):
        ab = T.ab
        row = {"T": {"b": 70, "s": 30}, "C": {"b": 40, "s": 60}, "M": {"b": 50, "s": 50}, "N": {"b": 55, "s": 45}}
        self.assertEqual(ab.box_leans(row), {"T": 1, "C": -1, "M": 0, "N": 1})
        self.assertEqual(ab.box_leans(None), {})
        rows = [{"k": "d", "t": 1, "n": "X", "c": "low_conf", "bx": {"T": 1, "C": -1}, "o15": 0.2},
                {"k": "d", "t": 2, "n": "X", "c": "low_conf", "bx": {"T": 1, "C": -1}, "o15": -0.2}]
        text = "\n".join(ab.tape_summary(rows))
        self.assertIn("T 50% (2 में)", text)
        self.assertIn("C 50% (2 में)", text)
