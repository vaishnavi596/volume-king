"""B713 (owner 29 Dec "हाँ, सुधार बनाओ"): the fixes from the all-pages audit - phone pages only, no trade rule and no Demo order changes."""
import asyncio
import copy
import pathlib
import sys
import tempfile
import textwrap
import time
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
for _p in ("backend", "ops", "src"):
    sys.path.append(str(ROOT / _p))
import crypto_engine as ce  # noqa: E402
import v3_server_scan  # noqa: E402

MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
COLS = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "LIVE", "STALE", "CALL", "PUT")}


def cut(a, b):
    i = MAIN.index(a)
    return textwrap.dedent(MAIN[i:MAIN.index(b, i)])


def words(root):
    out = []

    def walk(c):
        for k in ("value", "text", "label"):
            if isinstance(getattr(c, k, None), str):
                out.append(getattr(c, k))
        for ch in c._get_children():
            walk(ch)
    walk(root)
    return " | ".join(out)


class Prices(unittest.TestCase):
    def test_a_39_name_table_counts_as_fresh(self):
        t = {"at": 1000, "rows": {str(i): {} for i in range(36)}}
        self.assertTrue(v3_server_scan.table_ready(t, 1010, True))
        self.assertFalse(v3_server_scan.table_ready({"at": 1000, "rows": {str(i): {} for i in range(29)}}, 1010, True))

    def test_stamp_of_a_server_price(self):
        from clone_v2_gateway import server_row_stamp
        now = time.time()
        self.assertEqual(server_row_stamp({"ts": now - 5})["quote_timestamp"], now - 5)
        self.assertLessEqual(server_row_stamp({"ts": now + 600})["quote_timestamp"], time.time())   # a phone clock 10 minutes late
        for bad in ({}, {"ts": None}, {"ts": "x"}, {"ts": 5}, {"ts": float("nan")}, {"ts": True}, None):
            self.assertEqual(server_row_stamp(bad), {})

    def store(self, quotes, table):
        from clone_v2_gateway import server_row_stamp
        env = {"quotes": quotes, "time": time, "server_row_stamp": server_row_stamp}
        exec(cut("    def server_prices_store(table):", "    area_stamps="), env)
        return env["server_prices_store"](table)

    def test_every_server_price_reaches_the_store(self):
        now = time.time()
        q = {"NIFTY": {"source": "Dhan", "price": 100.0, "quote_timestamp": now - 60, "bars": [1]}, "OLD": {"source": "Yahoo", "price": 5.0},
             "NEWER": {"source": "Dhan", "price": 7.0, "quote_timestamp": now - 1}}
        rows = {"NIFTY": {"ltp": 101.0, "ts": now - 3}, "OLD": {"ltp": 6.0, "ts": now}, "NEWER": {"ltp": 6.5, "ts": now - 50}, "NEW": {"ltp": 1.0, "ts": now}}
        t = {"at": now, "market_open": True, "rows": rows}
        self.assertEqual(self.store(q, t), 1)
        self.assertEqual((q["NIFTY"]["price"], q["NIFTY"]["bars"], q["OLD"]["price"], q["NEWER"]["price"], "NEW" in q), (101.0, [1], 5.0, 7.0, False))
        for bad in (dict(t, market_open=False), dict(t, at=now - 40), {}, None):
            q["NIFTY"]["price"] = 100.0
            self.assertEqual(self.store(q, bad), 0)

    def test_a_bad_price_never_enters(self):
        now = time.time()
        for bad in (None, 0, -1, "x", float("nan")):
            q = {"NIFTY": {"source": "Dhan", "price": 100.0, "quote_timestamp": now - 60}}
            self.store(q, {"at": now, "market_open": True, "rows": {"NIFTY": {"ltp": bad, "ts": now}}})
            self.assertEqual(q["NIFTY"]["price"], 100.0)

    def test_the_watchlist_is_refreshed_too(self):
        self.assertIn("if current[0] in (0,1,4):", MAIN)


