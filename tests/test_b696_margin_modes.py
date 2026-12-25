"""B696: Delta Demo accounts in cross or portfolio margin, a profit that money put in or taken out never moves, one coin's share in a
shared account, and the rules page showing why ETH did not open and key C working."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "backend"))
sys.path.append(os.path.join(ROOT, "src"))
sys.path.append(os.path.join(ROOT, "tests"))
import delta_demo as dd  # noqa: E402
import delta_rules as dr  # noqa: E402
from test_b677_delta_demo import FakeDelta, Clock, make, cmd, both  # noqa: E402
from test_b693_demo_rules import Fake  # noqa: E402


class FillsDelta(FakeDelta):
    """the tiny Delta with Delta's own fills call and a margin-mode read"""
    def __init__(self, side, px=100.0, bal=1000.0, mode=None, lev_error=None):
        super().__init__(side, px=px, bal=bal)
        self.__dict__.pop("fills", None)
        self.fills_, self.mode, self.lev_error, self.fills_broken = [], mode, lev_error, False

    def fills(self, pid, since):
        if self.fills_broken:
            raise dd.DeltaError("HTTP_500 ")
        return [{"side": s, "size": q, "price": p, "commission": p * q * 0.0005} for s, q, p in self.fills_]

    def margin_mode(self):
        return self.mode

    def set_leverage(self, pid, lev):
        if self.lev_error:
            raise dd.DeltaError(self.lev_error)
        self.lev = lev

    def _fill(self, side, size, px):
        self.fills_.append((side, size, px))
        self.__dict__["fills"] = []
        try:
            super()._fill(side, size, px)
        finally:
            self.__dict__.pop("fills", None)


def mk(tmp, L, S, cfg=None, budget=None):
    clock = Clock()
    settings = {"sides": {"L": dict(lev=10, range=15, max_avg=10), "S": dict(lev=10, range=15, max_avg=10)}, "ceiling": 600}
    settings.update(cfg or {})
    with open(os.path.join(tmp, "settings.json"), "w") as f:
        json.dump(settings, f)
    return dd.Demo(tmp, {"L": L, "S": S}, now=clock, budget=budget), clock


class Pieces(unittest.TestCase):
    def test_mode_refusal_words(self):
        for m in ("HTTP_400 portfolio_margin_not_supported", "cross_margin_enabled", "HTTP_400 invalid_margin_mode", "isolated_only"):
            self.assertTrue(dd.mode_refusal(m), m)
        for m in ("HTTP_400 insufficient_margin", "HTTP_400 invalid_leverage", "HTTP_401 ", ""):
            self.assertFalse(dd.mode_refusal(m), m)

    def test_client_reads_the_mode_and_only_testnet(self):
        c = dd.Client("k", "s")
        c.request = lambda m, p, q=None, body=None, auth=True: {"margin_mode": "Portfolio"} if p == "/v2/users/trading_preferences" else None
        self.assertEqual(c.margin_mode(), "portfolio")
        c.request = lambda m, p, q=None, body=None, auth=True: {"something": 1}
        self.assertIsNone(c.margin_mode())
        self.assertTrue(dd.Client("k", "s").base.startswith("https://cdn-ind.testnet"))


# B697 (tests/test_b697_demo_pnl_fills.py) covers money moved in or out and sizes that do not grow with the balance.


