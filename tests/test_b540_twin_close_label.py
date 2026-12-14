"""B540 (owner 12 Dec): shadows close at 15:15 even with no tick (last price); a raised stop hit in profit is labelled as profit kept."""
import os, sys, unittest
sys.path[:0] = [os.path.dirname(__file__), os.path.join(os.path.dirname(__file__), "..", "backend")]
import test_b318_auto_bot as T
T.ab.EARLY_CUT_ON = True   # B559: these tests exercise the early-cut code (switched off by default since 14 Dec)


class TwinCloseTests(unittest.TestCase):
    def _bot(self, px, t):
        bot, _o, _l = T.make(lambda: t[0])
        bot.deps["px_raw"] = lambda seg, sid: px["v"]
        bot.state["twins"] = [{"id": "w1", "kind": "CS", "name": "NIFTY", "side": "CE", "t": t[0], "qty": 1, "seg": "2", "sid": "1"}]
        return bot

    def test_no_tick_at_1515_closes_at_last_price(self):
        t = [T.ts(15, 0)]
        px = {"v": 100.0}
        bot = self._bot(px, t)
        bot._twin_tick(t[0]); t[0] += 30; px["v"] = 102.0; bot._twin_tick(t[0])
        t[0] = T.ts(15, 16); px["v"] = None; bot._twin_tick(t[0])
        ex = bot.state["twins"][0]["exit"]
        self.assertEqual((ex["reason"], ex["px"]), ("BOT_SQUARE_OFF", 102.0))

    def test_cut5_on_twin(self):
        t = [T.ts(10, 0)]
        px = {"v": 100.0}
        bot = self._bot(px, t)
        bot._twin_tick(t[0]); t[0] += 90; px["v"] = 96.8; bot._twin_tick(t[0])
        self.assertEqual(bot.state["twins"][0]["exit"]["reason"], "BOT_EARLY_CUT5")

    def test_profit_stop_label(self):
        bot, _o, _l = T.make(lambda: T.ts(10, 0))
        j = {"id": "x", "name": "TITAN", "side": "CE", "strike": 1, "lots": 1, "t": T.ts(10, 0), "entry": 100.0, "stop": 104.0, "target": 110.0,
             "partial": None, "label": "l", "why": {}, "path": [], "peak": 106.0, "peak_t": T.ts(10, 10), "trough": 100.0, "trough_t": T.ts(10, 0), "events": [], "lines": []}
        text = "\n".join(bot._jlines(j, {"t": T.ts(10, 30), "px": 104.0, "reason": "STOP_LOSS", "pnl": 300}))
        self.assertIn("ऊपर उठा स्टॉप लगा (मुनाफ़ा बचा)", text)


if __name__ == "__main__":
    unittest.main()
