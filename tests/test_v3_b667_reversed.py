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

    def test_the_wide_stop_record_runs_on_to_the_end_of_the_day(self):
        self.enter()
        w = next(x for x in self.bot.state["twins"] if x["kind"] == "S15")
        self.assertEqual((w["side"], w["entry"], w["stop"], w["target"]), ("CE", 100.0, 85.0, 105.0))
        for px in (92.5, 89.0, 87.9):
            self.px["CE"] = px
            self.t[0] += 3
            self.bot.fast_manage()
            if px == 92.5:
                self.end_real(-575.0)                      # the real trade ended at its own stop
        d = self.bot.duel()["w"]
        self.assertEqual((d["open"], d["net"]), (1, -957))
        self.assertEqual({k: v[1] for k, v in w["hit"].items()}, {"-7": 92.5, "-10": 89.0, "-12": 87.9})
        self.t[0] += 3 * 3600                              # far past the 60 minutes the old after-watch lasts
        self.px["CE"] = 105.5
        self.bot.fast_manage()
        self.assertEqual((w["exit"]["reason"], w["exit"]["pnl"]), ("TARGET", 325.0))
        self.assertEqual(self.bot.duel()["w"], {"n": 1, "open": 0, "w": 1, "l": 0, "net": 325, "tn": 1, "tw": 1, "tnet": 325})
        j = self.bot.state["journal"][-1]["s15"]
        self.assertEqual((sorted(j["hit"]), j["pnl"], j["x"][2]), (["-10", "-12", "-7", "5"], 325.0, "TARGET"))
        self.assertEqual(self.bot.duel()["o"]["net"], -575)
        with open(os.path.join(self.bot.deep.folder, "duel-days.jsonl"), encoding="utf-8") as fh:      # one line per finished record, whatever happens to the twin list
            rows = [json.loads(x) for x in fh]
        self.assertEqual([(r["kind"], r["rid"], r["x"][3]) for r in rows if r["kind"] == "S15"], [("S15", "p1", 325.0)])
        self.assertEqual(rows[-1]["hit"]["-10"][1], 89.0)
        self.bot.state["twins"] = []
        self.t[0] += 3
        self.bot.fast_manage()
        self.assertEqual(self.bot.duel()["w"]["net"], 325)                                             # the sums do not come from that list

    def test_the_wide_stop_record_ends_at_1515(self):
        self.enter()
        self.px["CE"] = 97.0
        self.end_real(10.0)
        self.t[0] = T.ts(15, 15) + 1
        self.bot.fast_manage()
        w = next(x for x in self.bot.state["twins"] if x["kind"] == "S15")
        self.assertEqual((w["exit"]["reason"], w["exit"]["pnl"]), ("BOT_SQUARE_OFF", -275.0))

    def ten(self):
        self.enter()
        w = next(x for x in self.bot.state["twins"] if x["kind"] == "S10")
        self.assertEqual((w["side"], w["entry"], w["stop"], w["target"]), ("CE", 100.0, 90.0, 107.0))
        return w

    def go(self, px, s=3):
        self.px["CE"] = px
        self.t[0] += s
        self.bot.fast_manage()

    def test_stop_ten_with_two_targets_out_of_one_record(self):
        w = self.ten()
        self.bot.deps["quote_raw"] = lambda seg, sid: {"bid": self.px["CE"] - 0.5, "ltp": self.px["CE"], "t": self.t[0]}
        self.go(92.0)
        self.end_real(-575.0)                                       # the real trade is out at 7%, both pairs go on
        self.go(91.0)
        d = self.bot.duel()
        self.assertEqual([(d[k]["open"], d[k]["net"]) for k in "pq"], [(1, -725), (1, -725)])
        self.go(105.4)
        d = self.bot.duel()
        self.assertEqual([(d[k]["open"], d[k]["w"], d[k]["net"]) for k in "pq"], [(0, 1, 325), (1, 0, 355)])   # +5%: one pair is done, at its target; the other runs
        self.go(88.0)                                               # back through the stop, never saw +7%
        d = self.bot.duel()
        self.assertEqual([(d[k]["n"], d[k]["open"], d[k]["net"], d[k]["tnet"], d[k]["from"]) for k in "pq"], [(1, 0, 325, 325, d["d"]), (1, 0, -950, -950, d["d"])])
        self.assertEqual((w["bid"], w["t5"]["bid"], sorted(w["hit"])), (87.5, 104.9, ["-7", "5"]))
        j = self.bot.state["journal"][-1]["s10"]
        self.assertEqual((j["pnl"], j["t5"]["pnl"], j["x"][2]), (-950.0, 325.0, "STOP_LOSS"))
        with open(os.path.join(self.bot.deep.folder, "duel-days.jsonl"), encoding="utf-8") as fh:
            r = [x for x in map(json.loads, fh) if x["kind"] == "S10"]
        self.assertEqual([(x["rid"], x["x"][3], x["t5"]["pnl"], x["bid"]) for x in r], [("p1", -950.0, 325.0, 87.5)])
        self.assertEqual((len(self.opened), self.bot.duel()["o"]["net"]), (1, -575))
        self.t[0] += 86400
        self.assertEqual([(self.bot.duel()[k]["n"], self.bot.duel()[k]["tnet"]) for k in "pq"], [(0, 325), (0, -950)])

    def test_stop_ten_without_a_target_is_the_same_for_both(self):
        self.ten()
        self.go(89.0)
        d = self.bot.duel()
        self.assertEqual([(d[k]["l"], d[k]["net"]) for k in "pq"], [(1, -875), (1, -875)])

    def test_stop_ten_a_jump_over_both_targets(self):
        self.ten()
        self.go(109.0)
        d = self.bot.duel()
        self.assertEqual([(d[k]["w"], d[k]["net"]) for k in "pq"], [(1, 325), (1, 475)])

    def test_stop_ten_ends_at_1515(self):
        self.ten()
        self.go(106.0)
        self.t[0] = T.ts(15, 15)
        self.go(101.0, 1)
        d = self.bot.duel()
        self.assertEqual([(d[k]["w"], d[k]["net"]) for k in "pq"], [(1, 325), (1, 25)])

    def five(self):
        self.enter()
        return next(x for x in self.bot.state["twins"] if x["kind"] == "X5")

    def test_sold_after_five_minutes_at_the_buyers_price(self):
        w = self.five()
        t0 = w["t0"]
        self.assertEqual((w["side"], w["entry"], w["stop"], w["target"]), ("CE", 100.0, round(100 - ab.SIMPLE_STOP_PCT, 2), None))
        q = {"bid": 107.5, "ask": 108.5, "ltp": 108.0, "t": 0}
        self.bot.deps["quote_raw"] = lambda seg, sid: dict(q)
        self.px["CE"] = 108.0                                       # past the real target: this record goes on
        self.t[0] = t0 + 297
        q["t"] = self.t[0]
        self.bot.fast_manage()
        self.assertIsNone(w["exit"])
        self.assertEqual((self.bot.duel()["x"]["open"], self.bot.duel()["x"]["net"]), (1, 550))
        self.t[0] = t0 + 300                                        # to the second, but the quote is 6 s old: wait for the next one
        q["t"] = self.t[0] - 6
        self.bot.fast_manage()
        self.assertIsNone(w["exit"])
        self.px["CE"] = 90.0                                        # under the stop while waiting: still sold at the next fresh price, not at the stop
        self.bot.fast_manage()
        self.assertIsNone(w["exit"])
        self.t[0] = t0 + 304
        q.update(bid=89.5, ltp=90.0, t=self.t[0])
        self.bot.fast_manage()
        self.assertEqual((w["exit"]["reason"], w["exit"]["px"], w["exit"]["pnl"], w["late"], w["src"], w["ltp"]), ("TIME_5M", 89.5, round(-10.5 * 75 - 50, 2), 4, "bid", 90.0))
        self.end_real(325.0)
        d = self.bot.duel()
        self.assertEqual({k: d["x"][k] for k in ("n", "open", "w", "l", "net", "tn", "tnet", "from")},
                         {"n": 1, "open": 0, "w": 0, "l": 1, "net": -838, "tn": 1, "tnet": -838, "from": d["d"]})
        self.assertNotIn("from", d["w"])
        self.assertEqual(d["o"]["net"], 325)                        # the real trade keeps its own result
        j = self.bot.state["journal"][-1]["x5"]
        self.assertEqual((j["e"], j["late"], j["src"], j["x"][2]), (100.0, 4, "bid", "TIME_5M"))
        with open(os.path.join(self.bot.deep.folder, "duel-days.jsonl"), encoding="utf-8") as fh:
            r = [x for x in map(json.loads, fh) if x["kind"] == "X5"]
        self.assertEqual([(x["rid"], x["late"], x["src"], x["x"][1]) for x in r], [("p1", 4, "bid", 89.5)])
        self.assertEqual(len(self.opened), 1)                       # nothing is traded for the record
        self.t[0] += 86400
        self.assertEqual((self.bot.duel()["x"]["n"], self.bot.duel()["x"]["tnet"]), (0, -838))

    def test_the_stop_still_counts_inside_the_five_minutes(self):
        w = self.five()
        self.t[0] = w["t0"] + 120
        self.px["CE"] = 91.0
        self.bot.fast_manage()
        self.assertEqual((w["exit"]["reason"], w["exit"]["px"]), ("STOP_LOSS", 91.0))

    def test_no_buyers_price_for_half_a_minute_takes_the_last_trade(self):
        w = self.five()
        self.bot.deps["quote_raw"] = lambda seg, sid: {"bid": 0, "ask": 101.0, "ltp": 101.0, "t": self.t[0]}
        self.px["CE"] = 101.0
        for late, done in ((0, False), (29, False), (30, True)):
            self.t[0] = w["t0"] + 300 + late
            self.bot.fast_manage()
            self.assertEqual(w["exit"] is not None, done)
        self.assertEqual((w["exit"]["px"], w["src"], w["late"]), (101.0, "ltp", 30))

    def test_no_price_at_all_ends_at_1515_with_the_last_seen_one(self):
        w = self.five()
        self.t[0] = w["t0"] + 60
        self.px["CE"] = 103.0
        self.bot.fast_manage()
        self.px["CE"] = None
        self.t[0] = w["t0"] + 900
        self.bot.fast_manage()
        self.assertIsNone(w["exit"])
        self.t[0] = T.ts(15, 15) + 1
        self.bot.fast_manage()
        self.assertEqual((w["exit"]["reason"], w["exit"]["px"], w["exit"]["no_tick"]), ("BOT_SQUARE_OFF", 103.0, True))

    def test_a_page_from_before_the_update_goes_on(self):
        self.bot.state["duel"] = {"since": "2026-12-23", "d": "2026-12-24", "o": {"a": 5.0}, "r": {}, "b": {}, "w": {}, "tot": {k: [1, 1, 10.0] for k in "orbw"}}
        self.enter()
        d = self.bot.duel()
        self.assertEqual((d["since"], d["x"]["tn"], d["o"]["tnet"]), ("2026-12-23", 0, 15))

    def blocked(self, **flow):
        """Two CALL trades run, the third signal (NIFTY CALL) is stopped by the direction rule."""
        self.live |= {"a", "b"}
        self.bot.state["day"] = ab.datetime.fromtimestamp(self.t[0], ab.IST).date().isoformat()
        self.bot.state["taken"] = [{"id": k, "name": n, "side": "CE", "strike": 1, "t": self.t[0] - 60} for k, n in (("a", "SENSEX"), ("b", "BANKNIFTY"))]
        for k, v in flow.items():
            setattr(self.bot, k, v)
        for _ in range(5):
            self.bot.step()
            self.t[0] += 20
        self.assertEqual(self.opened, [])
        return [w for w in self.bot.state["twins"] if w["kind"] in ("RD", "RX")]

    def test_a_trade_the_direction_rule_stopped_is_written_down_once(self):
        got = self.blocked()
        self.assertEqual([(w["kind"], w["name"], w["side"], w["entry"], w["target"]) for w in got], [("RD", "NIFTY", "CE", 100.0, 105.0)])
        self.assertEqual(got[0]["stop"], round(100 - ab.SIMPLE_STOP_PCT, 2))
        self.assertEqual(self.bot.duel()["b"]["open"], 1)
        self.assertEqual((self.bot.duel()["o"]["n"], self.bot.duel()["r"]["n"]), (0, 0))      # never mixed into the bot's own numbers
        self.px["CE"] = 105.5
        self.t[0] += 3
        self.bot.fast_manage()
        d = self.bot.duel()["b"]
        self.assertEqual((d["n"], d["open"], d["w"], d["net"], d["tnet"]), (1, 0, 1, round(5 * got[0]["qty"] - 50), round(5 * got[0]["qty"] - 50)))
        self.assertEqual(self.opened, [])

    def test_a_trade_another_check_would_stop_too_is_marked(self):
        got = self.blocked(_flow=lambda t, now: {"state": "ADVERSE", "s": -3, "t": now, "ev": {}})
        self.assertEqual([(w["kind"], w["also"]) for w in got], [("RX", "flow")])
        self.assertEqual(self.bot.duel()["b"]["n"], 0)

    def test_a_busy_day_does_not_push_a_running_record_out(self):
        w = self.enter()
        for k in range(ab.TWIN_KEEP + 50):   # B668: the list keeps TWIN_KEEP (was 400)
            self.bot._twin_add({"id": "z%d" % k, "kind": "CS", "name": "NIFTY", "t": self.t[0], "mv": 0})
        tw = self.bot.state["twins"]
        self.assertTrue(any(x is w for x in tw))
        self.assertEqual(len(tw), ab.TWIN_KEEP + 4)   # the reversed, the wide-stop, the 5-minute and the 10%-stop record of the running trade stay


if __name__ == "__main__":
    unittest.main()
