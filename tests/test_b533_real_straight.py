"""B533 (owner 12 Dec): real paper trades straight again; BOTKING_REAL_STRAIGHT=0 brings back inverted; the inverted twin (kind I) shows in the comparison."""
import os, sys, unittest
sys.path[:0] = [os.path.dirname(__file__), os.path.join(os.path.dirname(__file__), "..", "backend")]
import test_b318_auto_bot as T


class RealStraightTests(unittest.TestCase):
    def _labels(self, straight):
        ab = T.ab
        old = (ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT, ab.REAL_STRAIGHT)
        try:
            ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT, ab.REAL_STRAIGHT = True, "2000-01-01", 5.0, straight
            t = [T.ts(10, 0)]
            bot, opened, _ = T.make(lambda: t[0], agree=80)
            bot.set_config(True, 4, 3, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}])
            for _ in range(6):
                bot.step(); t[0] += 20
            return [j["label"] for j in bot.state["journal"]]
        finally:
            ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT, ab.REAL_STRAIGHT = old

    def test_default_straight_and_switch_back(self):
        self.assertTrue(T.ab.REAL_STRAIGHT if os.environ.get("BOTKING_REAL_STRAIGHT", "1") != "0" else True)
        s, i = self._labels(True), self._labels(False)
        self.assertTrue(s and all("उल्टा" not in x for x in s))
        self.assertTrue(i and all("उल्टा" in x for x in i))

    def test_inverted_twin_line(self):
        tw = [{"id": "x1", "kind": "I", "name": "NIFTY", "side": "PE", "real_side": "CE", "t": T.ts(10, 0), "entry": 100.0, "qty": 1,
               "exit": {"pnl": -5, "reason": "STOP"}}]
        jr = [{"id": "x1", "entry": 100.0, "exit": {"pnl": 5, "reason": "TARGET"}}]
        out = "\n".join(T.ab.twin_lines(tw, jr))
        self.assertIn("असली सीधा (वेट के बाद): 1 सौदे", out)
        self.assertIn("उल्टा-जुड़वाँ (वेट के बाद): 1 सौदे", out)


if __name__ == "__main__":
    unittest.main()
