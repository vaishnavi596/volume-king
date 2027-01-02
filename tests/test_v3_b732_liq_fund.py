"""B732 (owner 31 Dec 12:26 / 12:35): the crypto accounts against liquidation. The money sums, the stop that always comes before liquidation (paper and Demo), and the
warning on Home, which always stands under the open trades. Nothing in it moves money."""
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "src"), str(ROOT / "tests")]
import brief_report as br   # noqa: E402
import crypto_engine as ce   # noqa: E402
import delta_demo as dd   # noqa: E402
import liq_card as lc   # noqa: E402
import rules_book as rb   # noqa: E402
import test_v3_b667_phone_page as P   # noqa: E402
from test_b704_demo_policy import avgs, go, start_new, stops   # noqa: E402
from test_b704_hedge_policy import fake, pol, run, side   # noqa: E402
from test_v3_b724_rules_book import NOW, crypto   # noqa: E402

MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
WK = (40.0, 160.0)   # no 7-day warning in these prices


class Sums(unittest.TestCase):
    def test_need_is_the_loss_the_fee_and_maintenance_at_the_stop(self):
        for s in ("L", "S"):
            q, cost = 2.0, 200.0
            for m in (5.0, 20.0, 60.0):
                p = ce.money_ends(q, cost, s, m)
                self.assertAlmostEqual(ce.money_at(q, cost, s, p), m, places=6)
        self.assertIsNone(ce.money_ends(1.0, 100.0, "L", 500.0), "a LONG with more money than its value never ends")

    def test_told_figures(self):
        """what the owner was told on 31 Dec (crypto-liq-money-2026-12-31.md)"""
        for s, at25, at35 in (("L", 146, 270), ("S", 149, 275)):
            p = pol("SOL")
            self.assertAlmostEqual(ce.fund_need(p, 61.0, s, 1.0), at25, delta=8)
            self.assertAlmostEqual(ce.fund_need(dict(p, stop=35.0), 61.0, s, 1.0), at35, delta=14)

    def test_the_nearer_stop_stands_before_liquidation_and_never_past_the_wanted_one(self):
        for s, want in (("L", 75.0), ("S", 125.0)):
            for m in (8.0, 15.0, 22.0):
                at, end = ce.liq_stop(1.0, 100.0, s, want, m), ce.money_ends(1.0, 100.0, s, m)
                self.assertTrue(want < end < at if s == "L" else at < end < want)
                self.assertAlmostEqual(ce.money_at(1.0, 100.0, s, at) + ce.LIQ_ROOM * at, m, places=6)
            self.assertIsNone(ce.liq_stop(1.0, 100.0, s, want, 40.0), "the money reaches the stop: nothing changes")

    def test_levels(self):
        r = lambda have, now, cover: ce.fund_row("demo", "SOL", "L", have, 100.0, 25.0, cover, now)   # noqa: E731
        self.assertEqual([r(100, 5, 25)["lv"], r(80, 5, 18)["lv"], r(80, 9, 18)["lv"], r(80, 14, 18)["lv"]], [0, 1, 2, 3])
        self.assertEqual(r(81, 5, 18)["add"], 20)
        self.assertEqual(ce.fund_row("demo", "SOL", "L", 60.0, 100.0, 25.0)["lv"], 1, "no trade open: only short")

    def test_cover_counts_the_averages_on_the_way(self):
        more = [(1.5, 1 / 98.5 * 60), (3.0, 60 / 97.0)]
        self.assertEqual(ce.fund_cover(0.6, 60.0, "L", 100.0, 25.0, 10, 1000.0, more), 25.0)
        self.assertLess(ce.fund_cover(0.6, 60.0, "L", 100.0, 25.0, 10, 14.0, more), 25.0)


