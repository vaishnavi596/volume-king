"""B554 (owner 13 Dec audit): first sweep at the open, old-candle entry guard, trend gate inside one session."""
import unittest
from datetime import datetime, timedelta, timezone

import auto_bot as ab
import clone_signal_runner as r
from test_b318_auto_bot import make, ts as bts

IST = timezone(timedelta(hours=5, minutes=30))


def ts(y, mo, d, h, mi, s=0):
    return datetime(y, mo, d, h, mi, s, tzinfo=IST).timestamp()


class ClosedSleep(unittest.TestCase):
    def test_wakes_at_open(self):
        now = ts(2026, 12, 14, 9, 13, 0)   # Monday
        self.assertAlmostEqual(r.closed_sleep(now, 300), 122.0, delta=0.5)

    def test_far_from_open_keeps_default(self):
        self.assertEqual(r.closed_sleep(ts(2026, 12, 14, 7, 0), 300), 300)

    def test_after_open_and_weekend(self):
        self.assertEqual(r.closed_sleep(ts(2026, 12, 14, 15, 40), 300), 300)
        self.assertEqual(r.closed_sleep(ts(2026, 12, 13, 9, 13), 300), 300)   # Sunday


class TrendGateOneSession(unittest.TestCase):
    def test_previous_day_not_used(self):
        fri = ts(2026, 12, 11, 15, 0)
        mon = ts(2026, 12, 14, 9, 15)
        old = [[fri + i * 60, 100 + i * 0.5, 100 + i * 0.5 + 0.1, 100 + i * 0.5 - 0.1, 100 + i * 0.5, 1] for i in range(29)]
        new = [[mon + i * 60, 120, 120.1, 119.9, 120, 1] for i in range(3)]
        fri_only = old + [[fri + (29 + k) * 60, 115 + k, 115 + k, 115 + k, 115 + k, 1] for k in range(2)]
        self.assertIsNotNone(ab.trend_gate(fri_only, "PE"))   # inside one session the gate still works
        self.assertIsNone(ab.trend_gate(old + new, "PE"))


class LastBarGuard(unittest.TestCase):
    def rule(self):
        return {"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}

    def _bot(self, lag):
        t = [bts(10, 0)]
        bot, opened, _ = make(lambda: t[0])
        sig = bot.deps["signals"]

        def signals(n):
            b, s = sig(n)
            b = dict(b or {}, last_bar=int(t[0] - 60 - lag[0]))
            return b, s
        bot.deps["signals"] = signals
        bot.set_config(True, 4, 2, [self.rule()])
        return bot, opened, t

    def test_old_candles_block_then_fresh_trades(self):
        lag = [3 * 86400.0]   # still the last session's candles
        bot, opened, t = self._bot(lag)
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(opened, [])
        self.assertIn("कैंडल पुरानी", bot.state["status"]["NIFTY"]["why"])
        lag[0] = 30.0
        t[0] += 20; bot.step(); t[0] += 20; bot.step()
        self.assertEqual(len(opened), 1)

    def test_fresh_candles_unchanged(self):
        bot, opened, t = self._bot([20.0])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(len(opened), 1)


if __name__ == "__main__":
    unittest.main()
