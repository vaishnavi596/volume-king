"""B667 (owner 23 Dec 12:59 "हाँ, जोड़ दो"): "what if every trade of the old bot had been the other way round" - stop 5%, target 5%, record only."""
import json
import os
import sys
import unittest

sys.path[:0] = [os.path.dirname(__file__), os.path.join(os.path.dirname(__file__), "..", "backend")]
import test_b318_auto_bot as T   # noqa: E402

ab = T.ab


class Reversed(unittest.TestCase):
    def setUp(self):
        self.old = (ab.INVERT_SIGNALS, ab.ALT_FROM, ab.REAL_STRAIGHT, ab.STABLE_S, ab.MORNING_STABLE_S)
        ab.INVERT_SIGNALS, ab.ALT_FROM, ab.REAL_STRAIGHT = True, "2000-01-01", True
        self.t, self.px, self.done = [T.ts(10, 0)], {"CE": 100.0, "PE": 80.0}, {}
        self.bot, self.opened, self.live = T.make(lambda: self.t[0], agree=80)
        self.bot.deps.update(contract=lambda n, e, k, s: {"seg": "NSE_FNO", "sid": s, "lot": 75}, px_raw=lambda seg, sid: self.px[sid], watch_raw=lambda *a: None,
                             position=lambda i: ({"stop": None}, self.px["CE"]), closed_info=lambda i: self.done.get(i))
        do = self.bot.deps["open"]
        self.bot.deps["open"] = lambda *a, **k: dict(do(*a[:8]), qty=75, entry=self.px["CE"])
        self.bot.set_config(True, 4, 3, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "14:30"}])

    def tearDown(self):
        ab.INVERT_SIGNALS, ab.ALT_FROM, ab.REAL_STRAIGHT, ab.STABLE_S, ab.MORNING_STABLE_S = self.old

    def enter(self):
        for _ in range(8):
            if self.opened:
                break
            self.bot.step()
            self.t[0] += 20
        self.assertEqual((len(self.opened), self.opened[0][2]), (1, "CE"))
        self.bot.fast_manage()
        return next(w for w in self.bot.state["twins"] if w["kind"] == "I5")

    def end_real(self, pnl):
        self.live.clear()
        self.done["p1"] = {"closed_at": self.t[0], "exit": 1, "reason": "STOP_LOSS", "pnl": pnl}
        self.bot.step()

    def test_levels_and_the_old_track_untouched(self):
        w = self.enter()
        self.assertEqual((w["side"], w["entry"], w["stop"], w["target"]), ("PE", 80.0, 76.0, 84.0))
        i = next(x for x in self.bot.state["twins"] if x["kind"] == "I")
        self.assertEqual((i["side"], i["stop"], i["target"]), ("PE", round(80.0 * (1 - ab.SIMPLE_STOP_PCT / 100.0), 2), 84.0))     # K|I keeps the real trades' own stop
        self.assertEqual(len(self.opened), 1)                                          # nothing is traded for the record

    def test_target_net_after_costs_and_totals(self):
        self.enter()
        self.px.update(CE=92.0, PE=84.5)
        self.t[0] += 3
        self.bot.fast_manage()
        self.end_real(-650.0)
        d = self.bot.duel()
        self.assertEqual(d["r"], {"n": 1, "open": 0, "w": 1, "l": 0, "net": 250, "tn": 1, "tw": 1, "tnet": 250})     # (84 - 80) x 75 - 50
        self.assertEqual((d["o"]["net"], d["o"]["l"], d["o"]["tnet"]), (-650, 1, -650))
        self.t[0] += 86400
        d = self.bot.duel()
        self.assertEqual((d["r"]["n"], d["r"]["net"], d["r"]["tnet"], d["o"]["tnet"]), (0, 0, 250, -650))
        du = self.bot._duel_day(self.t[0])
        self.assertEqual((du["o"], du["tot"]["o"], du["tot"]["r"]), ({}, [1, 0, -650.0], [1, 1, 250.0]))
        self.assertEqual(ab.duel_view(du)["r"]["tnet"], 250)
        json.dumps(du)

    def test_it_runs_on_after_the_real_trade_and_a_jump_counts_in_full(self):
        self.enter()
        self.px["PE"] = 78.0
        self.end_real(300.0)
        self.t[0] += 3
        self.bot.fast_manage()
        d = self.bot.duel()
        self.assertEqual((d["r"]["open"], d["r"]["net"]), (1, -200))                   # still running: at its price now, costs off
        self.px["PE"] = 74.0
        self.t[0] += 3
        self.bot.fast_manage()                                                          # no open trade of the bot, the record is still followed every 3 s
        self.assertEqual((self.bot.duel()["r"]["open"], self.bot.duel()["r"]["net"]), (0, -500))   # sold at 74, not at 76

    def test_no_price_of_the_other_side_is_no_record(self):
        self.px["PE"] = None
        self.bot.step(); self.t[0] += 20; self.bot.step(); self.t[0] += 200; self.bot.step()
        d = self.bot.duel()
        self.assertEqual((d["o"]["n"], d["r"]["n"]), (1, 0))

    def test_a_busy_day_does_not_push_a_running_record_out(self):
        w = self.enter()
        for k in range(450):
            self.bot._twin_add({"id": "z%d" % k, "kind": "CS", "name": "NIFTY", "t": self.t[0], "mv": 0})
        tw = self.bot.state["twins"]
        self.assertTrue(any(x is w for x in tw))
        self.assertEqual(len(tw), 401)


if __name__ == "__main__":
    unittest.main()
