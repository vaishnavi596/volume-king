"""B712 (owner 29 Dec 12:15 / 12:28 "तीनों बनाओ"): the evening's five names out of all, the bot trades only those the next day, the old four go on as a record;
1-3-6 counts every closed loss; Home's totals never mix two rules."""
import json
import os
import pathlib
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "backend"), str(ROOT / "src")]
import night_five as nf   # noqa: E402
import test_v3_b709_lots136 as B   # noqa: E402

ab, T = B.ab, B.T
at = lambda d, h, m: datetime(2026, 12, d, h, m, tzinfo=nf.IST).timestamp()


def row(gap=0.5, prem=120.0, lot=100, turn=1e6, n=40):
    return {"g": [gap] * n, "p": prem, "lot": lot, "turn": turn, "k": 100.0, "t": 1}


def legs(day="2026-12-29", **names):
    return {"v": 1, "day": day, "n": {n: {"buy": "2027-01-28", "2026-12-29": row(9.0), "2027-01-28": r} for n, r in names.items()}}


class Pick(unittest.TestCase):
    NAMES = ["NIFTY", "BANKNIFTY", "SENSEX", "BSE", "MARUTI", "TCS", "HDFCBANK", "TATASTEEL"]

    def make(self, bad=(), **names):
        return nf.make(at(29, 19, 40), "2026-12-30", "2026-12-29", self.NAMES, legs(**names), bad)

    def test_all_names_on_the_same_footing_busiest_first(self):
        d = self.make(NIFTY=row(turn=9e9), BSE=row(turn=5e6), MARUTI=row(turn=8e6), TCS=row(turn=7e6), BANKNIFTY=row(turn=8e9), SENSEX=row(turn=6e6), HDFCBANK=row(turn=4e6))
        self.assertEqual(d["names"], ["NIFTY", "BANKNIFTY", "MARUTI", "TCS", "SENSEX"])
        self.assertEqual((d["rows"]["BSE"]["why"], d["rows"]["TATASTEEL"]["why"], d["why"]), ("turn", "measure", None))

    def test_only_an_option_the_bot_could_buy(self):
        d = self.make(NIFTY=row(prem=79.9), MARUTI=row(prem=401.0), TCS=row(prem=400.0), BSE=row(gap=2.1), HDFCBANK=row(n=5))
        self.assertEqual({n: d["rows"][n].get("why") for n in ("NIFTY", "MARUTI", "TCS", "BSE", "HDFCBANK")},
                         {"NIFTY": "cheap", "MARUTI": "costly", "TCS": None, "BSE": "gap", "HDFCBANK": "measure"})
        self.assertEqual(d["names"], ["TCS"])
        self.assertEqual((nf.PREM_MIN, nf.LOT_MAX), (ab.PREM_MIN_AM, 40000.0))        # the bot's own limits, not a second set

    def test_a_wider_gap_only_when_fewer_than_five_pass(self):
        many = {n: row(turn=1e6 + i) for i, n in enumerate(("NIFTY", "BANKNIFTY", "SENSEX", "BSE", "MARUTI"))}
        self.assertNotIn("TCS", self.make(TCS=row(gap=1.5, turn=9e9), **many)["names"])
        many.pop("MARUTI")
        self.assertEqual(self.make(TCS=row(gap=1.5, turn=9e9), **many)["names"][-1], "TCS")

    def test_the_gap_is_of_the_option_bought_tomorrow_not_of_the_dying_month(self):
        d = self.make(BSE=row(gap=0.4))
        self.assertEqual((d["rows"]["BSE"]["exp"], d["rows"]["BSE"]["gap"], d["names"]), ("2027-01-28", 0.4, ["BSE"]))

    def test_unclean_data_or_another_days_measure_gives_nothing(self):
        self.assertEqual(self.make(bad={"BSE"}, BSE=row())["rows"]["BSE"]["why"], "data")
        d = nf.make(at(29, 19, 40), "2026-12-30", "2026-12-29", self.NAMES, legs("2026-12-28", BSE=row()))
        self.assertEqual((d["names"], d["why"]), ([], "measure"))


