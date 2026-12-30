"""B623 (owner 19 Dec): crypto segment (Delta, paper only) - engine maths, ladders, RAM guard, wiring."""
import json
import os
import tempfile
import unittest
from pathlib import Path

import crypto_engine as ce

ROOT = Path(__file__).resolve().parents[1]


def cfg(preset="anmol", stop=True):
    s = ce.clean_settings({})
    return ce.track_cfg(s, "%s_%s" % (preset, "stop" if stop else "nostop"))


class SettingsTests(unittest.TestCase):
    def test_defaults_and_bad_values_fall_back(self):
        s = ce.clean_settings({"mode": "x", "wallet_side": -5, "presets": {"anmol": {"mult": 9, "steps": "abc", "max_avg": 4}}, "main_track": "zz"})
        self.assertEqual(s["mode"], "hedge")
        self.assertEqual(s["wallet_side"], 650.0)   # B628 (was 600 in B625)
        self.assertEqual(s["main_track"], "anmol_stop")
        self.assertEqual(s["presets"]["anmol"]["mult"], 1.1)
        self.assertEqual(s["presets"]["anmol"]["steps"], [3.3])
        self.assertEqual(s["presets"]["anmol"]["max_avg"], 4)
        self.assertEqual(s["presets"]["safe30"]["steps"], [3, 4, 5, 6, 7, 8])
        self.assertTrue(s["ram_resume_mb"] > s["ram_pause_mb"])

    def test_anmol_default_matches_owner_screens(self):
        p = ce.PRESETS["anmol"]
        self.assertEqual((p["lev"], p["base"], p["avg"], p["mult"], p["max_avg"], p["steps"], p["tp_floor"], p["tp_target"]),
                         (15, 15.0, 11.0, 1.1, 10, [3.3], 1.3, 1.6))

    def test_cmd_whitelist(self):
        self.assertEqual(ce.clean_cmd({"action": "close_all"})["action"], "close_all")
        with self.assertRaises(ValueError):
            ce.clean_cmd({"action": "buy_live"})

    def test_paper_only(self):
        src = (ROOT / "backend" / "crypto_engine.py").read_text(encoding="utf-8")
        self.assertIn("LIVE_ORDERS_ENABLED = False", src)
        self.assertNotIn("/v2/orders", src)
        self.assertNotIn("api-key", src.lower())


class LadderTests(unittest.TestCase):
    def run_prices(self, side, prices, c=None, ctx=None):
        c = c or cfg()
        sd = ce.new_side(side, 500.0)
        out = []
        t = 1000.0
        for p in prices:
            t += 60
            ce.step_side(sd, p, t, c, ctx or {"may_open": True}, out, "ETH", "anmol_stop")
        return sd, out

    def test_long_averages_on_drop_then_takes_profit_with_trail(self):
        sd, out = self.run_prices("L", [100, 96.6, 93.4, 97.0, 98.5, 99.0, 98.6])
        self.assertEqual([r["why"] for r in out], ["tp"])
        self.assertEqual(out[0]["n"], 2)
        self.assertGreater(out[0]["pnl"], 0)
        self.assertEqual(sd["qty"], 0.0)

    def test_short_mirror(self):
        sd, out = self.run_prices("S", [100, 103.4, 106.9, 103.0, 101.2, 100.8, 101.2])
        self.assertEqual([r["why"] for r in out], ["tp"])
        self.assertGreater(out[0]["pnl"], 0)

    def test_hard_stop_35(self):
        prices = [100] + [100 * (1 - 0.033) ** i for i in range(1, 15)]
        sd, out = self.run_prices("L", prices, cfg("anmol", True))
        self.assertTrue({"stop", "liq"} & {r["why"] for r in out})

    def test_no_stop_track_never_stops(self):
        prices = [100] + [100 * (1 - 0.033) ** i for i in range(1, 15)]
        sd, out = self.run_prices("L", prices, cfg("anmol", False))
        self.assertNotIn("stop", [r["why"] for r in out])

    def test_safe30_books_half_first(self):
        sd, out = self.run_prices("L", [100, 101.1], cfg("safe30", False))
        self.assertEqual([r["why"] for r in out], ["half"])
        self.assertTrue(sd["half"])

    def test_trend_guard_stops_averaging_after_three(self):
        c = cfg("safe30", False)
        c["lev"] = 3   # B638: isolated margin - a low leverage keeps the ladder alive for this averaging test
        sd, out = self.run_prices("L", [100, 97, 93, 88, 82, 76, 70], c, {"may_open": True, "trend_against": True})
        self.assertEqual(sd["n"], 3)

    def test_cooldown_before_reopen(self):
        c = cfg()
        sd = ce.new_side("L", 500.0)
        sd["closed_at"] = 1000
        out = []
        ce.step_side(sd, 100, 1005, c, {"may_open": True}, out, "BTC", "anmol_stop")
        self.assertEqual(sd["qty"], 0.0)
        ce.step_side(sd, 100, 1020, c, {"may_open": True}, out, "BTC", "anmol_stop")
        self.assertGreater(sd["qty"], 0.0)

    def test_liquidation_on_tiny_wallet(self):
        c = cfg("anmol", False)
        c["wallet_side"] = 20.0
        sd = ce.new_side("L", 20.0)
        out = []
        ce.step_side(sd, 100, 1000, c, {"may_open": True}, out, "SOL", "anmol_nostop")
        ce.step_side(sd, 80, 1100, c, {"may_open": False, "no_new_avg": True}, out, "SOL", "anmol_nostop")
        self.assertEqual([r["why"] for r in out], ["liq"])
        self.assertEqual(sd["liq"], 1)
        self.assertEqual(sd["wallet"], 20.0)

    def test_modes_and_weekend_metals(self):
        from datetime import datetime
        s = ce.clean_settings({"mode": "long"})
        c = ce.track_cfg(s, "safe30_stop")
        mon = datetime(2026, 12, 21, 12, 0, tzinfo=ce.IST)
        sun = datetime(2026, 12, 20, 12, 0, tzinfo=ce.IST)
        self.assertTrue(ce.ctx_for(s, c, "L", None, mon, "BTC")["may_open"])
        self.assertFalse(ce.ctx_for(s, c, "S", None, mon, "BTC")["may_open"])
        self.assertFalse(ce.ctx_for(s, c, "L", None, sun, "GOLD")["may_open"])
        self.assertTrue(ce.ctx_for(s, ce.track_cfg(s, "anmol_stop"), "L", None, sun, "GOLD")["may_open"])


