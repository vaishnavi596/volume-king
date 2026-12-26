"""B704 on the Delta TESTNET Demo (play money): the one hedge policy - switch OFF at start, a running trade ends on its old rule,
averages at fixed % with a falling target, the 7-day warning stops averages, Hold with its money check, restart mid-Hold, the stop
always before liquidation, and a position Delta shows late still gets its stop."""
import json
import os
import tempfile
import unittest

import delta_demo as dd
import crypto_engine as ce
from test_b677_delta_demo import FakeDelta, Clock, cmd, both


def make(tmp, wk=(95.0, 110.0), bal=1000.0, px=100.0, cap=300):
    clock = Clock()
    L, S = FakeDelta("L", px=px, bal=bal), FakeDelta("S", px=px, bal=bal)
    with open(os.path.join(tmp, "settings.json"), "w") as f:
        json.dump({"sides": {"L": dict(lev=10, range=15, max_avg=10), "S": dict(lev=10, range=15, max_avg=10)}, "ceiling": 600,
                   "trade_loss_cap": cap, "total_loss": 1000}, f)
    pf = os.path.join(tmp, "paper-state.json")
    price(pf, px, wk)
    d = dd.Demo(tmp, {"L": L, "S": S}, now=clock, price_file=pf)
    return d, L, S, clock, pf


def price(pf, px, wk=(95.0, 110.0), pol=None):
    with open(pf, "w") as f:
        json.dump({"coins": [{"coin": "SOL", "px": px, "wk": list(wk)}], "settings": {"policy": {"SOL": pol or {}}}}, f)
    os.utime(pf, ns=(int(px * 1e9), int(px * 1e9)))   # a new mark each time, like a rewrite


def go(d, L, S, clock, pf, px, wk=(95.0, 110.0), dt=5):
    price(pf, px, wk)
    clock.t += dt
    both(d, L, S, px)


def stops(fk):
    return [o for o in fk.orders_ if o.get("stop_order_type")]


def tps(fk):
    return [o for o in fk.orders_ if o["reduce_only"] and not o.get("stop_order_type")]


def avgs(fk):
    return [o for o in fk.orders_ if not o["reduce_only"]]


def start_new(tmp, **k):
    d, L, S, clock, pf = make(tmp, **k)
    cmd(tmp, "pol_on_L")
    d.tick()
    cmd(tmp, "demo_on")
    d.tick()
    return d, L, S, clock, pf


