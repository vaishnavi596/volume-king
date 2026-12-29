"""B709 (owner 29 Dec 09:58 "एक हार के बाद दूसरा लॉट 3 से, दूसरा हार के बाद तीसरा लॉट 6 पे ... आज से ही लागू करें"): 1-3-6 lots on the bot's own PAPER trades.
The real paper engine and the real bot run together here; every record line stays on 1 lot."""
import json
import os
import pathlib
import re
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "backend"), str(ROOT / "src")]
import test_b318_auto_bot as T   # noqa: E402
import server_paper_positions as sp   # noqa: E402
import test_v3_b667_phone_page as ph   # noqa: E402

ab = T.ab
TUE, LOT = (2026, 12, 29), 65
KEEP = ("INVERT_SIGNALS", "ALT_FROM", "REAL_STRAIGHT", "PLAIN_EXITS", "SIMPLE_STOP_PCT", "SIG_LIMIT", "STABLE_S", "MORNING_STABLE_S", "B484", "SAME_DIR_MAX", "DIR_RECENT_BLOCK", "CAP_PER_TRADE", "STEP_CAP", "HALF_BEFORE", "ENTRY_FROM")


class World(unittest.TestCase):
    """NIFTY / BANKNIFTY / SENSEX: a name trades when it is in self.want; its premium is self.px[name]."""
    paper_only = staticmethod(lambda: True)

    def setUp(self):
        old = {k: getattr(ab, k) for k in KEEP}
        self.addCleanup(lambda: [setattr(ab, k, v) for k, v in old.items()])
        ab.INVERT_SIGNALS, ab.ALT_FROM, ab.REAL_STRAIGHT, ab.PLAIN_EXITS, ab.SIMPLE_STOP_PCT, ab.SIG_LIMIT = True, "2000-01-01", True, True, 7.0, False
        ab.B484, ab.SAME_DIR_MAX, ab.DIR_RECENT_BLOCK, ab.CAP_PER_TRADE, ab.STEP_CAP, ab.HALF_BEFORE, ab.ENTRY_FROM = True, 9, False, 40000.0, 200000.0, "14:00", "09:30"
        self.dir, self.t = tempfile.mkdtemp(), [T.ts(10, 0, TUE)]
        self.px, self.want = {n: 100.0 for n in ("NIFTY", "BANKNIFTY", "SENSEX")}, set()
        self.asked = []
        self.start()

    def start(self):
        """A server start: both files are read again from the disk."""
        ab.STABLE_S = ab.MORNING_STABLE_S = 0
        self.book = sp.PaperEngine(os.path.join(self.dir, "paper.json"), clock=lambda: self.t[0])
        book, px = self.book, self.px

        def do_open(name, expiry, strike, side, lots, stop, target, partial, limit=None, **kw):
            self.asked.append((name, lots, stop, target, partial))
            book.last_price["%s %g %s" % (name, strike, side)] = px[name]
            return book.open_option("%s %g %s" % (name, strike, side), {"seg": "NSE_FNO", "sid": 1}, LOT, lots, px[name], stop, target, partial_pct=partial)

        def find(i):
            return next((p for p in book.positions if p["id"] == i), None)

        def info(i):
            p = find(i)
            return None if not p or p["status"] not in ("CLOSED", "CANCELLED") else {"reason": p.get("reason"), "exit": p.get("exit"), "pnl": p.get("net_pnl"), "closed_at": p.get("closed_at")}
        bull, none = T.BULL_BOX, {k: {"b": 50, "s": 50} for k in ab.BOXES}
        deps = {"signals": lambda n: ((bull, T.BULL_SCAN) if n in self.want else (none, {})), "spot": lambda n: 24510.0, "strikes": lambda n: ("2027-01-05", [24500.0]),
                "plan": lambda n, *a: {"ok": True, "plan": "NOW", "text": "t", "premium": px[n], "stop_premium": 60.0, "target_premium": 153.0, "agree_pct": 80, "lot_size": LOT},
                "open": do_open, "open_ids": lambda: {p["id"] for p in book.positions if p["status"] in ("OPEN", "PENDING")}, "today_net": lambda: 0.0,
                "position": lambda i: ((find(i), px[find(i)["symbol"].split()[0]]) if find(i) and find(i)["status"] == "OPEN" else (None, None)), "closed_info": info,
                "contract": lambda n, e, k, s: {"seg": n, "sid": s, "lot": LOT}, "px_raw": lambda seg, sid: px[seg], "watch_raw": lambda *a: None, "close": book.close,
                "result": lambda i: (info(i) or {}).get("pnl"), "tag": book.set_tag, "paper_only": self.paper_only}
        self.bot = ab.AutoBot(os.path.join(self.dir, "a.json"), deps, clock=lambda: self.t[0])
        self.bot.cfg["pool"], self.bot.cfg["count136"], self.bot.cfg["night5"] = {"enabled": False}, False, False   # B712: these are the tests of the old count (one raised trade at a time), still there behind its switch
        if not self.bot.cfg["rules"]:
            self.bot.set_config(True, 200, 10, [{"name": n, "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "15:15"} for n in self.px])

    def open(self, name, px=100.0):
        """The bot takes one trade in `name`; returns the paper position."""
        n = len(self.book.positions)
        self.px[name] = px
        self.want = {name}
        for _ in range(4):
            self.t[0] += 20
            self.bot.step()
            if len(self.book.positions) > n:
                break
        self.want = set()
        self.assertEqual(len(self.book.positions), n + 1, self.bot.state["status"].get(name))
        return self.book.positions[-1]

    def end(self, p, win, tick=True):
        name = p["symbol"].split()[0]
        self.t[0] += 5
        self.px[name] = p["target"] if win else p["stop"]
        self.book.observe({p["symbol"]: self.px[name]})
        self.assertEqual(p["status"], "CLOSED")
        if tick:
            self.bot.step()

    def go(self, name, win):
        p = self.open(name)
        self.end(p, win)
        return p["lots"]

    def j(self, p):
        return self.bot._jfind(p["id"])


class Chain(World):
    def test_loss_3_loss_6_then_back_to_1(self):
        self.bot.cfg["stop3"] = False   # B711 ends the day here; without it the count goes on
        self.assertEqual([self.go("NIFTY", w) for w in (True, False, False, False, True, False, True, False, False, True, True)], [1, 1, 3, 6, 1, 1, 3, 1, 3, 6, 1])
        rows = [(x["st"]["k"], x["st"]["c"], x["lots"]) for x in self.bot.state["journal"]]
        self.assertEqual(rows, [(1, None, 1), (1, "2912-1", 1), (2, "2912-1", 3), (3, "2912-1", 6), (1, None, 1), (1, "2912-2", 1), (2, "2912-2", 3), (1, "2912-3", 1), (2, "2912-3", 3), (3, "2912-3", 6), (1, None, 1)])

    def test_the_bigger_trade_keeps_every_other_rule(self):
        self.go("NIFTY", False)
        p = self.open("NIFTY")
        self.assertEqual((p["lots"], p["qty"], p["stop"], p["target"], p["partial_pct"], p["levels"], p["tag"], p["mode"]), (3, 3 * LOT, 93.0, 105.0, None, [], "सीधा", "PAPER"))
        self.px["NIFTY"] = 103.0
        self.book.observe({p["symbol"]: 103.0})
        self.bot.step()
        self.assertEqual((p["status"], p["lots"], p["stop"]), ("OPEN", 3, 93.0))        # no half booking, no moved stop
        self.end(p, True)
        self.assertEqual((p["reason"], p["net_pnl"]), ("TARGET", 5.0 * 3 * LOT - 50))   # out at the first target like a 1-lot trade

    def test_one_raised_trade_at_a_time_and_the_others_do_not_move_the_chain(self):
        a, b, c = self.open("NIFTY"), self.open("BANKNIFTY"), self.open("SENSEX")
        self.assertEqual([x["lots"] for x in (a, b, c)], [1, 1, 1])
        self.end(a, False)                       # the first closed loss starts the chain
        self.end(b, False)                       # a second loss before the step trade opens adds nothing
        s = self.open("NIFTY")
        self.assertEqual((s["lots"], self.j(s)["st"]["k"], self.j(s)["st"]["c"], self.j(a)["st"]["c"], self.j(b)["st"]["c"]), (3, 2, "2912-1", "2912-1", None))
        o = self.open("BANKNIFTY")
        self.assertEqual((o["lots"], self.j(o)["st"]["busy"]), (1, "2912-1"))
        self.end(o, False)                       # 1-lot results under a running chain: nothing
        self.end(c, True)
        o2 = self.open("BANKNIFTY")
        self.assertEqual(o2["lots"], 1)
        self.end(s, False)
        s6 = self.open("SENSEX")
        self.assertEqual(s6["lots"], 6)
        self.end(o2, True)                       # a small win does not end the chain
        self.assertEqual(self.open("NIFTY")["lots"], 1)
        self.end(s6, True)
        self.assertEqual(self.bot._step_plan(self.t[0])["k"], 1)

    def test_restart_keeps_the_chain(self):
        self.go("NIFTY", False)
        self.start()
        s = self.open("NIFTY")
        self.assertEqual(s["lots"], 3)
        self.start()
        s = self.book.positions[-1]
        self.assertEqual((s["status"], s["lots"], s["stop"], s["target"]), ("OPEN", 3, 93.0, 105.0))
        self.assertEqual(self.open("BANKNIFTY")["lots"], 1)                              # the raised one is still open
        self.end(s, False)
        self.start()
        self.assertEqual(self.open("SENSEX")["lots"], 6)

    def test_closed_a_moment_ago_counts_at_once(self):
        self.go("NIFTY", False)
        s = self.open("NIFTY")
        self.end(s, False, tick=False)           # the journal has not written it yet
        self.assertIsNone(self.j(s)["exit"])
        self.assertEqual(self.bot._step_plan(self.t[0])["k"], 3)

    def test_new_day_starts_at_one(self):
        self.go("NIFTY", False)
        self.go("NIFTY", False)
        self.assertEqual(self.bot._step_plan(self.t[0])["k"], 3)
        self.t[0] = T.ts(10, 0, (2026, 12, 30))
        self.assertEqual(self.go("NIFTY", False), 1)
        p = self.open("NIFTY")
        self.assertEqual((p["lots"], self.j(p)["st"]["c"]), (3, "3012-1"))

    def test_an_order_that_never_filled_keeps_the_step(self):
        st = ab.step_state([{"id": "a", "t": 1, "k": 1, "c": "x", "x": (5, -90.0)}, {"id": "b", "t": 6, "k": 2, "c": "x", "x": (9, None)}], 0)
        self.assertEqual(st, {"k": 2, "c": "x"})

    def test_a_refused_order_keeps_the_step(self):
        self.go("NIFTY", False)
        good = self.bot.deps["open"]

        def no(*a, **k):
            raise RuntimeError("भाव-बैंक तैयार नहीं")
        self.bot.deps["open"], self.want = no, {"NIFTY"}
        self.px["NIFTY"] = 100.0
        for _ in range(3):
            self.t[0] += 20
            self.bot.step()
        self.bot.deps["open"] = good
        self.assertEqual(self.open("NIFTY")["lots"], 3)


class Install(World):
    def test_trades_from_before_stay_and_only_new_losses_count(self):
        old = self.open("BANKNIFTY")
        self.go("NIFTY", False)
        self.bot._save()
        f = os.path.join(self.dir, "a.json")
        d = json.load(open(f, encoding="utf-8"))   # the file as the old version left it
        d["cfg"].pop("lots136"), d["state"].pop("l136_from"), d["state"]["duel"].pop("a"), d["state"]["duel"]["tot"].pop("a")
        for j in d["state"]["journal"]:
            j.pop("st")
        json.dump(d, open(f, "w", encoding="utf-8"))
        self.t[0] += 60
        self.start()
        self.assertTrue(self.bot.get_config()["lots136"])
        p = next(x for x in self.book.positions if x["id"] == old["id"])
        self.assertEqual((p["status"], p["lots"], p["stop"], p["target"]), ("OPEN", 1, old["stop"], old["target"]))
        self.assertEqual(self.go("NIFTY", True), 1)                                      # the loss from before the install starts nothing
        du = self.bot.duel()
        self.assertEqual((du["a"]["tnet"], du["a"]["tn"]), (du["o"]["tnet"], du["o"]["tn"]))
        self.end(p, False)
        self.assertEqual(self.open("NIFTY")["lots"], 3)                                  # an old trade that loses afterwards does


class Money(World):
    def test_limit_two_lakh_for_raised_trades_only(self):
        self.go("NIFTY", False)
        p = self.open("NIFTY", 600.0)            # 39,000 a lot: 3 lots 1,17,000
        self.assertEqual((p["lots"], self.j(p)["st"]["m"]), (3, 117000))
        self.end(p, False)
        p = self.open("NIFTY", 600.0)            # 6 lots would be 2,34,000
        self.assertEqual((p["lots"], self.j(p)["st"]["want"], self.j(p)["st"]["m"]), (5, 6, 195000))
        self.assertIn("6 की जगह 5 लॉट", " ".join(self.j(p)["why"]["notes"]))

    def test_a_name_too_dear_at_one_lot_is_still_not_bought(self):
        self.go("NIFTY", False)
        n = len(self.book.positions)
        self.px["NIFTY"], self.want = 620.0, {"NIFTY"}   # 40,300 a lot
        for _ in range(3):
            self.t[0] += 20
            self.bot.step()
        self.assertEqual(len(self.book.positions), n)
        self.assertIn("B484", self.bot.state["status"]["NIFTY"]["why"])


class PaperOnly(World):
    def test_no_word_or_a_live_engine_means_one_lot(self):
        for fn in (None, lambda: False, lambda: "yes", lambda: 1 / 0):
            self.bot.deps["paper_only"] = fn
            self.assertEqual([self.go("NIFTY", False), self.go("NIFTY", False)], [1, 1])
            self.assertEqual(self.bot.status()["l136"], {"on": False, "next": 1, "busy": False})

    def test_gateway_gives_the_word_from_the_code_constant(self):
        g = (ROOT / "backend/clone_v2_gateway.py").read_text(encoding="utf-8")
        self.assertIn("return LIVE_ORDERS_ENABLED is False and type(paper) is PaperEngine", g)
        self.assertIn('"paper_only": auto_paper_only', g)
        body = g[g.index("    def auto_open(name"):g.index("    def auto_position(")]
        self.assertLess(body.index("if lots > 1 and not auto_paper_only():"), body.index("paper_open_option(body"))
        self.assertIs(sp.LIVE_ORDERS_ENABLED, False)
        self.assertNotIn("lots136", re.sub(r"class AutoConfigIn.*?globals\(\)", "", g, flags=re.S).replace("body.lots136", ""))


class Switch(World):
    def rules(self):
        return self.bot.get_config()["rules"]

    def test_off_is_plain_one_lot_and_on_starts_a_new_count(self):
        self.go("NIFTY", False)
        self.bot.set_config(True, 200, 10, self.rules(), None, False)
        self.assertEqual([self.go("NIFTY", False), self.go("NIFTY", False)], [1, 1])
        self.assertNotIn("st", self.bot.state["journal"][-1])
        self.bot.set_config(True, 200, 10, self.rules())            # an app that does not know the switch
        self.assertFalse(self.bot.get_config()["lots136"])
        self.start()
        self.assertFalse(self.bot.get_config()["lots136"])
        self.t[0] += 1
        self.bot.set_config(True, 200, 10, self.rules(), None, True)
        self.assertEqual([self.go("NIFTY", False), self.go("NIFTY", True)], [1, 3])


class OneLotBase(World):
    def test_every_record_stays_on_one_lot_and_the_real_net_is_beside_it(self):
        self.go("NIFTY", False)
        p = self.open("NIFTY")
        j = self.j(p)
        self.assertEqual((j["lots"], j["qty"], j["qty_all"]), (3, LOT, 3 * LOT))
        self.assertEqual({w["qty"] for w in self.bot.state["twins"]}, {LOT})
        self.px["NIFTY"] = 102.0
        self.t[0] += 3
        self.bot.fast_manage()
        d = self.bot.duel()
        lost = -7.0 * LOT - 50
        self.assertEqual((d["o"]["net"], d["a"]["net"]), (round(lost + 2 * LOT - 50), round(lost + 2 * 3 * LOT - 50)))     # running
        self.assertEqual(d["l136"], {"on": True, "next": 1, "busy": True})
        self.end(p, False)
        self.assertEqual((j["exit"]["pnl"], j["exit"]["all"], p["net_pnl"]), (lost, -7.0 * 3 * LOT - 50, -7.0 * 3 * LOT - 50))
        d = self.bot.duel()
        self.assertEqual((d["o"]["net"], d["a"]["net"], d["a"]["n"], d["o"]["n"]), (round(2 * lost), round(lost + p["net_pnl"]), 2, 2))
        self.assertEqual(round(sum(x["net_pnl"] for x in self.book.positions)), d["a"]["net"])                              # the bot's row is the paper book's money
        self.assertEqual((d["m4"]["net"], d["l136"]["next"]), (round(lost + 2 * lost - 30), 6))                             # the old lot line still counts from 1 lot
        rep = "\n".join(ab.compact_lines(self.bot.state["journal"], [], [], T.ts(0, 0, TUE)))
        self.assertIn("L136|असल %+d|1लॉट %+d|3लॉट n1 w0|6लॉट n0 w0|कड़ी जीती 0, तीनों हार 0|खुला 0|सीमा से कटे 0" % (lost + p["net_pnl"], 2 * lost), rep)
        self.assertIn("|L3k2", rep)
        self.assertTrue(any("1 लॉट पर होता तो" in x for x in j["lines"]))
        self.t[0] += 86400
        du = self.bot._duel_day(self.t[0])
        self.assertEqual((du["tot"]["o"][2], du["tot"]["a"][2]), (2 * lost, lost + p["net_pnl"]))
        json.dumps(self.bot.state)

    def test_board_tap_is_left_alone(self):
        self.go("NIFTY", False)
        self.bot.state["journal"].append({"id": "tap", "name": "SENSEX", "t": self.t[0], "label": "हाथ से चुना (बोर्ड)", "exit": None, "lots": 1})
        self.assertEqual([r["id"] for r in self.bot._step_rows(self.t[0])], [self.bot.state["journal"][0]["id"]])


class Phone(ph.Phone):
    L = {"n": 3, "open": 0, "w": 1, "l": 2, "net": -900, "tn": 9, "tw": 4, "tnet": -4321}

    def test_the_bot_and_the_same_trades_at_one_lot(self):
        both = dict(ph.V["both"], a=dict(self.L, net=-2222), o=self.L, l136={"on": True, "next": 3, "busy": False})
        t = self.home(both=both)
        self.assertLess(t.index("-₹2,222"), t.index("1 लॉट पर होता तो"))
        self.assertIn("1-3-6: अगला सौदा 3 लॉट", t)
        self.assertIn("1-3-6 बंद, हर सौदा 1 लॉट", self.home(both=dict(both, l136={"on": False})))
        self.assertNotIn("1 लॉट पर होता तो", self.home())                               # an older server


if __name__ == "__main__":
    unittest.main()
