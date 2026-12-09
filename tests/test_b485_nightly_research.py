"""B485: nightly research - ranking, cache, next-day check, never raises."""
import os
import random
import sys
import tempfile
import unittest

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "backend"))
import nightly_research as nr  # noqa: E402

NOW = 1765300000


def _data(n=54, days=25, seed=3):
    random.seed(seed)
    daily, minute = {}, {}
    for i in range(n):
        name = "N%d" % i
        c, d = 100.0, []
        for k in range(days):
            o = c * (1 + random.uniform(-.01, .01))
            h = o * (1 + random.uniform(0, .03) * (1 + i / 30.0))
            l = o * (1 - random.uniform(0, .03))
            c = l + (h - l) * random.random()
            d.append([NOW - 86400 * (days - k), o, h, l, c, 1000])
        daily[name] = d
        minute[name] = [[NOW - 60 * (800 - k), 1, 1, 1, 100 + random.random() * i / 10.0, 1] for k in range(800)]
    return daily, minute


class Nightly(unittest.TestCase):
    def test_lists_sizes_and_order(self):
        daily, minute = _data()
        doc = nr.compute(daily, minute, [], NOW)
        self.assertEqual(len(doc["A"]), nr.A_SIZE)
        self.assertEqual(len(doc["B"]), nr.B_SIZE)
        self.assertEqual(len(doc["A"]) + len(doc["B"]) + len(doc["rest"]), 54)
        sc = [doc["rows"][k]["score"] for k in doc["A"]]
        self.assertEqual(sc, sorted(sc, reverse=True))

    def test_own_trades_move_the_score(self):
        daily, minute = _data()
        base = nr.compute(daily, minute, [], NOW)["rows"]["N30"]["score"]
        bad = [{"name": "N30", "t": NOW, "exit": {"pnl": -900.0}} for _ in range(6)]
        self.assertLess(nr.compute(daily, minute, bad, NOW)["rows"]["N30"]["score"], base)

    def test_cache_and_history(self):
        daily, minute = _data()
        td = tempfile.mkdtemp()
        d1 = nr.run(td, daily, minute, [], now=NOW)
        d2 = nr.run(td, daily, minute, [], now=NOW + 600)           # cached: same document
        self.assertEqual(d1["A"], d2["A"])
        for v in daily.values():
            v.append([NOW + 43200, 100, 103, 99, 101, 1])
        d3 = nr.run(td, daily, minute, [{"name": d1["A"][0], "t": NOW + 43300, "exit": {"pnl": 250.0}}], now=NOW + 86400)
        self.assertEqual(len(d3["history"]), 1)
        self.assertEqual(d3["history"][0]["A_n"], 1)
        self.assertTrue(any("कसौटी" in l for l in nr.lines(d3)))

    def test_garbage_never_raises(self):
        self.assertEqual(nr.compute({"X": [[1, 2]], "Y": None}, {}, [None, {"exit": 5}], NOW)["A"], [])
        self.assertIn("डेटा नहीं", nr.lines({})[0])
        nr.run("/nonexistent-dir-b485", {}, {}, [], now=NOW)


if __name__ == "__main__":
    unittest.main()
