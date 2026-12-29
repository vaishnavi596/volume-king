"""B710 (owner 29 Dec): "3 लॉट" / "6 लॉट" on a trade's card, and Home's button that stops the bot's new trades for the rest of the day. Paper only."""
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tests", "backend", "src")]
import test_v3_b709_lots136 as W   # noqa: E402
import v3_capital   # noqa: E402
import v3_server_desk as desk   # noqa: E402

LOT, T, ab = W.LOT, W.T, W.ab
WED = (2026, 12, 30)


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


MAIN = read("src", "main.py")


class Badge(W.World):
    def row(self, p):
        """The order as the phone gets it from /paper/book."""
        o = next(x for x in self.book.orders()["orders"] if x["id"] == p["id"])
        return dict(o, bot=p["id"] in self.bot.taken_ids(), step=self.bot.step_ids().get(p["id"], 0))

    def test_marks_and_rupees_of_a_whole_chain(self):
        got, net = [], 0
        for win in (False, False, True):
            p = self.open("NIFTY")
            o = self.row(p)
            s = v3_capital.day_summary(500000, [o])
            self.assertEqual((o["qty"], s["invested"], round(s["max_loss"])), (o["lots"] * LOT, 100.0 * o["lots"] * LOT, 7 * o["lots"] * LOT))   # real quantity, not the 1-lot one
            self.end(p, win)
            o = self.row(p)
            self.assertEqual(o["net_pnl"], (5 if win else -7) * o["lots"] * LOT - 50)
            net += o["net_pnl"]
            got.append(desk.step_mark(o))
        self.assertEqual(got, [None, (3, 1), (6, 2)])
        self.assertEqual(desk.dashboard_split([dict(x, bot=True) for x in self.book.orders()["orders"]])["total"], net)

    def test_cut_six_is_still_the_second_step(self):
        ab.STEP_CAP = 35000.0
        self.go("NIFTY", False), self.go("NIFTY", False)
        self.assertEqual(desk.step_mark(self.row(self.open("NIFTY"))), (5, 2))

    def test_no_mark_for_others(self):
        for o in ({"bot": True, "lots": 1, "step": 0}, {"bot": False, "lots": 6, "step": 0}, {"bot": True, "lots": 2, "step": 0}, {"bot": True, "lots": 3, "step": 0}, {"bot": True}, {}):
            self.assertIsNone(desk.step_mark(o), o)
        self.assertEqual([desk.step_mark({"bot": True}, n) for n in (1, 2, 3, 5, 6, None, "3")], [None, None, (3, 1), (5, 2), (6, 2), None, None])   # a server from before B710

    def test_busy_bot_gives_the_last_answer(self):
        self.go("NIFTY", False)
        p = self.open("NIFTY")
        self.assertEqual(self.bot.step_ids(), {p["id"]: 2})
        old, ab.READ_WAIT_S = ab.READ_WAIT_S, 0.01
        self.addCleanup(setattr, ab, "READ_WAIT_S", old)
        with self.bot.lock:
            self.assertEqual(self.bot.step_ids(), {p["id"]: 2})

    def test_colours_and_places(self):
        chip = MAIN[MAIN.index("def lot_chip(mark):"):MAIN.index("def lot_line(o):")]
        self.assertFalse(re.search(r"\b(GREEN|RED|CALL|PUT)\b", chip))
        for a, b in (("def closed_row(", "def pos_more_on("), ("def desk_trade_row(", "def desk_text("), ("def desk_positions_build(", "def desk_positions_card(")):
            self.assertIn("lot_line(o)", MAIN[MAIN.index(a):MAIN.index(b)])