class Modes(unittest.TestCase):
    def test_leverage_refused_for_the_mode_still_opens_with_the_stop_at_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            L, S = FillsDelta("L"), FillsDelta("S", lev_error="HTTP_400 portfolio_margin_leverage_not_allowed")
            d, clock = mk(tmp, L, S)
            cmd(tmp, "demo_on")
            d.tick()
            self.assertLess(S.size, 0)
            stops = [o for o in S.orders_ if o.get("stop_order_type")]
            self.assertEqual(len(stops), 1)
            self.assertEqual(int(stops[0]["size"]), abs(S.size))
            self.assertIn("leverage", d.state()["sides"]["S"]["lev_note"])

    def test_any_other_leverage_refusal_still_stops_the_open_and_says_why(self):
        with tempfile.TemporaryDirectory() as tmp:
            L, S = FillsDelta("L"), FillsDelta("S", lev_error="HTTP_400 invalid_leverage")
            d, clock = mk(tmp, L, S)
            cmd(tmp, "demo_on")
            d.tick()
            self.assertEqual(S.size, 0)
            self.assertGreater(L.size, 0)
            self.assertIn("invalid_leverage", d.state()["sides"]["S"]["order_err"])

    def test_known_portfolio_mode_passes_over_an_unworded_leverage_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            L, S = FillsDelta("L"), FillsDelta("S", mode="portfolio", lev_error="HTTP_400 bad_request")
            d, clock = mk(tmp, L, S)
            cmd(tmp, "demo_on")
            d.tick()
            self.assertLess(S.size, 0)
            self.assertEqual(d.state()["sides"]["S"]["mode"], "portfolio")

    def test_cross_account_too_small_for_the_loss_at_the_stop_opens_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            L, S = FillsDelta("L", bal=1000.0), FillsDelta("S", bal=120.0, mode="cross")   # need $129.53
            d, clock = mk(tmp, L, S)
            cmd(tmp, "demo_on")
            d.tick()
            self.assertEqual(S.size, 0)
            self.assertIn("$130 चाहिए", d.sides["S"]["block"])   # B699: need $129.53 (loss counted once)
            self.assertGreater(L.size, 0)

    def test_eth_staged_pair_held_when_portfolio_money_runs_short(self):
        with tempfile.TemporaryDirectory() as tmp:
            L, S = FillsDelta("L", bal=1000.0), FillsDelta("S", bal=50.0, mode="portfolio")   # 3 averages need $34.83, 5 need $55.79
            cfg = {"sides": {x: dict(lev=10, range=10, max_avg=3, base=10.0, avg=7.5, mult=1.1, tp=1.6) for x in ("L", "S")},
                   "trade_loss_cap": 180.0, "ceiling": 600}
            with open(os.path.join(tmp, "settings.json"), "w") as f:
                json.dump(cfg, f)
            clock = Clock()
            d = dd.Demo(tmp, {"L": L, "S": S}, now=clock, coin="ETH", staged={"max": 9})
            cmd(tmp, "demo_on")
            d.tick()
            self.assertLess(S.size, 0, "3 averages need $34.83 and fit in $50: the SHORT opens")
            for px in (102.9, 105.85, 108.9):   # the price climbs through the three averages (levels 102.86, 105.8, 108.82)
                clock.t += 5
                both(d, L, S, px)
            self.assertEqual(d.sides["S"]["n"], 3)
            self.assertEqual(d.sides["S"].get("stage"), 0)
            self.assertIn("Portfolio खाता", d.sides["S"].get("stage_hold") or "")

    def test_sol_alone_works_exactly_as_before(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp)
            self.assertIsNone(d.budget)
            cmd(tmp, "demo_on")
            d.tick()
            self.assertGreater(L.size, 0)
            self.assertLess(S.size, 0)
            self.assertIsNone(d.state()["sides"]["L"]["mode"])


class Budget(unittest.TestCase):
    def test_coin_share_blocks_and_limits_averages(self):
        with tempfile.TemporaryDirectory() as tmp:
            L, S = FillsDelta("L", bal=5000.0), FillsDelta("S", bal=5000.0)
            d, clock = mk(tmp, L, S, budget=20.0)
            cmd(tmp, "demo_on")
            d.tick()
            self.assertEqual(L.size, 0)
            self.assertIn("हिस्सा $20", d.sides["L"]["block"])

    def test_rules_give_eth_its_share(self):
        with tempfile.TemporaryDirectory() as tmp:
            pf = os.path.join(tmp, "state.json")
            with open(pf, "w") as f:
                json.dump({"at": 0, "coins": []}, f)
            clock = Clock()
            r = dr.Rules(os.path.join(tmp, "rules"), {}, now=clock, price_file=pf, h4_file=os.path.join(tmp, "h4.json"))
            r.tick()
            self.assertGreater(r.eth.budget, 150.0)
            self.assertLess(r.eth.budget, 200.0)


