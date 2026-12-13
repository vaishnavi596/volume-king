"""B555 (owner 14 Dec): no new trade before 09:30 IST."""
import unittest
from unittest import mock

import auto_bot as ab
from test_b318_auto_bot import make, ts


class EntryFrom(unittest.TestCase):
    def rule(self):
        return {"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:17", "end": "15:15"}

    def test_nothing_before_0930_then_trades(self):
        with mock.patch.object(ab, "ENTRY_FROM", "09:30"):
            t = [ts(9, 20)]
            bot, opened, _ = make(lambda: t[0])
            bot.set_config(True, 4, 2, [self.rule()])
            for _ in range(20):
                bot.step(); t[0] += 20
            self.assertEqual(opened, [])
            self.assertIn("09:30 से पहले", bot.state["status"]["NIFTY"]["why"])
            t[0] = ts(9, 31)
            for _ in range(12):
                bot.step(); t[0] += 20
            self.assertEqual(len(opened), 1)
            self.assertGreaterEqual(opened[0]["t"] if isinstance(opened[0], dict) and "t" in opened[0] else ts(9, 31), ts(9, 30))

    def test_default_is_0930(self):
        self.assertEqual(ab._hhmm(ab.ENTRY_FROM, 0), 9 * 60 + 30)


if __name__ == "__main__":
    unittest.main()