class B625Tests(unittest.TestCase):
    def test_capital_needed_for_25_and_35(self):
        anm = cfg("anmol", False)
        n25, f25 = ce.ladder_need(anm, 25)
        n35, f35 = ce.ladder_need(anm, 35)
        self.assertTrue(260 < n25 < 290 and 580 < n35 < 620, (n25, n35))
        self.assertEqual((f25, f35), (8, 10))
        self.assertLess(n35, 600.1 + 5)

    def test_levels_and_marks(self):
        lv, mk = ce.ladder_levels(cfg("anmol"), "L", 100.0)
        self.assertEqual(len(lv), 10)
        self.assertAlmostEqual(lv[0], 96.7, places=4)
        self.assertEqual(mk, {"25": 75.0, "35": 65.0})
        lv, mk = ce.ladder_levels(cfg("safe30"), "S", 100.0)
        self.assertAlmostEqual(lv[0], 103.0, places=4)
        self.assertEqual(mk["35"], 135.0)

    def test_guard_track_is_anmol_with_guard_and_no_stop(self):
        s = ce.clean_settings({})
        g = ce.track_cfg(s, "anmol_guard")
        self.assertTrue(g["guard"])
        self.assertEqual(g["stop_pct"], 0)
        self.assertEqual(g["max_avg"], 10)
        self.assertFalse(ce.track_cfg(s, "anmol_nostop")["guard"])
        self.assertIn("anmol_guard", ce.TRACKS)

    def test_weights_need_20_samples(self):
        w = ce.weights({"T1": {"n": 40, "hit": 30}, "OI": {"n": 10, "hit": 10}, "FUND": {"n": 30, "hit": 6}, "LEAN": {"n": 99, "hit": 99}})
        self.assertEqual(w, {"T1": 1.5, "FUND": 0.5})
        self.assertEqual(ce.lean({"T1": 1, "FUND": -1, "M15": 1}, 30, w)[0], "UP")

    def test_volume_vote(self):
        h1 = [[i * 3600, 100, 101, 99, 100, 10.0] for i in range(30)]
        h1[-2] = [28 * 3600, 100, 103, 99, 102.5, 30.0]   # last completed hour: 3x volume, green
        v, _a, _t = ce.votes(h1, [], None, None, None, None)
        self.assertEqual(v["VOL"], 1)

    def test_wallet_migrates_to_600_once(self):
        with tempfile.TemporaryDirectory() as d:
            ce._write(os.path.join(d, "settings.json"), ce.clean_settings({"wallet_side": 500}))
            ce._write(os.path.join(d, "engine.json"), {"sides": {"anmol_stop|BTC|L": ce.new_side("L", 500.0)}})
            e = ce.Engine(base=d, now=lambda: 1766140000.0, fetch=lambda *a, **k: {})
            self.assertEqual(e.settings["wallet_side"], 650.0)   # 500 -> 600 (B625) -> 650 (B628)
            self.assertEqual(e.sides["anmol_stop|BTC|L"]["wallet"], 650.0)
            self.assertEqual(e.sides["anmol_guard|BTC|L"]["wallet"], 650.0)
            e.save()
            e2 = ce.Engine(base=d, now=lambda: 1766140000.0, fetch=lambda *a, **k: {})
            self.assertEqual(e2.sides["anmol_stop|BTC|L"]["wallet"], 650.0)   # not bumped twice


class B627Tests(unittest.TestCase):
    def test_slippage_buys_higher_sells_lower(self):
        sd = ce.new_side("L", 600.0)
        ce._fill(sd, 100.0, 15, 15, 0.0, 0.1)
        self.assertAlmostEqual(ce.side_avg(sd), 100.1, places=6)
        self.assertGreater(sd["slip"], 0)
        sh = ce.new_side("S", 600.0)
        ce._fill(sh, 100.0, 15, 15, 0.0, 0.1)
        self.assertAlmostEqual(ce.side_avg(sh), 99.9, places=6)

    def test_net_counts_every_fee(self):
        sd = ce.new_side("L", 600.0)
        ce._fill(sd, 100.0, 15, 15, 0.059)
        self.assertLess(ce.side_net(sd, 100.0), 0)   # fee already out although price did not move
        self.assertAlmostEqual(ce.side_net(sd, 100.0), -sd["fees"], places=9)

    def test_liq_price(self):   # B638: isolated margin - only the $15 put in this position counts, not the $600 wallet
        sd = ce.new_side("L", 600.0)
        ce._fill(sd, 100.0, 15, 15, 0.0)
        lp = ce.liq_price(sd)
        self.assertAlmostEqual(15.0 + ce.side_upnl(sd, lp), ce.MAINT * sd["qty"] * lp, places=6)
        self.assertTrue(92 < lp < 94)   # ~1/15 below the entry, like Delta
        sh = ce.new_side("S", 600.0)
        ce._fill(sh, 100.0, 15, 15, 0.0)
        lp = ce.liq_price(sh)
        self.assertTrue(106 < lp < 107)
        ce._fill(sd, 96.7, 11, 15, 0.0)   # an average adds its own margin
        self.assertAlmostEqual(sd["margin"], 26.0)
        out = []
        ce._close(sd, 99.0, 1.0, 0.0, "tp", 1, out, "BTC", "anmol_stop", False)
        self.assertEqual(sd["margin"], 0.0)

    def test_walk_fills_near_trigger(self):
        pts = ce.walk((100, 90))
        self.assertTrue(all(abs(b / a - 1) <= 0.0006 for a, b in zip(pts[:-1], pts[1:])))
        c = cfg("anmol", False)
        c["lev"] = 5   # B638: isolated margin - low leverage so the ladder reaches its third average
        sd = ce.new_side("L", 600.0)
        out = []
        t = 1000.0
        for p in pts:
            t += 1
            ce.step_side(sd, p, t, c, {"may_open": True}, out, "BTC", "anmol_nostop", True)
        self.assertGreaterEqual(sd["n"], 2)
        self.assertAlmostEqual(sd["last"], 100 * 0.967 ** 3, delta=0.1)   # each average at its own price (3.3 % below the last), not at 90

    def test_gap_replay_is_marked_and_counted(self):
        with tempfile.TemporaryDirectory() as d:
            t = [1766140000.0]
            mem = ce.mem_avail_mb
            ce.mem_avail_mb = lambda: 400

            def fetch(path, params=None, timeout=15):
                if path.startswith("/v2/tickers/"):
                    return {"result": [{"symbol": s, "mark_price": "100", "funding_rate": "0", "oi": "1000", "quotes": {"best_bid": "99.99", "best_ask": "100.01"}}
                                       for s in ce.SYMBOL.values()]}
                if params["resolution"] == "1h":
                    return {"result": [{"time": params["end"] - (60 - i) * 3600, "open": 100, "high": 100, "low": 100, "close": 100} for i in range(60)]}
                if params["start"] > 1766140000 - 3600:   # the missed minutes: a 5 % drop and back
                    return {"result": [{"time": params["start"] + 60, "open": 100, "high": 106, "low": 95, "close": 105}]}
                return {"result": []}
            try:
                e = ce.Engine(base=d, now=lambda: t[0], fetch=fetch)
                e.once()
                n = e.replay_gap(t[0] - 1800)
                self.assertEqual(n, 1)
                self.assertGreater(e.gap_trades, 0)
                self.assertTrue(all(r["gap"] for r in e.recent))
                st = e.state()
                self.assertIn("/", [l for l in st["lines"] if l.startswith("CR|")][0])
                self.assertIn("maxDD", " ".join(st["lines"]))
                self.assertGreater(e.tick["BTC"]["slip"], 0)
            finally:
                ce.mem_avail_mb = mem