class RulesC(unittest.TestCase):
    def make(self, tmp, lev_error=None, mode=None):
        clock = Clock()
        pf = os.path.join(tmp, "state.json")
        row = {"coin": "GOLD", "px": 3600.0, "px_age": 3, "adx": 25.0, "atr": 0.5, "groups": {"up": 3, "dn": 0}}
        with open(pf, "w") as f:
            json.dump({"at": clock.t, "coins": [row], "settings": {"coin_fb": {"GOLD": {"base": 15.0, "lev": 10}}}}, f)
        r = dr.Rules(os.path.join(tmp, "rules"), {}, now=clock, price_file=pf, h4_file=os.path.join(tmp, "h4.json"))
        g, b = Fake(px=3600.0, cv="0.001"), Fake(px=50000.0, cv="0.001")
        if lev_error:
            def bad(pid, lev):
                raise dd.DeltaError(lev_error)
            g.set_leverage = bad
        g.margin_mode = b.margin_mode = lambda: mode   # one account (C) for both
        r.c = {"btc": b, "gold": g}
        dd._write(os.path.join(r.dir, "settings.json"), {"on": {"btc": False, "gold": True}})
        return r, g

    def test_key_c_shows_working_after_a_signed_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, g = self.make(tmp, mode="cross")
            r.tick()
            st = r.state()
            self.assertEqual(st["key_c"], "ok")
            self.assertEqual(st["mode_c"], "cross")

    def test_gold_opens_in_cross_with_the_stop_even_if_leverage_is_refused_for_the_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, g = self.make(tmp, lev_error="HTTP_400 cross_margin_leverage_fixed")
            r.tick()
            self.assertIsNotNone(r.m["gold"]["pos"])
            self.assertEqual(len([o for o in g.orders_ if o.get("stop_order_type")]), 1)

    def test_gold_other_refusal_opens_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, g = self.make(tmp, lev_error="HTTP_400 invalid_leverage")
            r.tick()
            self.assertIsNone(r.m["gold"]["pos"])
            self.assertIn("invalid_leverage", r.err.get("gold", ""))


if __name__ == "__main__":
    unittest.main()


class Page(unittest.TestCase):
    def test_rules_page_shows_eth_refusal_mode_and_key_c(self):
        import flet as ft
        import delta_demo_page as dp
        from test_b677_delta_demo import _layout_faults, B677HotfixPageStates
        from test_b693_demo_rules import Page as RulesPage

        class P:
            def run_task(self, *a):
                pass

            def open(self, *a):
                pass
        with tempfile.TemporaryDirectory() as tmp:
            rs = RulesPage("test_rules_part_paints_without_layout_faults").full_rules(tmp)
            rs["eth"]["sides"]["S"].update(order_err="HTTP_400 portfolio_margin_not_allowed", mode="portfolio")
            rs["eth"]["sides"]["L"].update(order_err="", mode="isolated", lev_note="")
            rs.update(key_c="ok", mode_c="cross")
            sol = B677HotfixPageStates("test_no_key_page_reaches_the_short_card_and_key_box")._states()["no_key"]
            cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "CALL", "PUT")}
            p = dp.DemoPanel(ft, P(), object(), cols, lambda: False, cache={"demo_state": sol, "rules_state": rs})
            p.paint()
            self.assertEqual(_layout_faults(ft, p.control), [])
            text = p.page_text()
            for w in ("SHORT: Delta ने नहीं माना: खाते का margin तरीका इसे नहीं मानता (HTTP_400 portfolio_margin_not_allowed)",
                      "SHORT खाता: Portfolio (पूरा खाता साझा) margin", "LONG खाता: Isolated (हर सौदे का अपना) margin",
                      "BTC + सोना खाता: Cross (पूरा खाता साझा) margin", "BTC + सोना (खाता C) key: चल रही ✓"):
                self.assertIn(w, text)

    def test_refusal_words(self):
        import delta_rules_page as rp
        self.assertEqual(rp.refusal_word(""), "")
        self.assertIn("margin कम", rp.refusal_word("HTTP_400 insufficient_margin"))
        self.assertEqual(rp.refusal_word("HTTP_400 something_else"), "HTTP_400 something_else")
