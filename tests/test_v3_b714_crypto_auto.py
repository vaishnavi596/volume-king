"""B714 (owner 29 Dec 21:23 "बाकी भी सुधार लगा दें"): the crypto auto bot (paper) needs all 4 vote groups; the OI vote compares with an hour ago, but only 17-33 minutes were kept,
so it never came and the bot took no trade since 22 Dec. Now it has its own hour of OI. Nothing else may move by it: hedge, record lines, the Delta Demo's gold rule."""
import json
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tests", "backend", "src")]
import random  # noqa: E402
import tempfile  # noqa: E402

import crypto_engine as ce  # noqa: E402
import crypto_page as cp  # noqa: E402
import delta_rules as dr  # noqa: E402
import test_b700_crypto_hours as H  # noqa: E402


PRICES, RUNS = {}, {}


class Up(H.World):
    """every coin climbs with small pull-backs; `oi` gives the open interest at a moment"""
    def __init__(self, oi, drift=0.00012):
        with mock.patch.object(H.World, "__init__", lambda s: None):
            super().__init__()
        self.clock, self.calls, self.down, self.oi, self.px = H.T0 + 28 * 60, 0, False, oi, dict.fromkeys(ce.SYMBOL.values())
        if PRICES:
            self.px = PRICES
            return
        rnd = random.Random(3)
        for i, sym in enumerate(self.px):
            p, a = 100.0 * (i + 1), []
            for _ in range(33 * 1440):
                p *= 1 + drift + rnd.gauss(0, 0.0004)
                a.append(p)
            self.px[sym] = a
        PRICES.update(self.px)

    def fetch(self, path, q=None):
        got = super().fetch(path, q)
        if path != "/v2/history/candles":
            for r in got["result"]:
                r["oi"] = str(self.oi(self.clock))
        return got


def flat(t):
    return 1000.0


def rising(t):
    return 1000.0 + max(0, t - H.T0) / 60.0