class SignalTests(unittest.TestCase):
    def bars(self, n, start, step, sec):
        out = []
        p = start
        for i in range(n):
            q = p + step
            out.append([i * sec, p, max(p, q) * 1.001, min(p, q) * 0.999, q])
            p = q
        return out

    def test_uptrend_votes_up(self):
        h1 = self.bars(200, 100, 0.3, 3600)
        m1 = self.bars(400, 160, 0.02, 60)
        v, a, atr = ce.votes(h1, m1, 0.0, 1010, 1000, m1[-61][4])
        self.assertEqual(v.get("T1"), 1)
        self.assertEqual(v.get("T4"), 1)
        self.assertEqual(v.get("OI"), 1)
        side, conf, strong = ce.lean(v, a)
        self.assertEqual(side, "UP")

    def test_crowded_funding_votes_against(self):
        v, a, atr = ce.votes([], [], 0.05, None, None, None)
        self.assertEqual(v.get("FUND"), -1)


class EngineTests(unittest.TestCase):
    def setUp(self):
        self._mem = ce.mem_avail_mb

    def tearDown(self):
        ce.mem_avail_mb = self._mem

    def fake(self, path, params=None, timeout=15):
        if path.startswith("/v2/tickers/"):
            return {"result": [{"symbol": s, "mark_price": str(100 + i), "funding_rate": "0.01", "oi": "1000"} for i, s in enumerate(ce.SYMBOL.values())]}
        if path == "/v2/history/candles":
            sec = 3600 if params["resolution"] == "1h" else 60
            n = 100 if sec == 3600 else 50
            return {"result": [{"time": params["end"] - (n - i) * sec, "open": 100, "high": 101, "low": 99, "close": 100} for i in range(n)]}
        raise AssertionError(path)

    def test_once_writes_state_and_report_lines(self):
        with tempfile.TemporaryDirectory() as d:
            t = [1766140000.0]
            e = ce.Engine(base=d, now=lambda: t[0], fetch=self.fake)
            ce.mem_avail_mb = lambda: 400
            e.once()
            st = json.load(open(os.path.join(d, "state.json")))
            self.assertEqual(len(st["coins"]), 5)
            self.assertFalse(st["live_orders"])
            self.assertTrue(any(l.startswith("CR|") for l in st["lines"]))
            self.assertTrue(any(l.startswith("CT|anmol_stop*") for l in st["lines"]))
            self.assertTrue(st["coins"][0]["sides"]["L"]["open"] and st["coins"][0]["sides"]["S"]["open"])   # hedge opened both sides
            self.assertEqual(st["coins"][0]["tracks"]["safe30_stop"]["L"]["max"], 6)   # B624: each track's own average count
            self.assertEqual(st["coins"][0]["tracks"]["anmol_stop"]["L"]["max"], 10)

    def test_ram_low_keeps_prices_running(self):
        """B628 (owner 20 Dec): low free RAM = LOW mode; prices and paper ladders keep running, only the hourly history waits."""
        with tempfile.TemporaryDirectory() as d:
            t = [1766140000.0]
            e = ce.Engine(base=d, now=lambda: t[0], fetch=self.fake)
            ce.mem_avail_mb = lambda: 400
            e.once()
            ce.mem_avail_mb = lambda: 90
            t[0] += 60
            e.once()
            self.assertNotEqual(e.mode, "LOW")   # one low read is not enough
            t[0] += 10
            e.once()
            self.assertEqual(e.mode, "LOW")
            self.assertEqual(e.pause_info["free"], 90)
            fed = e.feed_ok_at
            t[0] += 10
            e.once()
            self.assertEqual(e.feed_ok_at, t[0])   # prices still fetched while RAM is low
            self.assertGreater(e.feed_ok_at, fed)
            self.assertEqual(e.state()["coins"][0]["px_age"], 0)
            ce.mem_avail_mb = lambda: 300
            t[0] += 60
            e.once()
            self.assertEqual(e.mode, "LOW")   # must stay high 2 minutes first
            t[0] += 121
            e.once()
            self.assertIn(e.mode, ("FULL", "LIGHT"))
            self.assertEqual(e.pauses, 1)

    def test_wallet_650_migration(self):
        with tempfile.TemporaryDirectory() as d:
            sd = ce.new_side("L", 600.0)
            ce._write(os.path.join(d, "engine.json"), {"ver": 2, "sides": {"anmol_stop|BTC|L": sd}})
            ce._write(os.path.join(d, "settings.json"), dict(ce.clean_settings({}), wallet_side=600.0))
            e = ce.Engine(base=d, now=lambda: 1766140000.0, fetch=self.fake)
            self.assertEqual(e.settings["wallet_side"], 650.0)
            self.assertEqual(e.sides["anmol_stop|BTC|L"]["wallet"], 650.0)
            self.assertEqual(e.sides["anmol_stop|BTC|L"]["dep"], 650.0)
            self.assertEqual(e.sides["anmol_stop|ETH|S"]["wallet"], 650.0)
            self.assertEqual(ce.clean_settings({})["wallet_side"], 650.0)
            n35, _f = ce.ladder_need(ce.track_cfg(e.settings, "anmol_stop"), 35)
            self.assertLessEqual(n35, 650.0)

    def test_close_all_command(self):
        with tempfile.TemporaryDirectory() as d:
            t = [1766140000.0]
            e = ce.Engine(base=d, now=lambda: t[0], fetch=self.fake)
            ce.mem_avail_mb = lambda: 400
            e.once()
            ce._write(os.path.join(d, "cmd.json"), ce.clean_cmd({"action": "close_all"}))
            t[0] += 10
            e.once()
            self.assertFalse(e.settings["running"])
            self.assertTrue(all(not v["qty"] for v in e.sides.values()))