class Paper(unittest.TestCase):
    def test_new_rule_is_cut_before_liquidation_when_the_wallet_is_short(self):
        for s, px in (("L", [100 - i * 0.5 for i in range(60)]), ("S", [100 + i * 0.5 for i in range(60)])):
            p = pol("SOL")
            sd = side(s, 40.0)
            out = run(sd, px, p)
            self.assertEqual((sd["liq"], sd["stops"]), (0, 1))
            self.assertEqual([o["why"] for o in out if o.get("why") in ("liq", "liq_stop", "stop")], ["liq_stop"])
            self.assertGreater(sd["wallet"], 0, "a part of the money stays")

    def test_full_wallet_changes_nothing(self):
        old, ce.LIQ_STOP_ON = ce.LIQ_STOP_ON, False
        try:
            a = side("L", 650.0)
            oa = run(a, [100 - i * 0.5 for i in range(60)], pol("SOL"))
        finally:
            ce.LIQ_STOP_ON = old
        b = side("L", 650.0)
        ob = run(b, [100 - i * 0.5 for i in range(60)], pol("SOL"))
        self.assertEqual((a, oa), (b, ob))
        self.assertEqual(b["stops"], 1)

    def ladder(self, mine):
        sd = side("L", 650.0)
        cfg = dict(ce.track_cfg(ce.clean_settings({}), "anmol_stop", "GOLD", "L"), mine=mine)
        cfg.update(lev=15.0, stop_pct=30.0)
        out = []
        for i in range(60):
            ce.step_side(sd, 100 - i * 0.25, 1000.0 + 60 * i, cfg, {"may_open": i == 0, "lean": "L", "conf": 50}, out, "GOLD", "anmol_stop")
        return sd, out

    def test_own_old_ladder_too_but_not_the_comparison(self):
        sd, out = self.ladder(True)
        self.assertEqual(sd["liq"], 0)
        self.assertIn("liq_stop", [o.get("why") for o in out])
        sd, out = self.ladder(False)
        self.assertNotIn("liq_stop", [o.get("why") for o in out])

    def test_state_carries_the_rows_and_the_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = [1.8e9]
            e = ce.Engine(base=tmp, now=lambda: t[0], fetch=fake)
            for c in ce.COINS:
                e.tick[c] = {"px": 100.0, "t": t[0]}
            e.settings["policy"]["SOL"]["L"]["on"] = True
            sd = e.sides["%s|SOL|L" % ce.POLICY_TRACK]
            sd.update(wallet=12.0)
            ce.step_policy(sd, 100.0, t[0], e.settings["policy"]["SOL"]["L"], {"may_open": True}, [], "SOL")
            st = e.state()
            row = [r for r in st["funds"] if r["c"] == "SOL" and r["s"] == "L" and r["b"] == "new"][0]
            self.assertEqual(row["op"], 1)
            self.assertGreater(row["short"], 0)
            self.assertLess(row["pull"], 100.0)
            self.assertGreater(row["pull"], row["liq"])
            self.assertEqual(len(st["fund_tab"]["SOL"]["L"]), len(ce.FUND_STEPS))
            self.assertTrue([x for x in st["lines"] if x.startswith("CM|") and "SOL LN" in x])


