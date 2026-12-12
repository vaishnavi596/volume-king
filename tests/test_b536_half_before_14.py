"""B536 (owner 12 Dec): before 14:00 new trades take half the lots."""
import os, sys, unittest
sys.path[:0] = [os.path.dirname(__file__), os.path.join(os.path.dirname(__file__), "..", "backend")]
import test_b318_auto_bot as T


class HalfBefore14Tests(unittest.TestCase):
    def setUp(self):
        self._old = T.ab.HALF_BEFORE
        T.ab.HALF_BEFORE = "14:00"

    def tearDown(self):
        T.ab.HALF_BEFORE = self._old

    def _lots(self, hh, mm):
        t = [T.ts(hh, mm)]
        bot, opened, _ = T.make(lambda: t[0], agree=80)
        bot.set_config(True, 4, 3, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 4, "start": "09:20", "end": "15:00"}])
        for _ in range(6):
            bot.step(); t[0] += 20
        return opened[0][3] if opened else None

    def test_half_before_14_full_after(self):
        before, after = self._lots(11, 0), self._lots(14, 5)
        self.assertIsNotNone(before)
        self.assertIsNotNone(after)
        self.assertEqual((before, after), (2, 4))


if __name__ == "__main__":
    unittest.main()