class WiringTests(unittest.TestCase):
    def test_gateway_routes(self):
        gw = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
        for r in ('"/clone-v2/crypto/state"', '"/clone-v2/crypto/settings"', '"/clone-v2/crypto/cmd"'):
            self.assertIn(r, gw)

    def test_installer_caps_crypto_and_never_blocks_nse(self):
        sh = (ROOT / "ops" / "install_server_away_20261127.sh").read_text(encoding="utf-8")
        self.assertIn("MemoryMax=60M", sh)
        self.assertIn("OOMScoreAdjust=900", sh)
        self.assertIn('echo "NOTE: crypto_engine.py skipped"', sh)
        self.assertNotIn('BLOCKED: crypto', sh)

    def test_home_switch_and_client(self):
        main = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        dash = main[main.index("    def dashboard():"):main.index("    search=ft.TextField(")]
        self.assertNotIn("segment_bar", dash)   # B624: crypto is its own tab now
        self.assertIn("NAV_ORDER=(0,1,4,2,12,7,8,11,9,10)", main)   # B681
        self.assertIn("lambda:current[0]==pid and crypto_gen[0]==gen", main)
        self.assertIn("market_board_card(),", dash)
        cl = (ROOT / "src" / "clone_v2_gateway.py").read_text(encoding="utf-8")
        self.assertIn('"crypto/state","crypto/settings","crypto/cmd"', cl)
        self.assertIn("def crypto_cmd(self, action):", cl)

    def test_report_has_crypto_lines(self):
        rp = (ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")
        self.assertIn('Path(base) / "crypto" / "state.json"', rp)


if __name__ == "__main__":
    unittest.main()


class PagePaintTests(unittest.TestCase):
    def test_panel_paints_engine_state_for_every_track(self):
        import flet as ft
        import crypto_page
        with tempfile.TemporaryDirectory() as d:
            t = [1766140000.0]
            mem = ce.mem_avail_mb
            ce.mem_avail_mb = lambda: 400
            try:
                e = ce.Engine(base=d, now=lambda: t[0], fetch=EngineTests.fake.__get__(EngineTests()))
                e.once()
                st = json.load(open(os.path.join(d, "state.json")))
            finally:
                ce.mem_avail_mb = mem
        st["pause"] = {"at": 1766140000, "free": 95}
        st["mode"] = "LOW"
        st["age"] = 3
        cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER")}
        p = crypto_page.CryptoPanel(ft, object(), object(), cols, lambda: False, cache={"state": st, "open_coin": "BTC"})
        for view in crypto_page.TRACK_NAMES:
            p.cache["view"] = view
            p.paint()
        p.cache["view"] = "safe30_nostop"   # B630: filter_bot is now the last chip; check the 30% track's own view
        p.paint()
        texts = []

        def walk(c):
            if isinstance(c, ft.Text):
                texts.append(c.value)
            for ch in c._get_children():
                walk(ch)
        walk(p.control)
        joined = " | ".join(texts)
        self.assertIn("औसत किए 0/6", joined)   # B628 wording; the 30% track's own count (last view painted = safe30_nostop)
        self.assertIn("खाली RAM 95 MB) • भाव चालू", joined)   # B628: low RAM keeps prices
        self.assertTrue(any(x.startswith("भाव ") and x.endswith("s पुराना") for x in texts))   # price age shown
        self.assertIn("एंट्री/औसत भाव", joined)
        self.assertTrue("liquidation: नहीं (वॉलेट काफ़ी)" in joined or "बहुत दूर" in joined or "% दूर" in joined)
        self.assertIn("1 घंटा ट्रेंड:", joined)   # the opened coin's filter votes
        self.assertIn("आख़िरी 5 बंद सौदे", joined)
        p.toggle_coin("BTC")
        self.assertIsNone(p.cache["open_coin"])
        self.assertTrue(p.settings_built)
        self.assertTrue("काफ़ी" in joined or " कम" in joined)
        self.assertTrue(any(x.startswith("सीढ़ी: ") for x in texts))
        self.assertIn("आपका हेज बोट (हर कॉइन अपनी सेटिंग)", texts)   # B631/B637: separate P&L boxes
        self.assertIn("ऑटो बोट (4 वर्ग फ़िल्टर)", texts)
        self.assertIn("कुल क्रिप्टो (paper)", texts)
        self.assertTrue(any("35%:" in x and "चाहिए $" in x for x in texts))
        self.assertNotIn("selectable=True", (ROOT / "src" / "crypto_page.py").read_text(encoding="utf-8"))


class B629Tests(unittest.TestCase):
    def _panel(self, cache):
        import flet as ft
        import crypto_page
        with tempfile.TemporaryDirectory() as d:
            mem = ce.mem_avail_mb
            ce.mem_avail_mb = lambda: 400
            try:
                e = ce.Engine(base=d, now=lambda: 1766140000.0, fetch=EngineTests.fake.__get__(EngineTests()))
                e.once()
                st = json.loads(open(os.path.join(d, "state.json"), encoding="utf-8").read())
            finally:
                ce.mem_avail_mb = mem
        st["age"] = 2
        cache["state"] = st
        cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "LIVE")}
        return ft, crypto_page.CryptoPanel(ft, object(), object(), cols, lambda: False, cache=cache), st

    def test_folds_survive_repaint_and_new_panel(self):
        cache = {}
        ft, p, st = self._panel(cache)
        p.paint()
        t1 = p.folds["tracks"]
        p.paint()
        self.assertIs(p.folds["tracks"], t1)   # same tile object: a 5 s repaint never closes it
        t1.on_change(type("E", (), {"data": "true"})())
        self.assertTrue(cache["fold_tracks"])
        _ft, p2, _st = self._panel(cache)
        p2.paint()
        self.assertTrue(p2.folds["tracks"].initially_expanded)   # a new panel opens it again
        self.assertIn("settings", p.folds)

    def test_live_price_flash_and_stale_grey(self):
        cache = {}
        ft, p, st = self._panel(cache)
        p.page = type("P", (), {"run_task": lambda self, fn: None})()
        a = p.price_text("BTC", 100.0, 3)
        self.assertTrue(a.value.startswith("● "))
        self.assertEqual(a.color, "#000000")
        p.c = dict(p.c, GREEN="#00ff00", RED="#ff0000", LIVE="#7fd1ff", MUTED="#999999")
        self.assertEqual(p.price_text("BTC", 101.0, 3).color, "#00ff00")   # up: flashes green
        self.assertEqual(p.price_text("BTC", 100.5, 3).color, "#ff0000")   # down: flashes red
        old = p.price_text("BTC", 100.5, 60)
        self.assertIn("पुराना", old.value)
        self.assertEqual(old.color, "#6F7D8A")   # B630: own dark grey (STALE)

    def test_conn_strip_and_fonts_wired(self):
        src = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        self.assertIn('desk_host("conn",conn_strip)', src)
        self.assertIn("ft.FontWeight.W_500)   # B629", src)
        self.assertIn('live_px("pool|"', src)
        gw = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
        self.assertIn('_st["conn"] = conn_status(time.time())', gw)


