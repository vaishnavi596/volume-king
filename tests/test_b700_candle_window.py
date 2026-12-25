"""B700 (owner 25 Dec "6 सुधार बनाओ"), fix 3: on a day after a holiday beside a weekend the 1-minute candle download goes 5 days back instead of 4,
so the 15-minute opinion is there from the start (Mon 28 and Tue 29 Dec 2026 had it only from 10:30). Every other day asks for exactly the same days."""
import os
import re
import sys
import unittest
from datetime import date, datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "backend"))
sys.path.append(os.path.join(ROOT, "src"))
import clone_signal_runner as runner  # noqa: E402
from v3_equity_session_calendar import regular_equity_day  # noqa: E402

IST = runner.IST


def at(d, h=9, m=20):
    return datetime(d.year, d.month, d.day, h, m, tzinfo=IST)


def sessions(d):
    lo = date.fromisoformat(runner.candle_from(at(d).timestamp()))
    return [lo + timedelta(k) for k in range((d - lo).days) if regular_equity_day(at(lo + timedelta(k)))]


class Window(unittest.TestCase):
    def test_after_christmas_two_sessions(self):
        self.assertEqual(sessions(date(2026, 12, 28)), [date(2026, 12, 23), date(2026, 12, 24)])
        self.assertEqual(sessions(date(2026, 12, 29)), [date(2026, 12, 24), date(2026, 12, 28)])

    def test_ordinary_days_ask_the_same_days_as_before(self):
        d, same, wide = date(2026, 1, 5), 0, 0
        while d <= date(2027, 12, 31):
            if regular_equity_day(at(d)):
                back = (d - date.fromisoformat(runner.candle_from(at(d).timestamp()))).days
                before = sum(1 for k in range(1, 5) if regular_equity_day(at(d - timedelta(k))))
                self.assertEqual(back, 4 if before >= 2 else 5, d)   # never more: 5 days is the gateway's and Dhan's limit
                same, wide = same + (back == 4), wide + (back == 5)
            d += timedelta(1)
        self.assertGreater(same, 400)
        self.assertLess(wide, 40)

    def test_fifteen_minute_opinion_possible_from_the_first_minutes(self):
        d, now = date(2026, 12, 28), at(date(2026, 12, 28), 9, 31).timestamp()
        bars = []
        for s in sessions(d) + [d]:
            t0 = at(s, 9, 15).timestamp()
            bars += [[t0 + 60 * i, 100, 101, 99, 100, 5] for i in range(375) if t0 + 60 * i + 60 <= now]
        kept = bars[-runner.CANDLE_KEEP_BARS:]
        self.assertGreaterEqual(len(runner.agg_bars(kept, 15, now)), 30)
        self.assertLess(len(bars), 4 * 375)   # fewer bars in memory than an ordinary Friday (4 sessions)

    def test_both_candle_lanes_use_it_and_futures_do_not(self):
        with open(os.path.join(ROOT, "backend", "clone_signal_runner.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertEqual(len(re.findall(r"lo = candle_from\(", src)), 2)
        for call in re.findall(r"fut_refresh_name\(key, name, \S+ (\S+),", src):
            self.assertIn(call, ("lo", "_lo", "lo_f"))
        self.assertIn("fut_refresh_name(key, name, _fut, lo_f, today_iso", src)


if __name__ == "__main__":
    unittest.main()
