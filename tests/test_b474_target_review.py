"""B474: the first target is a review (profit locked, target extended), not an exit; the extended target or the locked stop ends the trade."""
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "backend"))
import server_paper_positions as sp  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


class Clock:
    def __init__(self): self.t = datetime(2026, 12, 9, 10, 0, tzinfo=IST).timestamp()
    def __call__(self): return self.t


class TargetReview(unittest.TestCase):
    def setUp(self):
        os.environ["BOTKING_TARGET_REVIEW"] = "1"
        self.addCleanup(os.environ.__setitem__, "BOTKING_TARGET_REVIEW", "0")
        os.environ.pop("BOTKING_PAPER_SQUAREOFF", None)
        self.e = sp.PaperEngine(os.path.join(tempfile.mkdtemp(), "p.json"), clock=Clock())
        self.e.open("SBIN", "BUY", 100, 100.0, 85.0, 120.0)

    def pos(self):
        return self.e.open_positions()[0]

    def test_target_does_not_close_and_locks_profit(self):
        self.assertEqual(self.e.observe({"SBIN": 120.5}), [])
        p = self.pos()
        self.assertTrue(p["target_reviewed"])
        self.assertAlmostEqual(p["stop"], 114.0)      # 100 + 70% of the 20 gain
        self.assertAlmostEqual(p["target"], 140.0)    # one more equal step

    def test_locked_stop_ends_trade_with_profit(self):
        self.e.observe({"SBIN": 121.0})
        closed = self.e.observe({"SBIN": 113.0})
        self.assertEqual(len(closed), 1)
        self.assertGreater(closed[0]["exit"], 100.0)

    def test_extended_target_closes(self):
        self.e.observe({"SBIN": 121.0})
        closed = self.e.observe({"SBIN": 141.0})
        self.assertEqual(closed[0]["reason"], "TARGET")

    def test_review_happens_only_once(self):
        self.e.observe({"SBIN": 121.0})
        self.e.observe({"SBIN": 130.0})
        self.assertAlmostEqual(self.pos()["target"], 140.0)


if __name__ == "__main__":
    unittest.main()


class NameGate(unittest.TestCase):
    def test_bad_name_record_blocks(self):
        sys.path.append(os.path.join(ROOT, "tests"))
        from test_b318_auto_bot import make, ts
        import auto_bot as ab
        bot = make(lambda: ts(9, 50))[0] if isinstance(make(lambda: ts(9, 50)), tuple) else make(lambda: ts(9, 50))
        now = ts(9, 50)
        bot.scout = [{"t": int(now) - 600 - i, "top": [["HDFCLIFE", 1, 70.0, 70.0, 70.0, 3, 600.0, {"o15": -0.2}]]} for i in range(6)]
        self.assertEqual(bot._name_today_bad("HDFCLIFE", "CE", now)[0], True)
        self.assertEqual(bot._name_today_bad("HDFCLIFE", "PE", now)[0], False)
        self.assertEqual(bot._name_today_bad("SBIN", "CE", now)[0], False)


class PostExit(unittest.TestCase):
    def test_summary(self):
        import auto_bot as ab
        j = [{"t": 1, "post": {"s0": 100.0, "t": 1, "r": {"15": 0.3, "30": -0.1}}},
             {"t": 2, "post": {"s0": 100.0, "t": 2, "r": {"15": -0.2}}}]
        out = "\n".join(ab.postexit_summary(j))
        self.assertIn("15 मिनट बाद: 2 हारे निकासों में 1 बार", out)
        self.assertIn("अभी कोई नमूना नहीं", ab.postexit_summary([])[0])


class Backfill(unittest.TestCase):
    def test_backfill(self):
        import auto_bot as ab
        t0 = 1_000_000
        ser = [[t0 + 60 * i, 100.0, 100.0, 100.0, 100.0 + (0.01 * i), 1] for i in range(-5, 90)]
        j = [{"name": "X", "side": "CE", "exit": {"t": t0, "pnl": -10.0, "reason": "STOP_LOSS"}},
             {"name": "X", "side": "PE", "exit": {"t": t0, "pnl": -10.0, "reason": "BOT_FLOW_EXIT"}},
             {"name": "X", "side": "CE", "exit": {"t": t0, "pnl": 5.0, "reason": "TARGET"}}]
        out = "\n".join(ab.postexit_backfill(j, {"X": ser}))
        self.assertIn("STOP_LOSS निकास (1)", out)
        self.assertIn("गार्ड/अन्य निकास (1)", out)
        self.assertIn("1 में से 1 लौटे", out)