class B630Tests(unittest.TestCase):
    def test_groups_need_three_of_four(self):   # B660: now all four
        g, sig, up, dn = ce.group_votes({"T1": 1, "T4": 1, "M15": 1, "ADX": 1, "BTC": 0, "FUND": -1, "OI": 0})
        self.assertEqual((sig, up, dn), (None, 3, 1))
        self.assertEqual(ce.group_votes({"T1": 1, "M15": 1, "ADX": 1, "FUND": 1, "VOL": -1})[1], "UP")   # VOL no longer votes
        self.assertEqual(ce.group_votes({"T1": 1, "M15": -1})[1], None)

    def _sides(self):
        return {"L": ce.new_side("L", 650.0), "S": ce.new_side("S", 650.0)}

    def test_filter_trade_entry_stop_target_trail_flip(self):
        sd = self._sides()
        out = []
        ce.step_filter(sd, 100.0, 1000, ("UP", 3, 0), 15, 1.0, True, 0.059, 0, out, "BTC")
        self.assertFalse(sd["L"]["qty"])   # ADX below 20: no trade
        ce.step_filter(sd, 100.0, 1000, ("UP", 3, 0), 25, 1.0, True, 0.059, 0, out, "BTC")
        L = sd["L"]
        self.assertTrue(L["qty"] and not sd["S"]["qty"])
        self.assertAlmostEqual(L["fstop"], 98.5, 2)   # 1.5 x ATR 1 %
        self.assertAlmostEqual(L["ftgt"], 103.0, 2)   # 2 x the stop
        self.assertEqual(L["fwhy"], "3/4 वर्ग ऊपर")
        ce.step_filter(sd, 102.0, 1010, (None, 2, 1), 25, 1.0, True, 0.059, 0, out, "BTC")
        self.assertAlmostEqual(L["fstop"], 102.0 * 0.985, 2)   # trailing after +1 %
        ce.step_filter(sd, 100.4, 1020, (None, 2, 1), 25, 1.0, True, 0.059, 0, out, "BTC")
        self.assertEqual(out[-1]["why"], "trail")
        self.assertGreater(out[-1]["pnl"], 0)
        ce.step_filter(sd, 100.0, 1100, ("DOWN", 0, 3), 25, 1.0, True, 0.059, 0, out, "BTC")
        self.assertFalse(sd["S"]["qty"])   # 15 min cooldown
        ce.step_filter(sd, 100.0, 2000, ("DOWN", 0, 3), 25, 1.0, True, 0.059, 0, out, "BTC")
        self.assertTrue(sd["S"]["qty"])
        ce.step_filter(sd, 100.1, 2010, ("UP", 3, 0), 25, 1.0, True, 0.059, 0, out, "BTC")
        self.assertEqual(out[-1]["why"], "flip")

    def test_engine_has_filter_track_and_page_shows_it(self):
        import flet as ft
        import crypto_page
        self.assertIn("filter_bot", ce.TRACKS)
        self.assertIn("filter_bot", crypto_page.TRACK_NAMES)
        self.assertEqual(ce.track_cfg(ce.clean_settings({}), "filter_bot")["max_avg"], 0)
        self.assertEqual(ce.clean_settings({"main_track": "filter_bot"})["main_track"], "filter_bot")
        src = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        self.assertIn('" • बंद"', src)
        self.assertIn("STALE if (prefs.get(\"source\")==\"Dhan\"", src)


class B631Tests(unittest.TestCase):
    def test_lifecycle_names_and_compact_forms(self):
        src = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        self.assertIn('state in ("resumed","resume","show")', src)
        self.assertIn('"pause","detach","hide"', src)
        self.assertNotIn('paper_state_status.value="Paper bot paused on background', src)
        self.assertIn("page.run_task(conn_tick)", src)
        self.assertIn("request_view_refresh(current[0])\n", src.replace("\r", "") + "\n")
        cp = (ROOT / "src" / "crypto_page.py").read_text(encoding="utf-8")
        self.assertIn("ft.ResponsiveRow(ctrls", cp)
        self.assertIn('("base", "शुरू $")', cp)


