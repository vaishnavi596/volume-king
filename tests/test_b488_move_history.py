import os, sys, unittest
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "backend"))
import auto_bot as ab
from datetime import datetime, timedelta


def day_bars(d, base, n=375, step=0.1):
    t0 = datetime(2026, 12, d, 9, 15, tzinfo=ab.IST)
    out, p = [], base
    for i in range(n):
        q = p + (step if (i // 10) % 2 == 0 else -step)
        out.append([(t0 + timedelta(minutes=i)).timestamp(), p, max(p, q) + 0.05, min(p, q) - 0.05, q, 100])
        p = q
    return out


class MoveHistory(unittest.TestCase):
    def test_incremental_and_profile(self):
        m = {"AAA": day_bars(7, 100) + day_bars(8, 101)}
        h = ab.move_hist_update({}, m, {})
        self.assertEqual(len(h["AAA"]), 2)
        m["AAA"] += day_bars(9, 102)
        before = dict(h["AAA"])
        h = ab.move_hist_update(h, m, {})
        self.assertEqual(len(h["AAA"]), 3)
        for k, v in before.items():
            self.assertEqual(h["AAA"][k], v)
        p = ab.move_profile(h["AAA"], 2)
        self.assertEqual(p["n"], 2)
        self.assertGreater(p["rng"], 0)
        self.assertTrue(ab.move_lines(h, ["AAA"]))

    def test_partial_day_skipped(self):
        h = ab.move_hist_update({}, {"CCC": day_bars(7, 100, n=200)}, {})
        self.assertEqual(h["CCC"], {})

    def test_daily_fallback_and_cap(self):
        d = [[datetime(2026, 1, 1, 9, 15, tzinfo=ab.IST).timestamp() + i * 86400, 100, 102, 99, 101, 1] for i in range(ab.MH_KEEP + 5)]   # B545: the cap grew from 20 to MH_KEEP
        h = ab.move_hist_update({}, {}, {"BBB": d})
        self.assertEqual(len(h["BBB"]), ab.MH_KEEP)
        self.assertEqual(list(h["BBB"].values())[0]["src"], "d")


if __name__ == "__main__":
    unittest.main()