class Day(unittest.TestCase):
    CON = {"%s|%s|%d|CE" % (n, e, k): ["X", 1, 1] for n, es in (("NIFTY", ("2026-12-29", "2027-01-05")), ("BSE", ("2026-12-29", "2027-01-28"))) for e in es for k in (90, 100, 110)}

    def test_which_expiry_on_which_day(self):
        self.assertEqual([nf.expiry_on(["2026-12-29", "2027-01-28"], d) for d in ("2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30")], ["2026-12-29"] + ["2027-01-28"] * 3)
        p = nf.plan(self.CON, ["NIFTY", "BSE"], "2026-12-24", "2026-12-28")
        self.assertEqual({n: (v["near"], v["buy"], v["morn"]) for n, v in p.items()}, {"NIFTY": ("2026-12-29", "2027-01-05", "2027-01-05"), "BSE": ("2026-12-29", "2027-01-28", "2027-01-28")})
        p = nf.plan(self.CON, ["BSE"], "2026-12-23", "2026-12-26")["BSE"]              # three days left: the bot still buys this month, the 09:31 version the next one
        self.assertEqual((p["buy"], p["morn"], sorted(p["ks"])), ("2026-12-29", "2027-01-28", ["2026-12-29", "2027-01-28"]))

    def leg(self, l=None, **k):
        r = dict({"ltp": 100.0, "bid": 99.5, "ask": 100.5, "vol": 400, "t": at(29, 11, 0)}, **k)
        return [(100.0, r, r), (110.0, dict(r, bid=1, ask=99), dict(r))]

    def test_measure_every_five_minutes_and_carry_on_after_a_restart(self):
        d = tempfile.mkdtemp()
        l = nf.Legs(d)
        self.assertTrue(l.note("BSE", "e", 100.0, self.leg(), 200, at(29, 11, 0)))
        self.assertFalse(l.note("BSE", "e", 100.0, self.leg(), 200, at(29, 11, 2)))
        l.save(at(29, 11, 2), {"BSE": {"buy": "e"}})
        l = nf.Legs(d)
        self.assertTrue(l.note("BSE", "e", 100.0, self.leg(vol=401), 200, at(29, 11, 6)))
        r = l.rows["BSE"]["e"]
        self.assertEqual((r["g"], r["p"], r["lot"], r["turn"], l.rows["BSE"]["buy"]), ([1.0, 1.0], 100.0, 200, 4 * 401 * 100 * 200, "e"))   # 401 cannot be shares: it counts lots
        self.assertFalse(l.note("BSE", "e", 100.0, self.leg(), 200, at(29, 16, 0)))
        self.assertFalse(l.note("BSE", "e", 100.0, self.leg(ltp=0), 200, at(29, 12, 0)))
        self.assertTrue(l.note("BSE", "e", 100.0, self.leg(t=at(30, 10, 0)), 200, at(30, 10, 0)))
        self.assertEqual(len(l.rows["BSE"]["e"]["g"]), 1)                               # a new day starts empty


