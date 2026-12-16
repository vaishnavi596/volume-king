"""B590 (owner 16 Dec): F is made from 09:15 - while today has < 30 bars, the previous session's last bars fill the lean window."""
import sys
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "src"))
import clone_signal_runner as runner  # noqa: E402


def ist(*a):
    return datetime(*a, tzinfo=runner.IST).timestamp()


def run(t_end, n, start=100.0, step=0.5):
    return [[t_end - (n - 1 - k) * 60, start + k * step, start + k * step + 0.4, start + k * step - 0.4, start + k * step, 10] for k in range(n)]


class FFromOpen(unittest.TestCase):
    def setUp(self):
        runner.F_PREV = True
        runner.FUT_TAIL.clear()
        runner.PREV_TAIL.clear()
        runner.STOCK_STATE["fut"].pop("SBIN", None)
        self.prev = run(ist(2026, 12, 15, 15, 29), 40)
        self.today = run(ist(2026, 12, 16, 9, 24), 10, start=120.0)

    def test_with_prev_fills_to_30_then_stops(self):
        b, pv = runner.with_prev(self.today, self.prev)
        self.assertEqual((len(b), pv), (30, 20))
        self.assertEqual(b[-10:], [list(x) for x in self.today])
        full = run(ist(2026, 12, 16, 9, 50), 31, start=120.0)
        self.assertEqual(runner.with_prev(full, self.prev), (full, 0))
        self.assertEqual(runner.with_prev(self.today, None)[1], 0)
        runner.F_PREV = False
        self.assertEqual(runner.with_prev(self.today, self.prev)[1], 0)

    def test_fut_row_made_before_0945(self):
        now = ist(2026, 12, 16, 9, 25)
        self.assertIsNone(runner.fut_row(self.today, None, "2026-12-29", now, "2026-12-16"))   # old behaviour: no F
        row = runner.fut_row(self.today, None, "2026-12-29", now, "2026-12-16", prev=self.prev)
        self.assertIsNotNone(row)
        self.assertEqual((row["pv"], row["day"]), (20, "2026-12-16"))
        self.assertGreater(row["bullish"], 50)

    def test_refresh_name_keeps_prev_and_live_works(self):
        bars = self.prev + self.today
        orig = runner.post
        runner.post = lambda path, body, key, timeout=25: {"bars": bars, "oi": None}
        try:
            now = ist(2026, 12, 16, 9, 25)
            ok = runner.fut_refresh_name("k", "SBIN", {"SBIN": [0, 0, 0, "2026-12-29"]}, "2026-12-12", "2026-12-16", now)
        finally:
            runner.post = orig
        self.assertTrue(ok)
        self.assertEqual(runner.FUT_TAIL["SBIN"]["day"], "2026-12-16")
        self.assertEqual(len(runner.FUT_TAIL["SBIN"]["bars"]), 10)
        self.assertEqual(len(runner.FUT_TAIL["SBIN"]["prev"]), 30)
        self.assertEqual(runner.STOCK_STATE["fut"]["SBIN"]["pv"], 20)
        t = ist(2026, 12, 16, 9, 25, 5)
        self.assertTrue(runner.fut_live_update("SBIN", {"t": t, "px": 126.0, "oi": 0}, t))
        self.assertEqual(runner.STOCK_STATE["fut"]["SBIN"]["src"], "live")

    def test_index_prev_tail_fetched_once(self):
        calls = []
        orig = runner.post

        def fake(path, body, key, timeout=25):
            calls.append(body)
            return {"bars": self.prev}
        runner.post = fake
        try:
            a = runner.index_prev_tail("k", "NIFTY", "2026-12-16")
            b = runner.index_prev_tail("k", "NIFTY", "2026-12-16")
        finally:
            runner.post = orig
        self.assertEqual(len(calls), 1)
        self.assertEqual((calls[0]["from_date"], calls[0]["to_date"]), ("2026-12-11", "2026-12-15"))
        self.assertEqual(len(a), 30)
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