class Crypto(unittest.TestCase):
    def setUp(self):
        import flet as ft
        import crypto_page as cp
        self.ft, self.cp = ft, cp
        e = self.e = ce.Engine(tempfile.mkdtemp())
        e.tick = {c: {"px": 100.0, "t": e.now()} for c in ce.COINS}
        self.mt = e.settings["coin_cfg"]["BTC"]["track"]

    def fill(self, key, px=100, money=15, lev=15, first=100.0, n=0):
        sd = self.e.sides[key]
        ce._fill(sd, px, money, lev, 0.0)
        sd["first"], sd["n"] = first, n
        return sd

    def panel(self, kind="dash", gw=None):
        st = ce.trim_state(self.e.state(), "mine")
        ran = []
        page = types.SimpleNamespace(run_task=lambda f, *a: ran.append((f, a)), open=lambda x: ran.append(x), close=lambda x: None)
        p = self.cp.CryptoPanel(self.ft, page, gw or object(), COLS, lambda: False, cache={"state": st}, kind=kind)
        p.ran = ran
        return p, st

    def rule_trade(self):
        self.e.settings["policy"]["GOLD"]["S"]["on"] = True
        sd = self.fill("policy|GOLD|S", 110, 5, 10, 110.0)   # SHORT at 110, now 100: +$4.5
        return sd

    def test_the_new_rule_is_in_every_total(self):
        p0, s0 = self.panel()
        f0, k0 = p0.fund(s0)[0], p0.capital(s0)
        self.rule_trade()
        p, st = self.panel()
        want = round(ce.side_net(self.e.sides["policy|GOLD|S"], 100.0), 2)
        self.assertGreater(want, 4)
        self.assertAlmostEqual(p.pol_net(st), want, places=2)
        tot, booked, run = p.pnl_parts(st)
        self.assertAlmostEqual(tot, want, places=2)
        self.assertAlmostEqual(booked + run, tot, places=6)
        self.assertAlmostEqual(p.fund(st)[0] - f0, want, places=2)
        k = p.capital(st)
        self.assertAlmostEqual(k["now"] - k0["now"], 5.0, places=2)
        pol = self.e.settings["policy"]["GOLD"]["S"]
        self.assertAlmostEqual(k["pnew"], pol["size"] * (len(ce.pol_levels(pol)) + 1) / pol["lev"], places=2)
        self.assertAlmostEqual(k["free"], k["fund"] - k["full"], places=6)
        p.cache["dash_open"] = ["GOLD"]
        p.paint()
        w = words(p.live)
        self.assertIn("नया नियम 10x", w)
        self.assertIn("इसमें नया नियम: नेट %s • खुले 1" % self.cp._m(want), w)

    def test_metal_page_counts_and_shows_it(self):
        self.rule_trade()
        p, st = self.panel("metal")
        p.paint()
        w = words(p.live)
        self.assertIn("नया नियम • औसत 0/", w)
        self.assertIn("खुले 1 •", w)
        self.assertNotIn("फ़िल्टर सही %", w)   # the dashboard only
        self.assertNotIn("5x, रेंज 30%, TP 1%", w)

    def test_an_older_server_without_the_margin(self):
        self.rule_trade()
        p, st = self.panel()
        r = next(x for x in st["coins"] if x["coin"] == "GOLD")
        for k in ("margin", "lev"):
            r["policy"]["S"].pop(k)
        self.assertAlmostEqual(p.pol_side(r, "S")["margin"], 5.0, places=2)
        r.pop("policy")
        self.assertEqual(p.pol_side(r, "S"), {})
        st.pop("policy", None)
        p.paint()

    def test_fund_tells_the_refill_apart(self):
        sd = self.fill("%s|BTC|L" % self.mt)
        sd["dep"] += 26.48
        sd["wallet"] += 26.48
        p, st = self.panel()
        fund, start, refill = p.fund(st)
        self.assertAlmostEqual(refill, 26.48, places=2)
        self.assertAlmostEqual(fund, start + p.pnl_parts(st)[0], places=1)

    def test_names_and_stop_price(self):
        self.fill("%s|SOL|L" % self.mt)
        self.e.settings["coin_cfg"]["SOL"]["L"].update(stop_pct=10.0, range=10)
        p, st = self.panel("hedge")
        p.cache["open_coin"] = "SOL"
        p.paint()
        w = words(p.live)
        self.assertIn("स्टॉप 90.0", w)
        self.assertNotIn("-35% स्टॉप", w.replace("30% सुरक्षित • -35% स्टॉप", ""))
        for gone in ("सीढ़ी:", "3/4 चाहिए", "3 वर्ग एक तरफ़", "35% रेंज और 5x"):
            self.assertNotIn(gone, w)

    def test_five_methods_once(self):
        p, st = self.panel()
        p.paint()
        self.assertEqual(words(p.live).count("Anmol • ट्रेंड गार्ड"), 1)

    # -- the coin's form
    class Gw:
        connected = True

        def __init__(self, e):
            self.e, self.sent = e, []

        def crypto_settings_patch(self, path, value):
            self.sent.append((path, value))
            s = copy.deepcopy(self.e.settings)
            d = s
            *ks, last = path.split(".")
            for k in ks:
                d = d[k]
            d[last] = value
            self.e.settings = ce.clean_settings(s)
            return {"ok": True, "settings": self.e.settings}

    def form_case(self):
        self.e.settings["coin_cfg"]["SOL"]["L"].update(range=10, stop_pct=10.0, steps=[0.952], max_avg=10)
        gw = self.Gw(self.e)
        p, st = self.panel("hedge", gw)
        p.cache["open_coin"] = "SOL"
        p.confirm = lambda text, fn: (p.ran.append(text), fn())
        p.paint()
        return p, gw

    def run_last(self, p):
        f, a = [x for x in p.ran if isinstance(x, tuple)][-1]
        asyncio.run(f(*a))

    def shown(self, p, label):
        out = []

        def walk(c):
            if getattr(c, "label", None) == label:
                out.append(c)
            for ch in c._get_children():
                walk(ch)
        walk(p.live)
        return out

    def test_range_button_then_save_keeps_the_new_gap(self):
        p, gw = self.form_case()
        p.ask_range(("mine", "SOL"), "L", 15)
        self.run_last(p)
        p.paint()
        self.assertEqual(self.e.settings["coin_cfg"]["SOL"]["L"]["steps"], [1.429])
        self.assertIs(self.shown(p, "गिरावट % (कॉमा)")[0], p.forms[("mine", "SOL")]["fields"]["L"]["steps"])   # the box on the screen is the box Save reads
        n = len(gw.sent)
        p.ask_coin_save(("mine", "SOL"))
        self.assertEqual(len(gw.sent), n)
        self.assertEqual(self.e.settings["coin_cfg"]["SOL"]["L"]["steps"], [1.429])

    def test_other_number_of_averages_spreads_them_again(self):
        p, gw = self.form_case()
        self.shown(p, "अधि. औसत")[0].value = "5"
        p.ask_coin_save(("mine", "SOL"))
        self.assertIn("5 औसत अब रेंज 10% के भीतर हर 1.82% पर", [x for x in p.ran if isinstance(x, str)][-1])
        self.run_last(p)
        one = self.e.settings["coin_cfg"]["SOL"]["L"]
        self.assertEqual((one["max_avg"], one["steps"], one["range"]), (5, [1.818], 10))
        self.assertEqual({x[0] for x in gw.sent}, {"coin_cfg.SOL.L.max_avg", "coin_cfg.SOL.L.steps"})   # nothing else is sent

    def test_steps_typed_by_hand_drop_the_range(self):
        p, gw = self.form_case()
        self.shown(p, "गिरावट % (कॉमा)")[0].value = "2,3"
        p.ask_coin_save(("mine", "SOL"))
        self.run_last(p)
        one = self.e.settings["coin_cfg"]["SOL"]["L"]
        self.assertEqual((one["steps"], one["range"]), ([2.0, 3.0], 0))


