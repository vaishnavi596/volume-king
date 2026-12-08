import unittest
from backend import auto_bot as ab


class B455(unittest.TestCase):
    def test_constants_reverted(self):
        self.assertEqual(ab.SAME_DIR_MAX, 2)
        self.assertEqual((ab.STOCK_MIN_BOX, ab.STOCK_MIN_FILTER), (60.0, 80.0))
        self.assertGreater(ab.WAIT_TREND_NOW_PCT, 100)

    def test_flow_exit_off(self):
        self.assertFalse(ab.FLOW_EXIT_ON)
        self.assertFalse(hasattr(ab, "LOSS_PAUSE_N"))


if __name__ == "__main__":
    unittest.main()


class B457Trend(unittest.TestCase):
    def _bars(self, drift):
        return [[i * 60, 100 + i * drift, 100 + i * drift + 0.1, 100 + i * drift - 0.1, 100 + i * drift, 1] for i in range(40)]

    def test_blocks_counter_trend(self):
        up = self._bars(0.5)
        self.assertIsNotNone(ab.trend_gate(up, "PE"))
        self.assertIsNone(ab.trend_gate(up, "CE"))
        self.assertIsNotNone(ab.trend_gate(self._bars(-0.5), "CE"))

    def test_choppy_and_short_pass(self):
        flat = [[i * 60, 100, 101, 99, 100 + (i % 2), 1] for i in range(40)]
        self.assertIsNone(ab.trend_gate(flat, "PE"))
        self.assertIsNone(ab.trend_gate(self._bars(0.5)[:10], "PE"))
        self.assertIsNone(ab.trend_gate(None, "PE"))
