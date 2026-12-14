# -*- coding: utf-8 -*-
import os, sys, unittest
_R = os.path.join(os.path.dirname(__file__), "..")
for _p in (os.path.join(_R, "src"), os.path.join(_R, "backend")):
    if _p not in sys.path:
        sys.path.append(_p)
import clone_signal_runner as r

BAR = [1, 1, 2, 0.5, 1.5, 10]


class DailyCollectTests(unittest.TestCase):
    def test_failed_name_is_retried_then_filled(self):
        calls = {"A": 0, "B": 0}
        def fetch(n):
            calls[n] += 1
            return [BAR] if (n == "A" or calls[n] >= 3) else None   # B fails twice (429), then works
        got, fresh, missing = r.daily_collect(["A", "B"], {}, fetch, sleep=lambda s: None)
        self.assertEqual(sorted(got), ["A", "B"])
        self.assertEqual(missing, [])
        self.assertEqual(calls["B"], 3)

    def test_still_failing_name_keeps_old_bars(self):
        old = {"B": [[0, 1, 1, 1, 1, 1]], "GONE": [BAR]}
        got, fresh, missing = r.daily_collect(["A", "B"], old, lambda n: [BAR] if n == "A" else None, sleep=lambda s: None, passes=2)
        self.assertEqual(sorted(got), ["A", "B"])          # B kept from the old file, GONE (not in names) dropped
        self.assertEqual(got["B"], [[0, 1, 1, 1, 1, 1]])
        self.assertEqual(fresh, {"A"})
        self.assertEqual(missing, ["B"])


if __name__ == "__main__":
    unittest.main()
