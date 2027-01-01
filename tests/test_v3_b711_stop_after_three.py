"""B711 (owner 29 Dec 11:36 "हाँ, बनवा दो"): a whole 1-3-6 chain lost = the bot takes no new trade that day. Paper only."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tests", "backend", "src")]
import test_v3_b709_lots136 as W   # noqa: E402
import v3_server_desk as desk   # noqa: E402

ab, T = W.ab, W.T


class Three(W.World):
    def tries(self, name="BANKNIFTY", n=6):
        k = len(self.book.positions)
        self.want = {name}
        for _ in range(n):
            self.t[0] += 20
            self.bot.step()
        self.want = set()
        return len(self.book.positions) - k

    def lose3(self):
        return [self.go("NIFTY", False) for _ in range(3)]

    def why(self):
        return (self.bot.hold_view()["held"] or {}).get("why")

    def test_third_loss_stops_the_day_and_the_open_trade_runs_on(self):
        o = self.open("SENSEX")
        self.bot.deps["day_total"] = lambda: -4650.4
        self.assertEqual(self.lose3(), [1, 3, 6])
        h = self.bot.hold_view()["held"]
        self.assertEqual((h["why"], h["net"]), ("3L", -4650))
        self.assertEqual(self.tries(), 0)
        self.assertIn("3 हार पर आज रुका", self.bot.state["status"]["BANKNIFTY"]["why"])
        self.assertEqual((o["status"], o["stop"], o["target"]), ("OPEN", 93.0, 105.0))
        self.end(o, True)
        self.assertEqual(o["reason"], "TARGET")
        self.assertEqual([w["name"] for w in self.bot.state["twins"] if w["kind"] == "HD"], ["BANKNIFTY"])   # the usual record after a stop
        line = desk.bot_day_lines(self.bot.hold_view())
        self.assertRegex(line[0], r"^लगातार 3 हार पर रुका • \d\d:\d\d पर -₹4,650$")
        self.assertEqual(line[2], "फिर चालू करें")

    def test_two_losses_or_a_won_third_do_not_stop(self):
        self.go("NIFTY", False), self.go("NIFTY", False)
        self.assertIsNone(self.why())
        self.assertEqual(self.go("NIFTY", True), 6)
        self.assertIsNone(self.why())
        self.assertEqual(self.go("NIFTY", True), 1)

    def test_three_plain_losses_without_a_chain_do_not_stop(self):
        a, b, c = self.open("NIFTY"), self.open("BANKNIFTY"), self.open("SENSEX")   # all open at 1 lot
        for p in (a, b, c):
            self.end(p, False)
        self.assertIsNone(self.why())
        self.assertEqual(self.open("NIFTY")["lots"], 3)

    def test_go_on_starts_a_new_count(self):
        o = self.open("SENSEX")
        self.lose3()
        self.end(o, False)                                         # a 1-lot loss after the stop is not the new count's first loss
        self.bot.set_hold(False)
        self.assertIsNone(self.why())
        self.assertEqual([self.go("NIFTY", w) for w in (False, False)], [1, 3])   # the old chain does not stop it again
        self.assertIsNone(self.why())
        self.assertEqual(self.go("NIFTY", False), 6)
        self.assertEqual(self.why(), "3L")                         # a second whole chain does
        self.assertEqual([(h["on"], h.get("why")) for h in self.bot.state["holds"]], [(True, "3L"), (False, None), (True, "3L")])

    def test_cut_six_lots_stops_too(self):
        ab.STEP_CAP = 20000.0
        self.assertEqual(self.lose3(), [1, 3, 3])                  # 6,500 a lot: only 3 fit
        self.assertEqual(self.why(), "3L")

    def test_a_loss_by_costs_only_is_a_loss(self):
        self.go("NIFTY", False), self.go("NIFTY", False)
        p = self.open("NIFTY")
        self.t[0] += 5
        self.book.close(p["id"], 100.0)                            # sold at the buying price: -50
        self.assertEqual(p["net_pnl"], -50)
        self.bot.step()
        self.assertEqual(self.why(), "3L")

    def test_restart_in_the_middle_and_at_the_end(self):
        self.go("NIFTY", False), self.go("NIFTY", False)
        self.start()
        p = self.open("NIFTY")
        self.assertEqual(p["lots"], 6)
        self.end(p, False, tick=False)                             # closed by the paper engine while the bot is down
        self.start()
        self.assertEqual(self.tries(), 0)
        self.assertEqual(self.why(), "3L")
        self.start()
        self.assertEqual(self.why(), "3L")

    def test_next_day_is_free(self):
        self.lose3()
        self.t[0] = T.ts(10, 0, (2026, 12, 30))
        self.assertEqual(self.tries("NIFTY"), 1)
        self.assertEqual(self.book.positions[-1]["lots"], 1)
        self.assertIsNone(self.why())

    def test_owners_own_stop_is_not_followed_by_a_second_one(self):
        self.go("NIFTY", False), self.go("NIFTY", False)
        p = self.open("NIFTY")
        self.bot.set_hold(True)
        self.end(p, False)
        self.assertIsNone(self.why())
        self.bot.set_hold(False)
        self.assertEqual(self.tries(), 1)                          # the owner said go on, knowing of the third loss

    def test_switches(self):
        rules = self.bot.get_config()["rules"]
        save = lambda **k: self.bot.set_config(True, 200, 10, rules, **k)   # noqa: E731
        self.assertTrue(self.bot.get_config()["stop3"])
        self.lose3()
        save()                                                     # an app that does not know the switch changes nothing
        self.assertEqual(self.why(), "3L")
        self.assertFalse(save(stop3=False)["stop3"])
        self.assertIsNone(self.why())
        self.assertEqual(self.tries(), 1)
        self.assertTrue(save(stop3=True)["stop3"])
        self.assertIsNone(self.why())                              # the chain from before does not stop it now

    def test_off_with_136(self):
        self.lose3()
        self.bot.set_config(True, 200, 10, self.bot.get_config()["rules"], lots136=False)
        self.assertIsNone(self.why())
        self.assertEqual([self.go("NIFTY", False) for _ in range(4)], [1, 1, 1, 1])
        self.assertIsNone(self.why())

    def test_136_switched_off_while_the_third_trade_runs(self):
        self.go("NIFTY", False), self.go("NIFTY", False)
        p = self.open("NIFTY")
        self.bot.set_config(True, 200, 10, self.bot.get_config()["rules"], lots136=False)
        self.end(p, False)
        self.assertIsNone(self.why())
        self.assertEqual(self.tries(), 1)

    def test_a_chain_lost_inside_the_same_round(self):
        self.go("NIFTY", False), self.go("NIFTY", False)
        p, ask = self.open("NIFTY"), self.bot.deps["signals"]

        def signals(name):                                         # the paper engine closes the third trade while the bot is looking at the names
            if p["status"] == "OPEN" and self.t[0] > t0 + 60:
                self.book.observe({p["symbol"]: p["stop"]})
            return ask(name)
        t0 = self.t[0]
        self.bot.deps["signals"] = signals
        self.assertEqual(self.tries("BANKNIFTY", 3), 1)            # before the loss the bot trades on
        self.assertEqual(p["status"], "OPEN")
        self.assertEqual(self.tries("SENSEX", 6), 0)
        self.assertEqual((p["status"], self.why()), ("CLOSED", "3L"))

    def test_switched_on_later_looks_only_forward(self):
        rules = self.bot.get_config()["rules"]
        self.bot.set_config(True, 200, 10, rules, stop3=False)
        self.lose3()
        self.t[0] += 1
        self.bot.set_config(True, 200, 10, rules, stop3=True)
        self.assertEqual(self.tries(), 1)
        self.assertIsNone(self.why())

    def test_phone_and_gateway(self):
        m = open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8").read()
        self.assertEqual(m.count('((ab_c136,"count136"),(ab_n5,"night5"),(ab_s3,"stop3"),(ab_ow,"oneway"),(ab_ss,"side70"),(ab_tm,"today"))'), 2)   # read and saved; B721: the paper line's switch beside them
        self.assertIn("ab_on,ab_n5,ab_136,ab_c136,ab_s3,", m)
        self.assertIn("ab_n5,ab_s3,ab_ow,ab_ss,ab_tm):_f.on_change=ab_mark_switch", m)
        g = open(os.path.join(ROOT, "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn("body.count136, body.night5, body.stop3)", g)
        self.assertIn('"day_total": auto_day_total', g)


class ThreeByCount(Three):
    """B712's count (live since 29 Dec): every closed trade counts, so the stop is "three losses in a row", whatever their lots."""
    def start(self):
        super().start()
        self.bot.cfg["count136"] = True

    def test_three_plain_losses_without_a_chain_do_not_stop(self):
        a, b, c = self.open("NIFTY"), self.open("BANKNIFTY"), self.open("SENSEX")   # all open at 1 lot
        self.end(a, False), self.end(b, False)
        self.assertIsNone(self.why())
        self.end(c, False)
        self.assertEqual(self.why(), "3L")                         # the third loss in a row, though none had 6 lots
        self.assertEqual(self.tries(), 0)

    def test_a_win_in_between_clears_it(self):
        o = self.open("SENSEX")
        self.go("NIFTY", False), self.go("NIFTY", False)
        p = self.open("NIFTY")
        self.assertEqual(p["lots"], 6)
        self.end(o, True)
        self.end(p, False)                                         # the 6 lots lost, but it is one loss after a win
        self.assertIsNone(self.why())
        self.assertEqual(self.open("NIFTY")["lots"], 3)

    def test_two_losses_before_the_owners_stop_still_count(self):
        self.go("NIFTY", False), self.go("NIFTY", False)
        self.bot.set_hold(True)
        self.t[0] += 5
        self.bot.set_hold(False)
        self.assertEqual(self.go("NIFTY", False), 6)
        self.assertEqual(self.why(), "3L")

    def test_carried_over_midnight_is_yesterdays(self):
        self.go("NIFTY", False), self.go("NIFTY", False)
        self.t[0] = T.ts(10, 0, (2026, 12, 30))
        self.assertEqual(self.go("NIFTY", False), 1)
        self.assertIsNone(self.why())

    def test_pure(self):
        r = lambda t, v: {"id": str(t), "t": t, "k": 1, "c": None, "x": (t, v)}   # noqa: E731
        self.assertEqual(ab.step_thirds([r(1, -1.0), r(2, 0.0), r(3, None), r(4, -1.0), r(5, -1.0), r(6, -1.0), r(7, -1.0)], 0), [4, 7])
        self.assertEqual(ab.step_thirds([r(1, -1.0), r(2, -1.0), r(3, 1.0), r(4, -1.0)], 0), [])
        self.assertEqual(ab.step_thirds([r(1, -1.0), r(2, -1.0), r(3, -1.0)], 1), [])


if __name__ == "__main__":
    unittest.main()