class B632Tests(unittest.TestCase):
    def test_crypto_page_not_rebuilt_and_spread_line(self):
        src = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        self.assertIn("if target in CRYPTO_PAGES:return   # B632/B634", src)
        self.assertIn("if current[0] not in CRYPTO_PAGES:select(current[0])", src)
        lines = ce.report_lines({"coins": [{"coin": "BTC", "px": 1.0, "lean": "UP", "conf": 60, "spread": 0.0005}],
                                 "tracks": {"anmol_stop": {"equity": 1, "start": 1, "net": 0, "fees": 0, "fund": 0, "slip": 0.0004, "open": 0, "tp": 0, "stops": 0, "liq": 0}}})
        self.assertIn("CS|BTC 0.0005%", lines)
        self.assertTrue(any("slip 0.000" in x for x in lines))


class B633Tests(unittest.TestCase):
    def test_missed_reply_keeps_last_data_and_side_lines(self):
        import asyncio
        cache = {}
        ft, p, st = B629Tests()._panel(cache)

        class GW:
            connected = True
            fail = False

            def crypto_state(self):
                if self.fail:
                    return {"ok": False, "reason": "PAPER_UNAVAILABLE"}
                return st
        gw = GW()
        p.gw = gw
        p.control.update = lambda: None
        asyncio.run(p.refresh())
        self.assertTrue(p.state.get("coins"))
        gw.fail = True
        asyncio.run(p.refresh())
        self.assertTrue(p.state.get("coins"))   # last data kept
        self.assertEqual(p.state.get("stale_reason"), "PAPER_UNAVAILABLE")
        texts = []

        def walk(c):
            if isinstance(c, ft.Text):
                texts.append(c.value)
            for ch in c._get_children():
                walk(ch)
        walk(p.control)
        self.assertTrue(any(x.startswith("पिछला डेटा • सर्वर से जवाब नहीं") for x in texts))
        self.assertTrue({"LONG", "SHORT"} <= set(texts))   # B663: both sides next to each other, badge + money + averages done
        self.assertTrue(any(x.startswith("औसत ") and "/" in x for x in texts))
        self.assertTrue(any(x[:2] in ("+$", "-$") or x == "$0.00" for x in texts))


class B634Tests(unittest.TestCase):
    def test_every_crypto_page_kind_paints(self):
        import flet as ft
        import crypto_page
        cache = {}
        _ft, p0, st = B629Tests()._panel(cache)
        cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "LIVE", "STALE")}
        found = {}
        for kind in ("dash", "hedge", "hset", "filter", "pnl"):
            c2 = {"state": st, "open_coin": "BTC"}
            p = crypto_page.CryptoPanel(ft, object(), object(), cols, lambda: False, cache=c2, kind=kind)
            p.paint()
            texts = []

            def walk(c):
                if isinstance(c, ft.Text):
                    texts.append(c.value)
                for ch in c._get_children():
                    walk(ch)
            walk(p.control)
            found[kind] = " | ".join(texts)
        self.assertIn("कुल फ़ंड", found["dash"])
        self.assertIn("चलते बोट", found["dash"])
        self.assertIn("सबसे अच्छा:", found["dash"])
        self.assertIn("औसत के खाने (10)", found["hedge"])   # Anmol: 10 boxes
        self.assertIn("नया औसत", found["hedge"])
        self.assertIn("अगले ऑर्डर से लागू", found["hset"])
        self.assertIn("preset: Anmol", found["hset"])
        self.assertIn("फ़िल्टर बोट वर्ग", found["filter"])
        self.assertIn("6 तरीकों की तुलना", found["pnl"])
        self.assertIn("BTC का अपना हेज बोट", found["hedge"])   # B637: a tap opens the coin's own bot
        self.assertIn("BTC का ऑटो बोट", found["filter"])
        src = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        self.assertIn("on_horizontal_drag_end=swipe_end", src)
        self.assertIn('TEXT_SCALES={"S":-1,"M":0,"L":2,"XL":4}', src)


class B635Tests(unittest.TestCase):
    def test_loop_waits_until_the_page_is_marked_shown(self):
        import asyncio
        cache = {}
        ft, p, st = B629Tests()._panel(cache)
        shown = {"v": False, "calls": 0}

        class GW:
            connected = True

            def crypto_state(self):
                shown["calls"] += 1
                shown["v"] = False   # one refresh is enough for the test
                return st
        p.gw = GW()
        p.state = {}
        p.control.update = lambda: None
        p.visible = lambda: shown["v"]

        async def run():
            t = asyncio.ensure_future(p.loop())
            await asyncio.sleep(0.3)
            shown["v"] = True   # the app marks the page shown a moment after building it
            await asyncio.wait_for(t, 15)
        asyncio.run(run())
        self.assertEqual(shown["calls"], 1)
        self.assertTrue(p.state.get("coins"))


