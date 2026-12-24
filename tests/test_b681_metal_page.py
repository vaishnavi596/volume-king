"""B681: gold and silver on their own page (owner 24 Dec "हाँ, दोनों कर दो"), gold's own paper setting from the next trade of
each side, and the record-only 3-of-4 twin of the crypto auto bot."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "backend"))
import crypto_engine as ce  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "tests"))
import test_b623_crypto as t623  # noqa: E402


def fake(path, params=None, timeout=15):
    return t623.EngineTests.fake(None, path, params, timeout)


class B681Tests(unittest.TestCase):
    def engine(self, d, t):
        ce.mem_avail_mb = lambda: 400
        return ce.Engine(base=d, now=lambda: t[0], fetch=fake)

    def test_gold_switch_waits_for_a_flat_side_and_is_logged(self):
        with tempfile.TemporaryDirectory() as d:
            t = [1766140000.0]
            e = self.engine(d, t)
            tr = e.settings["coin_cfg"]["GOLD"]["track"]
            e.sides["%s|GOLD|L" % tr].update(qty=1.0, cost=100.0, first=100.0, last=100.0, n=0, margin=6.0)   # LONG runs
            e.work("GOLD", 100.0, t[0])
            self.assertEqual(e.settings["coin_cfg"]["GOLD"]["L"]["lev"], 15)       # running LONG keeps its setting
            self.assertEqual(e.settings["coin_cfg"]["GOLD"]["S"]["lev"], 5)        # flat SHORT takes gold's own
            self.assertEqual(e.settings["coin_cfg"]["GOLD"]["S"]["tp_target"], 1.0)
            self.assertEqual(e.settings["coin_cfg"]["GOLD"]["S"]["stop_pct"], 30.0)
            e.sides["%s|GOLD|L" % tr].update(qty=0.0, cost=0.0, first=0.0)
            e.work("GOLD", 100.0, t[0] + 5)
            self.assertEqual(e.settings["coin_cfg"]["GOLD"]["L"]["lev"], 5)
            self.assertEqual(e.settings["coin_cfg"]["SILVER"]["L"]["lev"], 15)      # silver unchanged
            saved = json.load(open(os.path.join(d, "settings.json")))
            self.assertIn("gold_own_v1_L", saved["migr"])
            log = [json.loads(x) for x in open(os.path.join(d, "settings-log.jsonl"))]
            self.assertEqual(len(log), 2)
            self.assertIn("coin_cfg.GOLD.S.lev", log[0]["changed"])
            # done once: the owner may change gold again and it is not undone
            e.settings["coin_cfg"]["GOLD"]["L"]["lev"] = 10
            e.work("GOLD", 100.0, t[0] + 10)
            self.assertEqual(e.settings["coin_cfg"]["GOLD"]["L"]["lev"], 10)
            self.assertEqual(len(open(os.path.join(d, "settings-log.jsonl")).readlines()), 2)

    def test_three_of_four_twin_trades_on_its_own(self):
        with tempfile.TemporaryDirectory() as d:
            t = [1766140000.0]
            e = self.engine(d, t)
            e.fsig["BTC"] = ("UP", 3, 0)   # 3 of 4: the real auto bot (needs 4) waits, the twin opens
            e.fsig["BTC"] = (None, 3, 0)
            e.regime["BTC"] = {"adx": 30.0, "atr": 1.0}
            e.work("BTC", 100.0, t[0])
            self.assertEqual(e.sides["filter_bot|BTC|L"]["qty"], 0.0)
            self.assertGreater(e.sides["%s|BTC|L" % ce.F3_TRACK]["qty"], 0)
            out = e.work("BTC", 80.0, t[0] + 60)   # the stop
            self.assertTrue(any(r["track"] == ce.F3_TRACK for r in out))
            e.save()
            st = json.load(open(os.path.join(d, "state.json")))
            self.assertEqual(st["filter3"]["cycles"], 1)
            self.assertNotIn(ce.F3_TRACK, st["tracks"])   # never in the totals
            e2 = self.engine(d, t)
            self.assertEqual(e2.f3_since, st["filter3"]["since"])

    def test_metal_page_and_hedge_page_split_the_coins(self):
        import flet as ft
        import crypto_page
        _ft, _p, st = t623.B629Tests()._panel({})
        cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "LIVE", "STALE")}
        found = {}
        for kind in ("hedge", "metal", "dash", "filter"):
            p = crypto_page.CryptoPanel(ft, object(), object(), cols, lambda: False, cache={"state": st}, kind=kind)
            p.paint()
            texts = []

            def walk(c):
                if isinstance(c, ft.Text):
                    texts.append(c.value)
                for ch in c._get_children():
                    walk(ch)
            walk(p.control)
            found[kind] = texts
        coins = lambda k: {x for x in found[k] if x in ("BTC", "ETH", "SOL", "GOLD", "SILVER")}
        self.assertEqual(coins("metal"), {"GOLD", "SILVER"} & {r["coin"] for r in st["coins"]})
        self.assertFalse(coins("hedge") & {"GOLD", "SILVER"})
        self.assertTrue(any("सोना-चाँदी • paper • नेट" in x for x in found["metal"]))
        self.assertTrue(any("धीमी चाल" in x for x in found["metal"]))
        self.assertTrue(any("रिकॉर्ड • 4 में से 3 वर्ग" in x or "रिकॉर्ड (3 में से 3 वर्ग)" in x for x in found["filter"]))


if __name__ == "__main__":
    unittest.main()


class B681CryptoLayout(unittest.TestCase):
    """no expanding child in a Column or a wrapping Row on the crypto pages (that is Flutter's endless grey box in a release build)"""

    def test_every_crypto_page_lays_out(self):
        import test_b677_delta_demo as t677
        import flet as ft
        import crypto_page
        _ft, _p, st = t623.B629Tests()._panel({})
        cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "LIVE", "STALE")}
        for kind in ("dash", "hedge", "filter", "metal"):
            for state in (st, {}):
                p = crypto_page.CryptoPanel(ft, object(), object(), cols, lambda: False, cache={"state": state}, kind=kind)
                p.paint()
                self.assertEqual(t677._layout_faults(ft, p.control), [], kind)


class B685CryptoPagesKeepGoing(unittest.TestCase):
    def test_hold_and_revive(self):
        import flet as ft
        import crypto_page
        _ft, _p, st = t623.B629Tests()._panel({})
        cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "LIVE", "STALE")}
        started = []

        class Page:
            def run_task(self, fn, *a):
                started.append(fn)
        held = {"v": True}
        p = crypto_page.CryptoPanel(ft, Page(), object(), cols, lambda: True, cache={"state": st}, kind="metal", hold=lambda: held["v"])
        p.paint()
        self.assertTrue(p.revive())
        self.assertFalse(p.revive())
        self.assertEqual(len(started), 1)
        before = list(p.live.controls)
        import asyncio
        asyncio.run(p.refresh())   # not connected: keeps the last data; held: no repaint
        self.assertEqual(p.live.controls, before)
