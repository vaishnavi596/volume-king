import unittest
from backend import auto_bot as ab


class B455(unittest.TestCase):
    def test_constants_reverted(self):
        self.assertEqual(ab.SAME_DIR_MAX, 2)
        self.assertEqual((ab.STOCK_MIN_BOX, ab.STOCK_MIN_FILTER), (60.0, 80.0))
        self.assertGreater(ab.WAIT_TREND_NOW_PCT, 100)

    def test_pause_constants(self):
        self.assertEqual(ab.LOSS_PAUSE_N, 6)
        self.assertEqual(ab.LOSS_PAUSE_MIN, 30)


if __name__ == "__main__":
    unittest.main()
