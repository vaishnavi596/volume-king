"""B700 (owner 25 Dec "6 सुधार बनाओ"), fix 2: the crypto engine's running hour is the real one at every minute, and a 4-hour bar is written only
from hours that had ended when they were downloaded. Before: the hour stayed frozen until the next download (votes up to an hour old) and a
4-hour bar kept the wrong close for ever."""
import json
import os
import random
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "backend"))
import crypto_engine as ce  # noqa: E402

T0 = 1798200000 // 14400 * 14400
START = T0 - 31 * 86400


class World:
    """an exchange with one price a minute, and its true 1m / 1h candles at any moment"""
    def __init__(self, seed=7):
        rnd = random.Random(seed)
        self.clock, self.px, self.calls, self.down = T0 + 28 * 60, {}, 0, False
        for i, sym in enumerate(ce.SYMBOL.values()):
            p, a = 100.0 * (i + 1), []
            for _ in range(33 * 1440):
                p *= 1 + rnd.gauss(0, 0.0009)
                a.append(p)
            self.px[sym] = a

    def price(self, sym, t):
        return self.px[sym][(int(t) - START) // 60]

    def bars(self, sym, a, sec):
        end, out = int(self.clock), []
        for t in range(max(START, int(a) - int(a) % sec), end + 1, sec):
            v = self.px[sym][(t - START) // 60:(min(t + sec, end // 60 * 60 + 60) - START) // 60]
            if v:
                o = self.price(sym, max(t - 60, START))
                out.append({"time": t, "open": o, "high": max(v + [o]), "low": min(v + [o]), "close": v[-1], "volume": 5})
        return out

    def fetch(self, path, q=None):
        if path == "/v2/history/candles":
            if q["resolution"] == "15m":   # B705: gold's own rule, one candle every 15 minutes - counted apart
                self.gold_calls = getattr(self, "gold_calls", 0) + 1
            else:
                self.calls += 1
            if self.down:
                raise OSError("down")
            return {"result": self.bars(q["symbol"], q["start"], {"1h": 3600, "15m": 900, "1m": 60}[q["resolution"]])}
        return {"result": [{"symbol": s, "mark_price": str(self.price(s, self.clock)), "funding_rate": "0.005", "oi": "1000"} for s in self.px]}


class Hours(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir, self.w = t.name, World()
        p = mock.patch.object(ce, "mem_avail_mb", lambda: 400)
        p.start()
        self.addCleanup(p.stop)
        self.e = ce.Engine(base=self.dir, now=lambda: self.w.clock, fetch=self.w.fetch)

    def true_hours(self, c):
        return [[b["time"], b["open"], b["high"], b["low"], b["close"]] for b in self.w.bars(ce.SYMBOL[c], self.w.clock - 3 * 86400, 3600)]

    def test_hourly_closes_and_votes_right_at_every_minute(self):
        wrong = n = 0
        end = T0 + 5 * 3600
        while self.w.clock < end:
            self.e.once()
            if self.e.last_vote == self.w.clock:
                for c in ("BTC", "SOL"):
                    n += 1
                    mine = [(b[0], round(b[4], 6)) for b in self.e.h1[c][-30:]]
                    want = [(b[0], round(b[4], 6)) for b in self.true_hours(c)[-30:]]
                    wrong += mine != want
            self.w.clock += 60
        self.assertGreater(n, 80)
        self.assertEqual(wrong, 0)

    def test_h4_bar_only_from_full_hours_and_right(self):
        seen = 0
        while self.w.clock < T0 + 9 * 3600:
            self.e.once()
            if self.w.clock >= T0 + 4 * 3600:
                with open(os.path.join(self.dir, "h4.json")) as f:
                    for c, b in json.load(f)["bars"].items():
                        t, true = b[-1][0], self.w.price(ce.SYMBOL[c], b[-1][0] + 14399)
                        self.assertAlmostEqual(b[-1][4], true, places=6)
                        seen = max(seen, t)
            self.w.clock += 60
        self.assertEqual(seen, T0 + 4 * 3600)

    def test_failed_download_does_not_freeze_the_hour(self):
        self.e.once()
        self.w.down = True
        for _ in range(150):
            self.w.clock += 60
            self.e.once()
        self.e.run_votes()
        mine, want = self.e.h1["BTC"][-3:], self.true_hours("BTC")[-3:]
        self.assertEqual([b[0] for b in mine], [b[0] for b in want])
        for a, b in zip(mine[1:], want[1:]):
            self.assertAlmostEqual(a[4], b[4], delta=b[4] * 0.002)
        last = [b for b in json.load(open(os.path.join(self.dir, "h4.json")))["bars"]["BTC"]][-1][0]
        self.assertLessEqual(last + 14400, self.e.h1_to["BTC"])   # no 4-hour bar from hours we did not download whole

    def test_same_number_of_downloads(self):
        self.e.once()
        first = self.w.calls
        for _ in range(180):
            self.w.clock += 60
            self.e.once()
        self.assertLessEqual(self.w.calls - first, 3 * first)   # one set an hour, as before
        self.assertLessEqual(self.w.gold_calls, 1 + 3 * 4)   # B705: one small request per finished 15-minute candle

    def test_part_of_an_hour_gives_no_volume_vote(self):
        h1 = [[0, 1, 1, 1, 1, 9.0], [3600, 1, 2, 1, 2, 3.0]]
        m1 = [[3600 + 60 * i, 2, 2.5, 1.5, 2 + i / 100.0] for i in range(60)] + [[7200, 3, 3, 3, 3]]
        out = ce.roll_h1(h1, m1, loaded_to=3600 + 1200)
        self.assertEqual(out[0], [0, 1, 1, 1, 1, 9.0])
        self.assertEqual(out[1], [3600, 1, 2.5, 1, 2.59])   # no volume: only 20 minutes of it were known
        self.assertEqual(out[2], [7200, 3, 3, 3, 3])
        self.assertEqual(ce.roll_h1(out, m1, 3600 + 1200), out)

    def test_date_from_which_votes_are_right_is_kept(self):
        self.e.once()
        self.e.save()
        t0 = self.e.votes_ok_since
        self.w.clock += 86400
        e2 = ce.Engine(base=self.dir, now=lambda: self.w.clock, fetch=self.w.fetch)
        self.assertEqual(e2.votes_ok_since, t0)
        self.assertTrue([x for x in self.e.state()["lines"] if x.startswith("CO|वोट सही")])


if __name__ == "__main__":
    unittest.main()
