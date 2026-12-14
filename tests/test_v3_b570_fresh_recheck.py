"""B570 (owner 14 Dec "अभी लगाओ"): a name held for fresh data is looked at again ~8 s after the ask, and a fetch that brought nothing new is not waited for again."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))
import auto_bot as ab  # noqa: E402
from test_b318_auto_bot import make, ts  # noqa: E402


def rule():
    return {"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}


class Recheck(unittest.TestCase):
    def setUp(self):
        self.t = [ts(10, 0)]
        self.bot, self.opened, _ = make(lambda: self.t[0])
        self.f_at = [self.t[0] - 200]   # F computed 200 s ago, O fresh
        self.bot.deps["fresh"] = lambda n: (self.t[0] - self.f_at[0], 30.0)
        self.bot.deps["want_fresh"] = lambda n: None
        self.bot.set_config(True, 4, 2, [rule()])
        self.bot.step(); self.t[0] += 20; self.bot.step()   # confirmation, then the hold
        self.assertEqual(self.opened, [])
        self.assertIn("ताज़ा डेटा मँगाया", self.bot.state["status"]["NIFTY"]["why"])

    def test_fresh_data_trades_8s_later_not_20(self):
        self.t[0] += 3
        self.assertEqual(self.bot.fresh_recheck(), 0)   # too early
        self.f_at[0] = self.t[0]    # the asked-for futures came in
        self.t[0] += 5
        self.assertEqual(self.bot.fresh_recheck(), 1)
        self.assertEqual(len(self.opened), 1)

    def test_nothing_new_goes_on_without_another_wait(self):
        self.t[0] += 8              # F only got older: the fetch brought nothing
        self.assertEqual(self.bot.fresh_recheck(), 1)
        self.assertEqual(len(self.opened), 1)
        self.assertEqual(self.bot.state["fstat"].get("fresh_nonew"), 1)

    def test_one_look_per_ask_and_off_switch(self):
        self.f_at[0] = self.t[0] - 100   # new data came but is still old -> asks again
        self.t[0] += 8
        self.bot.fresh_recheck()
        self.assertEqual(self.opened, [])
        self.assertEqual(self.bot.fresh_recheck(), 0)   # the new ask waits its own 8 s
        old = ab.FRESH_RECHECK_S
        try:
            ab.FRESH_RECHECK_S = 0
            self.t[0] += 10
            self.assertEqual(self.bot.fresh_recheck(), 0)
        finally:
            ab.FRESH_RECHECK_S = old

    def test_gateway_calls_it(self):
        with open(os.path.join(str(ROOT), "backend", "clone_v2_gateway.py"), encoding="utf-8") as fh:
            self.assertIn("auto.fresh_recheck()", fh.read())


if __name__ == "__main__":
    unittest.main()
