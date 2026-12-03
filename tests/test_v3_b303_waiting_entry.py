import os, sys, tempfile, unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "backend"))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
import server_paper_positions as sp
import v3_server_desk as desk
import dhan_option_metrics as dom

INST = {"seg": "NSE_FNO", "sid": 123}


class Clock:
    t = 1_780_000_000.0   # inside a weekday session

    def __call__(self):
        return self.t


def engine(clock=None):
    return sp.PaperEngine(path=os.path.join(tempfile.mkdtemp(), "p.json"), clock=clock or Clock())


class Waiting(unittest.TestCase):
    def place(self, e, limit=105.0):
        return e.open_option("NIFTY 25850 CE", INST, 75, 1, limit, 95.0, 120.0, [{"price": 100.0, "lots": 1}], 112.0, None, 90.0, True)

    def test_pending_buys_nothing_until_price_arrives(self):
        e = engine()
        pos = self.place(e)
        self.assertEqual(pos["status"], "PENDING")
        self.assertEqual(pos["fills"], [])
        self.assertEqual(e.open_positions(), [])
        e.observe({"NIFTY 25850 CE": 110.0})
        self.assertEqual(e.pending_positions()[0]["id"], pos["id"])
        self.assertEqual(e.heartbeat()["pending_count"], 1)
        self.assertIn("NIFTY 25850 CE", e.open_instruments())

    def test_trigger_then_rules_follow(self):
        e = engine()
        pos = self.place(e)
        e.observe({"NIFTY 25850 CE": 104.0})
        p = e.open_positions()[0]
        self.assertEqual(p["status"], "OPEN")
        self.assertEqual(p["fills"][0]["price"], 104.0)   # better price than the limit
        self.assertEqual(p["stop"], 95.0)
        self.assertEqual(p["target"], 120.0)
        self.assertEqual(len(p["levels"]), 1)             # averaging level kept
        e.observe({"NIFTY 25850 CE": 94.0})                # stop-loss rule still applies
        self.assertEqual(e.positions[0]["status"], "CLOSED")
        self.assertEqual(e.positions[0]["reason"], "STOP_LOSS")

    def test_manual_cancel_and_expiry(self):
        e = engine()
        a = self.place(e)
        e.close(a["id"])
        self.assertEqual(e.positions[0]["status"], "CANCELLED")
        self.assertEqual(e.positions[0]["reason"], "MANUAL_CANCEL")
        c = Clock()
        e2 = engine(c)
        self.place(e2)
        c.t += 24 * 3600
        e2.observe({"NIFTY 25850 CE": 110.0})
        self.assertEqual(e2.positions[0]["reason"], "EXPIRED")

    def test_pending_shows_in_orders_and_dashboard(self):
        e = engine()
        self.place(e)
        e.observe({"NIFTY 25850 CE": 110.0})
        book = e.orders()
        self.assertEqual(book["pending"], 1)
        row = book["orders"][0]
        self.assertEqual(row["status"], "PENDING")
        self.assertEqual(row["limit"], 105.0)
        text, col = desk.order_line(row)
        self.assertIn("प्रतीक्षा", text)
        split = desk.dashboard_split(book["orders"])
        self.assertEqual(len(split["waiting"]), 1)
        self.assertIn("कुल लाभ-हानि", desk.pnl_head(split)[0])

    def test_dashboard_totals(self):
        orders = [{"status": "CLOSED", "pnl": 500, "net_pnl": 450}, {"status": "CLOSED", "pnl": -200, "net_pnl": -230},
                  {"status": "OPEN", "floating_pnl": 100}, {"status": "CANCELLED", "reason": "EXPIRED"}]
        s = desk.dashboard_split(orders)
        self.assertEqual(s["realized"], 220.0)
        self.assertEqual(s["total"], 320.0)
        self.assertEqual((s["wins"], s["losses"]), (1, 1))


class Wider(unittest.TestCase):
    def chain(self, n=41, spot=25850.0):
        oc = {}
        for i in range(n):
            k = 25850 - 20 * 50 + i * 50
            oc["%d.000000" % k] = {"ce": {"oi": 10 + i, "last_price": 5.0, "previous_oi": 9, "volume": 1},
                                   "pe": {"oi": 20 + i, "last_price": 6.0, "previous_oi": 9, "volume": 1}}
        return {"status": "success", "data": {"last_price": spot, "oc": oc}}

    def test_ten_each_side(self):
        w = dom.listed_atm_window(self.chain(), spot=25850.0, wings=10)
        self.assertEqual(len(w["rows"]), 21)
        self.assertEqual(w["atm"], 25850.0)
        self.assertEqual(w["rows"][10]["strike"], 25850.0)

    def test_default_still_seven(self):
        self.assertEqual(len(dom.listed_atm_window(self.chain(), spot=25850.0)["rows"]), 7)

    def test_edge_falls_back_but_not_below_three(self):
        w = dom.listed_atm_window(self.chain(n=15, spot=25850.0 - 20 * 50 + 7 * 50), spot=25850.0 - 20 * 50 + 7 * 50, wings=10)
        self.assertEqual(len(w["rows"]) % 2, 1)
        self.assertGreaterEqual(len(w["rows"]), 7)


