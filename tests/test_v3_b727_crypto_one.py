"""B727: one crypto page beside the old ones. Every coin's paper hedge, auto bot and Demo rule under the fixed numbers; the Demo in no paper sum; another coin shuts what was open."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "src"), str(ROOT / "tests")]
import crypto_engine as ce   # noqa: E402
import rule_list   # noqa: E402
import test_b623_crypto as t623   # noqa: E402

MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
COLS = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "LIVE", "CALL", "PUT")}
SOL = {"demo_on": True, "sides": {"L": {"open": True, "n": 6, "max": 8, "pnl": 7.48, "open_net": -25.96, "warn": {"why": ["रेंज का 76% इस्तेमाल"]}}, "S": {"open": False, "pnl": 15.13}}}
RULES = {"ok": True, "eth": {"on": True, "sides": {"L": {"pnl": 4.0}, "S": {"pnl": 2.07}}}, "btc": {"on": False, "pnl": 0.0},
         "gold": {"on": True, "pnl": -2.9, "pos": {"side": 1, "size": 4, "entry": 3500.0}, "upnl": 1.5}}


def state():
    with tempfile.TemporaryDirectory() as d:
        mem, ce.mem_avail_mb = ce.mem_avail_mb, lambda: 400
        try:
            e = ce.Engine(base=os.path.join(d, "crypto"), now=lambda: 1766140000.0, fetch=t623.EngineTests.fake.__get__(t623.EngineTests()))
            e.once()
            st = json.loads(Path(d, "crypto", "state.json").read_text(encoding="utf-8"))
        finally:
            ce.mem_avail_mb = mem
    st["age"] = 2
    return st


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.st = state()

    def panel(self, cache=None, demo=True):
        import flet as ft
        import crypto_one
        self.errors = []
        cache = {} if cache is None else cache
        cache["state"] = self.st
        dc = {"demo_state": SOL, "rules_state": RULES} if demo else {}
        return crypto_one.OnePanel(ft, object(), object(), dict(COLS), lambda: False, lambda *a: self.errors.append(a), cache, dc)

    def texts(self, ctl):
        import flet as ft
        out = []

        def walk(c):
            if isinstance(c, ft.Text):
                out.append(str(c.value))
            for k in c._get_children():
                walk(k)
        walk(ctl)
        return out

    def test_all_coins_first_and_one_sum(self):
        p = self.panel()
        p.paint()
        t = self.texts(p.live)
        for s in ("सब", "BTC", "ETH", "SOL", "सोना", "चाँदी", "कुल हिसाब • पेपर", "कटे सौदे", "9  शनिवार-रविवार टूल", "पूँजी और लीवरेज की जाँच", "तुलना और सिर्फ़ रिकॉर्ड", "पेपर बोट: चालू, रोकें, सब बंद"):
            self.assertIn(s, t)
        net = sum(sum(p.figures(r)[:2]) for r in self.st["coins"])
        import crypto_page
        self.assertIn(crypto_page._m(net), t, "the sum is the paper's alone")
        self.assertIn("-$3.35", " ".join(t).replace("-3.35$", "-$3.35"), "the Demo of SOL stands in its own column")

    def test_sums_agree_with_the_old_pages(self):
        p = self.panel()
        old = p.pnl_parts(self.st)
        self.assertAlmostEqual(sum(sum(p.figures(r)[:2]) for r in self.st["coins"]), old[0], places=2)

    def test_every_coin_shows_its_fixed_numbers(self):
        import crypto_one
        for k, nos in crypto_one.RULE.items():
            p = self.panel()
            p.pick(k)
            t = self.texts(p.control)
            for no in nos:
                if no:
                    self.assertIn(str(no), t, k)
                    self.assertIn(rule_list.NAMES[no].replace("Demo ", ""), t, k)
            self.assertFalse(self.errors)
        self.assertEqual({n for v in crypto_one.RULE.values() for n in v if n}, set(range(7, 18)) - {9})

    def test_every_part_opens_without_a_fault_and_is_built_only_then(self):
        for k in (None, "BTC", "ETH", "SOL", "GOLD", "SILVER"):
            p = self.panel()
            p.pick(k)
            shut = len(self.texts(p.live))
            for f in ("closed", "weekend", "pnl", "capital", "records", "general", "bot", "hset", "policy", "detail", "auto", "gold", "demo"):
                p.flip(f)
                self.assertFalse([x for x in self.texts(p.control) if "नहीं बना" in x], (k, f))
                p.flip(f)
            self.assertEqual(len(self.texts(p.live)), shut)
            self.assertFalse(self.errors, (k, self.errors))

    def test_another_coin_shuts_what_was_open(self):
        p = self.panel()
        p.pick("BTC")
        p.flip("hset")
        p.flip("demo")
        self.assertTrue(p.demo.frame.visible)
        p.pick("ETH")
        self.assertFalse(p.is_open("hset") or p.is_open("demo") or p.demo.frame.visible)

    def test_demo_is_apart_and_warns(self):
        p = self.panel()
        p.pick("SOL")
        t = " ".join(self.texts(p.demo_head))
        for s in ("DEMO", "14", "पेपर के कुल में नहीं जुड़ता"):
            self.assertIn(s, t)
        self.assertIn("⚠ Demo SOL LONG: काट देना बेहतर, बटन नीचे Demo के अंदर", self.texts(p.live))   # B735: with the running trades on top
        self.assertFalse(self.texts(p.demo.live), "no Demo button before it is opened")
        self.assertEqual(p.demo.every, 15)
        p.flip("demo")
        self.assertEqual(p.demo.every, 5)
        self.assertIn("DEMO SOL बंद करो", " ".join(str(getattr(c, "text", "") or getattr(c, "value", "")) for c in self.flat(p.demo.live)))

    def flat(self, c):
        out = [c]
        for k in c._get_children():
            out += self.flat(k)
        return out

    def test_demo_now(self):
        import crypto_one as o
        self.assertEqual([round(x, 2) for x in o.demo_now("SOL", SOL, {})[2:4]], [22.61, -25.96])
        self.assertEqual(o.demo_now("ETH", {}, RULES)[:4], (True, True, 6.07, 0))
        self.assertEqual(o.demo_now("GOLD", {}, RULES)[2:4], (-2.9, 1.5))
        self.assertFalse(o.demo_now("BTC", {}, {})[0])

    def test_no_data_yet(self):
        p = self.panel(demo=False)
        p.state = {}
        p.paint()
        self.assertTrue(self.texts(p.live))


class Wiring(unittest.TestCase):
    def test_the_only_crypto_page(self):   # B735: the old pages are gone
        self.assertIn("NAV_ORDER=(0,1,4,2,CRYPTO_PAGE)", MAIN)
        self.assertIn("pages.append(lambda:[crypto_one_section(CRYPTO_PAGE)])", MAIN)

    def test_home_rows_open_the_coin(self):
        self.assertIn('"g_hedge":"GOLD"', MAIN)
        self.assertIn("navigate_to(CRYPTO_PAGE)", MAIN)

    def test_the_old_demo_page_shows_everything_as_before(self):
        src = (ROOT / "src" / "delta_rules_page.py").read_text(encoding="utf-8")
        self.assertIn("def rows(p, rs, sol, only=None):", src)
        for k in ("sol", "eth", "btc", "gold", "table"):
            self.assertIn('part("%s")' % k, src)


if __name__ == "__main__":
    unittest.main()
