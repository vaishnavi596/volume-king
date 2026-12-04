"""B400: no clock-based cuts by default; averaging levels and stop sit FAR (90% pullback / 2x / 3x) so a trade has room to recover."""
import os
import sys
import unittest

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "backend"))
import auto_bot as ab  # noqa: E402

SLOTS = {"सुबह 9:20-10:30": {"swing25": 0.25, "swing50": 0.33, "pull50": 0.063, "pull75": 0.112, "pull90": 0.20},
         "दोपहर 10:30-12:30": {"swing25": 0.20, "swing50": 0.26, "pull50": 0.044, "pull75": 0.078, "pull90": 0.20},
         "बाद में 12:30-14:30": {"swing25": 0.20, "swing50": 0.27, "pull50": 0.043, "pull75": 0.073, "pull90": 0.20}}


class FarLevels(unittest.TestCase):
    def levels(self, wide):
        old = ab.STUDY_WIDE
        ab.STUDY_WIDE = wide
        try:
            return ab.study_levels(SLOTS, 11 * 60, 150.0, 25500.0, 0.5)
        finally:
            ab.STUDY_WIDE = old

    def test_levels_are_farther_and_ordered(self):
        n, w = self.levels(False), self.levels(True)
        self.assertTrue(n and w)
        self.assertLess(w["levels"][0], n["levels"][0])           # level 1 deeper than before
        self.assertLess(w["levels"][1], n["levels"][1])
        self.assertLess(w["stop"], n["stop"])                     # stop farther too
        self.assertTrue(w["stop"] < w["levels"][1] < w["levels"][0] < 150.0)

    def test_nifty_distances_are_about_50_100_points(self):
        w = self.levels(True)
        step = 25500 * 0.002 * 0.5                                  # 0.2% of NIFTY x delta 0.5 = 25 premium points per 50 index points
        self.assertAlmostEqual(150.0 - w["levels"][0], step, delta=2.0)      # level 1: about 50 index points
        self.assertAlmostEqual(150.0 - w["levels"][1], 2 * step, delta=4.0)  # level 2: about 100 index points (the 40%-of-premium stop clamps it slightly)
        self.assertLessEqual(150.0 - w["stop"], 0.40 * 150.0 + 0.01)         # stop never beyond 40% of the premium

    def test_time_stop_is_off_by_default_and_square_off_off(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "backend", "auto_bot.py"), encoding="utf-8").read()
        self.assertIn('self.cfg.get("time_stop", False)', src)
        self.assertIn('"carry": True', src)


if __name__ == "__main__":
    unittest.main()