class Source(unittest.TestCase):
    def test_ui_wiring(self):
        src = open(os.path.join(HERE, "..", "src", "main.py"), encoding="utf-8").read()
        self.assertIn("tk_limit", src)
        self.assertIn("desk_cache.setdefault(\"open\",{}).setdefault(\"orders\",True)", src)
        self.assertNotIn("content.append(desk_report_tile())", src)
        self.assertIn("alignment=ft.MainAxisAlignment.CENTER", src)   # B355 added on_scroll to the same Row
        self.assertIn("# B303: 7 columns, no sideways scroll", src)
        gw = open(os.path.join(HERE, "..", "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn("wings=10", gw)
        self.assertIn("body.limit", gw)


if __name__ == "__main__":
    unittest.main()


class ServerCards(unittest.TestCase):
    def test_cards_from_book(self):
        import server_cards as sc
        e = engine()
        e.open_option("NIFTY 25850 CE", INST, 75, 1, 105.0, 95.0, 120.0, [], None, None, None, True)
        cards = sc.build(e.orders(), 1000.0)
        ids = [c["id"] for c in cards["cards"]]
        self.assertEqual(ids, ["pnl", "closed", "live"])
        live = cards["cards"][2]["lines"]
        self.assertTrue(any(l.get("btn", {}).get("action") == "cancel" for l in live))
        self.assertIn("कुल लाभ-हानि", cards["cards"][0]["lines"][0]["t"])

    def test_phone_paints_only_whitelisted_buttons(self):
        src = open(os.path.join(HERE, "..", "src", "main.py"), encoding="utf-8").read()
        i = src.index("def server_cards_view")
        self.assertIn('("close","cancel")', src[i:i + 2500])
        gw = open(os.path.join(HERE, "..", "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn('"/clone-v2/paper/cards"', gw)
        inst = open(os.path.join(HERE, "..", "ops", "install_server_away_20261127.sh"), encoding="utf-8").read()
        self.assertGreaterEqual(inst.count("server_cards.py"), 4)


class PartialProfit(unittest.TestCase):
    def mk(self, lots=4, pct=50.0, levels=None):
        e = engine()
        e.open_option("NIFTY 25850 CE", INST, 75, lots, 100.0, 90.0, 140.0, levels or [{"price": 95.0, "lots": 1}],
                      None, None, None, False, pct)
        return e

    def test_half_booked_at_half_way_then_target(self):
        e = self.mk()
        e.observe({"NIFTY 25850 CE": 119.0})            # not yet half way (trigger 120)
        self.assertFalse(e.open_positions()[0].get("booked"))
        e.observe({"NIFTY 25850 CE": 120.0})
        p = e.open_positions()[0]
        self.assertTrue(p["booked"])
        self.assertEqual((p["lots"], p["qty"]), (2, 150))
        self.assertEqual(p["booked_pnl"], round(150 * 20, 2))   # 2 lots sold at 120 vs entry 100
        self.assertEqual(p["target"], 140.0)                    # price levels unchanged
        e.observe({"NIFTY 25850 CE": 141.0})
        c = e.positions[0]
        self.assertEqual(c["status"], "CLOSED")
        # 2 lots sold at 120 (+20) and 2 lots closed at target 140 (+40)
        self.assertEqual(c["pnl"], round(150 * 20 + 150 * 40, 2))

    def test_sold_lots_return_once_at_first_averaging_level(self):
        e = self.mk()
        e.observe({"NIFTY 25850 CE": 121.0})
        e.observe({"NIFTY 25850 CE": 95.0})             # falls to the averaging level
        p = e.open_positions()[0]
        self.assertEqual(p["lots"], 4)                  # 2 left + 2 bought back
        self.assertTrue(p["rebought"])
        self.assertEqual(p["rebuy_lots"], 0)
        self.assertAlmostEqual(p["entry"], (100 * 150 + 95 * 150) / 300, places=3)
        e.observe({"NIFTY 25850 CE": 125.0})            # booked only once
        self.assertEqual(len(e.open_positions()[0]["sold"]), 1)

    def test_validation(self):
        e = engine()
        with self.assertRaises(ValueError):
            e.open_option("X", INST, 75, 1, 100.0, 90.0, 140.0, [], None, None, None, False, 50.0)   # needs 2 lots
        with self.assertRaises(ValueError):
            e.open_option("X", INST, 75, 2, 100.0, 90.0, 140.0, [], None, None, None, False, 5.0)    # out of range

    def test_odd_lots_cut_smaller_half_and_book_in_orders(self):
        e = self.mk(lots=5, levels=[])
        e.observe({"NIFTY 25850 CE": 121.0})
        self.assertEqual(e.open_positions()[0]["lots"], 3)
        row = e.orders()["orders"][0]
        self.assertTrue(row["booked"])
        self.assertEqual(row["booked_lots"], 2)


class WaitingNeverBuysNow(unittest.TestCase):
    def test_server_advertises_and_phone_refuses_without_it(self):
        e = engine()
        self.assertIn("limit_entry", e.heartbeat()["features"])
        src = open(os.path.join(HERE, "..", "src", "main.py"), encoding="utf-8").read()
        i = src.index('"limit_entry" not in feats')
        self.assertIn("raise ValueError", src[i:i + 300])
        self.assertLess(i, src.index("clone_v2_gateway.paper_open_option,chain_symbol.value"))   # refusal happens BEFORE the order is sent

    def test_price_above_limit_never_fills(self):
        e = engine()
        e.open_option("NIFTY 25850 CE", INST, 75, 1, 105.0, 95.0, 120.0, [], None, None, None, True)
        for px in (130.0, 112.0, 105.01):
            e.observe({"NIFTY 25850 CE": px})
            self.assertEqual(e.positions[0]["status"], "PENDING")
            self.assertEqual(e.open_positions(), [])