class Hold(W.World):
    def tries(self, name="BANKNIFTY", n=6):
        k = len(self.book.positions)
        self.want = {name}
        for _ in range(n):
            self.t[0] += 20
            self.bot.step()
        self.want = set()
        return len(self.book.positions) - k

    def hold(self, total):
        self.bot.deps["day_total"] = lambda: total
        return self.bot.set_hold(True)

    def test_stops_new_trades_only(self):
        p = self.open("NIFTY")
        v = self.hold(5240.4)
        self.assertEqual((v["on"], v["held"]), (True, {"t": int(self.t[0]), "net": 5240}))
        self.assertEqual(self.tries(), 0)
        self.assertIn("आपने आज के लिए रोका", self.bot.state["status"]["BANKNIFTY"]["why"])
        self.assertEqual((p["status"], p["stop"], p["target"], p["lots"]), ("OPEN", 93.0, 105.0, 1))
        self.end(p, True)                                          # the open trade ends at its own target
        self.assertEqual(p["reason"], "TARGET")
        self.assertTrue(self.bot.get_config()["enabled"])          # the permanent switch is not touched
        self.assertTrue(self.bot.status()["hold"]["held"])

    def test_open_trade_still_ends_at_1515(self):
        p = self.open("NIFTY")
        self.bot.set_hold(True)
        self.t[0] = T.ts(15, 15, W.TUE) + 5
        self.bot.step()
        self.assertEqual(p["status"], "CLOSED")

    def test_restart_keeps_it_and_the_next_day_frees_it(self):
        self.hold(100)
        self.start()
        self.assertEqual(self.tries(), 0)
        self.t[0] = T.ts(10, 0, WED)
        self.assertIsNone(self.bot.hold_view()["held"])
        self.assertEqual(self.tries(), 1)

    def test_same_button_starts_it_again_and_the_count_goes_on(self):
        self.go("NIFTY", False)
        self.bot.set_hold(True)
        self.assertEqual(self.tries(), 0)
        self.assertEqual(self.bot.status()["l136"]["next"], 3)
        self.bot.set_hold(False)
        self.assertEqual(self.open("NIFTY")["lots"], 3)
        self.assertEqual([h["on"] for h in self.bot.state["holds"]], [True, False])

    def test_the_options_switch_is_stronger(self):
        rules = self.bot.get_config()["rules"]
        self.bot.set_hold(True)
        self.bot.set_config(False, 200, 10, rules)
        self.assertRaises(ValueError, self.bot.set_hold, False)
        self.assertIsNone(desk.bot_day_lines(self.bot.hold_view()))
        self.bot.set_config(True, 200, 10, rules)
        self.assertEqual(self.tries(), 0)                          # saving the settings does not undo today's stop
        for bad in (None, 1, "on"):
            self.assertRaises(ValueError, self.bot.set_hold, bad)

    def test_second_press_keeps_the_first_time(self):
        self.hold(100)
        self.t[0] += 60
        self.assertEqual(self.hold(900)["held"]["net"], 100)
        self.assertEqual(len(self.bot.state["holds"]), 1)

    def test_a_waiting_order_is_dropped(self):
        gone = []
        self.bot.deps["cancel_pending"] = lambda i, why: gone.append((i, why)) or True
        self.bot.state["taken"] = [{"id": "w", "name": "NIFTY", "wait": True, "filled": False}, {"id": "o", "name": "SENSEX"}]
        self.bot.set_hold(True)
        self.assertEqual(gone, [("w", "BOT_HOLD")])

    def test_what_it_would_have_done_is_written_down_only(self):
        self.go("NIFTY", False)
        self.bot.set_hold(True)
        money = self.book.orders()["orders"]
        self.assertEqual(self.tries(), 0)
        run = [w for w in self.bot.state["twins"] if w["kind"] == "HD"]
        self.assertEqual([(w["name"], w["qty"], w["entry"], w["stop"], w["target"]) for w in run], [("BANKNIFTY", LOT, 100.0, 93.0, 105.0)])   # one at a time, 1 lot, 7 / 5
        self.px["BANKNIFTY"] = 105.0
        self.t[0] += 20
        self.bot.step()
        self.assertEqual(self.bot.hold_view()["after"], {"n": 1, "open": 0, "net": 5 * LOT - 50})
        self.assertEqual(self.book.orders()["orders"], money)      # nothing of it is in the book, the day's money or the 1-3-6 count
        self.assertEqual(self.bot.status()["l136"]["next"], 3)

    def test_the_record_keeps_the_direction_limit(self):
        ab.SAME_DIR_MAX = 2
        self.bot.set_hold(True)
        for n in ("NIFTY", "BANKNIFTY", "SENSEX"):
            self.tries(n)
        self.assertEqual([w["name"] for w in self.bot.state["twins"] if w["kind"] == "HD"], ["NIFTY", "BANKNIFTY"])


class Phone(unittest.TestCase):
    T0 = 1798524120   # 29 Dec 2026, 11:32 IST

    def test_lines(self):
        f = desk.bot_day_lines
        for d in (None, {}, {"on": False, "hours": True}, {"on": True, "hours": False, "held": None}):
            self.assertIsNone(f(d), d)
        self.assertEqual(f({"on": True, "hours": True, "held": None}), ("ऑटो-बोट चल रहा है", False, "आज के लिए रोकें", ""))
        t, held, label, small = f({"on": True, "hours": True, "held": {"t": self.T0, "net": 5240}, "after": {"n": 3, "open": 1, "net": -420}})
        self.assertEqual((held, label), (True, "फिर चालू करें"))
        self.assertRegex(t, r"आज के लिए रुका • \d\d:\d\d पर \+₹5,240$")
        self.assertIn("रोज़ के 5", small)
        self.assertIn("3 सौदे, -₹420 • 1 चल रहे (सिर्फ़ रिकॉर्ड)", small)
        self.assertIsNone(f({"on": True, "hours": False, "held": {"t": self.T0, "net": None}})[2])

    def test_wiring(self):
        row = MAIN[MAIN.index("def bot_hold_row("):MAIN.index("def desk_positions_build(")]
        self.assertIn("page.open(dlg_)", row)                      # never on the first tap
        self.assertNotIn("page.run_task(send)", row[:row.index("def yes(ev):")])
        self.assertEqual(MAIN.count("bot_hold_row()"), 3)
        self.assertIn('"auto/hold"', read("src", "clone_v2_gateway.py"))
        gw = read("backend", "clone_v2_gateway.py")
        seg = gw[gw.index('@app.post("/clone-v2/auto/hold")'):gw.index("class AutoTakeIn(")]
        self.assertIn("authorized(x_botking_key)", seg)
        self.assertIn('book["bot_day"] = app.state.auto_bot.hold_view()', gw)


if __name__ == "__main__":
    unittest.main()
