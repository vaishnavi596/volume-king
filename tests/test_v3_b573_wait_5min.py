import os, sys, unittest
sys.path[:0] = [os.path.join(os.path.dirname(__file__), "..", "backend")]
import auto_bot as ab


class B573Wait(unittest.TestCase):
    def test_wait_is_5_min_ladder_inside(self):
        self.assertEqual(ab.WAIT_PENDING_S, 5 * 60)
        self.assertLess(ab.WAIT_FOLLOW_S, ab.WAIT_CHASE_S)
        self.assertLess(ab.WAIT_CHASE_S, ab.WAIT_PENDING_S)

    def test_limits_unchanged(self):
        self.assertEqual(ab.WAIT_MAX_PENDING, 2)
        self.assertEqual(ab.WAIT_TREND_MAX_EXT, 3.0)
        self.assertEqual(ab.WAIT_TREND_NOW_PCT, 101)
        self.assertEqual(ab.EXT_MAX, 3)


if __name__ == "__main__":
    unittest.main()
