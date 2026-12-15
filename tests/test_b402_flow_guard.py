"""B402: the money decides after entry (bot trades): adverse -> stop averaging, second check -> exit; favour -> filters stand down; waiting orders follow the money."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "backend"))
sys.path.append(os.path.join(ROOT, "tests"))
import auto_bot as ab  # noqa: E402,F401
ab.INVERT_SIGNALS = False   # B493: the live 1-hour inversion experiment must not change the rule tests
import market_flow as mf  # noqa: E402
from test_b318_auto_bot import make, ts  # noqa: E402
ab.FLOW_CE_STRONG_ONLY = False   # B450 rule is tested separately; the older guard tests use CE trades
ab.FLOW_EXIT_ON = True   # B456: the exit logic itself is still tested


def rows(t_last, bu, call_side=0, put_side=0, n=3):
    """n recorder rows 300 s apart ending at t_last; call_side/put_side in {-1,0,1}: +1 = money UP on that side."""
    out = []
    for i in range(n):
        k = i - (n - 1)
        r = {"n": "NIFTY", "t": int(t_last + k * 300), "px": 100.0, "bu": bu, "co": 7000.0, "po": 7000.0, "cm": 28000.0, "pm": 28000.0}
        r["ft"] = r["t"]   # B585: real recorder rows carry the futures time; FAVOUR needs it fresh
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

    def test_adverse_stops_averaging_then_exits_after_two_minutes(self):
        now = ts(11, 0)
        bot, t, closed, dropped, _ = self.setup(rows(now - 20, "SHORT_BUILDUP"))   # futures short build-up alone = score -2 against a CE
        bot.fast_manage()
        self.assertEqual(dropped, ["x1"])
        self.assertEqual(closed, [])                   # first sight: no exit yet
        t[0] += 60
        bot.state_rows = rows(t[0] - 20, "SHORT_BUILDUP")
        bot.fast_manage()
        self.assertEqual(closed, [])                   # only 60 s held
        t[0] += 90
        bot.state_rows = rows(t[0] - 20, "SHORT_BUILDUP")
        bot.fast_manage()
        self.assertEqual(closed, [("x1", "BOT_FLOW_EXIT")])   # 150 s held >= 120

    def test_very_clear_adverse_exits_at_once(self):
        now = ts(11, 0)
        bot, t, closed, dropped, _ = self.setup(rows(now - 20, "SHORT_BUILDUP", call_side=-1))   # futures AND call writing = -3
        bot.fast_manage()
        self.assertEqual(closed, [("x1", "BOT_FLOW_EXIT")])

    def test_one_calm_row_does_not_reset_but_two_do(self):
        now = ts(11, 0)
        bot, t, closed, _d, _s = self.setup(rows(now - 20, "SHORT_BUILDUP"))
        bot.fast_manage()                                   # adverse clock starts
        t[0] += 60
        bot.state_rows = rows(t[0] - 20, "LONG_BUILDUP")    # ONE calm row (flicker)
        bot.fast_manage()
        self.assertEqual(bot.state["taken"][0]["fadv_n"], 1)
        t[0] += 60
        bot.state_rows = rows(t[0] - 20, "SHORT_BUILDUP")   # adverse again: the old clock still counts (120 s since the first row)
        bot.fast_manage()
        self.assertEqual(closed, [("x1", "BOT_FLOW_EXIT")])

    def test_money_returning_for_two_rows_clears_the_count(self):
        now = ts(11, 0)
        bot, t, closed, _d, _s = self.setup(rows(now - 20, "SHORT_BUILDUP"))
        bot.fast_manage()
        for _ in range(2):
            t[0] += 60
            bot.state_rows = rows(t[0] - 20, "LONG_BUILDUP")
            bot.fast_manage()
        self.assertEqual(bot.state["taken"][0]["fadv_n"], 0)
        t[0] += 60
        bot.state_rows = rows(t[0] - 20, "SHORT_BUILDUP")
        bot.fast_manage()
        self.assertEqual(closed, [])                        # the clock restarted when the money really came back

    def test_pe_trade_is_favoured_by_money_down(self):
        now = ts(11, 0)
        bot, t, closed, dropped, _ = self.setup(rows(now - 20, "SHORT_BUILDUP", call_side=-1), side="PE")
        bot.fast_manage(); t[0] += 200
        bot.state_rows = rows(t[0] - 20, "SHORT_BUILDUP", call_side=-1)
        bot.fast_manage()
        self.assertEqual((closed, dropped), ([], []))
        self.assertEqual(bot.state["taken"][0]["flow"]["state"], "FAVOUR")

    def test_b413_old_futures_give_no_favour_and_deep_drawdown_ends_favour(self):
        now = ts(11, 0)
        bot, t, closed, dropped, stops = self.setup(rows(now - 400, "LONG_BUILDUP", call_side=1))   # futures 400 s old: ignored (limit 300)
        bot.fast_manage()
        self.assertNotEqual((bot.state["taken"][0].get("flow") or {}).get("state"), "FAVOUR")
        bot2, t2, c2, d2, st2 = self.setup(rows(now - 20, "LONG_BUILDUP", call_side=1))            # fresh money with us
        bot2.deps["position"] = lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "stop": 80.0, "levels": [{"price": 90}], "averaged": False}, 90.0)
        bot2.fast_manage()
        self.assertTrue(bot2.state["taken"][0].get("fav_dd_logged"))                               # premium -10%: FAVOUR no longer suppresses the old rules

    def test_no_data_changes_nothing(self):
        bot, t, closed, dropped, _ = self.setup([])
        bot.fast_manage()
        self.assertEqual((closed, dropped), ([], []))

    def test_favour_skips_cost_lock_and_filter_exit(self):
        now = ts(11, 0)
        bot, t, closed, dropped, stops = self.setup(rows(now - 20, "LONG_BUILDUP", put_side=1))
        bot.deps["position"] = lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "stop": 80.0, "levels": [], "averaged": False}, 112.0)   # +12% would normally move the stop to cost
        bot.deps["advice"] = lambda i: {"action": "EXIT", "level": "act", "title": "x"}
        bot.fast_manage(); t[0] += 200; bot.state_rows = rows(t[0] - 20, "LONG_BUILDUP", put_side=1); bot.fast_manage()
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


class EntryGate(unittest.TestCase):
    """B403: no new trade against the money; strong money with the trade turns a WAIT plan into an immediate entry."""
    def _bot(self, flow_rows, plan):
        t = [ts(10, 30)]
        opened = []
        bot, opened, live = make(lambda: t[0], plan=plan, opened=opened)
        bot.deps["flow"] = lambda n: flow_rows
        bot.deps["cancel_pending"] = lambda *a: True
        bot.deps["plan"] = lambda *a: {"ok": True, "plan": plan, "text": "t", "premium": 100.0, "stop_premium": 60.0, "target_premium": 153.0, "agree_pct": 80,
                                       "wait": [{"premium": 96.0}]}
        bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}])
        bot.state["day"] = "2026-12-02"
        return bot, t, opened

    def run_cycles(self, bot, t, n=4):
        for _ in range(n):
            bot.step(); t[0] += 20

    def test_adverse_money_blocks_entry(self):
        now = ts(10, 30)
        bot, t, opened = self._bot(rows(now - 20, "SHORT_BUILDUP", call_side=-1), "NOW")   # money DOWN, signals bullish (CE)
        self.run_cycles(bot, t)
        self.assertEqual(opened, [])
        self.assertIn("पैसा उलटी दिशा", bot.state["status"]["NIFTY"]["why"])

    def test_strong_money_makes_wait_plan_immediate(self):
        now = ts(10, 30)
        bot, t, opened = self._bot(rows(now - 20, "LONG_BUILDUP", put_side=1), "WAIT")
        self.run_cycles(bot, t)
        self.assertTrue(opened)
        self.assertFalse(any(x.get("wait") for x in bot.state["taken"]))

    def test_b415_no_clock_pause_same_direction_needs_money(self):
        now = ts(10, 30)
        bot, t, opened = self._bot(rows(now - 20, "LONG_BUILDUP", put_side=1), "NOW")          # money UP = with a CE
        bot.state["last_exit"] = {"NIFTY": {"side": "CE", "t": int(now) - 5}}                  # a CE trade of this name exited 5 seconds ago
        self.run_cycles(bot, t)
        self.assertTrue(opened)                                                                # no 15-minute wait: the money is with it -> taken at once
        bot2, t2, opened2 = self._bot([], "NOW")                                               # no fresh money data
        bot2.state["last_exit"] = {"NIFTY": {"side": "CE", "t": int(now) - 5}}
        self.run_cycles(bot2, t2)
        self.assertEqual(opened2, [])                                                          # same direction again without the money = no
        self.assertIn("इसी दिशा", bot2.state["status"]["NIFTY"]["why"])
        bot3, t3, opened3 = self._bot([], "NOW")
        bot3.state["last_exit"] = {"NIFTY": {"side": "PE", "t": int(now) - 5}}                 # the market turned: the OPPOSITE direction is free at once
        self.run_cycles(bot3, t3)
        self.assertTrue(opened3)

    def test_no_data_keeps_old_behaviour(self):
        bot, t, opened = self._bot([], "NOW")
        self.run_cycles(bot, t)
        self.assertTrue(opened)


class MorningKept(unittest.TestCase):
    def test_morning_trade_kept_when_money_not_against(self):
        for rws, closed_expected in ((rows(ts(9, 40) - 20, "LONG_BUILDUP", put_side=1), False), (rows(ts(9, 40) - 20, "SHORT_BUILDUP", call_side=-1), True), ([], True)):
            t = [ts(9, 40)]
            bot, _o, live = make(lambda: t[0])
            closed = []
            bot.deps["position"] = lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "stop": 80.0}, 101.0)
            bot.deps["close"] = lambda i, px, reason="MANUAL": closed.append(reason)
            bot.deps["flow"] = lambda n, r=rws: r
            bot.set_config(True, 4, 2, [])
            live.add("m1"); bot.state["day"] = "2026-12-02"
            bot.state["taken"] = [{"id": "m1", "name": "NIFTY", "t": int(t[0]) - 900, "side": "CE", "strike": 24500, "exit_by": 9 * 60 + 30, "morning": True, "filled": True}]
            bot.fast_manage()
            self.assertEqual("BOT_MORNING_EXIT" in closed, closed_expected)


class ReportLines(unittest.TestCase):
    def test_guard_lines_show_each_open_trade_and_counters(self):
        now = ts(11, 0)
        t = [now]
        bot, _o, live = make(lambda: t[0])
        bot.deps["position"] = lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "stop": 80.0, "levels": []}, 98.0)
        bot.deps["close"] = lambda i, px, reason="MANUAL": live.discard(i)
        bot.deps["flow"] = lambda n: rows(now - 20, "SHORT_BUILDUP")
        bot.set_config(True, 4, 2, [])
        live.add("x1"); bot.state["day"] = "2026-12-02"
        bot.state["taken"] = [{"id": "x1", "name": "NIFTY", "t": int(now) - 900, "side": "CE", "strike": 24500, "exit_by": None, "filled": True}]
        bot.fast_manage()
        txt = "\\n".join(bot.guard_lines(now))
        self.assertIn("NIFTY", txt)
        self.assertIn("ADVERSE", txt)
        self.assertIn("एवरेज रोका", txt)
        t[0] += 150
        bot.deps["flow"] = lambda n: rows(t[0] - 20, "SHORT_BUILDUP")
        bot.fast_manage()
        self.assertIn("पैसे से निकास 1", "\\n".join(bot.guard_lines(t[0])))

    def test_report_wiring(self):
        g = open(os.path.join(ROOT, "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn("guard=guard_report_lines(base)", g)
        r = open(os.path.join(ROOT, "backend", "server_report.py"), encoding="utf-8").read()
        self.assertIn("पैसे की निगरानी (हर खुले सौदे पर)", r)


class SameDirection(unittest.TestCase):
    def test_third_trade_in_same_direction_is_refused(self):
        t = [ts(10, 30)]
        bot, opened, live = make(lambda: t[0])
        bot.set_config(True, 6, 5, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}])
        bot.state["day"] = "2026-12-02"
        bot.state["taken"] = [{"id": "a", "name": "TCS", "t": int(t[0]) - 900, "side": "CE", "strike": 1, "exit_by": None, "filled": True},
                              {"id": "b", "name": "INFY", "t": int(t[0]) - 900, "side": "CE", "strike": 1, "exit_by": None, "filled": True},
                              {"id": "c", "name": "WIPRO", "t": int(t[0]) - 900, "side": "CE", "strike": 1, "exit_by": None, "filled": True}]   # B452: cap is 3 now
        live.update({"a", "b", "c"})
        bot.deps["position"] = lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "stop": 80.0}, 101.0)
        for _ in range(4):
            bot.step(); t[0] += 20
        self.assertEqual(opened, [])                       # NIFTY signal is bullish (CE): already 3 CE open
        self.assertIn("एक ही दिशा", bot.state["status"]["NIFTY"]["why"])

    def test_opposite_direction_is_not_blocked_by_the_limit(self):
        t = [ts(10, 30)]
        bot, opened, live = make(lambda: t[0])
        bot.set_config(True, 6, 5, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}])
        bot.state["day"] = "2026-12-02"
        bot.state["taken"] = [{"id": "a", "name": "TCS", "t": int(t[0]) - 900, "side": "PE", "strike": 1, "exit_by": None, "filled": True},
                              {"id": "b", "name": "INFY", "t": int(t[0]) - 900, "side": "PE", "strike": 1, "exit_by": None, "filled": True}]
        live.update({"a", "b"})
        bot.deps["position"] = lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "stop": 80.0}, 101.0)
        for _ in range(4):
            bot.step(); t[0] += 20
        self.assertTrue(opened)


class B432HoldUnlessAdverse(unittest.TestCase):
    def test_neutral_money_advisor_exit_does_not_close_and_keeps_averaging(self):
        g = Guard()
        now = ts(11, 0)
        bot, t, closed, dropped, stops = g.setup(rows(now - 20, "NEUTRAL"))
        bot.deps["advice"] = lambda i: {"action": "EXIT", "level": "act", "title": "x"}
        bot.fast_manage(); t[0] += 200; bot.state_rows = rows(t[0] - 20, "NEUTRAL"); bot.fast_manage()
        self.assertEqual(closed, [])
        self.assertEqual(dropped, [])

    def test_adverse_money_still_exits(self):
        g = Guard()
        now = ts(11, 0)
        bot, t, closed, dropped, stops = g.setup(rows(now - 20, "SHORT_BUILDUP", call_side=-1, put_side=1))
        bot.fast_manage(); t[0] += 200; bot.state_rows = rows(t[0] - 20, "SHORT_BUILDUP", call_side=-1, put_side=1); bot.fast_manage()
        self.assertTrue(closed)


class B450CeStrongOnly(unittest.TestCase):
    def test_default_on(self):
        src = open(os.path.join(ROOT, "backend", "auto_bot.py"), encoding="utf-8").read()
        self.assertIn("FLOW_CE_STRONG_ONLY = True", src)