class B636LinkAndLightTests(unittest.TestCase):
    def test_net_reason_names_the_cause(self):
        import socket
        from urllib.error import URLError
        import clone_v2_gateway as g
        self.assertEqual(g.net_reason(URLError(socket.timeout("timed out"))), "TIMEOUT")
        self.assertEqual(g.net_reason(URLError(ConnectionRefusedError())), "REFUSED")
        self.assertEqual(g.net_reason(URLError(socket.gaierror())), "DNS")
        self.assertEqual(g.net_reason(socket.timeout()), "TIMEOUT")

    def test_pu_line_counts_causes(self):
        import time as _t
        import v3_report_codes as rc
        now = _t.time()
        line = rc.pu_line([(now - 5, "crypto/state", "TIMEOUT"), (now - 4, "snapshot/boxes", "TIMEOUT"), (now - 3, "crypto/state", "REFUSED")], now)
        self.assertIn("कारण TIMEOUT:2,REFUSED:1", line)

    def test_trim_state_keeps_one_track(self):
        import json, tempfile
        import crypto_engine as ce
        st = ce.Engine(tempfile.mkdtemp()).state()
        small = ce.trim_state(st, "anmol_stop")
        self.assertLess(len(json.dumps(small)), len(json.dumps(st)) / 2)
        self.assertEqual(set(small["coins"][0]["tracks"]), {"anmol_stop"})
        self.assertEqual(set(small["tracks"]), set(st["tracks"]))   # every track's totals stay
        self.assertTrue(small["lines"])
        self.assertIs(ce.trim_state(st, "nope"), st)

    def test_phone_asks_only_for_track_and_backs_off(self):
        src = open(os.path.join(ROOT, "src", "crypto_page.py"), encoding="utf-8").read()
        self.assertIn("self.gw.crypto_state, view", src)
        self.assertIn("15 if self.failed else 5", src)
        self.assertIn('self.cache["busy_at"]', src)
        self.assertIn("def set_live", src)
        gw = open(os.path.join(ROOT, "src", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn('params={"track"', gw)

    def test_doctor_says_link_broke_not_token(self):
        import v3_doctor_summary as ds
        src = open(os.path.join(ROOT, "src", "v3_doctor_summary.py"), encoding="utf-8").read()
        self.assertIn("सर्वर से जुड़ाव टूटा", src)
        self.assertIn("टोकन पिछली बार ठीक था", src)


class B637CoinOwnBotTests(unittest.TestCase):
    def test_old_settings_seed_every_coin_and_nothing_resets(self):
        import crypto_engine as ce
        old = ce.clean_settings({"main_track": "safe30_stop", "presets": {"safe30": {"lev": 12}}, "coins": {"SOL": False}})
        self.assertEqual(old["coin_cfg"]["BTC"]["track"], "safe30_stop")
        self.assertEqual(old["coin_cfg"]["BTC"]["L"]["lev"], 12)
        self.assertEqual(old["coin_cfg"]["BTC"]["S"]["stop_pct"], 35.0)
        self.assertFalse(old["coin_cfg"]["SOL"]["on"])
        self.assertFalse(old["coin_fb"]["SOL"]["on"])

    def test_each_coin_has_its_own_numbers(self):
        import crypto_engine as ce
        s = ce.clean_settings({"coin_cfg": {"SOL": {"lev": 5, "track": "anmol_stop", "max_avg": 4}}, "coin_fb": {"ETH": {"lev": 3}}})
        self.assertEqual(ce.track_cfg(s, "anmol_stop", "SOL")["lev"], 5)
        self.assertEqual(ce.track_cfg(s, "anmol_stop", "SOL")["max_avg"], 4)
        self.assertEqual(ce.track_cfg(s, "anmol_stop", "BTC")["lev"], 15)
        self.assertEqual(ce.track_cfg(s, "safe30_stop", "SOL")["lev"], 15)   # the comparison ladders keep the preset
        self.assertEqual(ce.track_cfg(s, "filter_bot", "ETH")["lev"], 3)
        self.assertEqual(ce.clean_settings({"coin_cfg": {"SOL": {"lev": 999}}})["coin_cfg"]["SOL"]["L"]["lev"], 15)

    def test_stopped_coin_opens_nothing_but_compare_runs(self):
        import crypto_engine as ce
        s = ce.clean_settings({"coin_cfg": {"BTC": {"on": False}}})
        cfg = ce.track_cfg(s, "anmol_stop", "BTC")
        cfg["on_coin"] = False
        from datetime import datetime
        self.assertFalse(ce.ctx_for(s, cfg, "L", None, datetime(2026, 12, 21, 10, 0, tzinfo=ce.IST), "BTC")["may_open"])
        cmp_cfg = ce.track_cfg(s, "anmol_nostop", "BTC")
        self.assertTrue(ce.ctx_for(s, cmp_cfg, "L", None, datetime(2026, 12, 21, 10, 0, tzinfo=ce.IST), "BTC")["may_open"])

    def test_state_has_mine_and_trim(self):
        import json, tempfile
        import crypto_engine as ce
        st = ce.Engine(tempfile.mkdtemp()).state()
        self.assertIn("mine", st)
        self.assertEqual(st["coins"][0]["mine"]["track"], "anmol_stop")
        small = ce.trim_state(st, "mine")
        self.assertEqual(set(small["coins"][0]["tracks"]), {"filter_bot"})
        self.assertIn("L", small["coins"][0]["mine"])

    def test_three_crypto_pages(self):
        main = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        self.assertIn('CRYPTO_PAGES={7:"dash",8:"hedge",9:"filter",10:"demo",11:"metal",12:"one"}', main)   # B681
        src = (ROOT / "src" / "crypto_page.py").read_text(encoding="utf-8")
        self.assertIn("def coin_bot_box", src)
        self.assertIn('new = dict((self.state or {}).get("settings") or {})', src)   # the general save keeps every coin's settings


class B638Tests(unittest.TestCase):
    def test_long_and_short_have_their_own_settings(self):
        s = ce.clean_settings({"coin_cfg": {"BTC": {"track": "anmol_stop", "L": {"lev": 8, "on": True}, "S": {"lev": 4, "on": False}}}})
        self.assertEqual(ce.track_cfg(s, "anmol_stop", "BTC", "L")["lev"], 8)
        self.assertEqual(ce.track_cfg(s, "anmol_stop", "BTC", "S")["lev"], 4)
        self.assertFalse(ce.track_cfg(s, "anmol_stop", "BTC", "S")["on_coin"])
        old = ce.clean_settings({"coin_cfg": {"ETH": {"lev": 6, "track": "anmol_stop"}}})   # a B637 single setting seeds both sides
        self.assertEqual((old["coin_cfg"]["ETH"]["L"]["lev"], old["coin_cfg"]["ETH"]["S"]["lev"]), (6, 6))

    def test_old_open_position_gets_margin(self):
        with tempfile.TemporaryDirectory() as d:
            sd = ce.new_side("L", 650.0)
            ce._fill(sd, 100.0, 15, 15, 0.0)
            sd.pop("margin")
            ce._write(os.path.join(d, "engine.json"), {"ver": 3, "sides": {"anmol_stop|BTC|L": sd}})
            e = ce.Engine(d)
            self.assertAlmostEqual(e.sides["anmol_stop|BTC|L"]["margin"], 15.0, places=3)

    def test_phone_pages(self):
        src = (ROOT / "src" / "crypto_page.py").read_text(encoding="utf-8")
        self.assertIn("def hedge_pnl", src)
        self.assertIn("संकेत का इंतज़ार", src)
        self.assertIn('"ऑटो • " if x.get("track") == "filter_bot" else "हेज • "', src)
        self.assertIn("run_spacing=16", src)
        self.assertIn("mg += m", src)   # averaging boxes: isolated liq


class B660Tests(unittest.TestCase):
    def test_auto_bot_waits_30_min_after_a_stop(self):
        sd = {"L": ce.new_side("L", 650.0), "S": ce.new_side("S", 650.0)}
        sd["L"].update(closed_at=1000, last_why="stop")
        out = []
        ce.step_filter(sd, 100.0, 1000 + 1000, ("UP", 4, 0), 25, 1.0, True, 0.059, 0, out, "BTC")
        self.assertEqual(sd["L"]["qty"], 0.0)   # 1000 s < 30 min
        ce.step_filter(sd, 100.0, 1000 + 1900, ("UP", 4, 0), 25, 1.0, True, 0.059, 0, out, "BTC")
        self.assertGreater(sd["L"]["qty"], 0.0)

    def test_range_and_day_loss_settings(self):
        s = ce.clean_settings({"coin_cfg": {"BTC": {"L": {"range": 10, "stop_pct": 10, "steps": [0.952]}, "day_loss": 25}}, "coin_fb": {"BTC": {"day_loss": 5}}})
        self.assertEqual(s["coin_cfg"]["BTC"]["L"]["range"], 10)
        self.assertEqual(s["coin_cfg"]["BTC"]["S"]["range"], 0)
        self.assertEqual(s["coin_cfg"]["BTC"]["day_loss"], 25)
        self.assertEqual(s["coin_fb"]["BTC"]["day_loss"], 5)
        self.assertEqual(ce.clean_settings({})["coin_cfg"]["ETH"]["day_loss"], 40)
        self.assertEqual(ce.clean_settings({})["coin_fb"]["ETH"]["day_loss"], 8)

    def test_day_loss_limit_blocks_new_entries(self):
        with tempfile.TemporaryDirectory() as d:
            e = ce.Engine(d)
            mt = e.settings["coin_cfg"]["SOL"]["track"]
            e.log_closed([{"t": int(e.now()), "coin": "SOL", "track": mt, "side": "L", "pnl": -45.0}, {"t": int(e.now()), "coin": "SOL", "track": "filter_bot", "side": "L", "pnl": -3.0}])
            self.assertTrue(e.day_hit("mine", "SOL"))
            self.assertFalse(e.day_hit("auto", "SOL"))
            self.assertFalse(e.day_hit("mine", "BTC"))
            row = [r for r in e.state()["coins"] if r["coin"] == "SOL"][0]
            self.assertTrue(row["day"]["mine_hit"])

    def test_phone_range_switch(self):
        import crypto_page as cp
        cf = {"lev": 15, "base": 15, "avg": 11, "mult": 1.1, "max_avg": 10}
        self.assertTrue(cp.range_safe(10, cf))
        self.assertFalse(cp.range_safe(35, cf))
        self.assertTrue(cp.range_safe(30, dict(cf, lev=5)))
        self.assertAlmostEqual(cp.ladder_cap(cf), 190.3, places=1)
        src = (ROOT / "src" / "crypto_page.py").read_text(encoding="utf-8")
        self.assertIn("बड़ी चाल", src)
        self.assertIn("आज घाटा-सीमा पूरी", src)


class B670CapitalTests(unittest.TestCase):
    def _state(self):
        d = tempfile.mkdtemp()
        e = ce.Engine(d)
        e.tick = {c: {"px": 100.0, "t": e.now()} for c in ce.COINS}
        mt = e.settings["coin_cfg"]["BTC"]["track"]
        sd = e.sides["%s|BTC|L" % mt]
        ce._fill(sd, 100, 15, 15, 0.0)
        ce._fill(sd, 97, 11, 15, 0.0)
        sd["n"], sd["first"] = 1, 100
        ce._fill(e.sides["filter_bot|ETH|S"], 100, 15, 10, 0.0)
        return ce.trim_state(e.state(), "mine")

    def test_capital_account(self):
        import flet as ft
        import crypto_page as cp
        st = self._state()
        cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "LIVE", "STALE", "CALL", "PUT")}
        p = cp.CryptoPanel(ft, object(), object(), cols, lambda: False, cache={"state": st, "fold_levcheck": True}, kind="dash")
        k = p.capital(st)
        self.assertAlmostEqual(k["now"], 15 + 11 + 15, places=3)   # hedge BTC LONG 26 + auto ETH SHORT 15
        self.assertAlmostEqual(k["full"], 10 * cp.ladder_cap(p.ccfg(st, "BTC", "mine", "L")) + 15, places=3)   # every side on, 10/10
        self.assertAlmostEqual(k["free"], k["fund"] - k["full"], places=6)
        def page_text():
            texts = []

            def walk(c):
                if isinstance(c, ft.Text):
                    texts.append(c.value)
                for ch in c._get_children():
                    walk(ch)
            walk(p.control)
            return " | ".join(x for x in texts if x)
        p.paint()
        j = page_text()
        for w in ("पूँजी का हिसाब", "अभी लगी", "हर सौदे के सारे औसत लगें तो लगेगी", "उतनी अलग रखने के बाद ख़ाली", "लीवरेज बदलें तो?",
                  "15x से 10x करें", "▸ BTC हेज", "▸ ऑटो बोट • सारे कॉइन", "पक्का "):
            self.assertIn(w, j)
        self.assertNotIn("जुड़ा 1/10", j)   # closed coin: only its one total line outside
        p.toggle_dash("BTC")
        p.paint()   # a repaint keeps it open
        j = page_text()
        for w in ("▾ BTC हेज", "कटा 0 बार • जुड़ा 1/10", "पूरे 10/10 पर $190", "अभी खुला", "LONG"):
            self.assertIn(w, j)
        p.toggle_dash("BTC")
        self.assertNotIn("जुड़ा 1/10", page_text())
        # every coin's total + the auto bot = the top number; booked + running = the top number
        top = float(st["mine"]["net"]) + float(st["tracks"]["filter_bot"]["net"])
        coins = sum(float((r["mine"].get(x) or {}).get("net") or 0) for r in st["coins"] for x in ("L", "S"))
        self.assertAlmostEqual(coins + float(st["tracks"]["filter_bot"]["net"]), top, places=1)
        tot, booked, run = p.pnl_parts(st)
        self.assertAlmostEqual(tot, top, places=1)
        self.assertAlmostEqual(booked + run, top, places=6)