class Evening(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.names = ["NIFTY", "BSE", "TCS"]
        self.due = ("2026-12-29", "2026-12-30")
        self.ready = {"for": "2026-12-30", "rows": {"BSE": {"why": ["costly"]}, "TCS": {"why": ["bars"]}}}

    def go(self, now, ready=None):
        return nf.evening(self.d, now, self.due, self.names, self.ready if ready is None else ready)

    def test_made_once_and_every_list_kept(self):
        nf.write_json(os.path.join(self.d, nf.LEGS_FILE), legs(NIFTY=row(), BSE=row(), TCS=row()))
        self.assertIsNone(self.go(at(29, 19, 12), {}))                                 # the morning version's list comes first
        d = self.go(at(29, 19, 15))
        self.assertEqual((d["for"], d["names"], d["rows"]["TCS"]["why"]), ("2026-12-30", ["BSE", "NIFTY"], "data"))
        self.assertIsNone(self.go(at(29, 23, 0)))
        self.assertEqual(len(open(os.path.join(self.d, "keep", nf.KEEP_FILE), encoding="utf-8").read().splitlines()), 1)

    def test_an_empty_list_is_tried_again_until_the_open(self):
        self.assertEqual(self.go(at(29, 19, 15))["why"], "measure")
        self.assertIsNone(self.go(at(29, 19, 25)))
        nf.write_json(os.path.join(self.d, nf.LEGS_FILE), legs(NIFTY=row()))
        self.assertEqual(self.go(at(30, 8, 30))["names"], ["NIFTY"])
        os.remove(os.path.join(self.d, nf.LIST_FILE))
        self.assertIsNone(self.go(at(30, 9, 0)))

    def test_the_day_comes_from_the_calendar_with_holidays(self):
        import morning_pick as mp
        off = {"2026-12-25"}
        ok = lambda x: x.weekday() < 5 and x.date().isoformat() not in off

        def nxt(now):
            x = nf.ist(now)
            while True:
                x += timedelta(days=1)
                if ok(x):
                    return x.date().isoformat()
        job = mp.EveningJob(self.d, self.names, {"is_day": ok, "next_day": nxt})
        self.assertEqual(job.days_for(at(24, 19, 30)), ("2026-12-24", "2026-12-28"))   # Christmas Friday and the weekend

    def test_runner_makes_it_and_follows_the_days_names(self):
        import clone_signal_runner as rn
        s = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
        b = s[s.index("def morning_ready_loop"):s.index("MOVE_FILE = Path")]
        self.assertLess(b.index("job.turn(time.time())"), b.index("night_five.evening("))
        self.assertIn("list(SYMBOLS) + list(STOCK_ROSTER)", b)
        with mock.patch.object(rn, "BASE_CHAIN", ("BSE",)), mock.patch.object(rn, "CHAIN_STOCKS", ("BSE",)), mock.patch.object(rn, "SLOW_NAMES", ("TCS",)), \
                mock.patch.object(rn, "OUT_FILE", pathlib.Path(self.d, "x.json")), mock.patch.object(rn, "ACTIVE_SEEN", {"at": 0.0}):
            nf.write_active(self.d, "2026-12-30", ["NIFTY", "MARUTI", "BSE", "HACK"], 1)
            rn.active_refresh(at(29, 10, 0))
            self.assertEqual(rn.CHAIN_STOCKS, ("BSE",))                                  # a word for another day
            rn.active_refresh(at(30, 10, 0))
            self.assertEqual((rn.CHAIN_STOCKS, "MARUTI" in rn.SLOW_NAMES, "TCS" in rn.SLOW_NAMES), (("BSE", "MARUTI"), False, True))
            self.assertEqual(set(rn.oi_names()), {"NIFTY", "BANKNIFTY", "SENSEX", "BSE", "MARUTI"})
            nine = ["a"] * 9
            self.assertEqual(rn.CHAIN_PACE.gap(at(30, 10, 0), nine), rn.CHAIN_PACE.gap(at(30, 10, 0), ["a"] * 4))   # never more calls a minute


class Bot(B.World):
    DAY = "2026-12-29"
    doc = {"for": DAY, "names": ["MARUTI", "NIFTY"], "made": 5}

    def start(self):
        super().start()
        self.px.setdefault("MARUTI", 100.0)
        self.px.setdefault("BSE", 100.0)
        self.bot.cfg["night5"] = True
        self.bot.deps["night5"] = lambda: self.doc
        self.bot.night_step(self.t[0])

    def run_names(self, *names, n=4):
        self.want = set(names)
        for _ in range(n):
            self.t[0] += 20
            self.bot.step()
        self.want = set()

    def o4(self):
        return [(w["name"], w.get("held")) for w in self.bot.state["twins"] if w["kind"] == "O4"]

    def test_only_the_five_are_ordered_the_old_names_are_written_down(self):
        self.assertEqual([(r["name"], r.get("rec")) for r in self.bot._active_rules()],
                         [("MARUTI", None), ("NIFTY", None), ("BANKNIFTY", True), ("SENSEX", True), ("BSE", True)])
        self.run_names("MARUTI", "BANKNIFTY", "BSE", n=8)
        self.assertEqual({p["symbol"].split()[0] for p in self.book.positions}, {"MARUTI"})
        self.assertEqual(sorted(self.o4()), [("BANKNIFTY", None), ("BSE", None)])
        w = next(w for w in self.bot.state["twins"] if w["kind"] == "O4")
        self.assertEqual((w["qty"], w["stop"], w["target"]), (B.LOT, 93.0, 105.0))
        self.assertIn("सिर्फ़ रिकॉर्ड", self.bot.state["status"]["BSE"]["why"])

    def test_the_line_of_the_old_four_is_its_records_and_the_bots_trades_in_them(self):
        self.go("NIFTY", True)
        self.go("MARUTI", False)
        self.run_names("BSE")
        self.px["BSE"] = 93.0
        self.t[0] += 5
        self.bot.step()
        d, win, lost = self.bot.duel(), 5.0 * B.LOT - 50, -7.0 * B.LOT - 50
        self.assertEqual((d["o"]["n"], d["o"]["net"]), (2, round(win + lost)))
        self.assertEqual((d["z"]["n"], d["z"]["net"], d["z"]["from"]), (2, round(win + lost), self.DAY))   # NIFTY real, BSE record; MARUTI is not theirs
        self.assertEqual(d["a"]["n"], 2)

    def test_the_old_four_have_their_own_direction_limit(self):
        ab.SAME_DIR_MAX = 2
        self.run_names("MARUTI", "NIFTY", "BANKNIFTY", "SENSEX", "BSE", n=8)
        self.assertEqual({p["symbol"].split()[0] for p in self.book.positions}, {"MARUTI", "NIFTY"})
        self.assertEqual(len(self.o4()), 1)                                             # NIFTY is one of the old bot's two
        self.assertFalse([w for w in self.bot.state["twins"] if w["kind"] in ("RD", "RX")])

    def test_the_owners_stop_for_the_day(self):
        self.bot.set_hold(True)
        self.run_names("MARUTI", "BSE")
        self.assertEqual((self.book.positions, self.o4()), ([], [("BSE", 1)]))
        self.assertEqual(self.bot.duel()["z"]["n"], 0)                                  # the line ends with the bot's, the record stays

    def test_no_list_means_the_old_four_and_says_why(self):
        for doc, why in ((None, "अभी नहीं बनी"), ({"for": "2026-12-28", "names": ["TCS"]}, "आज की सूची नहीं"), ({"for": self.DAY, "names": []}, "नाप पूरी नहीं")):
            self.doc, self.bot.state["n5"] = doc, None
            self.bot.night_step(self.t[0])
            v = self.bot.night_view()
            self.assertEqual((v["five"], v["names"]), (False, list(nf.OLD4)))
            self.assertIn(why, v["why"])
            self.assertFalse([r for r in self.bot._active_rules() if r.get("rec")])
        self.bot.deps["night5"] = lambda: 1 / 0
        self.bot.state["n5"] = None
        self.bot.night_step(self.t[0])
        self.assertEqual(self.bot.five_names(), ())
        self.go("BANKNIFTY", True)

    def test_the_names_stay_for_the_whole_day_and_a_restart(self):
        self.bot.step()
        self.doc = {"for": "2026-12-30", "names": ["TCS"]}                               # the evening's new list
        self.start()
        self.t[0] += 60
        self.bot.step()
        self.assertEqual(self.bot.five_names(), ("MARUTI", "NIFTY"))
        self.assertEqual(self.bot.night_view()["next"]["names"], ["TCS"])
        self.t[0] = T.ts(10, 0, (2026, 12, 30))
        self.bot.step()
        self.assertEqual(self.bot.five_names(), ("TCS",))

    def test_switch(self):
        r = self.bot.get_config()["rules"]
        self.bot.set_config(True, 200, 10, r)                                           # an app that does not know the switches
        self.assertEqual((self.bot.cfg["night5"], self.bot.cfg["count136"]), (True, False))
        self.bot.set_config(True, 200, 10, r, night5=False)
        self.assertEqual(self.bot.five_names(), ())
        self.assertIn("बंद", self.bot.night_view()["why"])
        self.start()                                                                     # it is on the disk (the start above turns it on again for the other tests)
        self.assertFalse(json.load(open(os.path.join(self.dir, "a.json"), encoding="utf-8"))["cfg"]["night5"])

    def test_view_board_and_live_names(self):
        self.go("MARUTI", True)
        v = self.bot.night_view()
        self.assertEqual((v["res"], v["other"]), ({"MARUTI": [1, 0, 275.0]}, []))
        self.assertEqual([r["n"] for r in self.bot.board()["rows"]][:2], ["MARUTI", "NIFTY"])
        self.assertEqual(self.bot.live_names(), ["MARUTI", "NIFTY", "BANKNIFTY", "SENSEX", "BSE"])
        json.dumps(self.bot.state)


class Count(B.World):
    def start(self):
        super().start()
        self.bot.cfg["count136"] = True

    def test_every_closed_loss_counts(self):
        self.bot.cfg["stop3"] = False   # B711 ends the day at the third loss; without it the count goes on
        self.assertEqual([self.go("NIFTY", w) for w in (True, False, False, False, True, False, True, False, False, True, True)], [1, 1, 3, 6, 1, 1, 3, 1, 3, 6, 1])
        a, b, c = self.open("NIFTY"), self.open("BANKNIFTY"), self.open("SENSEX")
        self.end(a, False)
        self.end(b, False)
        self.assertEqual(self.open("NIFTY")["lots"], 6)                                  # two losses closed, wherever they came from
        self.assertEqual(self.open("BANKNIFTY")["lots"], 6)                              # and it does not wait for the raised one
        self.end(c, True)
        self.assertEqual(self.bot._step_plan(self.t[0])["k"], 1)
        self.assertEqual(self.bot.status()["l136"], {"on": True, "next": 1, "busy": False, "all": 1, "lost": 0})

    def test_order_of_closing_not_of_opening(self):
        r = lambda i, t, x, v: {"id": i, "t": t, "k": 1, "c": None, "x": (x, v)}
        self.assertEqual(ab.step_count([r("a", 1, 50, -1.0), r("b", 2, 40, 9.0), r("c", 3, 45, -1.0)], 0)["k"], 3)
        self.assertEqual(ab.step_count([r("a", 1, 50, -1.0), r("b", 2, 60, 0.0), r("c", 3, 70, None), dict(r("d", 4, 1, 1), x=None)], 0)["k"], 3)
        self.assertEqual(ab.step_count([r(str(i), i, i, -1.0) for i in range(1, 5)], 0)["k"], 2)       # the third loss ends the run, the fourth starts the next
        self.assertEqual(ab.step_count([r("a", 1, 50, -1.0)], 50)["k"], 1)

    def test_new_day_switch_and_words(self):
        self.go("NIFTY", False)
        self.t[0] += 1
        self.bot.set_config(True, 200, 10, self.bot.get_config()["rules"], count136=False)
        self.assertEqual(self.bot._step_plan(self.t[0])["k"], 1)                         # another way of counting starts at nought
        self.bot.set_config(True, 200, 10, self.bot.get_config()["rules"], count136=True)
        self.t[0] += 1
        self.go("NIFTY", False)
        p = self.open("NIFTY")
        self.assertEqual(p["lots"], 3)
        self.assertIn("लगातार 1 हार, इसलिए 3 लॉट", " ".join(self.j(p)["why"]["notes"]))
        self.end(p, False)
        rep = "\n".join(ab.compact_lines(self.bot.state["journal"], [], [], T.ts(0, 0, B.TUE)))
        self.assertIn("L136A|हर हार गिनी|", rep)
        self.assertNotIn("\nL136|", rep)
        self.t[0] = T.ts(10, 0, (2026, 12, 30))
        self.assertEqual(self.open("NIFTY")["lots"], 1)

    def test_money_limit_and_paper_only(self):
        self.go("NIFTY", False)
        self.go("NIFTY", False)
        p = self.open("NIFTY", 600.0)
        self.assertEqual((p["lots"], self.j(p)["st"]["want"]), (5, 6))
        self.bot.deps["paper_only"] = lambda: False
        self.assertIsNone(self.bot._step_plan(self.t[0]))


class Totals(B.World):
    def test_a_changed_rule_starts_a_new_total_and_the_old_one_is_kept(self):
        self.go("NIFTY", True)
        self.go("NIFTY", False)
        d = self.bot.duel()
        self.assertEqual((d["era"]["from"], d["era"]["o"]["tn"], d["era"]["o"]["tnet"]), (self.bot.state["duel"]["d"], 2, d["o"]["tnet"]))
        self.bot.cfg.update(night5=True, count136=True)
        self.bot.deps["night5"] = lambda: {"for": "2026-12-30", "names": ["NIFTY"]}
        self.bot.step()
        self.assertEqual(self.bot.duel()["era"]["o"]["tn"], 2)                                  # not in the middle of a day
        self.t[0] = T.ts(10, 0, (2026, 12, 30))
        self.bot.step()
        self.go("NIFTY", True)
        d = self.bot.duel()
        self.assertEqual((d["era"]["from"], d["era"]["o"]["tn"], d["o"]["tn"], d["era"]["from"]), ("2026-12-30", 1, 3, "2026-12-30"))
        self.assertEqual([(e["from"], e["to"], e["m"], e["v"]["o"][0], e["v"]["a"][0]) for e in d["eras"]], [("2026-12-29", "2026-12-30", "4o", 2, 2)])
        self.bot.deps["night5"] = lambda: None                                           # a day without a list: the old four trade, the total goes on
        self.t[0] = T.ts(10, 0, (2026, 12, 31))
        self.bot.step()
        self.assertEqual((self.bot.five_names(), self.bot.duel()["era"]["from"]), ((), "2026-12-30"))

    def test_the_days_before_28_dec_are_taken_out_from_the_records(self):
        b = self.bot
        b.deep.folder = self.dir
        day = lambda d: T.ts(11, 0, (2026, 12, d))
        b.state["journal"] = [{"id": i, "name": "NIFTY", "t": day(d), "label": "", "exit": {"t": day(d) + 9, "pnl": v}} for i, d, v in (("p", 24, 500.0), ("q", 24, -200.0), ("x", 23, 7.0), ("r", 28, -900.0))]
        with open(os.path.join(self.dir, "duel-days.jsonl"), "w") as fh:
            for i, d, v in (("p", "2026-12-24", -40.0), ("q", "2026-12-24", 10.0), ("r", "2026-12-28", 5.0)):
                fh.write(json.dumps({"d": d, "kind": "I5", "rid": i, "x": [1, 1, "T", v]}) + "\n")
        b.state["duel"] = {"since": "2026-12-23", "d": "2026-12-28", "o": {}, "r": {}, "tot": dict({k: [0, 0, 0.0] for k in ab.DUEL_KEYS}, o=[3, 1, -600.0], a=[3, 1, -600.0], r=[3, 2, -25.0])}
        b._duel_tick(self.t[0])
        d = b.duel()
        self.assertEqual((d["era"]["from"], d["era"]["o"]["tn"], d["era"]["o"]["tnet"], d["o"]["tnet"]), ("2026-12-28", 1, -900, -600))
        self.assertEqual((d["era"]["r"]["tn"], d["era"]["r"]["tnet"]), (1, 5))


class Wiring(unittest.TestCase):
    G = (ROOT / "backend/clone_v2_gateway.py").read_text(encoding="utf-8")

    def test_gateway(self):
        for s in ('"night5": auto_night5', "body.lots136, body.count136, body.night5, body.stop3", 'payload["night5"] = app.state.auto_bot.night_view()', "list(leg_win[\"names\"].values())",
                  "ACTIVE_STOCKS[:] = want", "nfive.write_active("):
            self.assertIn(s, self.G)
        loop = self.G[self.G.index("    def slow_oi_loop():"):self.G.index("    def ws_preopen_check(")]
        self.assertLess(loop.index("legs_tick(now)"), loop.index("slow_oi_write(now)"))
        body = self.G[self.G.index("    def legs_tick(now):"):self.G.index("    def mem_avail_mb():")]
        self.assertNotIn("provider()", body)                                             # never a Dhan call

    def test_installer_brings_the_new_module_to_both_places(self):
        s = (ROOT / "ops/install_server_away_20261127.sh").read_text(encoding="utf-8")
        self.assertLess(s.index('"$WORK/night_five.py" && python3 -m py_compile'), s.index("prev_take ||"))
        self.assertIn('for _d in "$ROOT:640" "$SIG:600"; do [ -f "${_d%%:*}/night_five.py" ]', s)


if __name__ == "__main__":
    unittest.main()
