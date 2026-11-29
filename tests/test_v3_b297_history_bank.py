"""B297: history bank - daily snapshots of the runner's own files + full-day candles; display/study only."""
import gzip
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
import history_bank as hb  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def ts(day, h, m):
    return datetime(2026, 11, day, h, m, tzinfo=IST).timestamp()      # 23 Nov 2026 = Monday


def put(base, name, obj, gz=False):
    raw = json.dumps(obj).encode()
    with open(os.path.join(base, name), "wb") as fh:
        fh.write(gzip.compress(raw) if gz else raw)


def seed(base, day=23, market_open=True):
    put(base, "boxes-latest.json", {"market_open": market_open, "rows": {
        "SBIN": {"T": {"b": 60, "s": 40}, "C": {"b": 50, "s": 50}, "F": {"b": 55, "s": 45, "buildup": "LONG"}, "N": {"n": 3, "heads": ["x"]},
                 "O": {"b": 70, "s": 30, "pcr": 1.1, "expiry": "2026-12-01"}, "M": {"h30": {"lean": "UP"}}, "news_tone": "GOOD"}}})
    put(base, "quotes-latest.json", {"rows": {"SBIN": {"ltp": 800.5, "chg": 0.4, "t": 1}}})
    put(base, "chains-latest.json", {"rows": {"SBIN": {"metrics": {"ce_oi": 10, "pe_oi": 12, "pcr": 1.2, "max_pain": 800, "strike_count": 20,
        "atm_window": {"rows": [{"strike": 800, "ce": {"oi": 5, "previous_oi": 4}, "pe": {"oi": 6, "previous_oi": 5}}]}}, "expiry": "2026-12-01"}}})
    put(base, "scanner-latest.json", {"rows": {"SBIN": {"5m": {"bias": "BULL", "score": 80, "count": 13}}}, "top5": {}, "super5": []})
    put(base, "oi-lock.json", {"slots": {"0920": {"SBIN": {"lean": "BULL"}}}})
    start = datetime(2026, 11, day, 9, 15, tzinfo=IST).timestamp()
    bars = [[start + 60 * i, 800, 801, 799, 800.5, 10] for i in range(375)]
    put(base, "candles-latest.json.gz", {"bars": {"SBIN": [[start - 86400, 1, 1, 1, 1, 1]] + bars}}, gz=True)


class Bank(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp()
        seed(self.base)
        self.b = hb.HistoryBank(self.base)

    def test_slot_written_once_with_compact_content(self):
        self.assertEqual(self.b.tick(ts(23, 9, 19)), [])                      # not yet
        self.assertEqual(self.b.tick(ts(23, 9, 21)), ["0920"])
        self.assertEqual(self.b.tick(ts(23, 9, 25)), [])                      # already written
        day = self.b.get("2026-11-23")
        s = day["slots"]["0920"]
        self.assertEqual(s["boxes"]["SBIN"]["O"]["pcr"], 1.1)
        self.assertEqual(s["boxes"]["SBIN"]["N"]["heads"], ["x"])
        self.assertEqual(s["quotes"]["SBIN"], [800.5, 0.4])
        self.assertEqual(s["chains"]["SBIN"]["atm"], [[800, 5, 4, 6, 5]])
        self.assertEqual(s["scanner"]["5m"]["SBIN"], ["BULL", 80, 13])
        self.assertEqual(s["oi_lock"]["0920"]["SBIN"]["lean"], "BULL")

    def test_late_runner_still_catches_slot_but_not_after_window(self):
        self.assertEqual(self.b.tick(ts(23, 10, 40)), ["1030"])               # 10 minutes late
        self.assertEqual(self.b.tick(ts(23, 12, 20)), [])                     # 20 minutes late -> missed, never invented

    def test_closed_market_and_weekend_write_nothing(self):
        seed(self.base, market_open=False)
        self.assertEqual(self.b.tick(ts(23, 9, 21)), [])
        self.assertEqual(self.b.tick(ts(28, 9, 21)), [])                      # Saturday
        self.assertEqual(self.b.days(), [])

    def test_final_slot_needs_a_trading_day_and_saves_candles(self):
        self.assertEqual(self.b.tick(ts(23, 15, 33)), [])                     # no earlier slot -> not a trading day
        self.b.tick(ts(23, 15, 21))
        self.assertEqual(self.b.tick(ts(23, 15, 33)), ["1532"])
        c = self.b.get("2026-11-23", candles=True)
        self.assertEqual(len(c["bars"]["SBIN"]), 375)                         # yesterday's bar excluded

    def test_stats_summary_and_bad_day(self):
        self.b.tick(ts(23, 9, 21))
        st = self.b.stats()
        self.assertEqual((st["days"], st["first"]), (1, "2026-11-23"))
        self.assertIn("1 दिन", hb.summary_lines(self.b)[0])
        self.assertIsNone(self.b.get("../etc/passwd"))
        self.assertIsNone(self.b.get("2026-11-24"))

    def test_wiring_and_isolation(self):
        def rd(*a):
            with open(os.path.join(ROOT, *a), encoding="utf-8") as fh:
                return fh.read()
        self.assertIn("HISTORY.tick(now)", rd("backend", "clone_signal_runner.py"))
        self.assertIn('"/clone-v2/snapshot/history-bank"', rd("backend", "clone_v2_gateway.py"))
        self.assertIn("history_bank", rd("backend", "server_report.py"))
        for n in ("trade_advisor.py", "server_paper_positions.py", "box_table.py", "analysis_quality.py"):
            p = os.path.join(ROOT, "backend", n)
            if os.path.exists(p):
                self.assertNotIn("history_bank", rd("backend", n))


if __name__ == "__main__":
    unittest.main()