class Demo(unittest.TestCase):
    def test_stop_comes_nearer_after_two_reads_and_goes_back_with_money(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock, pf = start_new(tmp)
            own = float(stops(L)[0]["stop_price"])
            go(d, L, S, clock, pf, 96.5, wk=WK)
            go(d, L, S, clock, pf, 96.5, wk=WK)
            L.bal = 40.0
            go(d, L, S, clock, pf, 96.5, wk=WK)
            self.assertEqual(float(stops(L)[0]["stop_price"]), own, "one short read moves nothing")
            go(d, L, S, clock, pf, 96.5, wk=WK)
            near = float(stops(L)[0]["stop_price"])
            self.assertGreater(near, own)
            q, ent = L.size, L.cost / L.size
            self.assertGreater(near, ce.money_ends(q, ent * q, "L", 40.0), "before liquidation")
            self.assertEqual(len(stops(L)), 1)
            go(d, L, S, clock, pf, 96.4, wk=WK)
            self.assertEqual(avgs(L), [], "no more averages while the money is short")
            self.assertEqual(float(stops(L)[0]["stop_price"]), near, "it stays put")
            st = d.state()
            f = st["sides"]["L"]["fund"]
            self.assertEqual((f["b"], f["c"], f["s"], f["pull"]), ("demo", "SOL", "L", near))
            self.assertGreater(f["add"], 0)
            self.assertTrue(st["sides"]["L"]["liq_stop"])
            self.assertEqual(st["sides"]["L"]["stop"], near)
            L.bal = 1000.0
            go(d, L, S, clock, pf, 96.4, wk=WK)
            go(d, L, S, clock, pf, 96.4, wk=WK)
            self.assertEqual(float(stops(L)[0]["stop_price"]), own, "the owner added the money: the own stop is back")
            self.assertTrue(avgs(L))
            self.assertEqual(d.state()["sides"]["L"]["fund"]["lv"], 0)

    def test_the_cut_really_comes_and_a_new_trade_starts_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock, pf = start_new(tmp)
            go(d, L, S, clock, pf, 96.5, wk=WK)
            L.bal = 40.0
            for px in [96.5, 96.5] + [96.5 - 0.25 * i for i in range(80)]:
                go(d, L, S, clock, pf, px, wk=WK)
                if not L.size:
                    break
            self.assertEqual(L.size, 0)
            self.assertGreater(px, 76.0, "closed by the nearer stop, above the own one")
            self.assertGreater(L.bal, 0)
            self.assertIsNone(d.sides["L"]["liq_sp"])

    def test_unknown_or_half_read_money_never_moves_a_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock, pf = start_new(tmp)
            own = float(stops(L)[0]["stop_price"])
            for b in (0.0, 0.0, 0.0):
                L.bal = b
                go(d, L, S, clock, pf, 99.5, wk=WK)
            self.assertEqual(float(stops(L)[0]["stop_price"]), own)
            self.assertIsNone(d.fund("L"))

    def test_no_call_that_moves_money_between_accounts(self):
        src = (ROOT / "backend" / "delta_demo.py").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"sub_account|transfer|withdraw", src, re.I))


def row(**k):
    return dict(dict(b="demo", c="SOL", s="L", op=1, have=80.0, need=146.0, short=66.0, stop=25.0, lv=1, now=4.0, cover=16.0, left=12.0, add=70, liq=105.0), **k)


def full(**k):
    return row(**dict(dict(s="S", have=200.0, need=149.0, short=0, add=None, lv=0, left=21.0, cover=25.0), **k))


def inp(l, s, funds=(), **k):
    c = dict(crypto(), funds=list(funds), fund_tab={"SOL": {"stop": [25.0, 25.0], "lev": 10, "n": [4, 7, 10, 13, 16, 19, 22], "L": [1, 2, 3, 4, 146, 6, 270], "S": [1, 2, 3, 4, 149, 6, 275]}})
    return dict({"crypto": c, "demo": {"at": NOW, "demo_on": True, "sides": {"L": {"fund": l}, "S": {"fund": s}}}}, **k)


def card(v, opened=False):
    return lc.Card(P.page(), {"opened": lambda: opened, "flip": lambda: 0, "coin": lambda: None, "choose": lambda c: 0}).build(v).text()


