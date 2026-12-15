import os, unittest
import auto_bot, market_flow
from datetime import datetime


def _bars(closes, t0=None):
    t0 = t0 or int(datetime(2026, 12, 15, 10, 0, tzinfo=auto_bot.IST).timestamp())
    return [[t0 + 60 * i, c, c * 1.0005, c * 0.9995, c, 1] for i, c in enumerate(closes)]


class MoveCtx(unittest.TestCase):
    def test_ran_and_pos(self):
        closes = [100.0] * 40 + [100.0 + 0.02 * i for i in range(1, 21)]   # last 20 min climbing
        mc = auto_bot.move_ctx(_bars(closes), "CE")
        self.assertGreater(mc["ran"], 0)
        self.assertGreater(mc["pos"], 0.8)
        self.assertLess(auto_bot.move_ctx(_bars(closes), "PE")["ran"], 0)
        mc["d"] = "R"
        self.assertTrue(auto_bot._mc_code(mc).startswith("|dR zऊ r+"))

    def test_ran_flag(self):
        self.assertTrue(auto_bot._mc_ran({"ran": 0.4, "m15": 0.3}))
        self.assertFalse(auto_bot._mc_ran({"ran": 0.1, "m15": 0.3}))
        self.assertFalse(auto_bot._mc_ran({}))

    def test_tb_line_and_vs_kind(self):
        j = lambda n, p, mc: {"id": n, "name": n, "side": "CE", "strike": 1, "t": 1000, "entry": 10.0, "peak": 10.0, "trough": 10.0, "lots": 1,
                              "label": "x", "mc": mc, "exit": {"t": 1100, "reason": "STOP_LOSS", "pnl": p}}
        out = auto_bot.compact_lines([j("A", -800, {"ran": 0.4, "m15": 0.3, "d": "R", "pos": 0.9}), j("B", 500, {"ran": 0.0, "m15": 0.3, "d": "R", "pos": 0.5})], [], [], 0)
        self.assertIn("TB|चल-निकली n1 w0 -800|बाकी n1 w1 +500", out)
        self.assertTrue(any(x.startswith("T|A|") and "|dR zऊ r+0.40/0.30" in x for x in out))


class FavFresh(unittest.TestCase):
    def setUp(self):
        self.b = auto_bot.AutoBot.__new__(auto_bot.AutoBot)
        self.b._fstat = lambda *a, **k: None

    def test_old_futures_not_favour(self):
        fv = {"s": 2, "state": "FAVOUR", "t": 1000, "ev": {"ft": 1000 - 300}}
        r = self.b._fav_fresh(fv, 1000)
        self.assertEqual(r["state"], "NEUTRAL")
        self.assertTrue(r["stale"])
        self.assertEqual(self.b._fav_fresh(dict(fv, ev={"ft": None}), 1000)["state"], "NEUTRAL")

    def test_fresh_futures_favour(self):
        fv = {"s": 3, "state": "FAVOUR", "t": 1000, "ev": {"ft": 1000 - 60}}
        self.assertEqual(self.b._fav_fresh(fv, 1000)["state"], "FAVOUR")

    def test_adverse_untouched(self):
        fv = {"s": -2, "state": "ADVERSE", "t": 1000, "ev": {"ft": 1}}
        self.assertIs(self.b._fav_fresh(fv, 1000), fv)

    def test_flow_returns_ft(self):
        import inspect
        self.assertIn('"ft": ft', inspect.getsource(market_flow.flow))


if __name__ == "__main__":
    unittest.main()
