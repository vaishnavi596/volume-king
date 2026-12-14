# -*- coding: utf-8 -*-
import os, sys, unittest
sys.path.insert(0, os.path.dirname(__file__))
import test_b318_auto_bot as T


class PlanFallbackTests(unittest.TestCase):
    def _run(self, fallback):
        ab = T.ab
        old = (ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT, ab.ALT_ONLY_INV, ab.PLAN_FALLBACK)
        try:
            ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT, ab.ALT_ONLY_INV, ab.PLAN_FALLBACK = True, "2000-01-01", 5.0, True, fallback
            t = [T.ts(10, 0)]
            bot, opened, live = T.make(lambda: t[0], agree=80)
            bot.deps["plan"] = lambda *a: {"ok": False, "reason": "सलाह के लिए कैंडल या दैनिक इतिहास अभी कम है"}
            bot.deps["contract"] = lambda n, e, s, side: {"seg": "NSE_FNO", "sid": 5, "lot": 50}
            bot.deps["watch_raw"] = lambda *a: None
            bot.deps["px_raw"] = lambda seg, sid: 120.0
            bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "15:10"}])
            bot.step(); t[0] += 20; bot.step()
            return opened
        finally:
            ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SIMPLE_PCT, ab.ALT_ONLY_INV, ab.PLAN_FALLBACK = old

    def test_thin_history_still_trades_in_simple_mode(self):
        self.assertEqual(len(self._run(True)), 1)

    def test_switch_off_keeps_old_skip(self):
        self.assertEqual(len(self._run(False)), 0)


if __name__ == "__main__":
    unittest.main()