class Home(unittest.TestCase):
    def test_the_open_trades_stand_above_the_warning(self):
        body = MAIN[MAIN.index("    def rules_home_page():"):]
        body = body[body.index("return [update_bar()"):]
        self.assertLess(body.index("desk_positions_card()"), body.index("fund_part()"))
        self.assertLess(body.index("fund_part()"), body.index('"r_total"'))
        self.assertEqual(MAIN.count("fund_part()"), 2, "one place only, the same in every state")

    def test_server_block(self):
        v = rb.collect(inp(row(), full(), [row(b="old", c="GOLD", lv=3)]), NOW)
        f = v["fund"]
        self.assertEqual([(r["b"], r["c"], r["s"], r["no"]) for r in f["rows"]], [("demo", "SOL", "L", 14), ("demo", "SOL", "S", 14), ("old", "GOLD", "L", 10)])
        self.assertEqual(f["rows"][0]["spare"], 51)
        self.assertEqual(list(f["tab"]), ["SOL"])

    def test_older_services_and_faults(self):
        self.assertIsNone(rb.collect({"crypto": crypto()}, NOW)["fund"])
        self.assertIsNone(rb.collect({"crypto": crypto(), "demo": {"demo_on": True, "sides": {"L": {}}}}, NOW)["fund"])
        self.assertIsNone(rb.collect(inp({"b": 1}, "x"), NOW)["fund"], "a broken row takes only the warning")
        self.assertTrue(rb.collect(inp({"b": 1}, "x"), NOW)["rows"])
        for f in (None, {}, {"rows": []}, {"rows": 3}):
            self.assertIsNone(lc.data({"fund": f}))
            self.assertIsNone(lc.sig({"fund": f}, False, None))
        off = inp(row(), full())
        off["demo"]["demo_on"] = False
        self.assertEqual(rb.collect(off, NOW)["fund"]["rows"], [], "Demo is off: nothing to warn about")

    def test_quiet_line_when_all_have_their_money(self):
        t = card(rb.collect(inp(full(s="L"), full()), NOW))
        self.assertIn("क्रिप्टो खाते: सब में पैसा पूरा", t)
        self.assertNotIn("डालें", t)

    def test_yellow_box(self):
        t = card(rb.collect(inp(row(), full()), NOW))
        for x in ("क्रिप्टो खाते: 1 में पैसा कम", "⚠ SOL LONG खाते में $70 डालें", "$80", "$146", "$66", "12.0%", "SHORT खाते में $51 ख़ाली है", "पैसा आप Delta में ख़ुद भेजेंगे, ऐप नहीं भेजता", "अभी 4.0% उल्टा • पैसा 16.0% तक"):
            self.assertIn(x, t)

    def test_red_box_says_where_it_is_cut(self):
        t = card(rb.collect(inp(row(lv=3, now=13.0, left=3.0, pull=106.2), full()), NOW))
        self.assertIn("⚠ SOL LONG: अभी $70 डालें या काटें", t)
        self.assertIn("liq से पहले 106.20 पर कटेगा", t)

    def test_paper_never_asks_for_money(self):
        t = card(rb.collect(inp(full(s="L"), full(), [row(b="old", c="GOLD", lv=3, left=2.1, liq=3358.3, pull=3394.5), row(b="old", c="ETH", lv=2)]), NOW))
        self.assertIn("पेपर सोना LONG: liq 3358.30, 2.1% चाल दूर • 3394.50 पर पहले कटेगा", t)
        self.assertNotIn("डालें", t)
        self.assertIn("पेपर में कम: ETH LONG पुराना $66 (है $80, चाहिए $146)", t, "B740: a short paper side is named, and still asks for nothing")

    def test_opened_shows_every_account_and_the_table(self):
        t = card(rb.collect(inp(row(), full(), [row(b="new", c="GOLD", lv=0, short=0)]), NOW), True)
        for x in ("Demo", "पेपर नया", "35%", "$270", "$275", "$545", "25%  आज का स्टॉप", "स्टॉप का घाटा कम नहीं करता"):
            self.assertIn(x, t)

    def test_the_short_report_carries_it(self):
        t = br.text(NOW, False, "CM|SOL LN $1/2 पूरा", rb.collect(inp(row(pull=106.2), full(), [row(b="old", c="GOLD", lv=3), row(b="new", c="BTC", lv=0, short=0)]), NOW), [])
        self.assertIn("LQ|D14 SOLL $80/146 +70 4>16/25% ST*106.2|D14 SOLS $200/149 ok 4>25/25%|P10 GOLDL $80/146 +70", t)
        self.assertNotIn("NEW|CM", t)
        self.assertNotIn("LQ|", br.text(NOW, False, "", rb.collect({"crypto": crypto()}, NOW), []))

    def test_old_figures_say_so(self):
        i = inp(row(), full())
        i["demo"]["at"] = NOW - 1800
        self.assertIn("30 मिनट पुराना", card(rb.collect(i, NOW)))


if __name__ == "__main__":
    unittest.main()
