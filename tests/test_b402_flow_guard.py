"""B402: the money decides after entry (bot trades): adverse -> stop averaging, second check -> exit; favour -> filters stand down; waiting orders follow the money."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "backend"))
sys.path.append(os.path.join(ROOT, "tests"))
import auto_bot as ab  # noqa: E402,F401
import market_flow as mf  # noqa: E402
from test_b318_auto_bot import make, ts  # noqa: E402


def rows(t_last, bu, call_side=0, put_side=0, n=3):
    """n recorder rows 300 s apart ending at t_last; call_side/put_side in {-1,0,1}: +1 = money UP on that side."""
    out = []
    for i in range(n):
        k = i - (n - 1)
        r = {"n": "NIFTY", "t": int(t_last + k * 300), "px": 100.0, "bu": bu, "co": 7000.0, "po": 7000.0, "cm": 28000.0, "pm": 28000.0}
        if i == n - 1:
            if call_side:   # call buying (OI up, premium up) = +1 ; call writing (OI up, premium down) = -1
                r["co"] = 7700.0; r["cm"] = 7700.0 * (4.0 * (1.1 if call_side > 0 else 0.9))
            if put_side:    # put writing (OI up, premium down) = +1 ; put buying = -1
                r["po"] = 7700.0; r["pm"] = 7700.0 * (4.0 * (0.9 if put_side > 0 else 1.1))
        out.append(r)
    return out


class Guard(unittest.TestCase):
    def setup(self, state_rows, side="CE", age=1200):
        t = [ts(11, 0)]
        bot, _o, live = make(lambda: t[0])
        closed, dropped, stops = [], [], []
        bot.deps["position"] = lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "stop": 80.0, "levels": [{"price": 90}], "averaged": False}, 98.0) if i in live else (None, None)
        bot.deps["close"] = lambda i, px, reason="MANUAL": (closed.append((i, reason)), live.discard(i))
        bot.deps["drop_levels"] = lambda i: dropped.append(i)
        bot.deps["edit_stop"] = lambda i, s: stops.append(s)
        bot.state_rows = state_rows
        bot.deps["flow"] = lambda n: bot.state_rows
        bot.set_config(True, 4, 2, [])
        live.add("x1"); bot.state["day"] = "2026-12-02"
        bot.state["taken"] = [{"id": "x1", "name": "NIFTY", "t": int(t[0]) - age, "side": side, "strike": 24500, "exit_by": None, "filled": True}]
        return bot, t, closed, dropped, stops

    def test_adverse_stops_averaging_then_exits_on_second_row(self):
        now = ts(11, 0)
        bot, t, closed, dropped, _ = self.setup(rows(now - 20, "SHORT_BUILDUP", call_side=-1))   # futures short build-up + call writing = money DOWN; trade is a CE
        bot.fast_manage()
        self.assertEqual(dropped, ["x1"])
        self.assertEqual(closed, [])                   # first sight: no exit yet
        bot.fast_manage()
        self.assertEqual(closed, [])                   # same recorder row is not counted twice
        t[0] += 200
        bot.state_rows = rows(t[0] - 20, "SHORT_BUILDUP", call_side=-1)    # a NEW row, still adverse
        bot.fast_manage()
        self.assertEqual(closed, [("x1", "BOT_FLOW_EXIT")])

    def test_money_returning_clears_the_count(self):
        now = ts(11, 0)
        bot, t, closed, _d, _s = self.setup(rows(now - 20, "SHORT_BUILDUP", call_side=-1))
        bot.fast_manage()
        t[0] += 200
        bot.state_rows = rows(t[0] - 20, "LONG_BUILDUP")
        bot.fast_manage()
        self.assertEqual(bot.state["taken"][0]["fadv_n"], 0)
        t[0] += 200
        bot.state_rows = rows(t[0] - 20, "SHORT_BUILDUP", call_side=-1)
        bot.fast_manage()
        self.assertEqual(closed, [])                   # count restarted from 1

    def test_pe_trade_is_favoured_by_money_down(self):
        now = ts(11, 0)
        bot, t, closed, dropped, _ = self.setup(rows(now - 20, "SHORT_BUILDUP", call_side=-1), side="PE")
        bot.fast_manage(); t[0] += 200
        bot.state_rows = rows(t[0] - 20, "SHORT_BUILDUP", call_side=-1)
        bot.fast_manage()
        self.assertEqual((closed, dropped), ([], []))
        self.assertEqual(bot.state["taken"][0]["flow"]["state"], "FAVOUR")

    def test_no_data_changes_nothing(self):
        bot, t, closed, dropped, _ = self.setup([])
        bot.fast_manage()
        self.assertEqual((closed, dropped), ([], []))

    def test_favour_skips_cost_lock_and_filter_exit(self):
        now = ts(11, 0)
        bot, t, closed, dropped, stops = self.setup(rows(now - 20, "LONG_BUILDUP", put_side=1))
        bot.deps["position"] = lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "stop": 80.0, "levels": [], "averaged": False}, 112.0)   # +12% would normally move the stop to cost
        bot.deps["advice"] = lambda i: {"action": "EXIT", "level": "act", "title": "x"}
        bot.fast_manage(); t[0] += 400; bot.fast_manage()
        self.assertEqual((closed, stops), ([], []))


class Waiting(unittest.TestCase):
    def test_wiring_text(self):
        src = open(os.path.join(ROOT, "backend", "auto_bot.py"), encoding="utf-8").read()
        self.assertIn("BOT_WAIT_FLOW", src)
        self.assertIn('fv["s"] >= 3', src)
        gw = open(os.path.join(ROOT, "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn('"flow": auto_flow', gw)
        self.assertIn("FLOW_EXIT", gw)
        self.assertIn("set_guard", gw)
        mn = open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8").read()
        self.assertIn("clone_v2_gateway.paper_guard(", mn)


if __name__ == "__main__":
    unittest.main()