class DemoPolicy(unittest.TestCase):
    def test_switch_starts_off_and_old_rule_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock, pf = make(tmp)
            cmd(tmp, "demo_on")
            d.tick()
            self.assertEqual(d.sides["L"]["rule"], "old")
            self.assertFalse(d.pol_on["L"] or d.pol_on["S"])
            st = json.load(open(os.path.join(tmp, "state.json")))
            self.assertFalse(st["sides"]["L"]["pol"]["on"])
            self.assertEqual(st["sides"]["L"]["pol"]["rule"], "old")
            self.assertEqual(st["sides"]["L"]["pol"]["max"], 16)
            # a settings write can never turn it on
            with open(os.path.join(tmp, "settings.json"), "w") as f:
                json.dump({"pol_on": {"L": True}}, f)
            d2 = dd.Demo(tmp, {"L": L, "S": S}, now=clock, price_file=pf)
            self.assertFalse(d2.pol_on["L"])

    def test_running_trade_ends_on_old_rule_next_one_is_new(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock, pf = make(tmp)
            cmd(tmp, "demo_on")
            d.tick()
            cmd(tmp, "pol_on_L")
            go(d, L, S, clock, pf, 100.5)
            self.assertEqual(d.sides["L"]["rule"], "old")
            self.assertAlmostEqual(float(stops(L)[0]["stop_price"]), 85.0, places=2)   # old 15 % range still
            go(d, L, S, clock, pf, 101.7)   # old TP 1.6 %
            self.assertEqual(L.size, 0)
            self.assertEqual(d.trades[-1]["rule"], "old")
            go(d, L, S, clock, pf, 101.7, dt=40)
            self.assertEqual(d.sides["L"]["rule"], "new")
            self.assertAlmostEqual(float(stops(L)[0]["stop_price"]), 101.7 * 0.75, places=1)   # SOL stop 25 %

    def test_open_new_rule_orders_and_averages_1_to_16(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock, pf = start_new(tmp)
            self.assertEqual(d.sides["L"]["rule"], "new")
            self.assertEqual(d.sides["S"]["rule"], "old")   # the other side keeps its own switch
            self.assertEqual(L.size, 1)
            self.assertAlmostEqual(float(stops(L)[0]["stop_price"]), 75.0, places=2)
            self.assertAlmostEqual(float(tps(L)[0]["limit_price"]), 101.6, places=2)
            self.assertEqual(sorted(round(float(o["limit_price"]), 2) for o in avgs(L)), [97.0, 98.5])
            lv = ce.pol_levels(d.pol("L"))
            seen = []
            for i, x in enumerate(lv):
                px = round(100 * (1 - x / 100.0) - 0.01, 2)
                go(d, L, S, clock, pf, px, wk=(60.0, 110.0))
                go(d, L, S, clock, pf, px, wk=(60.0, 110.0))
                seen.append(d.sides["L"]["n"])
                self.assertEqual(int(stops(L)[0]["size"]), L.size)
                avg = L.cost / L.size
                tgt = ce.pol_target_pct(d.pol("L"), d.sides["L"]["n"])
                self.assertAlmostEqual(float(tps(L)[0]["limit_price"]), round(avg * (1 + tgt / 100.0), 2), places=2)
            self.assertEqual(seen, list(range(1, 17)))
            self.assertEqual(avgs(L), [])   # all 16 filled, nothing more rests
            st = json.load(open(os.path.join(tmp, "state.json")))
            self.assertEqual(st["sides"]["L"]["pol"]["tgt_pct"], 0.6)
            self.assertIn("सारे 16 औसत भरे", st["sides"]["L"]["avg_why"])

    def test_jump_over_several_averages_catches_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock, pf = start_new(tmp)
            for _ in range(4):
                go(d, L, S, clock, pf, 93.0, wk=(60.0, 110.0))
            self.assertEqual(d.sides["L"]["n"], 5)   # 1.5, 3, 4, 5, 6.25 % (7.5 % is 92.5, not reached)
            self.assertEqual(d.sides["L"]["n"], len([x for x in ce.pol_levels(d.pol("L")) if 100 * (1 - x / 100.0) >= 93.0]))

    def test_warning_stops_averages_and_resume_starts_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock, pf = start_new(tmp)
            go(d, L, S, clock, pf, 95.5, wk=(90.0, 110.0))
            go(d, L, S, clock, pf, 95.5, wk=(90.0, 110.0))
            self.assertFalse(d.sides["L"]["frozen"])   # under 10 %: no warning
            go(d, L, S, clock, pf, 89.5, wk=(92.0, 110.0))   # 10.5 % against and below the 7-day low
            go(d, L, S, clock, pf, 89.5, wk=(92.0, 110.0))
            self.assertTrue(d.sides["L"]["frozen"])
            self.assertEqual(avgs(L), [])
            self.assertEqual(len(stops(L)), 1)
            st = json.load(open(os.path.join(tmp, "state.json")))
            self.assertIn("चेतावनी", st["sides"]["L"]["avg_why"])
            cmd(tmp, "pol_resume_L")
            go(d, L, S, clock, pf, 89.5, wk=(92.0, 110.0))
            go(d, L, S, clock, pf, 89.5, wk=(92.0, 110.0))
            self.assertFalse(d.sides["L"]["frozen"])
            self.assertTrue(avgs(L))

    def test_no_warning_without_the_break(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock, pf = start_new(tmp)
            for _ in range(2):
                go(d, L, S, clock, pf, 88.0, wk=(80.0, 110.0))
            self.assertFalse(d.sides["L"]["frozen"])

    def test_hold_money_check_and_stop_to_65_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock, pf = start_new(tmp)
            L.model_margin = True
            for _ in range(2):
                go(d, L, S, clock, pf, 94.0, wk=(60.0, 110.0))
            L.bal = 5.0   # too little money: refused, nothing changes
            go(d, L, S, clock, pf, 94.0, wk=(60.0, 110.0))
            cmd(tmp, "pol_hold_L")
            go(d, L, S, clock, pf, 94.0, wk=(60.0, 110.0))
            self.assertFalse(d.sides["L"]["hold"])
            self.assertIn("पैसा कम", d.pressed[-1].get("why") or "")
            L.bal = 1000.0
            go(d, L, S, clock, pf, 94.0, wk=(60.0, 110.0))
            cmd(tmp, "pol_hold_L")
            go(d, L, S, clock, pf, 94.0, wk=(60.0, 110.0))
            go(d, L, S, clock, pf, 94.0, wk=(60.0, 110.0))
            self.assertTrue(d.sides["L"]["hold"])
            self.assertEqual(len(stops(L)), 1)
            self.assertAlmostEqual(float(stops(L)[0]["stop_price"]), 35.0, places=2)
            self.assertEqual(avgs(L), [])
            self.assertGreater(L.margin_calls, 0)   # money moved into the position so the 65 % stop comes before liquidation
            pos = L.position(7)
            liq_room = (pos["margin"] - (pos["entry"] - 35.0) * L.size) / (35.0 * L.size)
            self.assertGreaterEqual(liq_room, dd.MAINT)
            d.save()
            d2 = dd.Demo(tmp, {"L": L, "S": S}, now=clock, price_file=pf)   # restart mid-hold
            go(d2, L, S, clock, pf, 93.5, wk=(60.0, 110.0))
            self.assertTrue(d2.sides["L"]["hold"])
            self.assertAlmostEqual(float(stops(L)[0]["stop_price"]), 35.0, places=2)
            self.assertEqual(avgs(L), [])
            cmd(tmp, "pol_end_L")
            go(d2, L, S, clock, pf, 93.5, wk=(60.0, 110.0))
            go(d2, L, S, clock, pf, 93.5, wk=(60.0, 110.0))
            self.assertFalse(d2.sides["L"]["hold"])
            self.assertAlmostEqual(float(stops(L)[0]["stop_price"]), 75.0, places=2)

    def test_end_hold_past_the_stop_closes_and_counts_apart(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock, pf = start_new(tmp)
            cmd(tmp, "pol_hold_L")
            go(d, L, S, clock, pf, 99.0, wk=(60.0, 110.0))
            for px in (90.0, 80.0, 72.0):
                go(d, L, S, clock, pf, px, wk=(60.0, 110.0))
            self.assertGreater(L.size, 0)   # 28 % against, still on hold
            cmd(tmp, "pol_end_L")
            go(d, L, S, clock, pf, 72.0, wk=(60.0, 110.0))
            go(d, L, S, clock, pf, 72.0, wk=(60.0, 110.0))
            self.assertEqual(L.size, 0)
            self.assertEqual(d.trades[-1]["rule"], "new")
            self.assertLess(d.sides["L"]["pnl_new"], 0)
            self.assertEqual(d.sides["L"]["cycles_new"], 1)

    def test_cut_by_hand(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock, pf = start_new(tmp)
            cmd(tmp, "close_L")
            go(d, L, S, clock, pf, 99.0)
            go(d, L, S, clock, pf, 99.0)
            self.assertEqual(L.size, 0)
            self.assertEqual(d.trades[-1]["why"], "manual")
            self.assertEqual(d.trades[-1]["rule"], "new")

    def test_late_position_still_gets_its_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock, pf = make(tmp)
            real = L.place
            held = []

            def slow(pid, size, side, order_type="limit_order", **k):
                if order_type == "market_order" and not k.get("stop_type") and not k.get("reduce_only") and not held:
                    held.append((side, size))   # Delta takes the order but shows the position only later
                    return {}
                return real(pid, size, side, order_type=order_type, **k)
            L.place = slow
            cmd(tmp, "demo_on")
            d.tick()
            self.assertEqual(L.size, 0)
            for dt in (5, 5, 30):   # first 5 s, then 10 s, then 40 s late
                clock.t += dt
                if dt == 30:
                    L._fill(*held[0], L.px)
                d.tick()
            self.assertGreater(L.size, 0)
            self.assertEqual(len(stops(L)), 1)
            self.assertEqual(int(stops(L)[0]["size"]), L.size)


    def test_sol_59_whole_contracts_stay_under_the_150_cap_at_todays_price(self):
        self.assertEqual(ce.pol_defaults("SOL")["size"], 59.0)
        p = ce.pol_defaults("SOL")
        self.assertLess(ce.pol_full_need(p, 61.0, "L")[0] - p["size"] / p["lev"] * 17, 150)   # paper: exact size
        for px, opens in ((61.0, True), (70.0, False)):
            with tempfile.TemporaryDirectory() as tmp:
                d, L, S, clock, pf = make(tmp, px=px, cap=150)
                cmd(tmp, "pol_on_L")
                d.tick()
                cmd(tmp, "pol_on_S")
                d.tick()
                cmd(tmp, "demo_on")
                d.tick()
                for s, fk in (("L", L), ("S", S)):
                    need, loss = d.pol_plan(d.pol(s), s)
                    self.assertEqual(loss < 150, opens, (px, s, loss))   # 17 whole contracts of 1 SOL, fees in
                    self.assertEqual(bool(fk.size), opens, d.sides[s].get("block"))
                    if not opens:
                        self.assertIn("आपकी सीमा $150", d.sides[s]["block"])

    def test_shared_account_checks_the_new_rules_money(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock, pf = make(tmp, px=61.0, cap=150)
            d.product = S.product()
            d.px = 61.0
            old_need = dd.ladder_loss(d.cf("S"))["need"]
            new_need = d.pol_plan(d.pol("S"), "S")[0]
            self.assertGreater(new_need, old_need)
            S.bal = (old_need + new_need) / 2   # enough for the old ladder, not for the new band
            d.mode["S"] = "portfolio"
            cmd(tmp, "demo_on")
            d.tick()
            self.assertLess(S.size, 0)   # old rule: opens
            self.assertEqual(d.shared_short("S", d.cf("S")), "")
            why = d.shared_short("S", d.cf("S"), d.pol("S"))
            self.assertIn("Portfolio खाता", why)
            self.assertIn("$%.0f चाहिए" % new_need, why)

    def test_shared_account_blocks_a_new_rule_trade_it_cannot_carry(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock, pf = make(tmp, px=61.0, cap=150)
            d.product = S.product()
            d.px = 61.0
            new_need = d.pol_plan(d.pol("S"), "S")[0]
            S.bal = new_need - 5
            d.mode["S"] = "portfolio"
            d.mode_at["S"] = clock.t + 10 ** 6   # keep the mode as set (no re-read in this test)
            cmd(tmp, "pol_on_S")
            d.tick()
            cmd(tmp, "demo_on")
            d.tick()
            self.assertEqual(S.size, 0)   # the account's own money check stops it first; the shared check (above) would too
            self.assertIn("$%.0f चाहिए" % new_need, d.sides["S"]["block"])


class DemoPage(unittest.TestCase):
    def test_page_shows_the_new_rule_liq_stop_loss_and_why(self):
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
        import flet as ft
        import delta_demo_page as dp
        from test_b677_delta_demo import _layout_faults

        class P:
            def run_task(self, *a):
                pass

            def open(self, *a):
                pass
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock, pf = start_new(tmp)
            for _ in range(2):
                go(d, L, S, clock, pf, 89.5, wk=(92.0, 110.0))   # 3 averages, then the warning
            d.save()
            sol = json.load(open(os.path.join(tmp, "state.json")))
            sol["sides"]["L"]["liq"] = 61.23456
            sol["sides"]["L"]["liq_pct"] = 31.6
            sol["sides"]["L"]["avg"] = 96.123456789
        cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "CALL", "PUT")}
        p = dp.DemoPanel(ft, P(), object(), cols, lambda: False, cache={"demo_state": sol, "rules_state": {"ok": False, "reason": "RULES_NOT_RUNNING"}})
        p.paint()
        self.assertEqual(_layout_faults(ft, p.control), [])
        text = p.page_text()
        for w in ("नया नियम (एक नीति) • LONG: चालू", "नया नियम (एक नीति) • SHORT: बंद", "चेतावनी: औसत रुके", "liq 61.235 (31.6% दूर)",
                  "स्टॉप पर घाटा", "अगला औसत क्यों नहीं: चेतावनी: औसत रुके", "भाव 96.123 •", "16 औसत • हर ऑर्डर $59 • 10x • स्टॉप 25%"):
            self.assertIn(w, text)
        self.assertNotIn("96.123456", text)
        asked = []
        p.confirm = lambda title, text, fn: asked.append((title, text))
        sd = sol["sides"]["L"]
        p.ask_pol("", "L", "hold", sd)
        self.assertIn("चाहिए $", asked[-1][1])
        sd = dict(sd, bal={"total": 1.0})
        p.ask_pol("", "L", "hold", sd)
        self.assertIn("कमी $", asked[-1][1])


    def test_same_server_numbers_do_not_repaint_the_whole_page(self):
        import asyncio
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
        import flet as ft
        import delta_demo_page as dp

        class Gw:
            connected = True
            at = 100

            def demo_state(self):
                return {"sides": {"L": {}, "S": {}}, "at": self.at, "age": 3, "safety": []}

            def rules_state(self):
                return {"ok": True, "at": 50, "age": 4}

        class P:
            def run_task(self, *a):
                pass

            def open(self, *a):
                pass
        cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "CALL", "PUT")}
        gw = Gw()
        p = dp.DemoPanel(ft, P(), gw, cols, lambda: False, cache={})
        n = []
        real = p.paint
        p.paint = lambda: (n.append(1), real())
        for _ in range(3):
            asyncio.run(p.refresh())
        self.assertEqual(len(n), 1)
        gw.at = 101   # the server wrote new numbers
        asyncio.run(p.refresh())
        self.assertEqual(len(n), 2)
        Gw.demo_state = lambda self: {"sides": {"L": {}, "S": {}}, "at": 101, "age": 130, "safety": []}   # the service stopped: shown
        asyncio.run(p.refresh())
        self.assertEqual(len(n), 3)


class EthPolicy(unittest.TestCase):
    def test_eth_presses_reach_the_eth_hedge_and_numbers_are_eths(self):
        import delta_rules as dr
        with tempfile.TemporaryDirectory() as tmp:
            pf = os.path.join(tmp, "paper.json")
            with open(pf, "w") as f:
                json.dump({"coins": [{"coin": "ETH", "px": 1573.0, "wk": [1500, 1700]}], "settings": {"policy": {"ETH": {"stop": 30}}}}, f)
            clock = Clock()
            r = dr.Rules(os.path.join(tmp, "rules"), {}, now=clock, price_file=pf, h4_file=os.path.join(tmp, "h4.json"))
            for a in ("eth_pol_on_L", "eth_pol_hold_S", "eth_pol_resume_L", "eth_close_S"):
                self.assertEqual(dr.clean_cmd({"action": a})["action"], a)
            r.do_cmd({"action": "eth_pol_on_L"})
            r.eth.take_cmd()
            self.assertTrue(r.eth.pol_on["L"])
            self.assertFalse(r.eth.pol_on["S"])
            p = r.eth.pol("L")
            self.assertEqual((p["size"], p["stop"], len(ce.pol_levels(p))), (32.0, 30.0, 19))
            with self.assertRaises(ValueError):
                dr.clean_cmd({"action": "eth_pol_live_L"})


if __name__ == "__main__":
    unittest.main()
