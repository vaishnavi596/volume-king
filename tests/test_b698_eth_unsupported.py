"""B698: Delta's bare "unsupported" on the leverage call (portfolio account, 25 Dec) - the open goes on with the stop at once, the
account counts as shared for the money check before the order goes out, a bare "unsupported" on any order still stops; the refused
step is named on the page; the paper comparison uses the head's open figure."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("backend", "src", "tests"):
    sys.path.append(os.path.join(ROOT, d))
import delta_demo as dd  # noqa: E402
import delta_rules as dr  # noqa: E402
from test_b677_delta_demo import Clock, cmd  # noqa: E402
from test_b696_margin_modes import FillsDelta  # noqa: E402
from test_b693_demo_rules import Fake  # noqa: E402


def mk(tmp, L, S):
    clock = Clock()
    with open(os.path.join(tmp, "settings.json"), "w") as f:
        json.dump({"sides": {x: dict(lev=10, range=15, max_avg=10) for x in ("L", "S")}, "ceiling": 600}, f)
    return dd.Demo(tmp, {"L": L, "S": S}, now=clock), clock


class OrderUnsupported(FillsDelta):
    def place(self, *a, **k):
        if not k.get("stop_type") and not k.get("reduce_only"):
            raise dd.DeltaError("HTTP_400 unsupported")
        return super().place(*a, **k)


class Demo(unittest.TestCase):
    def test_unsupported_leverage_opens_with_the_stop_at_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            L, S = FillsDelta("L"), FillsDelta("S", bal=300.0, lev_error="HTTP_400 unsupported")
            d, clock = mk(tmp, L, S)
            cmd(tmp, "demo_on")
            d.tick()
            self.assertLess(S.size, 0)
            stops = [o for o in S.orders_ if o.get("stop_order_type")]
            self.assertEqual(len(stops), 1)
            self.assertEqual(int(stops[0]["size"]), abs(S.size))
            self.assertTrue(d.sides["S"]["shared"])
            self.assertEqual(d.state()["sides"]["S"]["order_err"], "")

    def test_unsupported_leverage_with_too_little_money_sends_no_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            L, S = FillsDelta("L"), FillsDelta("S", bal=120.0, lev_error="HTTP_400 unsupported")   # need $129.53
            d, clock = mk(tmp, L, S)
            cmd(tmp, "demo_on")
            d.tick()
            self.assertEqual(S.size, 0)
            self.assertEqual(S.fills_, [], "no order went out")
            self.assertIn("$130 चाहिए", d.sides["S"]["block"])   # B699: need $129.53 (loss counted once)
            self.assertGreater(L.size, 0)

    def test_unsupported_on_the_opening_order_still_stops_and_names_the_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            L, S = FillsDelta("L"), OrderUnsupported("S")
            d, clock = mk(tmp, L, S)
            cmd(tmp, "demo_on")
            d.tick()
            self.assertEqual(S.size, 0)
            self.assertEqual(d.state()["sides"]["S"]["order_err"], "open|HTTP_400 unsupported")

    def test_other_leverage_refusal_names_the_leverage_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            L, S = FillsDelta("L"), FillsDelta("S", lev_error="HTTP_400 invalid_leverage")
            d, clock = mk(tmp, L, S)
            cmd(tmp, "demo_on")
            d.tick()
            self.assertEqual(S.size, 0)
            self.assertEqual(d.state()["sides"]["S"]["order_err"], "leverage|HTTP_400 invalid_leverage")

    def test_stop_refused_in_such_an_account_closes_the_position(self):
        with tempfile.TemporaryDirectory() as tmp:
            L, S = FillsDelta("L"), FillsDelta("S", bal=300.0, lev_error="HTTP_400 unsupported")
            S.fail_stop = True
            d, clock = mk(tmp, L, S)
            cmd(tmp, "demo_on")
            d.tick()   # opens, first stop try refused
            clock.t += 5
            d.tick()   # second try refused: the guard closes it
            self.assertEqual(S.size, 0)
            self.assertEqual(S.orders_, [])

    def test_lev_unsupported_is_only_the_bare_code(self):
        self.assertTrue(dd.lev_unsupported("HTTP_400 unsupported"))
        self.assertTrue(dd.lev_unsupported("unsupported"))
        self.assertFalse(dd.lev_unsupported("HTTP_400 unsupported_product_type_x"))
        self.assertFalse(dd.lev_unsupported("HTTP_400 insufficient_margin"))


class RulesC(unittest.TestCase):
    def make(self, tmp, bal):
        clock = Clock()
        pf = os.path.join(tmp, "state.json")
        row = {"coin": "GOLD", "px": 3600.0, "px_age": 3, "adx": 25.0, "atr": 0.5, "groups": {"up": 3, "dn": 0}}
        with open(pf, "w") as f:
            json.dump({"at": clock.t, "coins": [row], "settings": {"coin_fb": {"GOLD": {"base": 15.0, "lev": 10}}}}, f)
        r = dr.Rules(os.path.join(tmp, "rules"), {}, now=clock, price_file=pf, h4_file=os.path.join(tmp, "h4.json"))
        g, b = Fake(px=3600.0, cv="0.001"), Fake(px=50000.0, cv="0.001")
        g.bal = bal

        def unsup(pid, lev):
            raise dd.DeltaError("HTTP_400 unsupported")
        g.set_leverage = unsup
        r.c = {"btc": b, "gold": g}
        dd._write(os.path.join(r.dir, "settings.json"), {"on": {"btc": False, "gold": True}})
        return r, g

    def test_gold_opens_with_stop_when_leverage_is_unsupported(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, g = self.make(tmp, 1000.0)
            r.tick()
            self.assertIsNotNone(r.m["gold"]["pos"])
            self.assertEqual(len([o for o in g.orders_ if o.get("stop_order_type")]), 1)

    def test_gold_with_too_little_money_sends_no_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, g = self.make(tmp, 15.8)   # passes the $15 margin check (x1.05), not margin $14.76 plus the stop loss $1.18
            r.tick()
            self.assertIsNone(r.m["gold"]["pos"])
            self.assertEqual(g.size, 0)
            self.assertIn("साझा margin वाला खाता", r.m["gold"]["note"])


class Page(unittest.TestCase):
    def test_step_named_in_hindi(self):
        import delta_rules_page as rp
        self.assertEqual(rp.refusal_word("leverage|HTTP_400 unsupported"), "leverage बदलना पर: Delta इस खाते में यह नहीं मानता (HTTP_400 unsupported)")
        self.assertEqual(rp.refusal_word("open|HTTP_400 insufficient_margin"), "खुलने का ऑर्डर पर: खाते में margin कम (HTTP_400 insufficient_margin)")
        self.assertEqual(rp.refusal_word("HTTP_400 x"), "HTTP_400 x")

    def test_compare_line_uses_the_head_open_figure(self):
        import flet as ft
        import delta_demo_page as dp

        class P:
            def run_task(self, *a):
                pass
        st = {"started_at": 1, "cmp": {"L": {"net": 1.0}, "S": {"net": 2.0}},
              "sides": {"L": {"pnl": 7.48, "upnl": -2.0, "open_net": -2.62, "open": True}, "S": {"pnl": 3.79, "upnl": -4.27, "open_net": -4.89, "open": True}}}
        cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "CALL", "PUT")}
        p = dp.DemoPanel(ft, P(), object(), cols, lambda: False, cache={})
        line = p.compare_line(st).value
        self.assertIn("Demo +3.76", line.replace("$", ""))


if __name__ == "__main__":
    unittest.main()
