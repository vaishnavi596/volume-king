"""B537 (owner 12 Dec): five names sit out until BENCH_UNTIL."""
import os, sys, unittest
sys.path[:0] = [os.path.dirname(__file__), os.path.join(os.path.dirname(__file__), "..", "backend")]
import test_b318_auto_bot as T


class BenchTests(unittest.TestCase):
    def _opened(self, bench, until):
        ab = T.ab
        old = (ab.BENCH, ab.BENCH_UNTIL)
        try:
            ab.BENCH, ab.BENCH_UNTIL = bench, until
            t = [T.ts(10, 0)]
            bot, opened, _ = T.make(lambda: t[0], agree=80)
            bot.set_config(True, 4, 3, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}])
            for _ in range(6):
                bot.step(); t[0] += 20
            return len(opened)
        finally:
            ab.BENCH, ab.BENCH_UNTIL = old

    def test_bench_until_date(self):
        self.assertEqual(self._opened({"NIFTY"}, "2999-01-01"), 0)
        self.assertEqual(self._opened({"NIFTY"}, "2000-01-01"), 1)
        self.assertEqual(self._opened({"TECHM"}, "2999-01-01"), 1)

    def test_default_list(self):
        self.assertTrue({"TECHM", "HEROMOTOCO", "SHRIRAMFIN", "TRENT", "GRASIM"} <= T.ab.BENCH or os.environ.get("BOTKING_BENCH") is not None)


if __name__ == "__main__":
    unittest.main()