class Auto(unittest.TestCase):
    def run_(self, world, minutes=130, stop=None, step=10):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        with mock.patch.object(ce, "mem_avail_mb", lambda: 400):
            e = ce.Engine(base=d.name, now=lambda: world.clock, fetch=world.fetch)
            for _ in range(minutes * 60 // step):
                e.once()
                if stop and stop(e):
                    break
                world.clock += step
        return e

    def day(self, oi):
        """130 minutes, run once for all tests that only look at the result"""
        if oi not in RUNS:
            RUNS[oi] = self.run_(Up(oi))
        return RUNS[oi]

    opened = staticmethod(lambda e: [k for k, sd in e.sides.items() if k.startswith(ce.FILTER_TRACK + "|") and (sd["qty"] or sd["cycles"])])

    def test_takes_a_trade_after_an_hour_and_not_before(self):
        w = Up(rising)
        t0 = w.clock
        e = self.run_(w, stop=self.opened)
        self.assertTrue(self.opened(e))
        self.assertTrue(all(k.endswith("|L") for k in self.opened(e)))
        self.assertGreaterEqual(w.clock - t0, 3600)
        self.assertLessEqual(w.clock - t0, 3600 + 2 * 300 + 60)                 # at the first votes after the hour
        k = self.opened(e)[0]
        self.assertAlmostEqual(e.sides[k]["margin"], 15.0)                         # its own $15 at 10x, on paper
        rec = e.sides[k]["rec"]
        self.assertEqual((rec["votes"]["OI"], rec["groups"]["O"]), (1, 1))         # the record holds the votes it went by
        self.assertIn("4/4", e.sides[k]["fwhy"])

    def test_no_new_money_no_trade(self):
        e = self.day(flat)
        self.assertEqual(self.opened(e), [])
        a = e.auto_sig["SOL"]
        self.assertEqual((a["oi"], a["g"]["O"], a["sig"]), (0, 0, None))
        self.assertGreaterEqual(a["min"], 60)

    def test_everything_else_stays_as_it_was(self):
        a, b = self.day(rising), self.day(flat)
        self.assertTrue(self.opened(a))
        own = lambda e: {k: sd for k, sd in e.sides.items() if not k.startswith(ce.FILTER_TRACK + "|")}   # noqa: E731
        self.assertEqual(own(a), own(b))                                         # hedge books, 3-of-4 line, 2x / 3x lines
        self.assertEqual((a.lean, a.fgroups, a.fsig), (b.lean, b.fgroups, b.fsig))
        ra, rb = ({r["coin"]: r for r in e.state()["coins"]} for e in (a, b))
        for c in ce.COINS:
            self.assertEqual(ra[c]["groups"], rb[c]["groups"])
            self.assertEqual(ra[c]["groups"]["g"]["O"], 0)
            self.assertEqual(dr.f3_signal(ra[c]), dr.f3_signal(rb[c]))          # what the Demo's gold rule reads
        self.assertNotIn("OI", ra["SOL"]["votes"])
        self.assertEqual(ra["SOL"]["auto"]["sig"], "UP")
        self.assertNotIn("v", ra["SOL"]["auto"])

    def test_paper_only(self):
        s = open(os.path.join(ROOT, "backend", "crypto_engine.py"), encoding="utf-8").read()
        self.assertFalse(ce.LIVE_ORDERS_ENABLED)
        for w in ("api-key", "signature", "hmac", "/v2/orders", "method=", "DELTA_"):
            self.assertNotIn(w, s)
        for f in ("delta_rules.py", "delta_demo.py"):                              # no Demo program looks at the auto bot's book or its votes
            t = open(os.path.join(ROOT, "backend", f), encoding="utf-8").read()
            self.assertNotIn("filter_bot", t)
            self.assertNotIn("auto_sig", t)
            self.assertNotIn('get("auto")', t)
            self.assertNotIn('["auto"]', t)

    def test_the_hour_old_point(self):
        pts = [(t, 1.0 * t, 2.0) for t in range(0, 7200, 60)]
        self.assertEqual(ce.oi_hour(pts, 7140)[0], 3540)
        self.assertEqual(ce.oi_hour(pts, 3600)[0], 0)
        self.assertIsNone(ce.oi_hour(pts, 3599))
        self.assertIsNone(ce.oi_hour([], 5000))
        self.assertIsNone(ce.oi_hour([(0, 1.0, 2.0), (4000, 1.0, 2.0)], 5000))      # the feed was out an hour ago: no vote, not an older one
        self.assertEqual([ce.oi_vote(o, 1000.0, p, 100.0) for o, p in ((1003, 101), (1003, 99), (1003, 100.05), (1001, 101), (900, 101))], [1, -1, 0, 0, 0])

    def test_small_in_memory_whatever_the_pace(self):
        e = self.run_(Up(rising), minutes=100, step=5)
        self.assertTrue(all(len(p) <= 90 for p in e.oi_min.values()))
        self.assertGreaterEqual(e.oi_min["BTC"][-1][0] - e.oi_min["BTC"][0][0], 4500)
        self.assertLess(e.oi_hist["BTC"][-1][0] - e.oi_hist["BTC"][0][0], 1200)     # what there was: 200 looks

    def test_right_and_wrong_of_the_new_vote_is_counted_apart(self):
        e = self.run_(Up(rising), minutes=140)
        self.assertGreater(e.shadow["OI60"]["n"], 0)
        self.assertNotIn("OI", e.shadow)
        json.dumps(e.state())


class Page(unittest.TestCase):
    def line(self, st):
        p = cp.CryptoPanel.__new__(cp.CryptoPanel) if hasattr(cp, "CryptoPanel") else None
        p.c = {"GOLD": "g"}
        p.t = lambda s, *a: s
        p.box = lambda rows, **k: rows
        return p.no_oi_line(st)

    def test_says_how_long_it_still_takes(self):
        st = lambda m: {"shadow": {"T1": {"n": 5}}, "coins": [{"coin": "SOL", "auto": {"min": m}}, {"coin": "BTC", "auto": {"min": 0}}]}   # noqa: E731
        self.assertIn("करीब 48 मिनट", self.line(st(12))[0][0])
        self.assertEqual(self.line(st(60)), [])
        self.assertIn("एक बार भी नहीं आया", self.line({"shadow": {"T1": {"n": 5}}, "coins": [{}]})[0][0])    # an older server


if __name__ == "__main__":
    unittest.main()