class Demo(unittest.TestCase):
    def test_each_side_follows_its_running_trade(self):
        import delta_demo_page as dp
        f = dp.DemoPanel.rule_now if hasattr(dp, "DemoPanel") else next(v for v in vars(dp).values() if isinstance(v, type) and hasattr(v, "rule_now")).rule_now
        pol = {"on": True, "rule": "old", "need": 140.0, "max": 16}
        self.assertEqual(f({"open": True, "need": 96.0, "pol": pol})[::2], (False, 96.0))            # the old trade finishes on the old rule
        self.assertEqual(f({"open": True, "need": 96.0, "pol": dict(pol, rule="new")})[::2], (True, 140.0))
        self.assertEqual(f({"open": False, "need": 96.0, "pol": pol})[::2], (True, 140.0))           # nothing open: the next trade's rule
        self.assertEqual(f({"open": False, "need": 96.0, "pol": dict(pol, on=False)})[::2], (False, 96.0))
        self.assertEqual(f({})[::2], (False, 0.0))

    def test_one_rupee_rate(self):
        import crypto_page as cp
        import delta_demo_page as dp
        self.assertEqual(float(cp.INR), float(dp.INR))


class Words(unittest.TestCase):
    def test_hindi_lines_keep_their_words(self):
        from i18n import translate
        for lang in ("English", "हिंदी"):
            for t in ("कॉइन टैप करें = बोट, सेटिंग और पूरी जानकारी", "सौदा बंद करें", "Home की डोरी पर डॉक्टर बंद करें"):
                self.assertEqual(translate(t, lang), t)

    def test_nothing_that_saves_records_changed(self):
        """phone only: the one server line adds two numbers to what the page reads"""
        src = (ROOT / "backend" / "crypto_engine.py").read_text(encoding="utf-8")
        self.assertIn('v["margin"], v["lev"] = round(side_margin(sd, pol["lev"]), 2), pol["lev"]', src)


if __name__ == "__main__":
    unittest.main()
