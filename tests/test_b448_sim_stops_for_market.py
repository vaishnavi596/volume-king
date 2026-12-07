"""B448: the nightly simulator stops before the market opens."""
import os, sys, unittest
from datetime import datetime, timedelta, timezone
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "backend"))
import sim_bot  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def ts(y, m, d, hh, mm):
    return datetime(y, m, d, hh, mm, tzinfo=IST).timestamp()


class Window(unittest.TestCase):
    def test_weekday_morning_is_inside(self):
        self.assertTrue(sim_bot.market_window(ts(2026, 12, 8, 8, 45)))
        self.assertTrue(sim_bot.market_window(ts(2026, 12, 8, 9, 15)))
        self.assertTrue(sim_bot.market_window(ts(2026, 12, 8, 16, 14)))

    def test_night_and_early_morning_are_outside(self):
        self.assertFalse(sim_bot.market_window(ts(2026, 12, 8, 8, 44)))
        self.assertFalse(sim_bot.market_window(ts(2026, 12, 8, 16, 15)))
        self.assertFalse(sim_bot.market_window(ts(2026, 12, 7, 23, 30)))

    def test_weekend_is_outside(self):
        self.assertFalse(sim_bot.market_window(ts(2026, 12, 12, 10, 0)))   # Saturday


if __name__ == "__main__":
    unittest.main()
