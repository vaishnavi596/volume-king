"""B294: OI lock at 9:15/9:20/9:25 for every name; scored against the close; display only - never part of any vote."""
import glob
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
import oi_lock as ol  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def ts(day, h, m, s=0):
    return datetime(2026, 11, day, h, m, s, tzinfo=IST).timestamp()      # 23 Nov 2026 is a Monday


def metrics(ce_d, pe_d, prev=1000):
    rows = [{"strike": 25000 + 50 * i, "ce": {"oi": prev + ce_d, "previous_oi": prev}, "pe": {"oi": prev + pe_d, "previous_oi": prev}} for i in range(7)]
    return {"atm_window": {"source": "dhan", "rows": rows}}


class Lock(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.v = ol.OiLock(os.path.join(self.d, "oi-lock.json"))

    def test_side_change_percent(self):
        s = ol.side_change(metrics(100, -50))
        self.assertAlmostEqual(s["ce"], 10.0)
        self.assertAlmostEqual(s["pe"], -5.0)
        self.assertEqual(ol.side_change({}), {"ce": None, "pe": None})

    def test_lock_is_first_reading_in_window_and_never_changes(self):
        snap = {"bullish": 70, "bearish": 30}
        self.assertEqual(self.v.update("NIFTY", snap, metrics(0, 100), 25000, ts(23, 9, 14)), [])               # too early
        self.assertEqual(self.v.update("NIFTY", snap, metrics(0, 100), 25010, ts(23, 9, 21)), ["0920"])
        self.assertEqual(self.v.update("NIFTY", {"bullish": 20, "bearish": 80}, metrics(100, 0), 24900, ts(23, 9, 23)), [])   # already locked
        r = self.v.snapshot()["slots"]["0920"]["NIFTY"]
        self.assertEqual((r["lean"], r["px"], r["b"]), ("BULL", 25010, 70))
        self.assertEqual(self.v.update("NIFTY", snap, metrics(0, 100), 25020, ts(23, 9, 40)), [])               # slot window over
        self.assertEqual(self.v.update("SBIN", snap, metrics(0, 100), 800, ts(23, 9, 26)), ["0920", "0925"])   # B308: 9:20 window is 10 min

    def test_no_usable_reading_waits_inside_window(self):
        self.assertEqual(self.v.update("SBIN", {}, {}, 800, ts(23, 9, 20)), [])
        self.assertEqual(self.v.update("SBIN", {"bullish": 55}, metrics(10, 10), 800, ts(23, 9, 22)), ["0920"])
        self.assertEqual(self.v.snapshot()["slots"]["0920"]["SBIN"]["lean"], "NONE")                           # 55% is not a clear lean

    def test_weekend_and_restart(self):
        self.assertEqual(self.v.update("NIFTY", {"bullish": 70}, metrics(0, 100), 25000, ts(28, 9, 20)), [])   # Saturday
        self.v.update("NIFTY", {"bullish": 70}, metrics(0, 100), 25000, ts(23, 9, 20))
        v2 = ol.OiLock(self.v.path)
        self.assertIn("NIFTY", v2.snapshot()["slots"]["0920"])

    def test_close_price_and_score_and_history(self):
        for name, b, px in (("A", 80, 100.0), ("B", 20, 100.0), ("C", 50, 100.0), ("D", 80, 100.0)):
            self.v.update(name, {"bullish": b}, metrics(0, 50), px, ts(23, 9, 20))
        for name, px in (("A", 101.0), ("B", 99.0), ("C", 105.0), ("D", 98.0)):
            self.v.update(name, {}, {}, px, ts(23, 15, 25))
        day = self.v.snapshot()
        # A bull & up = hit, B bear & down = hit, C no clear lean, D bull but fell = miss
        self.assertEqual(ol.score(day), (2, 3, 1))
        self.v.update("A", {"bullish": 80}, metrics(0, 50), 100, ts(24, 9, 20))                                  # next day archives yesterday
        self.assertEqual(self.v.history()[0]["day"], "2026-11-23")
        text = "\n".join(ol.summary_lines(self.v.snapshot(), self.v.history()))
        self.assertIn("2026-11-23", text)
        self.assertIn("2/3", text)

    def test_summary_before_any_lock(self):
        self.assertIn("अभी नहीं बना", ol.summary_lines(self.v.snapshot())[0])


class Isolation(unittest.TestCase):
    def test_never_part_of_votes_or_advice(self):
        names = ["trade_advisor.py", "scanner_engine.py", "five_engine.py", "server_paper_positions.py", "box_table.py", "analysis_quality.py"]
        paths = [os.path.join(ROOT, "backend", n) for n in names] + [os.path.join(ROOT, "src", n) for n in names]
        shown = ("main.py", "v3_oi_lock_ui.py", "clone_v2_gateway.py")   # B295: only the Home card and its fetch may know the lock
        for p in glob.glob(os.path.join(ROOT, "src", "*.py")):
            if os.path.basename(p) not in shown:
                paths.append(p)
        for p in set(paths):
            if os.path.exists(p):
                with open(p, encoding="utf-8") as fh:
                    self.assertNotIn("oi_lock", fh.read(), p)

    def test_wiring(self):
        def rd(*a):
            with open(os.path.join(ROOT, *a), encoding="utf-8") as fh:
                return fh.read()
        self.assertIn("OI_LOCK.update(", rd("backend", "clone_signal_runner.py"))
        g = rd("backend", "clone_v2_gateway.py")
        self.assertIn('"/clone-v2/snapshot/oi-lock"', g)
        self.assertIn('"vote": False', g)
        self.assertIn("oi_lock.py history_bank.py; do", rd("ops", "install_server_away_20261127.sh"))
        self.assertIn("oi_lock", rd("backend", "server_report.py"))


if __name__ == "__main__":
    unittest.main()
